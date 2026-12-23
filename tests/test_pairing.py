"""Exercise the owner's guided setup without access to any real adapter."""

import asyncio
import inspect
import logging
import re
import shutil
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, AsyncMock, Mock

import probatio as vol
import pytest
import scootscoot as sc
from fake_scooter import FakeScooter
from homeassistant import bootstrap, config_entries, loader
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from scootscoot.crypto import CryptoStatus, NbCrypto
from scootscoot.framing import BT_ID, CMD_AUTH, CMD_PRE_COMM, CMD_SET_PWD, SYNC1
from scootscoot.handshake import Handshake
from test_integration import ADDRESS, RADIO, SERIAL, simulate_frontend

from custom_components.ha_ninebot_x3 import link, pairing, pairing_log, protocol
from custom_components.ha_ninebot_x3.const import DOMAIN
from custom_components.ha_ninebot_x3.profiles import GT3_D, MODELS

KEY = bytes(range(16))


class Channel:
    """Simulated owner-confirmed AuthV2 replies with no radio or real credentials."""

    def __init__(self, model=GT3_D, generation="gen2", serial=SERIAL, answers=(0, 1)):
        suite = model.transport(generation).crypto
        self.board = model.ble
        self.sync = suite.sync2
        self.serial = serial.encode()
        self.crypto = NbCrypto(ecb_input=suite.ecb_input)
        self.crypto.set_key(self.serial, suite.initial_key2)
        self.commands = []
        self.answers = iter(answers)
        self.auth = bytes(reversed(range(16)))

    def reply(self, cmd, index, payload=b""):
        frame = bytes([SYNC1, self.sync, len(payload), self.board, BT_ID, cmd, index]) + payload
        self.response = self.crypto.encrypt(frame)

    async def send(self, raw):
        plain, status = self.crypto.decrypt(raw)
        assert status == CryptoStatus.OK
        cmd = plain[5]
        self.commands.append(cmd)
        if cmd == CMD_PRE_COMM:
            self.reply(cmd, 1, self.auth + self.serial)
            self.crypto.set_auth_param(self.auth)
            self.crypto.start_sn()
            self.crypto.set_key(self.serial, self.auth)
        elif cmd == CMD_SET_PWD:
            assert plain[7:] == KEY
            assert self.commands.count(CMD_SET_PWD) == 1
        else:
            assert cmd == CMD_AUTH and plain[7:] == self.serial
            self.reply(cmd, 1)

    async def recv(self, seconds):
        if self.commands[-1] == CMD_SET_PWD:
            index = next(self.answers, None)
            if index is None:
                await asyncio.sleep(seconds)
                raise TimeoutError
            self.reply(CMD_SET_PWD, index)
            if index == 1:
                self.crypto.set_key(KEY, self.auth)
        return self.response


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model,gen,serial", [(GT3_D, "gen2", SERIAL), (MODELS["f3"], "gen3", "1EFDA1234A5678")]
)
async def test_wait_for_button_without_rewriting_password(model, gen, serial, caplog):
    caplog.set_level(logging.DEBUG, logger=pairing_log.__name__)
    channel = Channel(model, gen, serial, answers=(0, 0, 1))
    save = AsyncMock(return_value=KEY)
    trace = pairing_log.PairingTrace()
    result = await pairing.negotiate(channel, serial, model, gen, save, trace=trace)
    assert result.confirmed and result.key == KEY
    assert channel.commands == [CMD_PRE_COMM, CMD_SET_PWD, CMD_AUTH]
    save.assert_awaited_once()
    assert trace.pending == 2
    for step in (
        "pre_comm_wait",
        "identity_check",
        "save_pending",
        "set_pwd_send",
        "button_wait",
        "button_confirmed",
        "auth_accepted",
    ):
        assert f"stage={step}" in caplog.text
    assert "pending=2" in caplog.text
    for secret in (
        serial,
        serial.encode().hex(),
        KEY.hex(),
        channel.auth.hex(),
        channel.response.hex(),
    ):
        assert secret not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize("key", MODELS)
async def test_every_model_pairs_over_nordic_uart(monkeypatch, key):
    """A MAX G3 exposes both services but only answers the gen2 greeting on Nordic UART."""
    model = MODELS[key]
    serial = (model.prefixes or ("TEST",))[0] + "A1234A5678"
    scooter = FakeScooter(serial, {}, board=model.ble)
    monkeypatch.setattr(pairing, "establish_connection", scooter.connect)
    monkeypatch.setattr(pairing, "prepare_key", AsyncMock(return_value=KEY))
    trace = pairing_log.PairingTrace()
    result = await pairing.provision(None, RADIO, serial, model, model.generation, trace=trace)
    assert result.confirmed and scooter.password == KEY
    assert any(step.startswith("nordic_uart:") for step in trace.timeline)


@pytest.mark.asyncio
@pytest.mark.parametrize("pending", [(), (0,), (0, 0)])
async def test_missing_ack_closes_link_without_reissuing(monkeypatch, pending, caplog):
    channel = Channel(answers=pending)
    monkeypatch.setattr(pairing, "CONFIRM_SECONDS", 0.02)
    save = AsyncMock(return_value=KEY)
    trace = pairing_log.PairingTrace()
    result = await pairing.negotiate(channel, SERIAL, GT3_D, "gen2", save, trace=trace)
    trace.step("reconnect_login")
    trace.finish("pair_reconnect_failed", sc.HandshakeFailed(KEY.hex()))
    assert "button_timeout:" in caplog.text and f"pending={len(pending)}" in caplog.text
    assert "stage=reconnect_login error=HandshakeFailed" in caplog.text
    assert KEY.hex() not in caplog.text
    assert not result.confirmed and result.key == KEY
    assert str(KEY) not in repr(result)
    assert channel.commands == [CMD_PRE_COMM, CMD_SET_PWD]
    save.assert_awaited_once()


@pytest.mark.asyncio
async def test_lost_login_reply_after_confirmed_button():
    channel = Channel(answers=(1,))
    recv = channel.recv

    async def lose_login_reply(seconds):
        if channel.commands[-1] == CMD_AUTH:
            raise TimeoutError
        return await recv(seconds)

    channel.recv = lose_login_reply
    result = await pairing.negotiate(
        channel,
        SERIAL,
        GT3_D,
        "gen2",
        AsyncMock(return_value=KEY),
        trace=pairing_log.PairingTrace(),
    )
    assert result.confirmed and result.key == KEY
    assert channel.commands == [CMD_PRE_COMM, CMD_SET_PWD, CMD_AUTH]


@pytest.mark.asyncio
async def test_rejection_stops_and_identity_checked_before_write():
    save = AsyncMock(return_value=KEY)
    channel = Channel(answers=(2,))
    with pytest.raises(sc.AuthenticationFailed):
        await pairing.negotiate(
            channel, SERIAL, GT3_D, "gen2", save, trace=pairing_log.PairingTrace()
        )
    assert channel.commands == [CMD_PRE_COMM, CMD_SET_PWD]
    channel = Channel()
    channel.serial = b"03SDG1234A1234"
    save.reset_mock()
    with pytest.raises(pairing.WrongScooter):
        await pairing.negotiate(
            channel, SERIAL, GT3_D, "gen2", save, trace=pairing_log.PairingTrace()
        )
    save.assert_not_awaited()
    assert channel.commands == [CMD_PRE_COMM]


@pytest.mark.asyncio
async def test_storage_failure_prevents_password_write():
    save = AsyncMock(side_effect=pairing.StorageFailure)
    channel = Channel()
    with pytest.raises(pairing.StorageFailure):
        await pairing.negotiate(
            channel, SERIAL, GT3_D, "gen2", save, trace=pairing_log.PairingTrace()
        )
    assert channel.commands == [CMD_PRE_COMM]


@pytest.mark.asyncio
async def test_ha_assistant(tmp_path, monkeypatch, caplog):
    shutil.copytree(Path(__file__).parents[1] / "custom_components", tmp_path / "custom_components")
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    cfg = hass.config_entries = config_entries.ConfigEntries(hass, {})
    await loader.async_get_custom_components(hass)
    assert await bootstrap.async_load_base_functionality(hass)
    hass.config.components.update({"bluetooth_adapters", "bluetooth"})
    simulate_frontend(hass, monkeypatch)
    info = SimpleNamespace(name=SERIAL, address=ADDRESS, device=RADIO, connectable=True)
    monkeypatch.setattr(bluetooth, "async_ble_device_from_address", Mock(return_value=RADIO))
    monkeypatch.setattr(bluetooth, "async_last_service_info", Mock(return_value=None))
    monkeypatch.setattr(bluetooth, "async_register_callback", Mock(return_value=lambda: None))
    monkeypatch.setattr(bluetooth, "async_track_unavailable", Mock(return_value=lambda: None))
    saved = []

    async def start(hass, device, name, model, generation, *, trace):
        key = await pairing.prepare_key(hass, name)
        saved.append(key)
        assert key == await pairing.pending_key(hass, name)
        return pairing.PairingResult(key, confirmed=len(saved) > 3)

    real_provision = pairing.provision
    submit = AsyncMock(side_effect=start)

    async def verify_session(device, name, key, model, generation, *, trace):
        assert key == saved[-1]
        progress = await cfg.flow.async_configure(fid)
        assert progress["progress_action"] == ("verify_missing" if len(saved) <= 3 else "verify")
        if len(saved) == 1:
            raise sc.AuthenticationFailed(f"{key.hex()} {name}") from TimeoutError(ADDRESS)
        if len(saved) == 2:
            raise TimeoutError(f"{name} {ADDRESS}")

    check = AsyncMock(side_effect=verify_session)
    monkeypatch.setattr(pairing, "provision", submit)
    monkeypatch.setattr(protocol, "validate", check)
    try:
        initial = await cfg.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
        fid = initial["flow_id"]
        assert initial["step_id"] == "discovered"
        initial = await cfg.flow.async_configure(fid, {})
        assert initial["step_id"] == "pair_guide"
        assert initial["data_schema"]({}) == {
            "confirm": False,
            "parked_seconds": 600,
            "active_seconds": 120,
            "detail_seconds": 3600,
        }
        assert "generation" not in initial["description_placeholders"]
        for obsolete in (
            {"password": "abc"},
            {"generation": "gen3"},
            {"action": "existing"},
            {"action": "recover"},
        ):
            with pytest.raises(vol.Invalid):
                initial["data_schema"]({"confirm": True, **obsolete})
        invalid = await cfg.flow.async_configure(fid, {"confirm": True, "parked_seconds": 2.5})
        assert invalid["errors"] == {"parked_seconds": "whole_seconds"}
        submit.assert_not_awaited()
        refused = await cfg.flow.async_configure(fid, {})
        assert refused["errors"] == {"confirm": "consent_required"}
        submit.assert_not_awaited()
        active = hass.data.setdefault(f"{DOMAIN}_pairing", set())
        active.add(SERIAL)
        await cfg.flow.async_configure(fid, {"confirm": True})
        await hass.async_block_till_done()
        busy = await cfg.flow.async_configure(fid, {})
        assert busy["errors"] == {"base": "busy"}
        submit.assert_not_awaited()
        active.clear()
        running = await cfg.flow.async_configure(fid, {"confirm": True})
        assert running["progress_action"] == "press_button"
        await hass.async_block_till_done()
        retry = await cfg.flow.async_configure(fid)
        assert retry["errors"] == {"base": "pair_reconnect_rejected"}
        assert retry["data_schema"]({}) == {
            "confirm": False,
            "parked_seconds": 600,
            "active_seconds": 120,
            "detail_seconds": 3600,
        }
        assert not cfg.async_entries(DOMAIN)
        # Retry in the same dialog, then abandon it and start from discovery.
        await cfg.flow.async_configure(fid, {"confirm": True})
        await hass.async_block_till_done()
        retry = await cfg.flow.async_configure(fid)
        assert retry["errors"] == {"base": "pair_reconnect_failed"}
        assert saved[0] != saved[1]
        assert check.await_count == 2
        failures = [
            record.getMessage()
            for record in caplog.records
            if record.name == pairing_log.__name__
            and record.levelno == logging.WARNING
            and "result=pair_reconnect_" in record.getMessage()
        ]
        assert len(failures) == 2
        assert "error=AuthenticationFailed cause=TimeoutError" in failures[0]
        assert "error=TimeoutError" in failures[1]
        assert all(
            "stage=reconnect_login" in line and "verify_missing:" in line for line in failures
        )
        assert all("reconnect_lookups=1" in line for line in failures)
        assert failures[0].split()[1] != failures[1].split()[1]
        assert SERIAL not in str(failures) and ADDRESS not in str(failures)
        assert not cfg.async_entries(DOMAIN)
        check.reset_mock()
        cfg.flow.async_abort(fid)
        flow = await cfg.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
        fid = flow["flow_id"]
        flow = await cfg.flow.async_configure(fid, {"ble_key": ""})
        assert flow["data_schema"]({}) == {
            "confirm": False,
            "parked_seconds": 600,
            "active_seconds": 120,
            "detail_seconds": 3600,
        }
        assert saved[1].hex() not in str(flow)
        running = await cfg.flow.async_configure(fid, {"confirm": True})
        assert running["progress_action"] == "press_button"
        await hass.async_block_till_done()
        result = await cfg.flow.async_configure(fid)
        assert result["type"] == "create_entry"
        entry = result["result"]
        assert len(set(saved)) == 3
        assert entry.data["password"] == saved[-1].hex()
        check.assert_awaited_once_with(RADIO, SERIAL, saved[-1], GT3_D, "gen2", trace=ANY)
        assert submit.await_count == 3
        await hass.async_block_till_done()
        assert await pairing.pending_key(hass, SERIAL) is None
        assert all(k.hex() not in caplog.text for k in saved)
        reauth = await cfg.flow.async_init(
            DOMAIN, context={"source": "reauth", "entry_id": entry.entry_id}, data=dict(entry.data)
        )
        fid = reauth["flow_id"]
        assert reauth["step_id"] == "pair_again"
        assert reauth["data_schema"]({}) == {"confirm": False}
        await cfg.flow.async_configure(reauth["flow_id"], {"confirm": True})
        await hass.async_block_till_done()
        reauthenticated = await cfg.flow.async_configure(reauth["flow_id"])
        assert reauthenticated["reason"] == "reauth_successful"
        await hass.async_block_till_done()
        assert len(set(saved)) == 4 and entry.data["password"] == saved[3].hex()
        assert await pairing.pending_key(hass, SERIAL) is None
        # Test successful provisioning via the real assistant and a simulated GATT link.
        channel = Channel(answers=(1,))
        disconnected = asyncio.Event()

        @asynccontextmanager
        async def open_link(device, profile, *, trace):
            try:
                yield channel
            finally:
                disconnected.set()

        async def check_reconnect(device, name, key, model, gen, *, trace):
            assert disconnected.is_set() and key == KEY
            assert entry.runtime_data.pairing_guard().locked()

        monkeypatch.setattr(pairing, "provision", real_provision)
        monkeypatch.setattr(pairing, "pairing_link", open_link)
        monkeypatch.setattr(pairing, "secrets", SimpleNamespace(token_bytes=lambda n: KEY))
        verify = AsyncMock(side_effect=check_reconnect)
        monkeypatch.setattr(protocol, "validate", verify)
        change = await cfg.flow.async_init(
            DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
        )
        fid = change["flow_id"]
        assert change["step_id"] == "pair_again"
        running = await cfg.flow.async_configure(fid, {"confirm": True})
        assert running["progress_action"] == "press_button"
        await hass.async_block_till_done()
        success = await cfg.flow.async_configure(fid)
        assert success["reason"] == "reconfigure_successful"
        await hass.async_block_till_done()
        assert channel.commands == [CMD_PRE_COMM, CMD_SET_PWD, CMD_AUTH]
        verify.assert_awaited_once()
        assert entry.data["password"] == KEY.hex()
        assert await pairing.pending_key(hass, SERIAL) is None
        assert KEY.hex() not in caplog.text
        assert await cfg.async_unload(entry.entry_id)
    finally:
        await hass.async_stop(force=True)


@pytest.mark.asyncio
async def test_abort_releases_connection(monkeypatch):
    client = Mock(disconnect=AsyncMock())
    channel = Mock(start=AsyncMock(), stop=AsyncMock())
    monkeypatch.setattr(pairing, "establish_connection", AsyncMock(return_value=client))
    monkeypatch.setattr(pairing, "select_transport", Mock(return_value=pairing.NORDIC_UART))
    monkeypatch.setattr(link, "select_transport", Mock())
    monkeypatch.setattr(pairing, "BleTransport", Mock(return_value=channel))
    with pytest.raises(asyncio.CancelledError):
        async with pairing.pairing_link(
            RADIO, GT3_D.transport("gen2"), trace=pairing_log.PairingTrace()
        ):
            raise asyncio.CancelledError
    channel.stop.assert_awaited_once()
    client.disconnect.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("dropped", [False, True])
async def test_pairing_disconnect_diagnostics(monkeypatch, caplog, dropped):
    caplog.set_level(logging.DEBUG, logger=pairing_log.__name__)
    client = Mock(backend_id="bluez_dbus", disconnect=AsyncMock())
    connect = AsyncMock(return_value=client)
    channel = Mock(start=AsyncMock(), stop=AsyncMock())
    monkeypatch.setattr(pairing, "establish_connection", connect)
    monkeypatch.setattr(pairing, "select_transport", Mock(return_value=pairing.NORDIC_UART))
    monkeypatch.setattr(link, "select_transport", Mock())
    monkeypatch.setattr(pairing, "BleTransport", Mock(return_value=channel))
    trace = pairing_log.PairingTrace()
    async with pairing.pairing_link(RADIO, GT3_D.transport("gen2"), trace=trace):
        callback = connect.await_args.kwargs["disconnected_callback"]
        trace.step("button_wait")
        if dropped:
            callback(client)
    callback(client)  # Normal teardown must never be reported as a radio failure.
    assert "stage=connected_bluez" in caplog.text
    assert "stage=nordic_uart" in caplog.text
    assert ("link_loss=button_wait@" in caplog.text) is dropped
    assert ("link_loss=" in caplog.text) is dropped
    assert trace.stage == "disconnect"


@pytest.mark.asyncio
@pytest.mark.parametrize("valid", [False, True])
async def test_verification_diagnostics(monkeypatch, caplog, valid):
    caplog.set_level(logging.DEBUG, logger=pairing_log.__name__)
    trace = pairing_log.PairingTrace()
    session = SimpleNamespace(
        serial=SERIAL, read_raw=AsyncMock(return_value=b"\x31\x00" if valid else None)
    )

    @asynccontextmanager
    async def connected(self):
        yield session

    monkeypatch.setattr(sc.Scooter, "session", connected)
    if valid:
        await protocol.validate(RADIO, SERIAL, KEY, trace=trace)
        trace.finish(None)
        assert "result=verified stage=reading_verified" in caplog.text
        assert all(
            r.levelno < logging.WARNING for r in caplog.records if r.name == pairing_log.__name__
        )
    else:
        with pytest.raises(protocol.NoMeasurements) as err:
            await protocol.validate(RADIO, SERIAL, KEY, trace=trace)
        trace.finish("pair_no_reading", err.value)
        assert "response_missing" in caplog.text and "error=NoMeasurements" in caplog.text
    assert "stage=verify_identity" in caplog.text
    assert "stage=read_vcu_battery" in caplog.text
    assert all(value not in caplog.text for value in (SERIAL, ADDRESS, KEY.hex()))


def test_trace_durations_and_private_exception_data(monkeypatch, caplog):
    monkeypatch.setattr(pairing_log, "monotonic", Mock(side_effect=[0, 1, 3, 5, 6]))
    trace = pairing_log.PairingTrace()
    trace.step("button_wait")
    trace.disconnected()
    trace.step("reconnect_login")
    try:
        raise sc.ProtocolError(f"{SERIAL} {KEY.hex()}") from ValueError(ADDRESS)
    except sc.ProtocolError as exc:
        trace.finish("pair_reconnect_protocol", exc)
    assert "elapsed_ms=6000" in caplog.text
    assert "link_loss=button_wait@3000ms" in caplog.text
    assert "durations_ms=[start:1000,button_wait:4000,reconnect_login:1000]" in caplog.text
    assert "error=ProtocolError cause=ValueError" in caplog.text
    assert all(value not in caplog.text for value in (SERIAL, ADDRESS, KEY.hex()))
    assert not any(record.exc_info for record in caplog.records)


def test_library_errors_become_fixed_categories():
    """Fail when a library update rewords or adds a ProtocolError in the handshake."""
    source = inspect.getsource(Handshake)
    raised = re.findall(r'msg = (?:\(\s*)?f?"([^"]*)"\s*(?:\)\s*)?raise ProtocolError', source)
    assert len(raised) == source.count("raise ProtocolError") == 7
    secret = KEY.hex()
    for message in raised:
        category = pairing_log.fault(sc.ProtocolError(f"{message}{secret}"))
        assert category not in ("other", "none") and secret not in category
    assert pairing_log.fault(sc.ProtocolError(secret)) == "other"


def test_notifications_and_frames_are_counted_separately():
    trace = pairing_log.PairingTrace()
    trace.step("button_wait", listen=True)
    assert trace.rx == {"button_wait": [0, 0, 0, 0]}
    assembler = link.MeteredAssembler(trace)
    frame = bytes([SYNC1, 0xA5, 16]) + bytes(26)
    assert assembler.feed(frame[:20]) == []
    assert trace.rx["button_wait"] == [1, 0, 0, 1]
    assert assembler.feed(frame[20:]) == [frame]
    assert trace.rx["button_wait"] == [2, 1, 0, 0]
    assert assembler.feed(b"\0\0\0") == []
    assert trace.rx["button_wait"] == [3, 1, 1, 0]


@pytest.mark.parametrize(
    "mtu,characteristic,expected",
    [(23, 244, 244), (23, 20, 20), (247, 20, 244), (23, None, 20)],
)
def test_negotiated_write_size(mtu, characteristic, expected):
    found = characteristic and SimpleNamespace(max_write_without_response_size=characteristic)
    client = SimpleNamespace(
        mtu_size=mtu, services=SimpleNamespace(get_characteristic=lambda uuid: found)
    )
    assert link.write_limit(client, pairing.NORDIC_UART) == expected


@pytest.mark.asyncio
async def test_proxy_backend_is_recognized(monkeypatch):
    client = Mock(backend_id=type(partial(object)).__name__, disconnect=AsyncMock())
    monkeypatch.setattr(pairing, "establish_connection", AsyncMock(return_value=client))
    monkeypatch.setattr(pairing, "select_transport", Mock(return_value=pairing.NORDIC_UART))
    monkeypatch.setattr(link, "select_transport", Mock())
    monkeypatch.setattr(
        pairing, "BleTransport", Mock(return_value=Mock(start=AsyncMock(), stop=AsyncMock()))
    )
    trace = pairing_log.PairingTrace()
    async with pairing.pairing_link(RADIO, GT3_D.transport("gen2"), trace=trace):
        assert any(step.startswith("connected_proxy:") for step in trace.timeline)

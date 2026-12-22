"""Exercise the owner's guided setup without access to any real adapter."""

import asyncio
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import probatio as vol
import pytest
import scootscoot as sc
from homeassistant import bootstrap, config_entries, loader
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from scootscoot.crypto import CryptoStatus, NbCrypto
from scootscoot.framing import BT_ID, CMD_AUTH, CMD_PRE_COMM, CMD_SET_PWD, SYNC1
from test_integration import ADDRESS, RADIO, SERIAL

from custom_components.ha_ninebot_x3 import pairing, protocol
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
async def test_wait_for_button_without_rewriting_password(model, gen, serial):
    channel = Channel(model, gen, serial, answers=(0, 0, 1))
    save = AsyncMock(return_value=KEY)
    result = await pairing.negotiate(channel, serial, model, gen, save)
    assert result.confirmed and result.key == KEY
    assert channel.commands == [CMD_PRE_COMM, CMD_SET_PWD, CMD_AUTH]
    save.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("pending", [(), (0,), (0, 0)])
async def test_missing_ack_closes_link_without_reissuing(monkeypatch, pending):
    channel = Channel(answers=pending)
    monkeypatch.setattr(pairing, "CONFIRM_SECONDS", 0.02)
    save = AsyncMock(return_value=KEY)
    result = await pairing.negotiate(channel, SERIAL, GT3_D, "gen2", save)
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
    result = await pairing.negotiate(channel, SERIAL, GT3_D, "gen2", AsyncMock(return_value=KEY))
    assert result.confirmed and result.key == KEY
    assert channel.commands == [CMD_PRE_COMM, CMD_SET_PWD, CMD_AUTH]


@pytest.mark.asyncio
async def test_rejection_stops_and_identity_checked_before_write():
    save = AsyncMock(return_value=KEY)
    channel = Channel(answers=(2,))
    with pytest.raises(sc.AuthenticationFailed):
        await pairing.negotiate(channel, SERIAL, GT3_D, "gen2", save)
    assert channel.commands == [CMD_PRE_COMM, CMD_SET_PWD]
    channel = Channel()
    channel.serial = b"03SDG1234A1234"
    save.reset_mock()
    with pytest.raises(pairing.WrongScooter):
        await pairing.negotiate(channel, SERIAL, GT3_D, "gen2", save)
    save.assert_not_awaited()
    assert channel.commands == [CMD_PRE_COMM]


@pytest.mark.asyncio
async def test_storage_failure_prevents_password_write():
    save = AsyncMock(side_effect=pairing.StorageFailure)
    channel = Channel()
    with pytest.raises(pairing.StorageFailure):
        await pairing.negotiate(channel, SERIAL, GT3_D, "gen2", save)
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
    info = SimpleNamespace(name=SERIAL, address=ADDRESS, device=RADIO, connectable=True)
    monkeypatch.setattr(bluetooth, "async_ble_device_from_address", Mock(return_value=RADIO))
    monkeypatch.setattr(bluetooth, "async_last_service_info", Mock(return_value=None))
    monkeypatch.setattr(bluetooth, "async_register_callback", Mock(return_value=lambda: None))
    monkeypatch.setattr(bluetooth, "async_track_unavailable", Mock(return_value=lambda: None))
    saved = []

    async def start(hass, device, name, model, generation):
        key = await pairing.prepare_key(hass, name)
        saved.append(key)
        assert key == await pairing.pending_key(hass, name)
        return pairing.PairingResult(key, confirmed=len(saved) > 3)

    real_provision = pairing.provision
    submit = AsyncMock(side_effect=start)

    async def verify_session(device, name, key, model, generation):
        assert key == saved[-1]
        progress = await cfg.flow.async_configure(fid)
        assert progress["progress_action"] == ("verify_missing" if len(saved) <= 3 else "verify")
        if len(saved) == 1:
            raise sc.AuthenticationFailed
        if len(saved) == 2:
            raise TimeoutError

    check = AsyncMock(side_effect=verify_session)
    monkeypatch.setattr(pairing, "provision", submit)
    monkeypatch.setattr(protocol, "validate", check)
    try:
        initial = await cfg.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
        fid = initial["flow_id"]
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
        assert retry["errors"] == {"base": "pair_timeout"}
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
        assert retry["errors"] == {"base": "pair_timeout"}
        assert saved[0] != saved[1]
        assert check.await_count == 2
        assert not cfg.async_entries(DOMAIN)
        check.reset_mock()
        cfg.flow.async_abort(fid)
        flow = await cfg.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
        fid = flow["flow_id"]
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
        check.assert_awaited_once_with(RADIO, SERIAL, saved[-1], GT3_D, "gen2")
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
        async def open_link(device, profile):
            try:
                yield channel
            finally:
                disconnected.set()

        async def check_reconnect(device, name, key, model, gen):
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
    monkeypatch.setattr(pairing, "select_transport", Mock(return_value=object()))
    monkeypatch.setattr(pairing, "BleTransport", Mock(return_value=channel))
    with pytest.raises(asyncio.CancelledError):
        async with pairing.pairing_link(RADIO, GT3_D.transport("gen2")):
            raise asyncio.CancelledError
    channel.stop.assert_awaited_once()
    client.disconnect.assert_awaited_once()

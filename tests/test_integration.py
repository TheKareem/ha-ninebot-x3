"""Run a real HA config entry and platforms with a simulated BLE radio."""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
import struct
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fake_scooter import FakeScooter
from homeassistant import bootstrap, config_entries, loader
from homeassistant.components import bluetooth, websocket_api
from homeassistant.components.sensor import async_rounded_state
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from scootscoot import client as library
from scootscoot.framing import CMD_AUTH, CMD_PRE_COMM, CMD_SET_PWD

from custom_components.ha_ninebot_x3 import (
    card,
    coordinator,
    number,
    pairing,
    pairing_flow,
    protocol,
    shfw,
)
from custom_components.ha_ninebot_x3.const import DOMAIN
from custom_components.ha_ninebot_x3.diagnostics import async_get_config_entry_diagnostics
from custom_components.ha_ninebot_x3.profiles import MODELS

SERIAL = "03SDH1234A0001"
ADDRESS = "C0:FF:EE:00:00:01"
RADIO = SimpleNamespace(name=SERIAL, address=ADDRESS)
FIXTURE = json.loads(Path(__file__).with_name("sample.json").read_text())


class Session:
    serial = SERIAL

    def __init__(self):
        self.calls = []
        self.data = FIXTURE.copy()

    async def read_raw(self, board, index, size, **options):
        boards = protocol.ADDRESS | {"MCU": 0x02}
        name = next(k for k, v in boards.items() if v == board)
        token = f"{name}:0x{index:02X}"
        self.calls.append(token)
        raw = self.data.get(token)
        return bytes.fromhex(raw) if raw else None


def simulate_frontend(hass, monkeypatch):
    """The dashboard card needs a web server, which these tests do not start."""
    hass.config.components.update({"http", "frontend"})
    hass.http = SimpleNamespace(async_register_static_paths=AsyncMock())
    load_card = Mock()
    monkeypatch.setattr(card, "add_extra_js_url", load_card)
    return load_card


@pytest.mark.asyncio
async def test_real_ha_entry(tmp_path, monkeypatch):
    shutil.copytree(Path(__file__).parents[1] / "custom_components", tmp_path / "custom_components")
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await loader.async_get_custom_components(hass)
    assert await bootstrap.async_load_base_functionality(hass)
    hass.config.components.add("bluetooth_adapters")
    hass.config.components.add("bluetooth")
    load_card = simulate_frontend(hass, monkeypatch)
    info = SimpleNamespace(
        name=SERIAL, address=ADDRESS, connectable=True, device=RADIO, rssi=-66, time=monotonic()
    )
    latest = Mock(return_value=info)
    resolve = Mock(return_value=RADIO)
    session = Session()
    subscriptions = []

    def subscribe(*args, **kwargs):
        off = Mock(return_value=None)
        subscriptions.append(off)
        return off

    @asynccontextmanager
    async def connect(self):
        yield session

    monkeypatch.setattr(protocol.sc.Scooter, "session", connect)
    monkeypatch.setattr(bluetooth, "async_last_service_info", latest)
    monkeypatch.setattr(bluetooth, "async_ble_device_from_address", resolve)
    monkeypatch.setattr(bluetooth, "async_register_callback", subscribe)
    monkeypatch.setattr(bluetooth, "async_track_unavailable", subscribe)
    sightings = Mock(return_value=[])
    paths = Mock(return_value=[])
    monkeypatch.setattr(bluetooth, "async_scanner_devices_by_address", paths)
    monkeypatch.setattr(bluetooth, "async_scanner_count", Mock(return_value=2))
    scan = AsyncMock()
    monkeypatch.setattr(bluetooth, "async_request_active_scan", scan)
    monkeypatch.setattr(bluetooth, "async_discovered_service_info", sightings)
    try:
        cfg = hass.config_entries
        blocked = SimpleNamespace(**(vars(info) | {"connectable": False}))
        reject = await cfg.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=blocked)
        assert reject["reason"] == "not_supported"
        manual = await cfg.flow.async_init(DOMAIN, context={"source": "user"})
        assert manual["type"] == "menu" and manual["step_id"] == "empty"
        assert manual["menu_options"] == ["rescan"]
        retry = {"next_step_id": "rescan"}
        scan.side_effect = TimeoutError
        failed = await cfg.flow.async_configure(manual["flow_id"], retry.copy())
        assert failed["step_id"] == "scan_failed" and failed["menu_options"] == ["rescan"]
        scan.side_effect = None
        again = await cfg.flow.async_configure(manual["flow_id"], retry.copy())
        assert again["step_id"] == "empty" and again["flow_id"] == manual["flow_id"]
        sightings.return_value = [info]
        manual = await cfg.flow.async_configure(manual["flow_id"], retry.copy())
        assert manual["step_id"] == "user" and scan.await_count == 4
        manual = await cfg.flow.async_configure(manual["flow_id"], {"address": "rescan"})
        assert manual["step_id"] == "user" and scan.await_count == 5
        selected = await cfg.flow.async_configure(manual["flow_id"], {"address": ADDRESS})
        assert selected["step_id"] == "pair_guide"
        cfg.flow.async_abort(manual["flow_id"])
        # Actual GT3 D advertisement shape with the local name missing on one path.
        from custom_components.ha_ninebot_x3.profiles import NORDIC_UART

        unnamed = SimpleNamespace(
            name=ADDRESS,
            address=ADDRESS,
            connectable=True,
            device=SimpleNamespace(name=None),
            rssi=-80,
            manufacturer_data={0x434E: bytes(6)},
            service_uuids=[NORDIC_UART.service],
        )
        sightings.return_value = [unnamed]
        latest.return_value = unnamed
        # Without a name there is nothing to pair with, so only another search is offered.
        partial = await cfg.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=unnamed)
        assert partial["type"] == "abort" and partial["reason"] == "not_supported"
        partial = await cfg.flow.async_init(DOMAIN, context={"source": "user"})
        assert partial["step_id"] == "empty" and partial["menu_options"] == ["rescan"]
        assert partial["description_placeholders"]["incomplete"] == "1"
        cfg.flow.async_abort(partial["flow_id"])
        # Another scanner heard the local name in the scan response.
        paths.return_value = [
            SimpleNamespace(
                ble_device=unnamed.device, advertisement=SimpleNamespace(local_name=SERIAL)
            )
        ]
        joined = await cfg.flow.async_init(DOMAIN, context={"source": "user"})
        chosen = await cfg.flow.async_configure(joined["flow_id"], {"address": ADDRESS})
        assert chosen["step_id"] == "pair_guide"
        paths.assert_called_with(hass, ADDRESS, connectable=False)
        cfg.flow.async_abort(joined["flow_id"])
        paths.return_value = []
        sightings.side_effect = lambda h, connectable: [] if connectable else [blocked]
        empty = await cfg.flow.async_init(DOMAIN, context={"source": "user"})
        assert empty["description_placeholders"] == {
            "scanners": "2",
            "devices": "1",
            "incomplete": "1",
        }
        cfg.flow.async_abort(empty["flow_id"])
        # A complete but unknown name still leads to the model choice.
        unknown = SimpleNamespace(**(vars(unnamed) | {"name": "1XYZG1234A1234"}))
        sightings.side_effect = None
        sightings.return_value = [unknown]
        latest.return_value = unknown
        found = await cfg.flow.async_init(DOMAIN, context={"source": "user"})
        options = found["data_schema"].schema["address"].config["options"]
        assert [o["value"] for o in options] == [ADDRESS, "rescan"]
        cfg.flow.async_abort(found["flow_id"])
        model_step = await cfg.flow.async_init(
            DOMAIN, context={"source": "bluetooth"}, data=unknown
        )
        assert model_step["step_id"] == "discovered"
        model_step = await cfg.flow.async_configure(model_step["flow_id"], {})
        assert model_step["step_id"] == "model"
        assert set(model_step["data_schema"]({"profile": "x3"})) == {"profile"}
        guide = await cfg.flow.async_configure(model_step["flow_id"], {"profile": "x3"})
        assert guide["step_id"] == "pair_guide"
        assert guide["data_schema"]({})["parked_seconds"] == 600
        cfg.flow.async_abort(model_step["flow_id"])
        sightings.return_value = [info]
        latest.return_value = info
        flow = await cfg.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
        assert flow["step_id"] == "discovered"
        flow = await cfg.flow.async_configure(flow["flow_id"], {})
        assert flow["step_id"] == "pair_guide"
        provision = AsyncMock(
            side_effect=[
                pairing.PairingResult(bytes(range(16)), confirmed=False),
                pairing.PairingResult(bytes(reversed(range(16))), confirmed=True),
                pairing.PairingResult(bytes([17]) * 16, confirmed=True),
            ]
        )
        monkeypatch.setattr(pairing, "provision", provision)

        async def finish_pair(form):
            assert form["step_id"] in {"pair_guide", "pair_again"}
            values = form["data_schema"]({})
            assert not values["confirm"]
            if "parked_seconds" in values:
                assert values["parked_seconds"] == 600
                values.update(parked_seconds=45, active_seconds=15, detail_seconds=600)
            wait = await cfg.flow.async_configure(form["flow_id"], {**values, "confirm": True})
            assert wait["progress_action"] == "press_button"
            await hass.async_block_till_done()
            return await cfg.flow.async_configure(form["flow_id"])

        result = await finish_pair(flow)
        assert result["type"] == "create_entry", result["type"]
        entry = result["result"]
        await hass.async_block_till_done()
        assert entry.state == config_entries.ConfigEntryState.LOADED, entry.state
        load_card.assert_called_once_with(
            hass, f"/ha_ninebot_x3/ninebot-x3-card.js?v={card.fingerprint()}"
        )
        hass.http.async_register_static_paths.assert_awaited_once()
        installed, _ = hass.data[websocket_api.DOMAIN][f"{DOMAIN}/card"]
        page = Mock()
        installed(hass, page, {"id": 1})
        page.send_result.assert_called_once_with(1, {"version": card.fingerprint()})
        coord = entry.runtime_data
        for _ in range(50):
            if coord.data.get("status") == "ok":
                break
            await asyncio.sleep(0.01)
        assert coord.options["parked_seconds"] == 45
        assert coord.options["active_seconds"] == 15
        assert coord.update_interval.total_seconds() in (15, 45)
        assert coord.data["status"] == "ok"
        resolve.assert_called_with(hass, ADDRESS, connectable=True)
        assert entry.unique_id == SERIAL
        registry = er.async_get(hass)
        entities = er.async_entries_for_config_entry(registry, entry.entry_id)
        print("registry", len(entities), "active", sum(e.disabled_by is None for e in entities))
        lookup = {e.unique_id.removeprefix(SERIAL + "_"): e.entity_id for e in entities}
        assert len(lookup) == 135
        assert sum(e.disabled_by is None for e in entities) == 71
        assert hass.states.get(lookup["bms1_rbmssoc"]).state == "95"
        assert hass.states.get(lookup["vcu_rbattery"]).state == "72"
        assert hass.states.get(lookup["cell_delta"]).state == "2"
        for key in ("cell_01", "cell_13", "cell_min", "cell_max"):
            state = hass.states.get(lookup[key])
            shown = async_rounded_state(hass, state.entity_id, state)
            assert shown == f"{float(state.state):.3f}"
        assert hass.states.get(lookup["fault"]).state == "off"
        assert hass.states.get(lookup["refresh"]).state != "unavailable"
        assert "password" not in json.dumps(
            await async_get_config_entry_diagnostics(hass, entry), default=str
        )
        assert session.calls.count("BMS1:0xA0") == 1
        await coord.async_refresh()
        assert session.calls.count("BMS1:0xA0") == 1
        # Check early wakeups, mode changes and disabled parked polling without waiting.
        with monkeypatch.context() as timer:
            clock = Mock(return_value=coord._due - 4.5)
            timer.setattr(coordinator, "monotonic", clock)
            read = AsyncMock()
            timer.setattr(protocol, "read_vehicle", read)
            await coord.async_refresh()
            assert coord.update_interval.total_seconds() == 4.5
            read.assert_not_awaited()
            for speed, current, expected in [(0, 0, 45), (1, 0, 15), (0, -0.2, 15)]:
                clock.return_value = coord._due
                read.return_value = protocol.Snapshot(
                    {"vcu_rspeed": speed, "bms1_rbmscur": current}, None, None
                )
                await coord.async_refresh()
                assert coord.update_interval.total_seconds() == expected
                assert coord._due == clock.return_value + expected
            timer.setitem(coord.options, "parked_seconds", 0)
            clock.return_value = coord._due
            read.return_value = protocol.Snapshot({"vcu_rspeed": 0}, None, None)
            await coord.async_refresh()
            assert coord._due == float("inf")
            clock.return_value += 7200
            await coord.async_refresh()
            assert read.await_count == 4
        latest.return_value = None
        await coord.async_refresh()
        # Out of range: the last readings stay, momentary ones do not.
        assert hass.states.get(lookup["bms1_rbmssoc"]).state == "95"
        assert hass.states.get(lookup["fault"]).state == "off"
        for key in ("vcu_rspeed", "bms1_rbmscur", "bms1_power", "rssi"):
            assert hass.states.get(lookup[key]).state == "unavailable"
        # The refresh button stays pressable and says why nothing was read.
        assert hass.states.get(lookup["refresh"]).state != "unavailable"
        press = ("button", "press", {"entity_id": lookup["refresh"]})
        with pytest.raises(HomeAssistantError) as refused:
            await hass.services.async_call(*press, blocking=True)
        assert refused.value.translation_domain == DOMAIN
        assert refused.value.translation_key == "not_connected"
        assert hass.states.get(lookup["last_poll_ok"]).state == "off"
        assert hass.states.get(lookup["in_range"]).state == "off"
        latest.return_value = info
        await coord.async_refresh()
        assert session.calls.count("BMS1:0xA0") == 2
        assert hass.states.get(lookup["bms1_rbmssoc"]).state == "95"
        session.data = {}
        coord._force = True
        await coord.async_refresh()
        assert coord.data["status"] == "failed" and coord.data["failures"] == 1
        assert hass.states.get(lookup["cell_delta"]).state == "2"
        assert hass.states.get(lookup["vcu_rspeed"]).state == "unavailable"
        calls = len(session.calls)
        await coord.async_refresh()
        assert len(session.calls) == calls
        session.data = FIXTURE.copy()
        coord._force = True
        await coord.async_refresh()
        assert coord.data["status"] == "ok" and coord.data["failures"] == 0
        duplicate = await cfg.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
        assert duplicate["reason"] == "already_configured"
        options = await cfg.options.async_init(entry.entry_id)
        assert options["step_id"] == "init"
        assert options["menu_options"] == ["settings", "reconnect"]
        options = await cfg.options.async_configure(
            options["flow_id"], {"next_step_id": "settings"}
        )
        assert options["step_id"] == "settings"
        assert options["data_schema"]({})["active_seconds"] == 15
        assert "charge_sign" not in options["data_schema"]({})
        assert "second_battery" not in options["data_schema"]({})
        invalid = await cfg.options.async_configure(options["flow_id"], {"active_seconds": 15.5})
        assert invalid["errors"] == {"active_seconds": "whole_seconds"}
        session.data.update(
            {
                "VCU:0x55": "5f00",
                "BMS1:0x8D": "c800",
                "BMS1:0x92": "04000000",
                "BMS1:0x02": b"BATTERY0000001".hex(),
                "BMS2:0x02": b"BATTERY0000002".hex(),
                "BMS2:0x8C": "d914",
            }
        )
        updated = await cfg.options.async_configure(
            options["flow_id"],
            {
                "active_seconds": 90,
                "detail_seconds": 7200,
                "parked_seconds": 0,
            },
        )
        assert updated["type"] == "create_entry"
        await hass.async_block_till_done()
        assert entry.runtime_data is not coord
        assert entry.runtime_data.options["active_seconds"] == 90
        assert entry.runtime_data.update_interval.total_seconds() == 90
        assert entry.runtime_data.options["parked_seconds"] == 0
        assert entry.runtime_data.options["detail_seconds"] == 7200
        entities = er.async_entries_for_config_entry(registry, entry.entry_id)
        extended = {e.unique_id.removeprefix(SERIAL + "_"): e.entity_id for e in entities}
        assert len(extended) == 157
        assert hass.states.get(extended["charging"]).state == "on"
        assert float(hass.states.get(extended["charge_power"]).state) == 106.74
        assert float(hass.states.get(extended["bms2_rbmsvolt"]).state) == 53.37
        again = await cfg.flow.async_init(
            DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
        )
        assert provision.await_count == 1
        result = await finish_pair(again)
        assert result["reason"] == "reconfigure_successful"
        await hass.async_block_till_done()
        assert entry.runtime_data.key == bytes(reversed(range(16)))
        # A configured GT3 D stays registered while a second scooter appears later.
        manual = await cfg.flow.async_init(DOMAIN, context={"source": "user"})
        assert manual["step_id"] == "empty"
        f3_serial = "1EFDA1234A5678"
        f3_address = "C0:FF:EE:00:00:02"
        f3_radio = SimpleNamespace(name=f3_serial, address=f3_address)
        second_info = SimpleNamespace(
            **(vars(info) | {"name": f3_serial, "device": f3_radio, "address": f3_address})
        )
        sightings.return_value = [info, second_info]
        found = await cfg.flow.async_configure(manual["flow_id"], retry.copy())
        assert found["step_id"] == "user"
        auth = await cfg.flow.async_configure(found["flow_id"], {"address": f3_address})
        assert auth["description_placeholders"]["model"] == "Ninebot F3 / F3 Pro"
        session.serial = f3_serial
        resolve.return_value = f3_radio
        latest.return_value = second_info
        result = await finish_pair(auth)
        assert [c.args[-1] for c in provision.await_args_list] == ["gen2", "gen2", "gen2"]
        assert result["type"] == "create_entry"
        second = result["result"]
        await hass.async_block_till_done()
        assert second.data["generation"] == "gen2" and second.data["profile"] == "f3"
        assert second.runtime_data.data["bms1_rbmssoc"] == 95
        assert entry.runtime_data.model.key == "gt3_d" and entry.unique_id == SERIAL
        assert await cfg.async_unload(second.entry_id)
        assert await cfg.async_unload(entry.entry_id)
        assert len(subscriptions) == 8 and all(cb.called for cb in subscriptions)
    finally:
        await hass.async_stop(force=True)


@asynccontextmanager
async def pairing_home(tmp_path, monkeypatch, scooter, *, key=""):
    """Only the radio and HA's Bluetooth cache are simulated."""
    shutil.copytree(Path(__file__).parents[1] / "custom_components", tmp_path / "custom_components")
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await loader.async_get_custom_components(hass)
    assert await bootstrap.async_load_base_functionality(hass)
    hass.config.components.update({"bluetooth_adapters", "bluetooth"})
    simulate_frontend(hass, monkeypatch)
    info = SimpleNamespace(
        name=SERIAL, address=ADDRESS, connectable=True, device=RADIO, rssi=-66, time=monotonic()
    )
    monkeypatch.setattr(bluetooth, "async_last_service_info", Mock(return_value=info))
    monkeypatch.setattr(bluetooth, "async_ble_device_from_address", Mock(return_value=RADIO))
    monkeypatch.setattr(bluetooth, "async_register_callback", Mock(return_value=lambda: None))
    monkeypatch.setattr(bluetooth, "async_track_unavailable", Mock(return_value=lambda: None))
    monkeypatch.setattr(pairing, "establish_connection", scooter.connect)
    monkeypatch.setattr(library, "establish_connection", scooter.connect)
    monkeypatch.setattr(pairing, "CONFIRM_SECONDS", 0.05)
    monkeypatch.setattr(pairing_flow, "RECONNECT_DELAY", 0)
    try:
        flow = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "bluetooth"}, data=info
        )
        await hass.config_entries.flow.async_configure(flow["flow_id"], {"ble_key": key})
        yield hass, flow["flow_id"]
    finally:
        await hass.async_stop(force=True)


def simulated_scooter(**kwargs):
    registers = {}
    for token, value in FIXTURE.items():
        board, index = token.split(":")
        registers[protocol.ADDRESS[board], int(index, 16)] = value
    return FakeScooter(SERIAL, registers, **kwargs)


async def attempt(hass, flow_id, values=None):
    await hass.config_entries.flow.async_configure(flow_id, values or {"confirm": True})
    await hass.async_block_till_done()
    return await hass.config_entries.flow.async_configure(flow_id)


def summary(caplog):
    return [r.getMessage() for r in caplog.records if "Pairing attempt=" in r.getMessage()][-1]


def assert_private(caplog, scooter):
    secrets = [SERIAL, ADDRESS, SERIAL.encode().hex(), scooter.auth.hex(), str(scooter.auth)]
    secrets += [key.hex() for key in scooter.offered] + [str(key) for key in scooter.offered]
    assert all(secret not in caplog.text for secret in secrets)


@pytest.mark.asyncio
async def test_observed_timeout_reports_the_reconnect_failure(tmp_path, monkeypatch, caplog):
    """No pending reply, no confirmation, then a login reply that fails validation."""
    caplog.set_level(logging.DEBUG, logger="custom_components.ha_ninebot_x3")
    scooter = simulated_scooter()
    scooter.on_password = "silent"
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        failed = await attempt(hass, flow_id)
        assert failed["errors"] == {"base": "pair_reconnect_protocol"}
        line = summary(caplog)
        for part in (
            "result=pair_reconnect_protocol stage=login_auth_check error=ProtocolError",
            "fault=validation_failed",
            "confirmation=missing pending=0 refused=0 link_loss=none reconnect_lookups=1",
            "stored_password=yes/yes login_reply=session write_limit=244",
            "button_wait:0/0/0/0",
            "login_auth:1/1/0/0",
        ):
            assert part in line
        assert not hass.config_entries.async_entries(DOMAIN)
        assert [link.commands for link in scooter.links] == [
            [CMD_PRE_COMM, CMD_SET_PWD],
            [CMD_PRE_COMM, CMD_AUTH],
        ]
        # A manual retry needs new consent and uses a fresh password.
        scooter.on_password = "confirm"
        assert (await attempt(hass, flow_id))["type"] == "create_entry"
        assert len(set(scooter.offered)) == len(scooter.offered) == 2
        assert_private(caplog, scooter)


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["confirm", "lost_ack"])
async def test_paired_entry_polls_without_another_password(tmp_path, monkeypatch, caplog, mode):
    caplog.set_level(logging.DEBUG, logger="custom_components.ha_ninebot_x3")
    scooter = simulated_scooter()
    scooter.on_password = mode
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        created = await attempt(hass, flow_id)
        assert created["type"] == "create_entry"
        entry = created["result"]
        assert entry.data["password"] == scooter.offered[0].hex()
        await hass.async_block_till_done()
        states = er.async_get(hass).entities.get_entries_for_config_entry_id(entry.entry_id)
        battery = next(e for e in states if e.unique_id.endswith("bms1_rbmssoc"))
        assert 0 <= float(hass.states.get(battery.entity_id).state) <= 100
        links = len(scooter.links)
        entry.runtime_data._due = 0
        await entry.runtime_data.async_refresh()
        assert len(scooter.links) == links + 1
        assert entry.runtime_data.data["status"] == "ok"
        assert len(scooter.offered) == 1
        # Password and login frames always fit in one write on this link.
        assert all(link.writes[1] in (27, 29) for link in scooter.links)
        assert_private(caplog, scooter)


@pytest.mark.asyncio
async def test_battery_temperatures_without_a_sensor(tmp_path, monkeypatch, caplog):
    scooter = simulated_scooter()
    temperatures = protocol.ADDRESS["BMS1"], 0x96
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        entry = (await attempt(hass, flow_id))["result"]
        await hass.async_block_till_done(wait_background_tasks=True)
        registry = er.async_get(hass)

        def probes():
            found = registry.entities.get_entries_for_config_entry_id(entry.entry_id)
            keys = {e.unique_id.removeprefix(f"{SERIAL}_"): e for e in found}
            return {k: e for k, e in keys.items() if k.startswith("probe_")}

        async def restart():
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done(wait_background_tasks=True)

        fitted = {f"probe_{i}" for i in (1, 2, 3, 5, 6, 7)}
        assert entry.runtime_data.data["status"] == "ok"
        assert set(probes()) == fitted
        # Entities left behind by earlier versions disappear, enabled or not.
        for key, disabled in (("probe_4", er.RegistryEntryDisabler.INTEGRATION), ("probe_8", None)):
            registry.async_get_or_create(
                "sensor", DOMAIN, f"{SERIAL}_{key}", config_entry=entry, disabled_by=disabled
            )
        assert len(probes()) == 8
        await restart()
        assert set(probes()) == fitted
        # A scooter that measures slot 8 gets the entity.
        scooter.registers[temperatures] = "160016001700ff001500150016001900"
        await restart()
        assert set(probes()) == fitted | {"probe_8"}
        entity = probes()["probe_8"]
        assert entity.disabled_by is None and entity.original_name == "Battery temperature 8"
        assert hass.states.get(entity.entity_id).state == "25"
        # Once measured, it stays even if a later poll has no reading for it.
        scooter.registers[temperatures] = "160016001700ff00150015001600ff00"
        await restart()
        assert set(probes()) == fitted | {"probe_8"}


@pytest.mark.asyncio
async def test_shfw_sensors_only_with_shfw(tmp_path, monkeypatch, caplog):
    scooter = simulated_scooter()
    block, energy, speed = (0x02, 0xE4), (0x16, 0x4D), (0x16, 0x57)
    scooter.registers[energy] = "d204"  # Must not be shown without SHFW.
    scooter.silent = {0x02}
    monkeypatch.setattr(shfw, "REPLY_SECONDS", 0.05)
    live = b"cfw.sh".ljust(22, b"\0")
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        entry = (await attempt(hass, flow_id))["result"]
        await hass.async_block_till_done(wait_background_tasks=True)
        registry = er.async_get(hass)

        def states():
            found = registry.entities.get_entries_for_config_entry_id(entry.entry_id)
            return {
                e.unique_id.removeprefix(f"{SERIAL}_shfw_"): hass.states.get(e.entity_id).state
                for e in found
                if "_shfw_" in e.unique_id
            }

        def stock_only():
            found = registry.entities.get_entries_for_config_entry_id(entry.entry_id)
            return {e.unique_id.removeprefix(f"{SERIAL}_") for e in found} & shfw.STOCK_ONLY

        async def poll(full=False):
            coord = entry.runtime_data
            coord._due = 0
            if full:
                coord._detail_due = 0
            await coord.async_refresh()
            await hass.async_block_till_done(wait_background_tasks=True)
            # Whatever the motor controller does, the regular readings are complete.
            assert coord.data["status"] == "ok" and coord.data["bms1_rbmssoc"] == 95

        async def restart():
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done(wait_background_tasks=True)

        def asked():
            return scooter.boards.count(0x02)

        # Silent: no sensors, not even disabled ones, and no question while parked.
        assert states() == {} and asked() == 1
        assert stock_only() == shfw.STOCK_ONLY
        await poll()
        assert states() == {} and asked() == 1
        scooter.registers[speed] = "6400"
        await poll()
        assert states() == {} and asked() == 2
        # Original firmware: it answers with something else.
        scooter.silent = set()
        for other in ("00" * 28, "11" * 28):
            scooter.registers[block] = other
            await poll()
            await restart()
            assert states() == {}
            assert stock_only() == shfw.STOCK_ONLY
        # SHFW is found on a ride. The readings it leaves outdated disappear.
        scooter.registers[block] = (live + struct.pack("<3h", 450, 387, 12)).hex()
        await poll()
        assert states() == {
            "motor_temperature": "45.0",
            "controller_temperature": "38.7",
            "power_reduction": "12",
            "trip_energy": "1234",
        }
        assert stock_only() == set()
        # Parked with a sleeping motor controller: only the momentary value disappears.
        scooter.registers[speed] = "0000"
        scooter.silent = {0x02}
        parked = {
            "motor_temperature": "45.0",
            "controller_temperature": "38.7",
            "power_reduction": "unavailable",
            "trip_energy": "1234",
        }
        for _ in range(4):
            await poll()
            assert states() == parked
        await restart()
        assert states() == parked and stock_only() == set()
        diagnostics = await async_get_config_entry_diagnostics(hass, entry)
        assert diagnostics["shfw_seen"] is True and diagnostics["shfw_answer"] is None
        assert diagnostics["readings"]["shfw"] == {
            "shfw_motor_temperature": 45.0,
            "shfw_controller_temperature": 38.7,
            "shfw_power_reduction": None,
            "shfw_trip_energy": 1234,
        }
        # One reply without the marker hides the values. SHFW may still be starting.
        shfw_reply, scooter.registers[block] = scooter.registers[block], "00" * 28
        scooter.silent = set()
        await poll()
        assert set(states().values()) == {"unavailable"}
        scooter.registers[block] = shfw_reply
        await poll()
        assert states()["motor_temperature"] == "45.0"
        # Back to the original firmware: the sensors disappear for good.
        scooter.registers[block] = "11" * 28
        await poll()
        await poll()
        assert set(states().values()) == {"unavailable"}
        assert stock_only() == set()
        await poll()
        assert states() == {} and stock_only() == shfw.STOCK_ONLY
        await restart()
        assert states() == {} and stock_only() == shfw.STOCK_ONLY
        # They come back with SHFW, and also go if nobody answers during a ride.
        scooter.registers[block] = shfw_reply
        await poll(full=True)
        assert len(states()) == 4
        scooter.registers[speed] = "6400"
        scooter.silent = {0x02}
        for _ in range(3):
            assert len(states()) == 4
            await poll()
        assert states() == {} and stock_only() == shfw.STOCK_ONLY


@pytest.mark.asyncio
async def test_diagnostics_answer_open_questions_without_identity(tmp_path, monkeypatch, caplog):
    scooter = simulated_scooter()
    scooter.registers[protocol.ADDRESS["BMS1"], 0x02] = b"BATTERY0000001".hex()
    scooter.registers[protocol.ADDRESS["BMS1"], 0x0E] = "6841"
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        entry = (await attempt(hass, flow_id))["result"]
        await hass.async_block_till_done(wait_background_tasks=True)
        coord = entry.runtime_data
        shared = await async_get_config_entry_diagnostics(hass, entry)
        assert shared["firmware"] == {"vcu_rctrlv": "1.2.3", "bms1_rbmsver": "4.1.6.8"}
        readings = shared["readings"]
        assert readings["trip"]["vcu_rsinglemileage"] == 12.3
        assert readings["charging"]["charging"] is coord.data["charging"]
        assert readings["energy"]["bms1_rbmscyclecountlt"] is not None
        # Every listed key exists, so a typo cannot hide behind null.
        known = {
            e.unique_id.removeprefix(f"{SERIAL}_") for e in er.async_get(hass).entities.values()
        }
        assert {k for keys in readings.values() for k in keys} <= known | set(shfw.KEYS)
        text = json.dumps(shared, default=str)
        secrets = (SERIAL, ADDRESS, entry.data["password"], "BATTERY0000001", b"BATTERY".hex())
        assert all(secret not in text for secret in secrets)
        # Out of range, momentary readings must not look current.
        monkeypatch.setattr(bluetooth, "async_last_service_info", Mock(return_value=None))
        await coord.async_refresh()
        shared = await async_get_config_entry_diagnostics(hass, entry)
        assert shared["readings"]["charging"]["charging"] is None
        assert shared["readings"]["trip"]["vcu_rsinglemileage"] == 12.3
        assert shared["firmware"]


async def charge_limit_home(hass, flow_id):
    entry = (await attempt(hass, flow_id))["result"]
    await hass.async_block_till_done(wait_background_tasks=True)
    found = er.async_get(hass).entities.get_entries_for_config_entry_id(entry.entry_id)
    ids = {e.unique_id.removeprefix(f"{SERIAL}_"): e.entity_id for e in found}

    def limits():
        """What the setting and the existing sensor show."""
        shown = {hass.states.get(ids[k]).state for k in ("charge_limit", "bms1_rmaxpower")}
        assert len(shown) == 1
        return shown.pop()

    async def change(value):
        data = {"entity_id": ids["charge_limit"], "value": value}
        await hass.services.async_call("number", "set_value", data, blocking=True)

    return entry, limits, change


@pytest.mark.asyncio
@pytest.mark.parametrize("mode,requests", [(None, 1), ("lost_ack", 1), ("lost_once", 2)])
async def test_charge_limit_is_set_and_confirmed(tmp_path, monkeypatch, caplog, mode, requests):
    scooter = simulated_scooter()
    scooter.on_write = mode
    register = protocol.ADDRESS["BMS1"], 0x82
    connect = protocol.client

    def impatient(*args, **kwargs):
        scooter_client = connect(*args, **kwargs)
        scooter_client._read_timeout = 0.05
        return scooter_client

    monkeypatch.setattr(protocol, "client", impatient)
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        entry, limits, change = await charge_limit_home(hass, flow_id)
        # Polling alone never writes.
        assert limits() == "80" and scooter.written == []
        await change(90)
        assert scooter.written == [(*register, b"\x5a\x00")] * requests
        assert scooter.registers[register] == "5a00" and limits() == "90"
        # The value is already set, so there is nothing to write.
        await change(90)
        assert len(scooter.written) == requests
        # The next poll without diagnostics and a restart out of range keep it.
        entry.runtime_data._due = 0
        await entry.runtime_data.async_refresh()
        assert limits() == "90"
        monkeypatch.setattr(bluetooth, "async_last_service_info", Mock(return_value=None))
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert limits() == "90"
        assert_private(caplog, scooter)


@pytest.mark.asyncio
async def test_failed_charge_limit_keeps_the_known_value(tmp_path, monkeypatch, caplog):
    scooter = simulated_scooter()
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        entry, limits, change = await charge_limit_home(hass, flow_id)

        async def fails(value, reason):
            with pytest.raises(HomeAssistantError) as refused:
                await change(value)
            assert refused.value.translation_key == reason
            assert limits() == "80"

        # Outside the range, the battery firmware would switch its limit off.
        for value in (79, 101):
            await fails(value, "out_of_range")
        assert scooter.written == []
        scooter.on_write = "ignore"
        await fails(90, "charge_limit_rejected")
        assert len(scooter.written) == 2
        scooter.on_write = "drop"
        await fails(90, "charge_limit_failed")
        assert len(scooter.written) == 3
        # After an unclear result, the next poll reads the limit from the scooter.
        scooter.registers[protocol.ADDRESS["BMS1"], 0x82] = "5a00"
        entry.runtime_data._due = 0
        await entry.runtime_data.async_refresh()
        assert limits() == "90"
        monkeypatch.setattr(bluetooth, "async_ble_device_from_address", Mock(return_value=None))
        with pytest.raises(HomeAssistantError) as refused:
            await change(85)
        assert refused.value.translation_key == "not_connected"
        assert len(scooter.written) == 3 and limits() == "90"
        assert_private(caplog, scooter)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "key,settings",
    [("max_g3", 2), ("f3", 2), ("zt3_pro", 1), ("gt3", 0), ("gt3_pro", 0), ("e3", 0)],
)
async def test_charge_limit_by_model(key, settings):
    added = []
    model = MODELS[key]
    entry = SimpleNamespace(
        async_on_unload=Mock(),
        runtime_data=SimpleNamespace(
            model=model,
            name_ble=SERIAL,
            address=ADDRESS,
            data={},
            last_update_success=True,
            has_second=True,
            async_add_listener=Mock(),
        ),
    )
    await number.async_setup_entry(None, entry, added.extend)
    assert len(added) == settings and model.known_firmware is bool(added)
    # Without a reading, the scooter's limit is unknown and cannot be changed.
    assert not any(entity.available for entity in added)


@pytest.mark.asyncio
async def test_charge_limit_of_the_external_battery(tmp_path, monkeypatch, caplog):
    scooter = simulated_scooter()
    vcu, main, second = (protocol.ADDRESS[board] for board in ("VCU", "BMS1", "BMS2"))
    battery = {
        **{(second, i): v for (board, i), v in scooter.registers.items() if board == main},
        (main, 0x02): b"BATTERY0000001".hex(),
        (second, 0x02): b"BATTERY0000002".hex(),
        (second, 0x8C): "d914",
        (second, 0x82): "6400",
    }
    scooter.registers[vcu, 0x1C] = "0408"
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        entry, limits, _ = await charge_limit_home(hass, flow_id)

        def entity(key):
            found = er.async_get(hass).entities.get_entries_for_config_entry_id(entry.entry_id)
            return next((e.entity_id for e in found if e.unique_id == f"{SERIAL}_{key}"), None)

        async def poll():
            entry.runtime_data._force = True
            await entry.runtime_data.async_refresh()
            await hass.async_block_till_done(wait_background_tasks=True)

        def shown(key="second_charge_limit"):
            return hass.states.get(entity(key)).state

        async def change(value):
            data = {"entity_id": entity("second_charge_limit"), "value": value}
            await hass.services.async_call("number", "set_value", data, blocking=True)

        async def fails(value, reason):
            with pytest.raises(HomeAssistantError) as refused:
                await change(value)
            assert refused.value.translation_key == reason

        # The setting only exists once a battery has been found.
        assert entity("second_charge_limit") is None
        scooter.registers |= battery | {(vcu, 0x1C): "040a"}
        await poll()
        assert shown() == shown("bms2_rmaxpower") == "100"
        await change(85)
        assert scooter.written == [(second, 0x82, b"\x55\x00")]
        assert shown() == shown("bms2_rmaxpower") == "85"
        # The main battery keeps its own limit.
        assert limits() == "80" and scooter.registers[main, 0x82] == "5000"
        for value in (79, 101):
            await fails(value, "out_of_range")
        scooter.on_write = "ignore"
        await fails(90, "charge_limit_rejected")
        scooter.on_write = None
        writes = len(scooter.written)
        # Nothing is written if the main battery answers, or nobody does.
        scooter.registers[second, 0x02] = battery[main, 0x02]
        await fails(90, "second_battery_missing")
        scooter.registers[second, 0x02] = battery[second, 0x02]
        # Or if the battery does not report a limit in the known range.
        scooter.registers[second, 0x82] = "0000"
        await fails(90, "charge_limit_failed")
        scooter.registers[second, 0x82] = "5500"
        for key in battery:
            if key[0] == second:
                del scooter.registers[key]
        await fails(90, "second_battery_missing")
        assert len(scooter.written) == writes and shown() == "85"
        # Unplugged, its limit is unknown. A confirmed change must not bring it back.
        scooter.registers[vcu, 0x1C] = "0408"
        await poll()
        assert shown() == "unavailable" and limits() == "80"
        assert_private(caplog, scooter)


@pytest.mark.asyncio
async def test_charge_limit_on_the_other_max_g3_address(monkeypatch):
    scooter = simulated_scooter(board=0x04)
    scooter.registers[0x22, 0x82] = "6400"
    scooter.silent = {0x07}
    monkeypatch.setattr(library, "establish_connection", scooter.connect)
    connect = protocol.client

    def impatient(*args, **kwargs):
        scooter_client = connect(*args, **kwargs)
        scooter_client._read_timeout = 0.05
        return scooter_client

    monkeypatch.setattr(protocol, "client", impatient)
    await protocol.set_charge_limit(RADIO, SERIAL, b"\xaa" * 16, 85, model=MODELS["max_g3"])
    assert scooter.written == [(0x22, 0x82, b"\x55\x00")]
    with pytest.raises(ValueError):
        await protocol.set_charge_limit(RADIO, SERIAL, b"\xaa" * 16, 79)
    assert len(scooter.written) == 1


@pytest.mark.asyncio
async def test_external_battery_comes_and_goes(tmp_path, monkeypatch, caplog):
    scooter = simulated_scooter()
    vcu, first, second = (protocol.ADDRESS[board] for board in ("VCU", "BMS1", "BMS2"))
    scooter.registers |= {(vcu, 0x1C): "0408", (first, 0x02): b"BATTERY0000001".hex()}
    pack = {
        (second, 0x02): b"BATTERY0000002".hex(),
        (second, 0x8C): "d914",
        (second, 0x8F): "4d00",
    }
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        entry = (await attempt(hass, flow_id))["result"]
        await hass.async_block_till_done(wait_background_tasks=True)
        # Up to 1.0.11 this was an option. A stored choice no longer matters.
        hass.config_entries.async_update_entry(entry, options={"second_battery": False})
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        assert "second_battery" not in entry.runtime_data.options

        def level():
            registry = er.async_get(hass)
            key = f"{SERIAL}_bms2_rbmssoc"
            entity_id = registry.async_get_entity_id("sensor", DOMAIN, key)
            return entity_id and hass.states.get(entity_id).state

        async def poll():
            scooter.boards.clear()
            entry.runtime_data._due = 0
            await entry.runtime_data.async_refresh()
            await hass.async_block_till_done()
            assert entry.runtime_data.data["status"] == "ok"
            return second in scooter.boards

        async def reload():
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done(wait_background_tasks=True)

        assert level() is None and not await poll()

        # Plugged in: the next ordinary poll finds it, without any setting.
        scooter.registers |= pack | {(vcu, 0x1C): "040a"}
        assert await poll() and level() == "77"
        # One missed answer does not count as unplugged.
        scooter.silent = {second}
        assert await poll() and level() == "unavailable"
        shared = await async_get_config_entry_diagnostics(hass, entry)
        assert shared["second_battery_reported"] and shared["second_battery_check"] == "no_answer"
        assert "bms2_rbmssoc" in entry.runtime_data._held
        scooter.silent = set()
        assert await poll() and level() == "77"

        # Unplugged: no outdated charge level, not even out of range or after a restart.
        for register in pack:
            del scooter.registers[register]
        scooter.registers[vcu, 0x1C] = "0408"
        assert await poll() and level() == "unavailable"
        assert not await poll()
        with monkeypatch.context() as away:
            away.setattr(bluetooth, "async_last_service_info", Mock(return_value=None))
            await reload()
            assert entry.runtime_data.data["status"] == "offline"
            assert level() == "unavailable"
        await reload()
        assert entry.runtime_data.has_second and level() == "unavailable"

        scooter.registers |= pack | {(vcu, 0x1C): "040a"}
        assert await poll() and level() == "77"
        assert "BATTERY" not in caplog.text


@pytest.mark.asyncio
async def test_last_values_survive_a_restart_out_of_range(tmp_path, monkeypatch, caplog):
    scooter = simulated_scooter()
    second = {0x02: b"BATTERY0000002".hex(), 0x8C: "d914", 0x8D: "38ff"}
    scooter.registers[protocol.ADDRESS["BMS1"], 0x02] = b"BATTERY0000001".hex()
    scooter.registers.update({(protocol.ADDRESS["BMS2"], k): v for k, v in second.items()})
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        entry = (await attempt(hass, flow_id))["result"]
        await hass.async_block_till_done(wait_background_tasks=True)

        def state(key):
            found = er.async_get(hass).entities.get_entries_for_config_entry_id(entry.entry_id)
            entity = next(e for e in found if e.unique_id == f"{SERIAL}_{key}")
            return hass.states.get(entity.entity_id).state

        kept = ("bms1_rbmssoc", "bms2_rbmsvolt", "cell_01", "vcu_rctrlv", "fault")
        kept += ("last_success", "last_seen")
        before = {key: state(key) for key in kept}
        assert "unavailable" not in before.values()
        assert state("bms2_rbmscur") == "-2.0"
        polls = len(scooter.links)
        files = list((tmp_path / ".storage").glob(f"{DOMAIN}.last_values_*"))
        assert len(files) == 1
        text = files[0].read_text()
        assert all(s not in text for s in (SERIAL, ADDRESS, entry.data["password"]))

        monkeypatch.setattr(bluetooth, "async_last_service_info", Mock(return_value=None))
        assert await hass.config_entries.async_unload(entry.entry_id)
        # Up to 1.0.5, the trip distance was stored as raw text.
        saved = json.loads(text)
        assert saved["data"]["values"]["vcu_rsinglemileage"] == 12.3
        saved["data"]["values"]["vcu_rsinglemileage"] = "7b 00"
        files[0].write_text(json.dumps(saved))
        refresh = coordinator.X3Coordinator.async_request_refresh
        monkeypatch.setattr(coordinator.X3Coordinator, "async_request_refresh", AsyncMock())
        assert await hass.config_entries.async_setup(entry.entry_id)
        # Before the first refresh, reachability is not known yet.
        assert {key: state(key) for key in kept} == before
        assert state("in_range") == state("vcu_rsinglemileage") == "unavailable"
        monkeypatch.setattr(coordinator.X3Coordinator, "async_request_refresh", refresh)
        await entry.runtime_data.async_refresh()
        assert {key: state(key) for key in kept} == before
        assert state("in_range") == "off" and state("status") == "offline"
        for key in ("vcu_rspeed", "bms1_rbmscur", "bms1_power", "bms2_rbmscur", "bms2_power"):
            assert state(key) == "unavailable"
        assert len(scooter.links) == polls

        await hass.config_entries.async_remove(entry.entry_id)
        assert not files[0].exists()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mode,login,error,links",
    [
        ("reject", None, "pair_rejected", 1),
        ("drop", None, "pair_reconnect_protocol", 2),
        ("lost_ack", "rejected", "pair_reconnect_rejected", 2),
        ("lost_ack", "unexpected_command", "pair_reconnect_protocol", 2),
        ("lost_ack", "no_reading", "pair_reconnect_no_reading", 2),
        ("lost_ack", "drop", "pair_reconnect_failed", 2),
        ("confirm", "unexpected_command", "pair_verify_protocol", 2),
        ("confirm", "drop", "pair_verify_failed", 2),
        ("confirm", "rejected", "pair_rejected", 2),
    ],
)
async def test_failed_pairing_never_saves(tmp_path, monkeypatch, caplog, mode, login, error, links):
    caplog.set_level(logging.DEBUG, logger="custom_components.ha_ninebot_x3")
    monkeypatch.setattr("scootscoot.handshake.AUTH_TIMEOUT", 0.02)
    scooter = simulated_scooter()
    scooter.on_password = mode
    if login == "no_reading":
        scooter.registers = {}
    elif login:
        scooter.on_login = login
        if mode == "confirm":
            # The first link confirms and logs in. Only the verification fails.
            connect = scooter.connect
            scooter.on_login = None

            async def second_link(*args, **kwargs):
                if scooter.links:
                    scooter.on_login = login
                return await connect(*args, **kwargs)

            scooter.connect = second_link
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        failed = await attempt(hass, flow_id)
        assert failed["errors"] == {"base": error}
        assert not hass.config_entries.async_entries(DOMAIN)
        assert len(scooter.offered) == 1 and len(scooter.links) == links
        assert not any(link.is_connected for link in scooter.links)
        if mode == "drop":
            assert "link_loss=button_wait@" in summary(caplog) or "link_loss=set_pwd_send@" in (
                summary(caplog)
            )
        if login == "drop":
            assert "link_loss=login_auth@" in summary(caplog)
        assert_private(caplog, scooter)


async def reconnect_guide(hass, entry):
    """Press the reconnect button in the options dialog."""
    options = hass.config_entries.options
    menu = await options.async_init(entry.entry_id)
    guide = await options.async_configure(menu["flow_id"], {"next_step_id": "reconnect"})
    assert guide["step_id"] == "pair_again"
    assert guide["data_schema"]({}) == {"confirm": False}
    return guide["flow_id"]


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["confirm", "lost_ack"])
async def test_reconnect_button_sets_a_new_key(tmp_path, monkeypatch, caplog, mode):
    caplog.set_level(logging.DEBUG, logger="custom_components.ha_ninebot_x3")
    scooter = simulated_scooter()
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        entry = (await attempt(hass, flow_id))["result"]
        await hass.async_block_till_done()
        options = hass.config_entries.options
        hass.config_entries.async_update_entry(entry, options={"parked_seconds": 45})
        # Home Assistant may already be asking for a new login.
        entry.async_start_reauth(hass)
        await hass.async_block_till_done()
        assert len(hass.config_entries.flow.async_progress()) == 1
        before, coord, links = dict(entry.data), entry.runtime_data, len(scooter.links)
        scooter.on_password = mode
        fid = await reconnect_guide(hass, entry)
        refused = await options.async_configure(fid, {"confirm": False})
        assert refused["errors"] == {"confirm": "consent_required"}
        assert len(scooter.links) == links and len(scooter.offered) == 1
        running = await options.async_configure(fid, {"confirm": True})
        assert running["progress_action"] == "press_button"
        await hass.async_block_till_done()
        done = await options.async_configure(fid)
        assert (done["type"], done["reason"]) == ("abort", "reconnect_successful")
        await hass.async_block_till_done()
        assert len(scooter.offered) == 2
        assert entry.data == before | {"password": scooter.offered[1].hex()}
        assert entry.data["password"] != before["password"]
        assert dict(entry.options) == {"parked_seconds": 45}
        # The reloaded entry reads with the new key, and the old login request is gone.
        assert entry.runtime_data is not coord
        assert entry.runtime_data.data["status"] == "ok"
        assert not hass.config_entries.flow.async_progress()
        assert await pairing.pending_key(hass, SERIAL) is None
        assert_private(caplog, scooter)


@pytest.mark.asyncio
async def test_failed_reconnect_keeps_the_entry_and_can_be_repeated(tmp_path, monkeypatch, caplog):
    scooter = simulated_scooter()
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        entry = (await attempt(hass, flow_id))["result"]
        await hass.async_block_till_done()
        options, before = hass.config_entries.options, dict(entry.data)
        scooter.on_password = "reject"
        fid = await reconnect_guide(hass, entry)
        await options.async_configure(fid, {"confirm": True})
        await hass.async_block_till_done()
        failed = await options.async_configure(fid)
        assert failed["step_id"] == "pair_again" and failed["errors"] == {"base": "pair_rejected"}
        assert dict(entry.data) == before
        # Closing the dialog while the scooter waits for its button frees the connection.
        scooter.on_password = "pending"
        scooter.asked.clear()
        monkeypatch.setattr(pairing, "CONFIRM_SECONDS", 30)
        await options.async_configure(fid, {"confirm": True})
        await asyncio.wait_for(scooter.asked.wait(), 5)
        assert entry.runtime_data.pairing_guard().locked()
        options.async_abort(fid)
        await hass.async_block_till_done()
        assert not any(link.is_connected for link in scooter.links)
        assert not entry.runtime_data.pairing_guard().locked()
        assert dict(entry.data) == before
        scooter.on_password = "confirm"
        fid = await reconnect_guide(hass, entry)
        await options.async_configure(fid, {"confirm": True})
        await hass.async_block_till_done()
        assert (await options.async_configure(fid))["reason"] == "reconnect_successful"
        await hass.async_block_till_done()
        assert len(set(scooter.offered)) == len(scooter.offered) == 4
        assert entry.data["password"] == scooter.offered[-1].hex()
        assert_private(caplog, scooter)


@pytest.mark.asyncio
async def test_cancelled_pairing_releases_the_link(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG, logger="custom_components.ha_ninebot_x3")
    scooter = simulated_scooter()
    scooter.on_password = "pending"
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        monkeypatch.setattr(pairing, "CONFIRM_SECONDS", 30)
        await hass.config_entries.flow.async_configure(flow_id, {"confirm": True})
        await asyncio.wait_for(scooter.asked.wait(), 5)
        hass.config_entries.flow.async_abort(flow_id)
        await hass.async_block_till_done()
        assert len(scooter.links) == 1 and not scooter.links[0].is_connected
        assert not hass.config_entries.async_entries(DOMAIN)
        assert not hass.data[f"{DOMAIN}_pairing"]
        assert "result=cancelled" in summary(caplog) and "set_pwd_send:1/1/0/0" in summary(caplog)
        assert_private(caplog, scooter)


@pytest.mark.asyncio
@pytest.mark.parametrize("write_size,paired", [(244, True), (20, False)])
async def test_split_frames_on_linux(tmp_path, monkeypatch, caplog, write_size, paired):
    """Model the hypothesis that the scooter ignores split password frames."""
    scooter = simulated_scooter(write_size=write_size)
    scooter.whole_frames = True
    monkeypatch.setattr("scootscoot.handshake.AUTH_TIMEOUT", 0.02)
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        result = await attempt(hass, flow_id)
        assert (result["type"] == "create_entry") is paired
        if not paired:
            assert result["errors"] == {"base": "pair_password_kept"}
            assert "write_limit=20" in summary(caplog)
            assert "set_pwd_send:1/2" in summary(caplog)
            assert "fault=no_reply" in summary(caplog)


@pytest.mark.asyncio
async def test_scooter_keeps_its_previous_password(tmp_path, monkeypatch, caplog):
    """Replay the GT3 D test of 22 December: every frame sent whole, two silent steps."""
    monkeypatch.setattr("scootscoot.handshake.AUTH_TIMEOUT", 0.02)
    scooter = simulated_scooter(write_size=248)
    scooter.on_password = scooter.on_login = "silent"
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        failed = await attempt(hass, flow_id)
        assert failed["errors"] == {"base": "pair_password_kept"}
        line = summary(caplog)
        for part in (
            "stage=login_auth error=HandshakeFailed cause=TimeoutError fault=no_reply",
            "stored_password=yes/yes login_reply=none write_limit=248",
            "tx=[pre_comm_send:1/1,set_pwd_send:1/1,login_greeting:1/1,login_auth:3/3]",
            "button_wait:0/0/0/0,login_greeting:3/1/0/0,login_auth:0/0/0/0",
        ):
            assert part in line
        assert len(scooter.offered) == 1
        assert not hass.config_entries.async_entries(DOMAIN)
        assert_private(caplog, scooter)


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["confirm", "pending"])
async def test_ignored_request_is_repeated_with_the_same_password(
    tmp_path, monkeypatch, caplog, mode
):
    """Repeat while the scooter is silent. Stop as soon as it asks for the button."""
    scooter = simulated_scooter()
    scooter.on_password = mode
    scooter.on_login = "silent" if mode == "pending" else None
    scooter.ignored_requests = 2
    monkeypatch.setattr("scootscoot.handshake.AUTH_TIMEOUT", 0.02)
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        monkeypatch.setattr(pairing, "RESEND_SECONDS", 0.02)
        monkeypatch.setattr(pairing, "CONFIRM_SECONDS", 0.5)
        result = await attempt(hass, flow_id)
        assert scooter.links[0].commands.count(CMD_SET_PWD) == 3
        assert len(scooter.offered) == 1
        assert all(CMD_SET_PWD not in link.commands for link in scooter.links[1:])
        if mode == "confirm":
            assert result["type"] == "create_entry"
            assert result["result"].data["password"] == scooter.offered[0].hex()
        else:
            assert "pending=1" in summary(caplog)
            assert "button_wait:2/2" in summary(caplog)
        assert_private(caplog, scooter)


@pytest.mark.asyncio
async def test_link_loss_while_repeating_still_verifies(tmp_path, monkeypatch, caplog):
    scooter = simulated_scooter()
    scooter.on_password = "lost_ack"
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        monkeypatch.setattr(pairing, "RESEND_SECONDS", 0.05)
        monkeypatch.setattr(pairing, "CONFIRM_SECONDS", 30)
        await hass.config_entries.flow.async_configure(flow_id, {"confirm": True})
        await asyncio.wait_for(scooter.asked.wait(), 5)
        await scooter.links[0].disconnect()
        await hass.async_block_till_done()
        result = await hass.config_entries.flow.async_configure(flow_id)
        assert result["type"] == "create_entry"
        assert result["result"].data["password"] == scooter.offered[0].hex()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mode,refused,error",
    [
        ("new_key", "new_password", None),
        ("unknown_key", "unknown", None),
        ("unknown_key_kept", "unknown", "pair_password_kept"),
    ],
)
async def test_unreadable_confirmation_is_checked_by_login(
    tmp_path, monkeypatch, caplog, mode, refused, error
):
    """Replay the third ZT3 attempt. The refused reply never counts as a confirmation."""
    caplog.set_level(logging.DEBUG, logger="custom_components.ha_ninebot_x3")
    monkeypatch.setattr("scootscoot.handshake.AUTH_TIMEOUT", 0.02)
    monkeypatch.setattr(pairing, "SETTLE_SECONDS", 0.02)
    scooter = simulated_scooter()
    scooter.on_password = mode
    scooter.on_login = "silent" if error else None
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        monkeypatch.setattr(pairing, "CONFIRM_SECONDS", 30)
        result = await attempt(hass, flow_id)
        assert "stage=button_unreadable previous=button_wait" in caplog.text
        assert "confirmation=missing" in summary(caplog)
        assert f"refused=1:{refused}/numbered" in summary(caplog)
        assert scooter.links[0].commands == [CMD_PRE_COMM, CMD_SET_PWD]
        assert all(CMD_SET_PWD not in link.commands for link in scooter.links[1:])
        if error:
            assert result["errors"] == {"base": error}
            assert not hass.config_entries.async_entries(DOMAIN)
        else:
            assert result["type"] == "create_entry"
            assert result["result"].data["password"] == scooter.offered[0].hex()
        assert_private(caplog, scooter)


@pytest.mark.asyncio
async def test_greeting_reveals_the_write_size(tmp_path, monkeypatch, caplog):
    """BlueZ can keep reporting 20 bytes while a 43-byte notification arrives in one piece."""
    caplog.set_level(logging.DEBUG, logger="custom_components.ha_ninebot_x3")
    scooter = simulated_scooter()
    scooter.whole_frames = True
    scooter.notify_size = 244
    connect = scooter.connect

    async def stale(*args, **kwargs):
        link = await connect(*args, **kwargs)
        for characteristic in link.services.characteristics:
            characteristic.max_write_without_response_size = 20
        return link

    scooter.connect = stale
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        created = await attempt(hass, flow_id)
        assert created["type"] == "create_entry"
        await hass.async_block_till_done()
        # Pairing, verification and the first poll all send their long frames whole.
        assert len(scooter.links) == 3
        assert all(link.writes[1] in (27, 29) for link in scooter.links)
        assert "write_limit=43" in summary(caplog)


@pytest.mark.asyncio
async def test_incomplete_service_list_is_looked_up_again(tmp_path, monkeypatch, caplog):
    """Replay the ZT3 attempt of 22:40, then the same fault during a regular poll."""
    monkeypatch.setattr("custom_components.ha_ninebot_x3.link.REDISCOVERY_SECONDS", 0)
    caplog.set_level(logging.DEBUG, logger="custom_components.ha_ninebot_x3")
    scooter = simulated_scooter()
    scooter.stale_services = "once"
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        created = await attempt(hass, flow_id)
        assert created["type"] == "create_entry"
        await hass.async_block_till_done()
        assert "service_refreshes=1" in summary(caplog)
        first, second = scooter.links[:2]
        assert first.cleared and not first.is_connected and not first.writes
        assert second.commands[:2] == [CMD_PRE_COMM, CMD_SET_PWD]
        assert not any(link.cleared for link in scooter.links[1:])
        coordinator = created["result"].runtime_data
        links = len(scooter.links)
        scooter.stale_services = "once"
        coordinator._due = 0
        await coordinator.async_refresh()
        assert coordinator.data["status"] == "ok" and len(scooter.links) == links + 2
        assert len(scooter.offered) == 1
        assert_private(caplog, scooter)


@pytest.mark.asyncio
async def test_missing_service_ends_after_one_more_lookup(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr("custom_components.ha_ninebot_x3.link.REDISCOVERY_SECONDS", 0)
    scooter = simulated_scooter()
    scooter.stale_services = "always"
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, flow_id):
        failed = await attempt(hass, flow_id)
        assert failed["errors"] == {"base": "pair_failed"}
        assert "stage=select_service error=ServiceNotFound" in summary(caplog)
        assert "fault=service_missing" in summary(caplog)
        assert len(scooter.links) == 2 and not scooter.offered
        assert not any(link.is_connected or link.writes for link in scooter.links)
        assert not hass.config_entries.async_entries(DOMAIN)


STORED = b"\xaa" * 16  # The password that the simulated scooter already holds.
WRONG = b"\xbb" * 16


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "text", [STORED.hex(), f" 0x{STORED.hex().upper()} ", STORED.hex(":"), STORED.hex(" ")]
)
async def test_existing_key_sets_up_without_pairing(tmp_path, monkeypatch, caplog, text):
    caplog.set_level(logging.DEBUG, logger="custom_components.ha_ninebot_x3")
    scooter = simulated_scooter()
    async with pairing_home(tmp_path, monkeypatch, scooter, key=text) as (hass, flow_id):
        flow = hass.config_entries.flow
        assert flow.async_get(flow_id)["step_id"] == "key_guide"
        values = {"ble_key": text, "parked_seconds": 45}
        running = await flow.async_configure(flow_id, values)
        assert running["progress_action"] == "check_key"
        await hass.async_block_till_done()
        created = await flow.async_configure(flow_id)
        assert created["type"] == "create_entry"
        entry = created["result"]
        assert entry.data["password"] == STORED.hex()
        assert entry.options["parked_seconds"] == 45
        await hass.async_block_till_done()
        assert entry.runtime_data.data["status"] == "ok"
        assert scooter.password == STORED and not scooter.offered
        assert all(CMD_SET_PWD not in link.commands for link in scooter.links)
        assert STORED.hex() not in caplog.text.lower() and text.strip() not in caplog.text
        assert_private(caplog, scooter)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "stored,login,error",
    [
        (STORED, None, "key_rejected"),
        (STORED, "silent", "key_rejected"),
        (STORED, "rejected", "key_rejected"),
        (None, None, "key_not_set"),
        (STORED, "drop", "key_failed"),
        (WRONG, "no_reading", "pair_no_reading"),
    ],
)
async def test_failed_key_login_leaves_the_scooter_alone(
    tmp_path, monkeypatch, caplog, stored, login, error
):
    """Never fall back to pairing. The user has to clear the field and consent first."""
    caplog.set_level(logging.DEBUG, logger="custom_components.ha_ninebot_x3")
    monkeypatch.setattr("scootscoot.handshake.AUTH_TIMEOUT", 0.02)
    entered = STORED if login in ("rejected", "drop") else WRONG
    scooter = simulated_scooter(password=stored)
    registers = scooter.registers
    if login == "no_reading":
        scooter.registers = {}
    else:
        scooter.on_login = login
    async with pairing_home(tmp_path, monkeypatch, scooter, key=entered.hex()) as (hass, flow_id):
        failed = await attempt(hass, flow_id, {"ble_key": entered.hex()})
        assert failed["step_id"] == "key_guide" and failed["errors"] == {"base": error}
        assert f"result={error}" in summary(caplog)
        assert not hass.config_entries.async_entries(DOMAIN)
        assert scooter.password == stored and not scooter.offered
        assert all(CMD_SET_PWD not in link.commands for link in scooter.links)
        assert not any(link.is_connected for link in scooter.links)
        assert entered.hex() not in caplog.text
        assert_private(caplog, scooter)
        # Clearing the field leads to the normal pairing, which still asks for consent.
        scooter.on_login, scooter.registers = None, registers
        guide = await hass.config_entries.flow.async_configure(flow_id, {"parked_seconds": 45})
        assert guide["step_id"] == "pair_guide" and not guide["errors"]
        assert guide["data_schema"]({})["parked_seconds"] == 45
        assert not scooter.offered
        created = await attempt(hass, flow_id)
        assert created["type"] == "create_entry"
        assert created["result"].data["password"] == scooter.offered[0].hex()


@pytest.mark.asyncio
async def test_key_field_in_the_scooter_list(tmp_path, monkeypatch, caplog):
    scooter = simulated_scooter()
    async with pairing_home(tmp_path, monkeypatch, scooter) as (hass, _):
        flow = hass.config_entries.flow
        info = bluetooth.async_last_service_info(hass, ADDRESS)
        monkeypatch.setattr(bluetooth, "async_discovered_service_info", Mock(return_value=[info]))
        monkeypatch.setattr(bluetooth, "async_scanner_devices_by_address", Mock(return_value=[]))
        monkeypatch.setattr(bluetooth, "async_request_active_scan", AsyncMock())

        def suggested(form):
            return {str(k): (k.description or {}).get("suggested_value") for k in form.schema}

        for bad in ("abc", STORED.hex()[:-1], STORED.hex() + "00", "g" * 32):
            form = await flow.async_init(DOMAIN, context={"source": "user"})
            assert suggested(form["data_schema"]) == {"address": None, "ble_key": ""}
            form = await flow.async_configure(form["flow_id"], {"address": ADDRESS, "ble_key": bad})
            assert form["step_id"] == "user" and form["errors"] == {"ble_key": "bad_key"}
            assert suggested(form["data_schema"]) == {"address": ADDRESS, "ble_key": bad}
            # Another search keeps what was typed.
            form = await flow.async_configure(
                form["flow_id"], {"address": "rescan", "ble_key": bad}
            )
            assert suggested(form["data_schema"]) == {"address": None, "ble_key": bad}
            flow.async_abort(form["flow_id"])
        for text, step in (("", "pair_guide"), ("  ", "pair_guide"), (STORED.hex(), "key_guide")):
            form = await flow.async_init(DOMAIN, context={"source": "user"})
            form = await flow.async_configure(
                form["flow_id"], {"address": ADDRESS, "ble_key": text}
            )
            assert form["step_id"] == step
            flow.async_abort(form["flow_id"])
        assert not scooter.links

"""Feed real Shelly events through HA's own Bluetooth manager. Only the radio is simulated."""

from __future__ import annotations

import shutil
from base64 import b64encode
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import Mock

import pytest
from aioshelly.ble import create_scanner
from aioshelly.ble.const import BLE_SCAN_RESULT_EVENT, BLE_SCAN_RESULT_VERSION
from bleak_retry_connector import BleakSlotManager
from bluetooth_adapters import BluetoothAdapters
from habluetooth import BaseHaRemoteScanner, HaBluetoothConnector, set_manager
from homeassistant import bootstrap, config_entries, loader
from homeassistant.components import bluetooth
from homeassistant.components.bluetooth.manager import HomeAssistantBluetoothManager
from homeassistant.components.bluetooth.match import IntegrationMatcher
from homeassistant.components.bluetooth.storage import BluetoothStorage
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er
from scootscoot import client as library
from test_integration import ADDRESS, SERIAL, attempt, simulate_frontend, simulated_scooter

from custom_components.ha_ninebot_x3 import pairing, pairing_flow
from custom_components.ha_ninebot_x3.const import DOMAIN

ADVERTISEMENT = bytes((2, 0x01, 6, 9, 0xFF, 0x4E, 0x43, *bytes(6)))
CHANGED = ADVERTISEMENT[:-1] + b"\x01"
SCAN_RESPONSE = bytes((len(SERIAL) + 1, 0x09)) + SERIAL.encode()


class NoAdapters(BluetoothAdapters):
    """A Home Assistant server without its own Bluetooth adapter."""

    @property
    def adapters(self):
        return {}

    @property
    def default_adapter(self):
        return "hci0"


class Radio:
    """One Shelly and one ESPHome proxy, registered the way their integrations do it."""

    def __init__(self, hass):
        self.shelly = create_scanner("AA:AA:AA:AA:AA:AA", "Shelly")
        connector = HaBluetoothConnector(Mock(), "BB:BB:BB:BB:BB:BB", lambda: True)
        self.proxy = BaseHaRemoteScanner("BB:BB:BB:BB:BB:BB", "ESPHome", connector, True)
        for scanner in (self.shelly, self.proxy):
            scanner.async_setup()
            bluetooth.async_register_scanner(hass, scanner)

    def heard_by_shelly(self, advertisement=ADVERTISEMENT, scan_response=SCAN_RESPONSE, rssi=-50):
        packet = [ADDRESS, rssi, *(b64encode(p).decode() for p in (advertisement, scan_response))]
        self.shelly.async_on_event(
            {"event": BLE_SCAN_RESULT_EVENT, "data": [BLE_SCAN_RESULT_VERSION, [packet]]}
        )

    def heard_by_proxy(self, rssi=-80):
        self.proxy._async_on_raw_advertisement(
            ADDRESS, rssi, ADVERTISEMENT + SCAN_RESPONSE, {}, bluetooth.MONOTONIC_TIME()
        )


@asynccontextmanager
async def shelly_home(tmp_path, monkeypatch, scooter):
    shutil.copytree(Path(__file__).parents[1] / "custom_components", tmp_path / "custom_components")
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await loader.async_get_custom_components(hass)
    assert await bootstrap.async_load_base_functionality(hass)
    hass.config.components.update({"bluetooth_adapters", "bluetooth"})
    simulate_frontend(hass, monkeypatch)
    monkeypatch.setattr(pairing, "establish_connection", scooter.connect)
    monkeypatch.setattr(library, "establish_connection", scooter.connect)
    monkeypatch.setattr(pairing, "CONFIRM_SECONDS", 0.05)
    monkeypatch.setattr(pairing_flow, "RECONNECT_DELAY", 0)
    storage = BluetoothStorage(hass)
    await storage.async_setup()
    # The matchers come from the integration's own manifest.
    matchers = [m for m in await loader.async_get_bluetooth(hass) if m["domain"] == DOMAIN]
    matcher = IntegrationMatcher(matchers)
    matcher.async_setup()
    manager = HomeAssistantBluetoothManager(
        hass, matcher, NoAdapters(), storage, BleakSlotManager()
    )
    set_manager(manager)
    await manager.async_setup()
    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    try:
        yield hass, Radio(hass)
    finally:
        await hass.async_stop(force=True)


async def discovered(hass):
    await hass.async_block_till_done(wait_background_tasks=True)
    return hass.config_entries.flow.async_progress_by_handler(DOMAIN)


@pytest.mark.asyncio
async def test_shelly_discovers_and_an_active_proxy_connects(tmp_path, monkeypatch):
    scooter = simulated_scooter()
    async with shelly_home(tmp_path, monkeypatch, scooter) as (hass, radio):
        manager = hass.config_entries.flow
        # A passive Shelly may miss the scan response, which carries the name.
        radio.heard_by_shelly(scan_response=b"")
        assert await discovered(hass) == []
        radio.heard_by_shelly()
        (flow,) = await discovered(hass)
        assert flow["step_id"] == "discovered"
        assert flow["context"]["title_placeholders"]["name"].endswith(SERIAL[-4:])

        # Say what is missing before the guide asks for a button press.
        form = await manager.async_configure(flow["flow_id"], {})
        assert form["step_id"] == "discovered" and form["errors"] == {"base": "listen_only"}
        assert scooter.links == []
        listed = await manager.async_init(DOMAIN, context={"source": "user"})
        assert listed["step_id"] == "user"
        listed = await manager.async_configure(listed["flow_id"], {"address": ADDRESS})
        assert listed["step_id"] == "user" and listed["errors"] == {"base": "listen_only"}
        manager.async_abort(listed["flow_id"])

        # The Shelly stays the stronger receiver, but the connection uses the proxy.
        radio.heard_by_proxy()
        assert len(await discovered(hass)) == 1
        form = await manager.async_configure(flow["flow_id"], {})
        assert form["step_id"] == "pair_guide"
        result = await attempt(hass, flow["flow_id"])
        assert result["type"] == "create_entry"


@pytest.mark.asyncio
async def test_shelly_reports_presence_without_polling(tmp_path, monkeypatch):
    scooter = simulated_scooter()
    async with shelly_home(tmp_path, monkeypatch, scooter) as (hass, radio):
        radio.heard_by_proxy()
        (flow,) = await discovered(hass)
        await hass.config_entries.flow.async_configure(flow["flow_id"], {})
        entry = (await attempt(hass, flow["flow_id"]))["result"]
        await hass.async_block_till_done(wait_background_tasks=True)

        def state(key):
            found = er.async_get(hass).entities.get_entries_for_config_entry_id(entry.entry_id)
            entity = next(e for e in found if e.unique_id == f"{SERIAL}_{key}")
            return hass.states.get(entity.entity_id).state

        assert state("status") == "ok" and state("rssi") == "-80"
        battery, polls = state("bms1_rbmssoc"), len(scooter.links)

        bluetooth.async_clear_advertisement_history(hass, ADDRESS)
        await entry.runtime_data.async_refresh()
        assert state("in_range") == "off" and state("status") == "offline"

        refresh = Mock(wraps=entry.runtime_data.async_request_refresh)
        monkeypatch.setattr(entry.runtime_data, "async_request_refresh", refresh)
        radio.heard_by_shelly()
        assert refresh.call_count == 1
        await entry.runtime_data.async_refresh()
        assert state("in_range") == "on" and state("status") == "listen_only"
        assert state("rssi") == "-50" and state("bms1_rbmssoc") == battery
        assert state("vcu_rspeed") == "unavailable"
        assert len(scooter.links) == polls
        # More advertisements from the Shelly change nothing, a connection path does.
        radio.heard_by_shelly(CHANGED)
        assert refresh.call_count == 1
        # HA reports a weaker proxy only with the next changed advertisement. The timer sees it too.
        radio.heard_by_proxy()
        radio.heard_by_shelly()
        assert refresh.call_count == 2
        await entry.runtime_data.async_refresh()
        assert state("status") == "ok" and len(scooter.links) == polls + 1

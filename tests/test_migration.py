"""Exercise the 1.x and 2.x migrations with actual Home Assistant registries."""

import shutil
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant import bootstrap, config_entries, loader
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from test_integration import ADDRESS, SERIAL

from custom_components.ha_ninebot_x3 import pairing, protocol
from custom_components.ha_ninebot_x3.const import DOMAIN
from custom_components.ha_ninebot_x3.migration import MIGRATE_FROM


@pytest.mark.asyncio
@pytest.mark.parametrize("discovered", [False, True])
@pytest.mark.parametrize("legacy_domain", ["segway_gt3", "ninebot_x3"])
async def test_legacy_migration(tmp_path, monkeypatch, discovered, legacy_domain):
    shutil.copytree(Path(__file__).parents[1] / "custom_components", tmp_path / "custom_components")
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    cfg = hass.config_entries = config_entries.ConfigEntries(hass, {})
    await loader.async_get_custom_components(hass)
    assert await bootstrap.async_load_base_functionality(hass)
    hass.config.components.update({"bluetooth_adapters", "bluetooth"})
    monkeypatch.setattr(bluetooth, "async_discovered_service_info", Mock(return_value=[]))
    monkeypatch.setattr(bluetooth, "async_last_service_info", Mock(return_value=None))
    monkeypatch.setattr(bluetooth, "async_register_callback", Mock(return_value=lambda: None))
    monkeypatch.setattr(bluetooth, "async_track_unavailable", Mock(return_value=lambda: None))
    scan = AsyncMock()
    monkeypatch.setattr(bluetooth, "async_request_active_scan", scan)
    try:
        # Simulate the config entry remaining after the old code was uninstalled.
        old = config_entries.ConfigEntry(
            domain=legacy_domain,
            version=1,
            minor_version=1,
            title="Mein Scooter",
            unique_id=SERIAL,
            source="user",
            options={
                "parked_minutes": 17,
                "active_seconds": 73,
                "detail_minutes": 32,
                "charge_sign": "positive",
            },
            discovery_keys=MappingProxyType({}),
            data={"address": ADDRESS, "password": bytes(range(16)).hex()},
            subentries_data=(),
        )
        with monkeypatch.context() as m:
            m.setattr(cfg, "async_setup", AsyncMock(return_value=False))
            await cfg.async_add(old)
        devices = dr.async_get(hass)
        device = devices.async_get_or_create(
            config_entry_id=old.entry_id,
            identifiers={(legacy_domain, SERIAL)},
            connections={(dr.CONNECTION_BLUETOOTH, ADDRESS)},
        )
        registry = er.async_get(hass)
        battery = registry.async_get_or_create(
            "sensor",
            legacy_domain,
            SERIAL + "_bms1_rbmssoc",
            config_entry=old,
            device_id=device.id,
            suggested_object_id="mein_akku",
        )
        unused = registry.async_get_or_create(
            "sensor",
            legacy_domain,
            SERIAL + "_cell_03",
            config_entry=old,
            device_id=device.id,
            disabled_by=er.RegistryEntryDisabler.USER,
        )

        async def open_transfer():
            flow = await cfg.flow.async_init(DOMAIN, context={"source": "user"})
            assert flow["step_id"] == "user"
            form = await cfg.flow.async_configure(flow["flow_id"], {"address": ADDRESS})
            assert form["step_id"] == "migrate"
            assert old.data["password"] not in str(form)
            return form["flow_id"]

        cancelled = await open_transfer()
        cfg.flow.async_abort(cancelled)
        assert cfg.async_get_entry(old.entry_id) is old
        assert registry.async_get(battery.entity_id).platform == legacy_domain
        if discovered:
            info = SimpleNamespace(
                name=SERIAL, address=ADDRESS, device=SimpleNamespace(name=SERIAL), connectable=True
            )
            flow = await cfg.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
            assert flow["step_id"] == "migrate"
            transfer = flow["flow_id"]
        else:
            transfer = await open_transfer()
        guide = await cfg.flow.async_configure(transfer, {})
        assert guide["step_id"] == "pair_guide"
        assert guide["data_schema"]({}) == {
            "confirm": False,
            "parked_seconds": 1020,
            "active_seconds": 73,
            "detail_seconds": 1920,
        }
        monkeypatch.setattr(
            bluetooth,
            "async_ble_device_from_address",
            Mock(return_value=SimpleNamespace(address=ADDRESS)),
        )
        new_password = bytes(reversed(range(16)))
        provision = AsyncMock(return_value=new_password)
        monkeypatch.setattr(pairing, "provision", provision)
        monkeypatch.setattr(protocol, "validate", AsyncMock())
        await cfg.flow.async_configure(transfer, {"confirm": True})
        await hass.async_block_till_done()
        result = await cfg.flow.async_configure(transfer)
        provision.assert_awaited_once()
        await hass.async_block_till_done()
        entry = result["result"]
        assert entry.state == config_entries.ConfigEntryState.LOADED
        assert entry.domain == "ha_ninebot_x3"
        assert entry.options["parked_seconds"] == 1020
        assert entry.options["active_seconds"] == 73
        assert entry.options["detail_seconds"] == 1920
        assert entry.options["charge_sign"] == "positive"
        assert "parked_minutes" not in entry.options
        assert entry.data["password"] == new_password.hex()
        assert entry.data["password"] != old.data["password"]
        assert entry.data["generation"] == "gen2"
        assert entry.title == old.title and entry.unique_id == SERIAL
        assert MIGRATE_FROM not in entry.data
        assert cfg.async_get_entry(old.entry_id) is None
        assert devices.async_get(device.id).identifiers == {(DOMAIN, SERIAL)}
        for prior in (battery, unused):
            after = registry.async_get(prior.entity_id)
            assert after.platform == DOMAIN and after.device_id == device.id
            assert after.config_entry_id == entry.entry_id and after.id == prior.id
            assert after.disabled_by == prior.disabled_by
        entities = er.async_entries_for_config_entry(registry, entry.entry_id)
        keys = {entity.unique_id.removeprefix(SERIAL + "_") for entity in entities}
        assert {"charging", "charge_power"} <= keys
        assert len(entities) == len(keys) == 123
        scan.assert_not_awaited()
        assert await cfg.async_reload(entry.entry_id)
        assert registry.async_get(battery.entity_id).device_id == device.id
        assert await cfg.async_unload(entry.entry_id)
    finally:
        await hass.async_stop(force=True)

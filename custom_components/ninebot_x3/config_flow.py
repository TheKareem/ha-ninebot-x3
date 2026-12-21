"""Local setup with connection validation, rediscovery and credential replacement."""

from __future__ import annotations

import asyncio
import re

import probatio as vol
import scootscoot as sc
from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.const import CONF_ADDRESS, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.helpers import selector

from . import protocol
from .const import DEFAULTS, DOMAIN
from .discovery import sighting
from .migration import MIGRATE_FROM, legacy_entries
from .pairing_flow import PairingFlow
from .profiles import MODELS, SERIAL, entry_model, identify

RESCAN = "rescan"
MANUAL = "manual"
SCAN_SECONDS = 12
MAC = re.compile(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}")

PASSWORD = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
)


def label(name):
    model = identify(name)
    return f"{model.label if model else 'Ninebot X3?'} · {name[-4:]}"


class X3Flow(PairingFlow, ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return X3Options()

    async def async_step_bluetooth(self, discovery_info):
        if not discovery_info.connectable:
            return self.async_abort(reason="not_supported")
        seen = sighting(self.hass, discovery_info)
        name = seen.name
        if not identify(name) and seen.strong_hint:
            address = discovery_info.address
            self._async_abort_entries_match({CONF_ADDRESS: address})
            self._manual_address = address
            self.context["title_placeholders"] = {"name": f"Ninebot X3? · {address[-5:]}"}
            if self._async_in_progress(match_context={"address": address}):
                return self.async_abort(reason="already_in_progress")
            self.context["address"] = address
            return await self.async_step_manual()
        if not identify(name):
            return self.async_abort(reason="not_supported")
        self.context["title_placeholders"] = {"name": label(name)}
        return await self._select(name, discovery_info.address)

    async def _select(self, name, address, *, manual=False):
        self._name = name
        self._address = address
        await self.async_set_unique_id(name, raise_on_progress=not manual)
        self._abort_if_unique_id_configured(updates=None if manual else {CONF_ADDRESS: address})
        previous = next((e for e in legacy_entries(self.hass) if e.unique_id == name), None)
        if previous is not None:
            self._previous_id = previous.entry_id
            return await self.async_step_migrate()
        return await self.async_step_credentials()

    async def async_step_migrate(self, user_input=None):
        previous = next(
            (
                e
                for e in legacy_entries(self.hass)
                if e.entry_id == self._previous_id and e.unique_id == self._name
            ),
            None,
        )
        if previous is None:
            return self.async_abort(reason="migration_missing")
        if user_input is None:
            return self.async_show_form(
                step_id="migrate",
                data_schema=vol.Schema({}),
                description_placeholders={"suffix": self._name[-4:]},
                last_step=True,
            )
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=previous.title,
            data={**previous.data, MIGRATE_FROM: previous.entry_id},
            options=dict(previous.options),
        )

    def _available(self):
        configured = self._async_current_ids(include_ignore=False)
        found = {}
        self._hints = {}
        occupied = {
            e.data.get(CONF_ADDRESS) for e in self._async_current_entries(include_ignore=False)
        }
        for info in bluetooth.async_discovered_service_info(self.hass, connectable=True):
            if info.address in occupied:
                continue
            seen = sighting(self.hass, info)
            if seen.name and seen.name not in configured:
                found[info.address] = seen.name
            elif not seen.name and seen.hint:
                kind = "Ninebot X3?" if seen.vendor or seen.prefix else "BLE UART?"
                self._hints[info.address] = f"{kind} · {info.address} ({info.rssi} dBm)"
                found[info.address] = None
        for entry in legacy_entries(self.hass):
            if entry.unique_id not in configured and entry.unique_id not in found.values():
                address = entry.data[CONF_ADDRESS]
                if not found.get(address):
                    found[address] = entry.unique_id
                    self._hints.pop(address, None)
        return found

    def _search_menu(self, step):
        paths = {
            i.address for i in bluetooth.async_discovered_service_info(self.hass, connectable=True)
        }
        all_seen = list(bluetooth.async_discovered_service_info(self.hass, connectable=False))
        passive = sum(
            1 for info in all_seen if info.address not in paths and sighting(self.hass, info).hint
        )
        return self.async_show_menu(
            step_id=step,
            menu_options=[RESCAN, MANUAL],
            description_placeholders={
                "scanners": str(bluetooth.async_scanner_count(self.hass, connectable=True)),
                "devices": str(len(all_seen)),
                "passive": str(passive),
            },
        )

    async def async_step_empty(self, user_input=None):
        return self._search_menu("empty")

    async def async_step_scan_failed(self, user_input=None):
        return self._search_menu("scan_failed")

    async def async_step_manual(self, user_input=None):
        """Use only the selected HA address. Never probe nearby unknown devices."""
        errors = {}
        address = getattr(self, "_manual_address", "")
        name = ""
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper().replace("-", ":")
            name = user_input["serial"].strip().upper()
            if not MAC.fullmatch(address):
                errors[CONF_ADDRESS] = "bad_address"
            if not SERIAL.fullmatch(name):
                errors["serial"] = "bad_serial"
            if not errors:
                info = bluetooth.async_last_service_info(self.hass, address, connectable=True)
                if info is None:
                    try:
                        async with asyncio.timeout(18):
                            await bluetooth.async_request_active_scan(
                                self.hass, duration=SCAN_SECONDS
                            )
                    except BleakError, TimeoutError, OSError:
                        pass
                    info = bluetooth.async_last_service_info(self.hass, address, connectable=True)
                if info is None:
                    heard = bluetooth.async_last_service_info(self.hass, address, connectable=False)
                    errors["base"] = "no_route" if heard else "not_seen"
                else:
                    detected = sighting(self.hass, info).name
                    if detected and identify(detected) and not name.startswith(detected):
                        errors["serial"] = "wrong_device"
                    else:
                        self._async_abort_entries_match({CONF_ADDRESS: address})
                        return await self._select(name, address, manual=True)
        return self.async_show_form(
            step_id="manual",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS, default=address): str,
                    vol.Required("serial", default=name): str,
                }
            ),
        )

    async def async_step_rescan(self, user_input=None):
        """Keep the same flow alive even when successive searches find nothing."""
        try:
            async with asyncio.timeout(18):
                await bluetooth.async_request_active_scan(self.hass, duration=SCAN_SECONDS)
        except BleakError, TimeoutError, OSError:
            devices = self._available()
            if devices:
                return await self._show_devices(devices)
            return await self.async_step_scan_failed()
        return await self._show_devices(self._available())

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            if address == RESCAN:
                return await self.async_step_rescan()
            if address == MANUAL or address in self._hints:
                self._manual_address = "" if address == MANUAL else address
                return await self.async_step_manual()
            if address not in self._devices:
                return await self._show_devices(self._available())
            return await self._select(self._devices[address], address, manual=True)
        devices = self._available()
        if not any(devices.values()):
            return await self.async_step_rescan()
        return await self._show_devices(devices)

    async def _show_devices(self, devices):
        self._devices = devices
        if not devices:
            return await self.async_step_empty()
        options = [
            selector.SelectOptionDict(
                value=addr, label=f"{label(name)} ({addr})" if name else self._hints[addr]
            )
            for addr, name in devices.items()
        ]
        options.append(selector.SelectOptionDict(value=MANUAL, label="manual"))
        options.append(selector.SelectOptionDict(value=RESCAN, label="rescan"))
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options,
                            translation_key="scooter",
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_credentials(self, user_input=None):
        return await self._credentials("credentials", user_input)

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self._credentials("reauth_confirm", user_input, self._get_reauth_entry())

    async def async_step_reconfigure(self, user_input=None):
        return await self._credentials("reconfigure", user_input, self._get_reconfigure_entry())

    async def _credentials(self, step, user_input, entry=None):
        name = entry.unique_id if entry else self._name
        address = entry.data[CONF_ADDRESS] if entry else self._address
        model = entry_model(entry) if entry else identify(name)
        generation = (
            entry.data.get("generation", model.generation)
            if entry
            else (model.generation if model else "gen3")
        )
        errors = {}
        if user_input is not None:
            selected = model or MODELS[user_input["profile"]]
            generation = user_input.get("generation", generation)
            if not user_input.get(CONF_PASSWORD, "").strip():
                return await self._guide(step, entry, name, address, selected, generation)
            try:
                key = protocol.parse_key(user_input[CONF_PASSWORD])
            except ValueError:
                errors[CONF_PASSWORD] = "bad_format"
            else:
                device = bluetooth.async_ble_device_from_address(
                    self.hass, address, connectable=True
                )
                if device is None:
                    # An adapter or proxy may have returned since the last attempt.
                    try:
                        async with asyncio.timeout(18):
                            await bluetooth.async_request_active_scan(
                                self.hass, duration=SCAN_SECONDS
                            )
                    except BleakError, TimeoutError, OSError:
                        pass
                    device = bluetooth.async_ble_device_from_address(
                        self.hass, address, connectable=True
                    )
                if device is None:
                    errors["base"] = "unavailable"
                else:
                    try:
                        await protocol.validate(device, name, key, selected, generation)
                    except sc.AuthenticationFailed, sc.PairingRequired:
                        errors["base"] = "invalid_auth"
                    except sc.VehicleBusy:
                        errors["base"] = "busy"
                    except (
                        TimeoutError,
                        sc.ScootScootError,
                        BleakError,
                        protocol.NoMeasurements,
                        OSError,
                    ):
                        errors["base"] = "cannot_connect"
                    else:
                        return self._finish_credentials(
                            step, entry, name, address, key, selected, generation
                        )
        schema = {}
        if not model:
            schema[vol.Required("profile")] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value=m.key, label=m.label)
                        for m in MODELS.values()
                    ],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
        schema[vol.Required("generation", default=generation)] = selector.SelectSelector(
            selector.SelectSelectorConfig(options=["gen2", "gen3"], translation_key="generation")
        )
        schema[vol.Optional(CONF_PASSWORD)] = PASSWORD
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema(schema),
            description_placeholders={
                "suffix": name[-4:],
                "model": model.label if model else "Ninebot X3",
            },
            errors=errors,
        )

    def _finish_credentials(self, step, entry, name, address, key, selected, generation):
        data = {
            CONF_ADDRESS: address,
            CONF_PASSWORD: key.hex(),
            "profile": selected.key,
            "generation": generation,
        }
        if entry:
            return self.async_update_reload_and_abort(
                entry,
                data_updates=data,
                reason="reauth_successful"
                if step == "reauth_confirm"
                else "reconfigure_successful",
            )
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=f"{selected.label} · {name[-4:]}", data=data)


class X3Options(OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        options = {**DEFAULTS, **self.config_entry.options}
        schema = {}
        for name, lo, hi in [
            ("parked_minutes", 0, 1440),
            ("active_seconds", 30, 3600),
            ("detail_minutes", 5, 1440),
        ]:
            schema[vol.Required(name, default=options[name])] = selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=lo, max=hi, step=1, mode=selector.NumberSelectorMode.BOX
                )
            )
        schema[vol.Required("second_battery", default=options["second_battery"])] = (
            selector.BooleanSelector()
        )
        schema[vol.Required("charge_sign", default=options["charge_sign"])] = (
            selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=["unknown", "positive", "negative"], translation_key="charge_sign"
                )
            )
        )
        model = entry_model(self.config_entry)
        if model.key != "gt3_d":
            schema.pop("second_battery")
        if model.key == "e3":
            schema.pop("charge_sign")
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema))

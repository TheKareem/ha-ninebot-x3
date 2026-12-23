"""Local setup with connection validation, rediscovery and credential replacement."""

from __future__ import annotations

import asyncio

import probatio as vol
from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import DOMAIN
from .discovery import route_problem, sighting
from .pairing_flow import PairingFlow, key_field
from .polling import interval_errors, intervals, polling_fields, polling_options
from .profiles import MODELS, entry_model, identify

RESCAN = "rescan"
SCAN_SECONDS = 12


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
        seen = sighting(self.hass, discovery_info)
        name = seen.name
        # HA reports the device again once a scan response delivers the missing name.
        if not name or not (identify(name) or seen.strong_hint):
            return self.async_abort(reason="not_supported")
        self.context["title_placeholders"] = {"name": label(name)}
        await self._claim(name, discovery_info.address)
        return await self.async_step_discovered()

    async def async_step_discovered(self, user_input=None):
        """A discovered scooter skips the list, so ask for an existing key here."""
        errors = self._check_selection(user_input) if user_input is not None else {}
        if user_input is not None and not errors:
            return await self.async_step_model()
        return self.async_show_form(
            step_id="discovered",
            data_schema=vol.Schema(key_field(self._key_text)),
            description_placeholders={"name": label(self._name), "address": self._address},
            errors=errors,
        )

    def _check_selection(self, user_input):
        """Stop before the pairing guide if only listening proxies hear the scooter."""
        errors = self._read_key(user_input)
        if not errors and route_problem(self.hass, self._address) == "listen_only":
            errors["base"] = "listen_only"
        return errors

    async def _claim(self, name, address, *, manual=False):
        self._name = name
        self._address = address
        await self.async_set_unique_id(name, raise_on_progress=not manual)
        self._abort_if_unique_id_configured(updates=None if manual else {CONF_ADDRESS: address})

    def _occupied(self):
        return {e.data.get(CONF_ADDRESS) for e in self._async_current_entries(include_ignore=False)}

    def _available(self):
        """Only scooters with a complete name can be paired. Any scanner may report them."""
        configured = self._async_current_ids(include_ignore=False)
        occupied = self._occupied()
        found = {}
        for info in bluetooth.async_discovered_service_info(self.hass, connectable=False):
            if info.address in occupied:
                continue
            name = sighting(self.hass, info).name
            if name and name not in configured:
                found[info.address] = name
        return found

    def _search_menu(self, step):
        all_seen = list(bluetooth.async_discovered_service_info(self.hass, connectable=False))
        occupied = self._occupied()
        incomplete = 0
        for info in all_seen:
            if info.address in occupied:
                continue
            seen = sighting(self.hass, info)
            if seen.hint and not seen.name:
                incomplete += 1
        return self.async_show_menu(
            step_id=step,
            menu_options=[RESCAN],
            description_placeholders={
                "scanners": str(bluetooth.async_scanner_count(self.hass, connectable=True)),
                "devices": str(len(all_seen)),
                "incomplete": str(incomplete),
            },
        )

    async def async_step_empty(self, user_input=None):
        return self._search_menu("empty")

    async def async_step_scan_failed(self, user_input=None):
        return self._search_menu("scan_failed")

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
            self._read_key(user_input)
            if address == RESCAN:
                return await self.async_step_rescan()
            if address not in self._devices:
                return await self._show_devices(self._available())
            self._address = address
            errors = self._check_selection(user_input)
            if errors:
                return await self._show_devices(self._devices, address, errors)
            await self._claim(self._devices[address], address, manual=True)
            return await self.async_step_model()
        devices = self._available()
        if not devices:
            return await self.async_step_rescan()
        return await self._show_devices(devices)

    async def _show_devices(self, devices, selected=None, errors=None):
        self._devices = devices
        if not devices:
            return await self.async_step_empty()
        options = [
            selector.SelectOptionDict(value=addr, label=f"{label(name)} ({addr})")
            for addr, name in devices.items()
        ]
        options.append(selector.SelectOptionDict(value=RESCAN, label="rescan"))
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_ADDRESS,
                        description={"suggested_value": selected} if selected else None,
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options,
                            translation_key="scooter",
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    **key_field(self._key_text),
                }
            ),
            errors=errors,
        )

    async def async_step_model(self, user_input=None):
        """Only unidentified scooters need a model choice."""
        model = identify(self._name)
        if model is None and user_input is None:
            return self.async_show_form(
                step_id="model",
                data_schema=vol.Schema(
                    {
                        vol.Required("profile"): selector.SelectSelector(
                            selector.SelectSelectorConfig(
                                options=[
                                    selector.SelectOptionDict(value=m.key, label=m.label)
                                    for m in MODELS.values()
                                ],
                                mode=selector.SelectSelectorMode.DROPDOWN,
                            )
                        )
                    }
                ),
                description_placeholders={"suffix": self._name[-4:]},
            )
        return await self._guide(
            "setup", None, self._name, self._address, model or MODELS[user_input["profile"]]
        )

    async def async_step_reauth(self, entry_data):
        return await self._guide_entry("reauth", self._get_reauth_entry())

    async def async_step_reconfigure(self, user_input=None):
        return await self._guide_entry("reconfigure", self._get_reconfigure_entry())

    @property
    def _flows(self):
        return self.hass.config_entries.flow

    def _finish_credentials(self, step, entry, name, data):
        if entry:
            return self.async_update_reload_and_abort(
                entry,
                data_updates=data,
                reason="reauth_successful" if step == "reauth" else "reconfigure_successful",
            )
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=f"{self._model.label} · {name[-4:]}", data=data, options=self._setup_options
        )


class X3Options(PairingFlow, OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        return self.async_show_menu(step_id="init", menu_options=["settings", "reconnect"])

    async def async_step_reconnect(self, user_input=None):
        """Pair this scooter again. The guide asks for consent before setting a new key."""
        return await self._guide_entry("reconnect", self.config_entry)

    @property
    def _flows(self):
        return self.hass.config_entries.options

    def _finish_credentials(self, step, entry, name, data):
        """Replace only the credentials. Finishing with an abort keeps the options."""
        manager = self.hass.config_entries
        manager.async_update_entry(entry, data={**entry.data, **data})
        manager.async_schedule_reload(entry.entry_id)
        return self.async_abort(reason="reconnect_successful")

    async def async_step_settings(self, user_input=None):
        options = polling_options(self.config_entry.options)
        errors = {}
        if user_input is not None:
            errors = interval_errors(user_input)
            if not errors:
                return self.async_create_entry(
                    title="", data={**options, **user_input, **intervals(user_input)}
                )
        schema = polling_fields(options)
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
        return self.async_show_form(
            step_id="settings", data_schema=vol.Schema(schema), errors=errors
        )

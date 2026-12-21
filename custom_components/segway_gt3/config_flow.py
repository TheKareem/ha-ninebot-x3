"""Local setup with connection validation, rediscovery and credential replacement."""

from __future__ import annotations

import probatio as vol
import scootscoot as sc
from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.const import CONF_ADDRESS, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.helpers import selector

from . import protocol
from .const import DEFAULTS, DOMAIN, MODEL

PASSWORD = selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
)


def candidate(info):
    for name in (info.name, info.device.name):
        if name and protocol.NAME.fullmatch(name):
            return name
    return None


class GT3Flow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return GT3Options()

    async def async_step_bluetooth(self, discovery_info):
        name = candidate(discovery_info)
        if not name or not discovery_info.connectable:
            return self.async_abort(reason="not_supported")
        self.context["title_placeholders"] = {"name": f"{MODEL} · {name[-4:]}"}
        return await self._select(name, discovery_info.address)

    async def _select(self, name, address, *, manual=False):
        self._name = name
        self._address = address
        await self.async_set_unique_id(name, raise_on_progress=not manual)
        self._abort_if_unique_id_configured(updates={CONF_ADDRESS: address})
        return await self.async_step_credentials()

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            return await self._select(self._devices[address], address, manual=True)
        configured = self._async_current_ids(include_ignore=False)
        self._devices = {}
        for info in bluetooth.async_discovered_service_info(self.hass, connectable=True):
            name = candidate(info)
            if name and name not in configured:
                self._devices[info.address] = name
        if not self._devices:
            return self.async_abort(reason="no_devices_found")
        options = [
            selector.SelectOptionDict(value=addr, label=f"{MODEL} · {name[-4:]} ({addr})")
            for addr, name in self._devices.items()
        ]
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options, mode=selector.SelectSelectorMode.DROPDOWN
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
        errors = {}
        if user_input is not None:
            try:
                key = protocol.parse_key(user_input[CONF_PASSWORD])
            except ValueError:
                errors[CONF_PASSWORD] = "bad_format"
            else:
                device = bluetooth.async_ble_device_from_address(
                    self.hass, address, connectable=True
                )
                if device is None:
                    errors["base"] = "unavailable"
                else:
                    try:
                        await protocol.validate(device, name, key)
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
                        data = {CONF_ADDRESS: address, CONF_PASSWORD: key.hex()}
                        if entry:
                            return self.async_update_reload_and_abort(
                                entry,
                                data_updates=data,
                                reason="reauth_successful"
                                if step == "reauth_confirm"
                                else "reconfigure_successful",
                            )
                        self._abort_if_unique_id_configured()
                        return self.async_create_entry(title=f"{MODEL} · {name[-4:]}", data=data)
        return self.async_show_form(
            step_id=step,
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): PASSWORD}),
            description_placeholders={"suffix": name[-4:]},
            errors=errors,
        )


class GT3Options(OptionsFlowWithReload):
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
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema))

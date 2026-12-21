"""Home Assistant's guided pairing and recovery steps."""

import asyncio
from contextlib import nullcontext

import probatio as vol
import scootscoot as sc
from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.const import CONF_ADDRESS
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector

from . import pairing, protocol
from .const import DOMAIN


class PairingFlow:
    """Shared by initial setup, reauthentication and reconfiguration."""

    async def _guide(self, step, entry, name, address, model, generation):
        self._pair_entry = entry
        self._pair_source = step
        self._name = name
        self._address = address
        self._model = model
        self._generation = generation
        self._pair_error = None
        return await self.async_step_pair_guide()

    async def async_step_pair_guide(self, user_input=None):
        try:
            pending = await pairing.pending_key(self.hass, self._name) is not None
        except pairing.StorageFailure, HomeAssistantError, OSError:
            return self.async_abort(reason="storage_failed")
        errors = {"base": self._pair_error} if self._pair_error else {}
        if user_input is not None:
            action = user_input["action"]
            if action == "existing":
                return await self._credentials(self._pair_source, None, self._pair_entry)
            if action == "pair" and not user_input.get("confirm"):
                errors = {"confirm": "consent_required"}
            elif action == "recover" and not pending:
                errors = {"base": "no_pending"}
            else:
                if self._pair_entry is None:
                    self._abort_if_unique_id_configured()
                    self._async_abort_entries_match({CONF_ADDRESS: self._address})
                self._pair_error = None
                self._pair_key = None
                self._write_requested = action == "pair"
                self._pair_task = self.hass.async_create_task(
                    self._run_assistant(), "Ninebot X3 assisted setup"
                )
                return self._pair_progress()
        options = ["pair", "existing"]
        if pending:
            options.insert(0, "recover")
        return self.async_show_form(
            step_id="pair_guide",
            description_placeholders={
                "model": self._model.label,
                "suffix": self._name[-4:],
                "generation": self._generation,
                "address": self._address,
            },
            data_schema=vol.Schema(
                {
                    vol.Required("action", default=options[0]): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options,
                            translation_key="pair_action",
                            mode=selector.SelectSelectorMode.LIST,
                        )
                    ),
                    vol.Optional("confirm", default=False): bool,
                }
            ),
            errors=errors,
        )

    def _pair_progress(self):
        return self.async_show_progress(
            step_id="pair_wait",
            progress_action="press_button" if self._write_requested else "verify_password",
            description_placeholders={"suffix": self._name[-4:]},
            progress_task=self._pair_task,
        )

    async def async_step_pair_wait(self, user_input=None):
        if not self._pair_task.done():
            return self._pair_progress()
        self._pair_error = self._pair_task.result()
        self._pair_task = None
        return self.async_show_progress_done(
            next_step_id="pair_retry" if self._pair_error else "pair_finish"
        )

    async def async_step_pair_retry(self, user_input=None):
        # Never replay a previous consent payload when leaving a progress step.
        return await self.async_step_pair_guide()

    async def async_step_pair_finish(self, user_input=None):
        return self._finish_credentials(
            self._pair_source,
            self._pair_entry,
            self._name,
            self._address,
            self._pair_key,
            self._model,
            self._generation,
        )

    async def _run_assistant(self):
        # Discovery and manual flows can refer to the same scooter simultaneously.
        active = self.hass.data.setdefault(f"{DOMAIN}_pairing", set())
        if self._name in active or self._address in active:
            return "busy"
        active.update((self._name, self._address))
        coordinator = getattr(self._pair_entry, "runtime_data", None)
        guard = coordinator.pairing_guard() if coordinator else nullcontext()
        try:
            async with asyncio.timeout(185), guard:
                return await self._pair_and_check()
        except pairing.WrongScooter:
            return "pair_wrong_device"
        except pairing.StorageFailure, HomeAssistantError:
            return "pair_storage"
        except sc.PairingTimeout:
            return "pair_timeout"
        except sc.VehicleBusy:
            return "busy"
        except sc.AuthenticationFailed, sc.PairingRequired:
            return "pair_rejected"
        except (
            TimeoutError,
            sc.ScootScootError,
            BleakError,
            protocol.NoMeasurements,
            OSError,
            ValueError,
        ):
            return "pair_failed"
        finally:
            active.difference_update((self._name, self._address))

    async def _pair_and_check(self):
        device = bluetooth.async_ble_device_from_address(self.hass, self._address, connectable=True)
        if device is None:
            return "unavailable"
        if self._write_requested:
            key = await pairing.provision(
                self.hass, device, self._name, self._model, self._generation
            )
            # Allow the single GATT slot to be released and re-resolve via HA.
            await asyncio.sleep(2)
            device = bluetooth.async_ble_device_from_address(
                self.hass, self._address, connectable=True
            )
            if device is None:
                return "pair_failed"
        else:
            key = await pairing.pending_key(self.hass, self._name)
            if key is None:
                return "no_pending"
        await protocol.validate(device, self._name, key, self._model, self._generation)
        self._pair_key = key
        return None

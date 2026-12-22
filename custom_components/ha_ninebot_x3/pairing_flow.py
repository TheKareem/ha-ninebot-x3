"""Home Assistant's guided owner pairing steps."""

import asyncio
from contextlib import nullcontext

import probatio as vol
import scootscoot as sc
from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.const import CONF_ADDRESS
from homeassistant.exceptions import HomeAssistantError

from . import pairing, protocol
from .const import DOMAIN
from .polling import interval_errors, intervals, polling_fields, polling_options


class PairingFlow:
    """Shared by initial setup, reauthentication and reconfiguration."""

    async def _guide(self, step, entry, name, address, model):
        self._pair_entry = entry
        self._pair_source = step
        self._name = name
        self._address = address
        self._model = model
        prior = entry.data.get("generation") if entry else None
        self._generation = prior if prior in ("gen2", "gen3") else model.generation
        previous = self._previous_entry() if step == "migrate" else entry
        self._setup_options = polling_options(previous.options if previous else {})
        self._pair_error = None
        return await self.async_step_pair_guide()

    async def async_step_pair_again(self, user_input=None):
        return await self.async_step_pair_guide(user_input)

    async def async_step_pair_guide(self, user_input=None):
        errors = {"base": self._pair_error} if self._pair_error else {}
        setup = self._pair_entry is None
        if user_input is not None:
            errors = interval_errors(user_input) if setup else {}
            if setup and not errors:
                self._setup_options.update(intervals(user_input))
            if not user_input.get("confirm"):
                errors["confirm"] = "consent_required"
            if not errors:
                if self._pair_source == "migrate" and self._previous_entry() is None:
                    return self.async_abort(reason="migration_missing")
                if self._pair_entry is None:
                    self._abort_if_unique_id_configured()
                    self._async_abort_entries_match({CONF_ADDRESS: self._address})
                self._pair_error = None
                self._pair_key = None
                self._pair_task = self.hass.async_create_task(
                    self._run_assistant(), "Ninebot X3 assisted setup"
                )
                return self._pair_progress()
        return self.async_show_form(
            step_id="pair_guide" if setup else "pair_again",
            description_placeholders={
                "model": self._model.label,
                "suffix": self._name[-4:],
                "address": self._address,
            },
            data_schema=vol.Schema(
                {
                    **(polling_fields(self._setup_options) if setup else {}),
                    vol.Required("confirm", default=False): bool,
                }
            ),
            errors=errors,
        )

    def _pair_progress(self):
        return self.async_show_progress(
            step_id="pair_wait",
            progress_action="press_button",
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
        key = await pairing.provision(self.hass, device, self._name, self._model, self._generation)
        # Reconnect once with the password just issued in this attempt.
        await asyncio.sleep(2)
        device = bluetooth.async_ble_device_from_address(self.hass, self._address, connectable=True)
        if device is None:
            return "pair_failed"
        await protocol.validate(device, self._name, key, self._model, self._generation)
        self._pair_key = key
        return None

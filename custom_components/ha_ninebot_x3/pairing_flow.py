"""Home Assistant's guided owner pairing steps."""

import asyncio
import re
from contextlib import nullcontext

import probatio as vol
import scootscoot as sc
from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.const import CONF_ADDRESS, CONF_PASSWORD
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector

from . import pairing, protocol
from .const import DOMAIN
from .discovery import route_problem
from .pairing_log import PairingTrace, fault
from .polling import interval_errors, intervals, polling_fields, polling_options
from .profiles import entry_model

RECONNECT_DELAY = 2
KEY_FIELD = "ble_key"
KEY = re.compile(r"(?:0[xX])?([0-9a-fA-F]{32})")


def key_field(text):
    """Optional existing key. The form hides it like any other password."""
    return {
        vol.Optional(KEY_FIELD, description={"suggested_value": text}): selector.TextSelector(
            selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD, autocomplete="off")
        )
    }


class PairingFlow:
    """Shared by initial setup, reauthentication, reconfiguration and the options dialog.

    Subclasses provide `_flows`, the manager running this flow, and `_finish_credentials`.
    """

    _ble_key = None  # An existing key from the user. None means pairing a new one.
    _key_text = ""

    def _read_key(self, user_input):
        """Take over the optional key. Accept common separators between the hex digits."""
        self._ble_key = None
        self._key_text = user_input.get(KEY_FIELD, "").strip()
        if not self._key_text:
            return {}
        match = KEY.fullmatch(re.sub(r"[\s:-]", "", self._key_text))
        if match is None:
            return {KEY_FIELD: "bad_key"}
        self._ble_key = bytes.fromhex(match[1])
        return {}

    async def _guide_entry(self, step, entry):
        return await self._guide(
            step, entry, entry.unique_id, entry.data[CONF_ADDRESS], entry_model(entry)
        )

    async def _guide(self, step, entry, name, address, model):
        self._pair_entry = entry
        self._pair_source = step
        self._name = name
        self._address = address
        self._model = model
        prior = entry.data.get("generation") if entry else None
        self._generation = prior if prior in ("gen2", "gen3") else model.generation
        self._setup_options = polling_options(entry.options if entry else {})
        self._pair_error = None
        if self._ble_key is not None:
            return await self.async_step_key_guide()
        return await self.async_step_pair_guide()

    async def async_step_key_guide(self, user_input=None):
        """Log in with the entered key. Clearing the field leads to a new pairing."""
        errors = {"base": self._pair_error} if self._pair_error else {}
        if user_input is not None:
            errors = interval_errors(user_input) | self._read_key(user_input)
            if not errors:
                self._setup_options.update(intervals(user_input))
                self._pair_error = None
                if self._ble_key is None:
                    return await self.async_step_pair_guide()
                return self._start("check_key")
        return self.async_show_form(
            step_id="key_guide",
            description_placeholders=self._target(),
            data_schema=vol.Schema(
                {**key_field(self._key_text), **polling_fields(self._setup_options)}
            ),
            errors=errors,
        )

    def _target(self):
        return {
            "model": self._model.label,
            "suffix": self._name[-4:],
            "address": self._address,
        }

    def _start(self, action):
        if self._pair_entry is None:
            self._abort_if_unique_id_configured()
            self._async_abort_entries_match({CONF_ADDRESS: self._address})
        self._pair_error = None
        self._pair_key = None
        self._pair_action = action
        # Register pair_wait before a fast connection can advance the UI.
        self._pair_task = self.hass.async_create_task(
            self._run_assistant(), "Ninebot X3 assisted setup", eager_start=False
        )
        return self._pair_progress()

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
                return self._start("press_button")
        return self.async_show_form(
            step_id="pair_guide" if setup else "pair_again",
            description_placeholders=self._target(),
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
            progress_action=self._pair_action,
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
        if self._ble_key is not None:
            return await self.async_step_key_guide()
        return await self.async_step_pair_guide()

    async def async_step_pair_finish(self, user_input=None):
        return self._finish_credentials(
            self._pair_source,
            self._pair_entry,
            self._name,
            {
                CONF_ADDRESS: self._address,
                CONF_PASSWORD: self._pair_key.hex(),
                "profile": self._model.key,
                "generation": self._generation,
            },
        )

    async def _run_assistant(self):
        trace = PairingTrace()
        trace.step("gen2" if self._generation == "gen2" else "gen3")
        # Discovery and manual flows can refer to the same scooter simultaneously.
        active = self.hass.data.setdefault(f"{DOMAIN}_pairing", set())
        trace.step("reservation")
        if self._name in active or self._address in active:
            return trace.finish("busy")
        active.update((self._name, self._address))
        coordinator = getattr(self._pair_entry, "runtime_data", None)
        guard = coordinator.pairing_guard() if coordinator else nullcontext()
        try:
            trace.step("wait_for_telemetry")
            async with asyncio.timeout(185), guard:
                result = await self._pair_and_check(trace)
            return trace.finish(result)
        except asyncio.CancelledError as exc:
            trace.finish("cancelled", exc)
            raise
        except (
            pairing.WrongScooter,
            pairing.StorageFailure,
            HomeAssistantError,
            protocol.NoMeasurements,
            TimeoutError,
            sc.ScootScootError,
            BleakError,
            OSError,
            ValueError,
        ) as exc:
            return trace.finish(self._pair_error_code(exc, trace), exc)
        finally:
            active.difference_update((self._name, self._address))

    def _key_error_code(self, exc, trace):
        """Blame the key only if the scooter answered the greeting but not this login."""
        if isinstance(exc, sc.VehicleBusy):
            return "busy"
        if isinstance(exc, protocol.NoMeasurements):
            return "pair_no_reading"
        if isinstance(exc, (sc.AuthenticationFailed, sc.PairingRequired)) or (
            trace.stage in ("login_auth", "login_auth_check")
            and fault(exc) in ("no_reply", "validation_failed")
        ):
            return "key_not_set" if trace.password_flags["login"] == "no" else "key_rejected"
        return "key_failed"

    def _pair_error_code(self, exc, trace):
        if self._pair_action == "check_key":
            return self._key_error_code(exc, trace)
        if isinstance(exc, pairing.WrongScooter):
            return "pair_wrong_device"
        if isinstance(exc, (pairing.StorageFailure, HomeAssistantError)):
            return "pair_storage"
        if isinstance(exc, sc.VehicleBusy):
            return "busy"
        rejected = isinstance(exc, (sc.AuthenticationFailed, sc.PairingRequired))
        # Report what failed on the new connection. The missing confirmation is context.
        if self._pair_action == "verify_missing":
            if isinstance(exc, protocol.NoMeasurements):
                return "pair_reconnect_no_reading"
            if isinstance(exc, sc.ProtocolError):
                return "pair_reconnect_protocol"
            if trace.password_flags["login"] == "yes" and fault(exc) == "no_reply":
                # Greeting answered, login ignored: the scooter holds some other password.
                return "pair_password_kept"
            return "pair_reconnect_rejected" if rejected else "pair_reconnect_failed"
        if isinstance(exc, protocol.NoMeasurements):
            return "pair_no_reading"
        if rejected:
            return "pair_rejected"
        if self._pair_action == "verify":
            if isinstance(exc, sc.ProtocolError):
                return "pair_verify_protocol"
            return "pair_verify_failed"
        return "pair_failed"

    async def _pair_and_check(self, trace):
        trace.step("initial_route")
        device = bluetooth.async_ble_device_from_address(self.hass, self._address, connectable=True)
        if device is None:
            return route_problem(self.hass, self._address) or "unavailable"
        if self._pair_action == "check_key":
            # A normal login never sends SET_PWD, so the scooter keeps its password.
            trace.step("check_key")
            await protocol.validate(
                device, self._name, self._ble_key, self._model, self._generation, trace=trace
            )
            self._pair_key = self._ble_key
            return None
        result = await pairing.provision(
            self.hass, device, self._name, self._model, self._generation, trace=trace
        )
        # Refresh the progress text while retaining the same cancellable task and lock.
        self._pair_action = "verify" if result.confirmed else "verify_missing"
        trace.step("verify_confirmed" if result.confirmed else "verify_missing")
        await self._flows.async_configure(self.flow_id)
        # A proxy can briefly lose the route while the scooter resumes advertising.
        trace.step("reconnect_delay")
        await asyncio.sleep(RECONNECT_DELAY)
        trace.step("reconnect_route")
        for attempt in range(11):
            if attempt:
                await asyncio.sleep(1)
            trace.lookup()
            device = bluetooth.async_ble_device_from_address(
                self.hass, self._address, connectable=True
            )
            if device is not None:
                break
        else:
            return route_problem(self.hass, self._address) or "unavailable"
        # No password write here, including when the final notification was lost.
        trace.step("reconnect_login")
        await protocol.validate(
            device, self._name, result.key, self._model, self._generation, trace=trace
        )
        self._pair_key = result.key
        return None

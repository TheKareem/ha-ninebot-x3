"""A single bounded BLE session per vehicle, with passive reachability between polls."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from time import monotonic

import scootscoot as sc
from bleak.exc import BleakError
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from . import protocol, shfw
from .const import DOMAIN
from .polling import polling_options
from .profiles import entry_model
from .registers import CHARGE_LIMIT, LIVE, NUMERIC, SECOND_CHARGE_LIMIT

_LOGGER = logging.getLogger(__name__)
SHFW_CHECKS = 3


def last_values_store(hass, entry):
    """The last readings of one scooter, kept across restarts."""
    return Store(hass, 1, f"{DOMAIN}.last_values_{entry.entry_id}", atomic_writes=True)


class X3Coordinator(DataUpdateCoordinator[dict]):
    def __init__(self, hass, entry):
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=30),
            always_update=False,
        )
        self.options = polling_options(entry.options)
        self.model = entry_model(entry)
        self.generation = entry.data.get("generation", self.model.generation)
        self.address = entry.data[CONF_ADDRESS]
        self.name_ble = entry.unique_id
        self.key = bytes.fromhex(entry.data[CONF_PASSWORD])
        self.data = {}
        self._lock = asyncio.Lock()
        self._due = 0.0
        self._detail_due = 0.0
        self._fast = {}
        self._detail = {}
        self._held = {}
        self._store = last_values_store(hass, entry)
        self._last_success = None
        self._last_seen = None
        self._last_ad = None
        self._absent = True
        self._force = False
        self._errors = 0
        self._state = "waiting"
        self._blocked = False
        self._active_task = None
        # An external battery was found at some point. It may be unplugged right now.
        self.has_second = False
        self.second_reported = None
        self.second_check = None
        self.has_shfw = False
        self.shfw_answer = None
        self._without_shfw = 0

    async def restore(self):
        """Show the readings from before a restart until the scooter answers again."""
        saved = await self._store.async_load()
        if saved is None:
            return
        self._held = {
            key: value
            for key, value in saved["values"].items()
            if not (key in NUMERIC and isinstance(value, str))
        }
        self._last_success = dt_util.parse_datetime(saved["last_success"])
        self._last_seen = dt_util.parse_datetime(saved["last_seen"])
        self.has_second = self.model.external_battery and (
            saved.get("second", False) or self._second_attached
        )
        self.has_shfw = self.model.may_run_shfw and saved.get("shfw", False)
        # Reachability stays unknown until the first refresh.
        self.data = self._held | {
            "last_success": self._last_success,
            "last_seen": self._last_seen,
        }

    async def _save(self):
        await self._store.async_save(
            {
                "values": self._held,
                "last_success": self._last_success.isoformat(),
                "last_seen": self._last_seen.isoformat(),
                "shfw": self.has_shfw,
                "second": self.has_second,
            }
        )

    @callback
    def listen(self):
        # HA callbacks are de-duplicated. A timer also samples HA's advertisement cache.
        self.config_entry.async_on_unload(
            bluetooth.async_register_callback(
                self.hass,
                self._arrived,
                bluetooth.BluetoothCallbackMatcher(address=self.address, connectable=True),
                bluetooth.BluetoothScanningMode.PASSIVE,
                replay=bluetooth.BluetoothCallbackReplay.DISABLED,
            )
        )
        self.config_entry.async_on_unload(
            bluetooth.async_track_unavailable(self.hass, self._gone, self.address, connectable=True)
        )

    @callback
    def _arrived(self, info, change):
        if self._absent and not self._blocked and not self._lock.locked():
            self.config_entry.async_create_background_task(
                self.hass, self.async_request_refresh(), "Ninebot X3 arrival"
            )

    @callback
    def _gone(self, info):
        if not self._lock.locked():
            self._absent = True
            self.config_entry.async_create_background_task(
                self.hass, self.async_request_refresh(), "Ninebot X3 departure"
            )

    async def async_shutdown(self):
        await super().async_shutdown()
        if self._active_task and not self._active_task.done():
            self._active_task.cancel()
            await asyncio.gather(self._active_task, return_exceptions=True)

    def pairing_guard(self):
        """Keep telemetry off the scooter's single GATT slot during owner setup."""
        return self._lock

    async def refresh_details(self):
        self._force = True
        await self.async_request_refresh()

    async def set_charge_limit(self, limit, reading):
        async with self._lock:
            device = bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
            if device is None:
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="not_connected")
            self._active_task = self.hass.async_create_task(
                protocol.set_charge_limit(
                    device,
                    self.name_ble,
                    self.key,
                    limit,
                    second=reading == SECOND_CHARGE_LIMIT,
                    model=self.model,
                    generation=self.generation,
                ),
                "Ninebot X3 charge limit",
            )
            try:
                await self._active_task
            except (
                sc.ScootScootError,
                protocol.NoMeasurements,
                protocol.LimitNotAccepted,
                protocol.SecondBatteryMissing,
                BleakError,
                TimeoutError,
                OSError,
            ) as exc:
                # The scooter may have stored the value anyway, so read it with the next poll.
                self._detail_due = 0.0
                _LOGGER.debug("Ninebot X3 charge limit failed (%s)", type(exc).__name__)
                reason = {
                    protocol.LimitNotAccepted: "charge_limit_rejected",
                    protocol.SecondBatteryMissing: "second_battery_missing",
                }.get(type(exc), "charge_limit_failed")
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key=reason
                ) from None
            finally:
                self._active_task = None
            confirmed = {reading: limit}
            if reading == CHARGE_LIMIT:
                # Read with the diagnostics only. The external battery's is read in every poll.
                self._detail = self._detail | confirmed
            self._held = self._held | confirmed
            self.data = self.data | confirmed
            if self._last_success:
                await self._save()
        self.async_update_listeners()

    async def _async_update_data(self):
        async with self._lock:
            return await self._cycle()

    def _status(self, info):
        if info and self._last_ad != info.time:
            self._last_ad = info.time
            self._last_seen = dt_util.utcnow() - timedelta(seconds=max(0, monotonic() - info.time))
        return {
            "in_range": info is not None,
            "rssi": info.rssi if info else None,
            "last_seen": self._last_seen,
            "last_success": self._last_success,
            "status": self._state,
            "last_poll_ok": self._state == "ok",
            "failures": self._errors,
        }

    def _last_known(self, info):
        """Without a current measurement, keep everything except momentary readings."""
        return self._held | self._status(info)

    @property
    def _second_attached(self):
        """Its readings are kept until the scooter is polled without the battery."""
        return any(key.startswith("bms2_") for key in self._held)

    def _follow_second(self, snapshot):
        self.second_reported = snapshot.second_reported
        if snapshot.second_check is not None:
            self.second_check = snapshot.second_check
        if snapshot.secondary:
            self.has_second = True
        elif snapshot.secondary is False:
            # Unplugged. Its last charge level would look like the current one.
            self._held = {k: v for k, v in self._held.items() if not k.startswith("bms2_")}

    def _shfw_values(self, snapshot):
        """Values only from a scooter that identified itself as SHFW."""
        if snapshot.shfw is not None:
            self.shfw_answer = snapshot.shfw
        if snapshot.shfw:
            self.has_shfw = True
            self._without_shfw = 0
        elif snapshot.shfw is False or snapshot.fast.get("vcu_rspeed", 0) > 0:
            # Not SHFW, or silent although the motor controller is awake while riding. SHFW
            # sets its marker shortly after power-on, so check again before giving up.
            self._without_shfw += 1
            if self._without_shfw >= SHFW_CHECKS:
                self.has_shfw = False
        if snapshot.shfw is False or not self.has_shfw:
            for key in shfw.KEYS:
                self._held.pop(key, None)
            return {}
        # A sleeping motor controller does not answer. Its last values stay.
        held = {k: v for k, v in self._held.items() if k in shfw.KEYS}
        return held | (snapshot.shfw_values or {})

    def _schedule_poll(self, seconds):
        """Set HA's next wakeup relative to the end of the BLE transaction."""
        self._due = monotonic() + seconds if seconds else float("inf")
        self.update_interval = timedelta(seconds=seconds or 30)

    async def _cycle(self):
        now = monotonic()
        forced, self._force = self._force, False
        info = bluetooth.async_last_service_info(self.hass, self.address, connectable=True)
        if self._blocked:
            return self._last_known(info)
        device = (
            bluetooth.async_ble_device_from_address(self.hass, self.address, connectable=True)
            if info
            else None
        )
        if device is None:
            if self._state != "offline" and self._last_success:
                # Also keep the time of the last sighting, which is newer than the last poll.
                await self._save()
            self._absent = True
            self._state = "offline"
            self.update_interval = timedelta(seconds=30)
            return self._last_known(None)
        arrived, self._absent = self._absent, False
        if not forced and not arrived and now < self._due:
            # HA aligns coordinator ticks to a second boundary. A slightly early
            # tick or an unrelated refresh must not restart the entire interval.
            if self._due != float("inf"):
                self.update_interval = timedelta(seconds=max(1, self._due - now))
            if self._state != "ok":
                return self._last_known(info)
            # Do not keep presenting stale live telemetry with parked polling disabled.
            if (
                self._due == float("inf")
                and self._last_success
                and (dt_util.utcnow() - self._last_success) > timedelta(minutes=15)
            ):
                self._state = "stale"
                return self._last_known(info)
            return self.data | self._status(info)
        full = forced or now >= self._detail_due
        self._active_task = self.hass.async_create_task(
            protocol.read_vehicle(
                device,
                self.name_ble,
                self.key,
                model=self.model,
                generation=self.generation,
                full=full,
                secondary=self._second_attached,
                charge_sign=self.options["charge_sign"],
                has_shfw=self.has_shfw,
            ),
            "Ninebot X3 telemetry",
        )
        try:
            snapshot = await self._active_task
        except sc.AuthenticationFailed, sc.PairingRequired:
            self._state = "invalid_auth"
            self._blocked = True
            self.data = self._last_known(info)
            raise ConfigEntryAuthFailed("Ninebot X3 BLE authentication failed") from None
        except (
            sc.ScootScootError,
            protocol.NoMeasurements,
            BleakError,
            TimeoutError,
            OSError,
        ) as exc:
            self._errors += 1
            self._schedule_poll(min(300, 30 * 2 ** min(4, self._errors - 1)))
            self._state = "busy" if isinstance(exc, sc.VehicleBusy) else "failed"
            if self._errors == 1:
                _LOGGER.debug("Ninebot X3 poll failed (%s)", type(exc).__name__)
            return self._last_known(info)
        finally:
            self._active_task = None

        self._state = "ok"
        self._last_success = dt_util.utcnow()
        self._errors = 0
        self._fast = snapshot.fast
        if snapshot.detail is not None:
            self._detail = snapshot.detail
            self._detail_due = monotonic() + self.options["detail_seconds"]
        self._follow_second(snapshot)
        moving = self._fast.get("vcu_rspeed", 0) > 0
        current = abs(self._fast.get("bms1_rbmscur", 0))
        interval = (
            self.options["active_seconds"]
            if moving or current > 0.15
            else self.options["parked_seconds"]
        )
        self._schedule_poll(interval)
        values = self._fast | self._detail | self._shfw_values(snapshot)
        status = self._status(info)
        self._held = self._held | {k: v for k, v in values.items() if k not in LIVE}
        await self._save()
        return values | status


type X3Entry = ConfigEntry[X3Coordinator]

"""Reachability and diagnostic flags independent of the display battery."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass as DC
from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory

from .entity import X3Entity
from .registers import PROTECTION

PARALLEL_UPDATES = 0
FLAGS = {
    "in_range": DC.PRESENCE,
    "last_poll_ok": DC.CONNECTIVITY,
    "fault": DC.PROBLEM,
    "warning": DC.PROBLEM,
    "maintenance": DC.PROBLEM,
    "charging": DC.BATTERY_CHARGING,
}
# Reported by the battery itself, so far only known from the GT3 D firmware.
REPORTED = {
    "discharging": None,
    "battery_protection": DC.PROBLEM,
    **dict.fromkeys(PROTECTION, DC.PROBLEM),
}


def flags_for(model, charge_sign):
    flags = dict(FLAGS)
    if model.key != "gt3_d":
        del flags["maintenance"]
    if model.reports_status:
        return flags | REPORTED
    if model.key == "e3":
        return {key: flags[key] for key in ("in_range", "last_poll_ok")}
    if charge_sign == "unknown":
        del flags["charging"]
    return flags


def describe(key, dc, model):
    reported = model.reports_status and key == "charging"
    return BinarySensorEntityDescription(
        key=key,
        translation_key="battery_charging" if reported else key,
        device_class=dc,
        entity_category=EntityCategory.DIAGNOSTIC
        if key == "last_poll_ok" or key in PROTECTION
        else None,
        entity_registry_enabled_default=key not in PROTECTION,
    )


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    flags = flags_for(coordinator.model, coordinator.options["charge_sign"])
    async_add_entities(
        X3Binary(coordinator, describe(key, dc, coordinator.model)) for key, dc in flags.items()
    )


class X3Binary(X3Entity, BinarySensorEntity):
    @property
    def is_on(self):
        return self.coordinator.data.get(self.entity_description.key)

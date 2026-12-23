"""Reachability and diagnostic flags independent of the display battery."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass as DC
from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory

from .entity import X3Entity, follow_shfw
from .registers import PROTECTION
from .shfw import STOCK_ONLY

PARALLEL_UPDATES = 0
FLAGS = {
    "in_range": DC.PRESENCE,
    "last_poll_ok": DC.CONNECTIVITY,
    "fault": DC.PROBLEM,
    "warning": DC.PROBLEM,
    "maintenance": DC.PROBLEM,
    "charging": DC.BATTERY_CHARGING,
}
# Reported by the battery itself, for models with known firmware.
REPORTED = {
    "discharging": None,
    "battery_protection": DC.PROBLEM,
    **dict.fromkeys(PROTECTION, DC.PROBLEM),
}


def flags_for(model, charge_sign):
    flags = dict(FLAGS)
    if model.known_firmware:
        return flags | REPORTED
    del flags["maintenance"]
    if model.key == "e3":
        return {key: flags[key] for key in ("in_range", "last_poll_ok")}
    if charge_sign == "unknown":
        del flags["charging"]
    return flags


def describe(key, dc, model):
    reported = model.known_firmware and key == "charging"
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
    descriptions = [describe(key, dc, coordinator.model) for key, dc in flags.items()]
    async_add_entities(X3Binary(coordinator, d) for d in descriptions if d.key not in STOCK_ONLY)
    stock = [d for d in descriptions if d.key in STOCK_ONLY]
    follow_shfw(entry, "binary_sensor", X3Binary, stock, async_add_entities, running=False)


class X3Binary(X3Entity, BinarySensorEntity):
    @property
    def is_on(self):
        return self.coordinator.data.get(self.entity_description.key)

"""Reachability and diagnostic flags independent of the display battery."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass as DC
from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory

from .entity import GT3Entity

PARALLEL_UPDATES = 0
FLAGS = {
    "in_range": DC.PRESENCE,
    "last_poll_ok": DC.CONNECTIVITY,
    "fault": DC.PROBLEM,
    "warning": DC.PROBLEM,
    "maintenance": DC.PROBLEM,
    "charging": DC.BATTERY_CHARGING,
}


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    async_add_entities(
        GT3Binary(
            coordinator,
            BinarySensorEntityDescription(
                key=key,
                translation_key=key,
                device_class=dc,
                entity_category=EntityCategory.DIAGNOSTIC if key == "last_poll_ok" else None,
            ),
        )
        for key, dc in FLAGS.items()
        if key != "charging" or coordinator.options["charge_sign"] != "unknown"
    )


class GT3Binary(GT3Entity, BinarySensorEntity):
    @property
    def is_on(self):
        return self.coordinator.data.get(self.entity_description.key)

"""One HA device per scooter, stable IDs across address changes."""

from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


def follow_shfw(entry, platform, create, descriptions, async_add_entities, *, running):
    """Offer these entities only while the scooter runs SHFW, or only while it does not."""
    coordinator = entry.runtime_data
    registry = er.async_get(coordinator.hass)
    added = False

    @callback
    def update():
        nonlocal added
        if coordinator.has_shfw is running:
            if not added:
                added = True
                async_add_entities(create(coordinator, d) for d in descriptions)
            return
        added = False
        for description in descriptions:
            if entity_id := registry.async_get_entity_id(
                platform, DOMAIN, f"{coordinator.name_ble}_{description.key}"
            ):
                registry.async_remove(entity_id)

    entry.async_on_unload(coordinator.async_add_listener(update))
    update()


def follow_second(entry, create, descriptions, async_add_entities):
    """Offer these entities once an external battery has been found."""
    coordinator = entry.runtime_data
    added = False

    @callback
    def update():
        nonlocal added
        if coordinator.has_second and not added:
            added = True
            async_add_entities(create(coordinator, d) for d in descriptions)

    entry.async_on_unload(coordinator.async_add_listener(update))
    update()


class X3Entity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, description):
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.name_ble}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.name_ble)},
            connections={(CONNECTION_BLUETOOTH, coordinator.address)},
            manufacturer="Segway",
            model=coordinator.model.label,
            name=f"{coordinator.model.label} · {coordinator.name_ble[-4:]}",
        )

    @property
    def available(self):
        return (
            super().available and self.coordinator.data.get(self.entity_description.key) is not None
        )

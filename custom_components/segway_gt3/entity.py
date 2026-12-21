"""One HA device per scooter, stable IDs across address changes."""

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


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

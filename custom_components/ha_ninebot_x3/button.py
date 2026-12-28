"""Local refresh only. This button sends no vehicle commands."""

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN
from .entity import X3Entity

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [
            Refresh(
                entry.runtime_data,
                ButtonEntityDescription(
                    key="refresh",
                    translation_key="refresh",
                    device_class=ButtonDeviceClass.UPDATE,
                    entity_category=EntityCategory.CONFIG,
                ),
            )
        ]
    )


class Refresh(X3Entity, ButtonEntity):
    @property
    def available(self):
        """Stay pressable without a connection, so that a press can say what is missing."""
        return self.coordinator.data.get("status") != "invalid_auth"

    async def async_press(self):
        await self.coordinator.refresh_details()
        if not self.coordinator.data.get("in_range"):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="not_connected")

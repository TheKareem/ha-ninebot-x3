"""ninebot-x3-ha local Bluetooth integration for the Segway Ninebot X3."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .coordinator import X3Coordinator, X3Entry

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON)


async def async_setup_entry(hass: HomeAssistant, entry: X3Entry) -> bool:
    coordinator = entry.runtime_data = X3Coordinator(hass, entry)
    coordinator.listen()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(
        hass, coordinator.async_request_refresh(), "Ninebot X3 initial data"
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: X3Entry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

"""ninebot-x3-ha local Bluetooth integration for the Segway GT3 D."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .coordinator import GT3Coordinator, GT3Entry

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON)


async def async_setup_entry(hass: HomeAssistant, entry: GT3Entry) -> bool:
    coordinator = entry.runtime_data = GT3Coordinator(hass, entry)
    coordinator.listen()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(
        hass, coordinator.async_request_refresh(), "GT3 D initial data"
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GT3Entry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

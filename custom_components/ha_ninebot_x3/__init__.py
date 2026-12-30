"""ha-ninebot-x3 local Bluetooth integration for the Segway Ninebot X3."""

from homeassistant.const import CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from . import pairing
from .card import register_card
from .const import DOMAIN
from .coordinator import X3Coordinator, X3Entry, last_values_store

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON, Platform.NUMBER)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    await register_card(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: X3Entry) -> bool:
    coordinator = entry.runtime_data = X3Coordinator(hass, entry)
    await coordinator.restore()
    coordinator.listen()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Retain interrupted pairing data until HA has accepted a verified entry.
    if entry.unique_id:
        await pairing.clear_if_verified(hass, entry.unique_id, entry.data[CONF_PASSWORD])
    entry.async_create_background_task(
        hass, coordinator.async_request_refresh(), "Ninebot X3 initial data"
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: X3Entry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: X3Entry) -> None:
    await last_values_store(hass, entry).async_remove()
    if entry.unique_id:
        await pairing.pending_store(hass, entry.unique_id).async_remove()

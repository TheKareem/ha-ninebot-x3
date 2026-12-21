"""One-time, explicitly confirmed adoption of a 1.x scooter configuration."""

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_ADDRESS, CONF_PASSWORD
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .profiles import MODELS, SERIAL

LEGACY_DOMAIN = "segway_gt3"
MIGRATE_FROM = "migrate_from"


def legacy_entries(hass):
    """Offer only complete local 1.x entries, never ignored discoveries."""
    for entry in hass.config_entries.async_entries(LEGACY_DOMAIN, include_ignore=False):
        if not (
            entry.unique_id
            and SERIAL.fullmatch(entry.unique_id)
            and entry.data.get(CONF_ADDRESS)
            and entry.data.get("profile", "gt3_d") in MODELS
        ):
            continue
        try:
            if len(bytes.fromhex(entry.data.get(CONF_PASSWORD, ""))) != 16:
                continue
        except TypeError, ValueError:
            continue
        yield entry


async def async_adopt(hass, entry):
    """Move registry records before HA adds platforms, preserving user customizations."""
    old_id = entry.data.get(MIGRATE_FROM)
    if not old_id:
        return
    old = hass.config_entries.async_get_entry(old_id)
    if old is None:
        return
    if old.domain != LEGACY_DOMAIN or old.unique_id != entry.unique_id:
        raise ConfigEntryError("Legacy scooter identity changed")
    if old.state != ConfigEntryState.NOT_LOADED:
        if not old.state.recoverable or not await hass.config_entries.async_unload(old_id):
            raise ConfigEntryNotReady("The previous scooter entry is still active")
    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    entities = list(er.async_entries_for_config_entry(registry, old_id))
    scooters = list(dr.async_entries_for_config_entry(devices, old_id))
    if any(
        item.platform != LEGACY_DOMAIN
        or registry.async_get_entity_id(item.domain, DOMAIN, item.unique_id)
        for item in entities
    ):
        raise ConfigEntryError("Conflicting scooter entity. Both configurations were kept.")
    if any((LEGACY_DOMAIN, entry.unique_id) not in device.identifiers for device in scooters):
        raise ConfigEntryError("Unexpected device in the previous scooter entry")
    hass.config_entries.async_update_entry(
        entry,
        pref_disable_new_entities=old.pref_disable_new_entities,
        pref_disable_polling=old.pref_disable_polling,
    )
    # A retry after interruption only sees records still owned by the original entry.
    # Moving the device first would prune entities still owned by the old entry.
    for item in entities:
        registry.async_update_entity_platform(
            item.entity_id, DOMAIN, new_config_entry_id=entry.entry_id
        )
    for device in scooters:
        identifiers = {
            (DOMAIN if domain == LEGACY_DOMAIN else domain, uid)
            for domain, uid in device.identifiers
        }
        devices.async_update_device(
            device.id, new_config_entry_id=entry.entry_id, new_identifiers=identifiers
        )


async def async_finish_adoption(hass, entry):
    """Retire the old configuration only after successful platform setup."""
    old_id = entry.data.get(MIGRATE_FROM)
    if not old_id:
        return
    old = hass.config_entries.async_get_entry(old_id)
    if old is not None:
        if (
            old.domain != LEGACY_DOMAIN
            or old.unique_id != entry.unique_id
            or old.state != ConfigEntryState.NOT_LOADED
            or er.async_entries_for_config_entry(er.async_get(hass), old_id)
            or dr.async_entries_for_config_entry(dr.async_get(hass), old_id)
        ):
            return
        await hass.config_entries.async_remove(old_id)
    data = dict(entry.data)
    del data[MIGRATE_FROM]
    hass.config_entries.async_update_entry(entry, data=data)

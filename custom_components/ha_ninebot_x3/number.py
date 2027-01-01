"""The charge limits, the only settings this integration changes on the scooter."""

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory

from .entity import X3Entity, follow_second
from .registers import CHARGE_LIMIT, CHARGE_LIMITS, SECOND_CHARGE_LIMIT

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class ChargeLimitDescription(NumberEntityDescription):
    reading: str


def describe(key, reading):
    return ChargeLimitDescription(
        key=key,
        reading=reading,
        translation_key=key,
        native_min_value=min(CHARGE_LIMITS),
        native_max_value=max(CHARGE_LIMITS),
        native_step=1,
        native_unit_of_measurement=PERCENTAGE,
        mode=NumberMode.SLIDER,
        entity_category=EntityCategory.CONFIG,
    )


MAIN = describe("charge_limit", CHARGE_LIMIT)
SECONDARY = describe("second_charge_limit", SECOND_CHARGE_LIMIT)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    # Writing was traced in the firmware of these models, or confirmed to work on them.
    if not coordinator.model.known_firmware:
        return
    async_add_entities([ChargeLimit(coordinator, MAIN)])
    if coordinator.model.external_battery:
        follow_second(entry, ChargeLimit, [SECONDARY], async_add_entities)


class ChargeLimit(X3Entity, NumberEntity):
    @property
    def available(self):
        """Stay usable without a connection, so that a change can say what is missing."""
        return (
            self.native_value is not None and self.coordinator.data.get("status") != "invalid_auth"
        )

    @property
    def native_value(self):
        return self.coordinator.data.get(self.entity_description.reading)

    async def async_set_native_value(self, value):
        await self.coordinator.set_charge_limit(round(value), self.entity_description.reading)

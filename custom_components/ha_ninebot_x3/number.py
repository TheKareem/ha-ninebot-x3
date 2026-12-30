"""The charge limit, the only setting this integration changes on the scooter."""

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory

from .entity import X3Entity
from .registers import CHARGE_LIMIT, CHARGE_LIMITS

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    # Writing was traced in the battery firmware of these models only.
    if coordinator.model.known_firmware:
        async_add_entities(
            [
                ChargeLimit(
                    coordinator,
                    NumberEntityDescription(
                        key="charge_limit",
                        translation_key="charge_limit",
                        native_min_value=min(CHARGE_LIMITS),
                        native_max_value=max(CHARGE_LIMITS),
                        native_step=1,
                        native_unit_of_measurement=PERCENTAGE,
                        mode=NumberMode.SLIDER,
                        entity_category=EntityCategory.CONFIG,
                    ),
                )
            ]
        )


class ChargeLimit(X3Entity, NumberEntity):
    @property
    def available(self):
        """Stay usable without a connection, so that a change can say what is missing."""
        return (
            self.native_value is not None and self.coordinator.data.get("status") != "invalid_auth"
        )

    @property
    def native_value(self):
        return self.coordinator.data.get(CHARGE_LIMIT)

    async def async_set_native_value(self, value):
        await self.coordinator.set_charge_limit(round(value))

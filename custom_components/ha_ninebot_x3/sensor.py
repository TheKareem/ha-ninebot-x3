"""Native measurements and opt-in board diagnostics."""

from homeassistant.components.sensor import SensorDeviceClass as DC
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.components.sensor import SensorStateClass as SC
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .entity import X3Entity
from .profiles import GT3_D
from .registers import FIELDS, SECOND, VERSIONS, metric_id

PARALLEL_UPDATES = 0
CLASSES = {
    "%": DC.BATTERY,
    "V": DC.VOLTAGE,
    "mV": DC.VOLTAGE,
    "A": DC.CURRENT,
    "W": DC.POWER,
    "Wh": DC.ENERGY,
    "°C": DC.TEMPERATURE,
    "km": DC.DISTANCE,
    "km/h": DC.SPEED,
    "s": DC.DURATION,
    "min": DC.DURATION,
    "dBm": DC.SIGNAL_STRENGTH,
}
CUMULATIVE = {
    "rMileage",
    "rRuntime",
    "rRideTime",
    "rSingleMileage",
    "rSingleRideTime",
    "rBmsCycleCountLT",
    "rBmsDeepDischargeCountLT",
    "rBmsCapacityThroughputLT",
    "rBmsEnergyThroughputLT",
}
# Percentages that are not a charge level.
NOT_A_LEVEL = {"rMaxPower", "rBmsHealth"}
OFF_BY_DEFAULT = {
    "rTimeFull",
    "rGearMode",
    "rPreciseMileage",
    "rBmsNominalVoltage",
    "rBmsCapacityThroughputLT",
    "rBmsEnergyThroughputLT",
}
# Proven by the firmware: VCU 0x6B is the battery temperature and BMS 0x94 counts to the
# charge limit. Models with unknown firmware are unverified and keep their names.
KNOWN_NAMES = {
    "vcu_rbodytemp": "vcu_battery_temperature",
    "bms1_rtimefull": "time_to_charge_limit",
}
# The GT3 D and the F3 Pro have no reading here, so probably no sensor is fitted.
OPTIONAL_PROBES = ("probe_4", "probe_8")
STATUS = ["waiting", "ok", "offline", "busy", "failed", "stale", "invalid_auth"]


def describe(
    key,
    unit=None,
    *,
    dc=None,
    diagnostic=False,
    enabled=True,
    cumulative=False,
    icon=None,
    options=None,
    precision=None,
    name=None,
):
    state_class = SC.TOTAL_INCREASING if cumulative else SC.MEASUREMENT if unit else None
    if unit == "Wh" and not cumulative:
        state_class = None  # Home Assistant does not accept energy as a measurement.
    return SensorEntityDescription(
        key=key,
        translation_key=name or key,
        native_unit_of_measurement=unit,
        device_class=CLASSES.get(unit) if dc is None else dc or None,
        state_class=state_class,
        entity_category=EntityCategory.DIAGNOSTIC if diagnostic else None,
        entity_registry_enabled_default=enabled,
        icon=icon,
        options=options,
        suggested_display_precision=precision,
    )


def registers(specs, names=None):
    for board, field, _, _ in specs:
        if field in ("rBmsTempFrequence", "rBmsCellVolFrequence"):
            continue
        key = metric_id(board, field)
        if field in FIELDS:
            unit = FIELDS[field][1] or None
            diag = field in (
                "rBattery",
                "rTimeFull",
                "rBmsDeepDischargeCountLT",
                "rErrorCode",
                "rWarnCode",
                "rMaintainCode",
                "rGearMode",
                "rBmsCapacity2",
                "rMaxPower",
                "rBmsHealth",
                "rBmsRemainCapacityLT",
                "rBmsNominalVoltage",
            )
            yield describe(
                key,
                unit,
                dc=False if field in NOT_A_LEVEL else None,
                diagnostic=diag,
                enabled=field not in OFF_BY_DEFAULT,
                cumulative=field in CUMULATIVE,
                name=(names or {}).get(key),
                icon="mdi:counter" if not unit else "mdi:battery-outline" if unit == "Ah" else None,
            )
        else:
            firmware = field in VERSIONS
            yield describe(
                key,
                diagnostic=True,
                enabled=firmware and field not in ("rTftV", "rBms2V"),
                icon="mdi:chip" if firmware else "mdi:code-braces",
            )


def descriptions_for(model):
    return (
        *registers(model.basic + model.extra, KNOWN_NAMES if model.known_firmware else None),
        *(
            describe(f"cell_{i:02}", "V", diagnostic=True, precision=3)
            for i in range(1, model.cells + 1)
        ),
        *(
            describe(f"probe_{i}", "°C", diagnostic=True)
            for i in range(1, 9)
            if f"probe_{i}" not in OPTIONAL_PROBES
        ),
        *(
            (
                describe("cell_min", "V", precision=3),
                describe("cell_max", "V", precision=3),
                describe("cell_delta", "mV"),
                describe("cell_sum", "V", diagnostic=True),
                describe("cell_difference", "mV", diagnostic=True),
            )
            if model.cells
            else ()
        ),
        describe("temp_min", "°C"),
        describe("temp_max", "°C"),
        describe("bms1_power", "W"),
        *(
            (describe("first_error_code", diagnostic=True, enabled=False, icon="mdi:counter"),)
            if model.key != "e3"
            else ()
        ),
        describe("rssi", "dBm", diagnostic=True),
        describe("last_seen", dc=DC.TIMESTAMP, diagnostic=True),
        describe("last_success", dc=DC.TIMESTAMP, diagnostic=True),
        describe("failures", diagnostic=True, icon="mdi:counter"),
        describe("status", dc=DC.ENUM, diagnostic=True, options=STATUS, icon="mdi:bluetooth"),
    )


MAIN = descriptions_for(GT3_D)
SECONDARY = (*registers(SECOND), describe("bms2_power", "W"))
SHFW = (
    describe("shfw_motor_temperature", "°C"),
    describe("shfw_controller_temperature", "°C"),
    describe("shfw_power_reduction", "%", dc=False, icon="mdi:thermometer-alert"),
    # Recovered energy is subtracted, so this can also fall during a trip.
    describe("shfw_trip_energy", "Wh"),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    descriptions = list(descriptions_for(coordinator.model))
    if coordinator.model.known_firmware or (
        coordinator.model.key != "e3" and coordinator.options["charge_sign"] != "unknown"
    ):
        descriptions.append(describe("charge_power", "W"))
    async_add_entities(X3Sensor(coordinator, d) for d in descriptions)
    follow_optional_probes(hass, entry, async_add_entities)
    follow_shfw(hass, entry, async_add_entities)
    if coordinator.model.key == "gt3_d" and coordinator.options["second_battery"]:
        added = False

        @callback
        def add_secondary():
            nonlocal added
            if coordinator.has_second and not added:
                added = True
                async_add_entities(X3Sensor(coordinator, d) for d in SECONDARY)

        entry.async_on_unload(coordinator.async_add_listener(add_secondary))
        add_secondary()


def follow_optional_probes(hass, entry, async_add_entities):
    """Offer these battery temperatures only on scooters that measure them."""
    coordinator = entry.runtime_data
    registry = er.async_get(hass)
    added = set()

    @callback
    def update():
        if "temp_max" not in coordinator.data:
            return  # The battery temperatures have not been read yet.
        for key in OPTIONAL_PROBES:
            if key in added:
                continue
            if key in coordinator.data:
                added.add(key)
                async_add_entities([X3Sensor(coordinator, describe(key, "°C", diagnostic=True))])
            elif entity_id := registry.async_get_entity_id(
                "sensor", DOMAIN, f"{coordinator.name_ble}_{key}"
            ):
                # Earlier versions created an entity that could never show a value.
                registry.async_remove(entity_id)

    entry.async_on_unload(coordinator.async_add_listener(update))
    update()


def follow_shfw(hass, entry, async_add_entities):
    """Offer these sensors only while the scooter runs SHFW."""
    coordinator = entry.runtime_data
    registry = er.async_get(hass)
    added = False

    @callback
    def update():
        nonlocal added
        if coordinator.has_shfw:
            if not added:
                added = True
                async_add_entities(X3Sensor(coordinator, d) for d in SHFW)
            return
        added = False
        for description in SHFW:
            if entity_id := registry.async_get_entity_id(
                "sensor", DOMAIN, f"{coordinator.name_ble}_{description.key}"
            ):
                registry.async_remove(entity_id)

    entry.async_on_unload(coordinator.async_add_listener(update))
    update()


class X3Sensor(X3Entity, SensorEntity):
    @property
    def native_value(self):
        return self.coordinator.data.get(self.entity_description.key)

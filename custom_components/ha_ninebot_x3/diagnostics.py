"""Only return non-identifying health data. Never dump a config entry or raw frames."""

from .registers import VERSIONS
from .shfw import KEYS as SHFW_KEYS

# Values are listed one by one, so a new reading never ends up in a shared file by accident.
READINGS = {
    "charging": (
        "charging",
        "discharging",
        "battery_protection",
        "charge_power",
        "vcu_rspeed",
        "vcu_rbattery",
        "bms1_rbmssoc",
        "bms1_rbmsvolt",
        "bms1_rbmscur",
        "bms1_rchargestatus",
        "bms1_rmaxpower",
        "bms1_rtimefull",
    ),
    "trip": ("vcu_rsinglemileage", "vcu_rsingleridetime", "vcu_raveragespeed"),
    "energy": (
        "bms1_rbmsenergythroughputlt",
        "bms1_rbmscapacitythroughputlt",
        "bms1_rbmsnominalvoltage",
        "bms1_rbmscapacity",
        "bms1_rbmscyclecountlt",
    ),
    "codes": ("vcu_rerrorcode", "vcu_rwarncode", "vcu_rmaintaincode"),
    "shfw": SHFW_KEYS,
}
FIRMWARE = {field.lower() for field in VERSIONS}


async def async_get_config_entry_diagnostics(hass, entry):
    coordinator = entry.runtime_data
    values = coordinator.data
    return {
        "profile": coordinator.model.key,
        "generation": coordinator.generation,
        "options": coordinator.options,
        "second_battery_seen": coordinator.has_second,
        "second_battery_reported": coordinator.second_reported,
        "second_battery_check": coordinator.second_check,
        "shfw_seen": coordinator.has_shfw,
        "shfw_answer": coordinator.shfw_answer,
        "state": {
            k: values.get(k) for k in ("status", "in_range", "rssi", "failures", "last_success")
        },
        "firmware": {k: v for k, v in sorted(values.items()) if k.partition("_")[2] in FIRMWARE},
        # null was not read, or is only true at the moment of a poll and that has passed.
        "readings": {
            topic: {key: values.get(key) for key in keys} for topic, keys in READINGS.items()
        },
        "available_fields": sorted(k for k, v in values.items() if v is not None),
    }

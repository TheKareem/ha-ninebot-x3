"""Only return non-identifying health data. Never dump a config entry or raw frames."""


async def async_get_config_entry_diagnostics(hass, entry):
    coordinator = entry.runtime_data
    values = coordinator.data
    return {
        "profile": coordinator.model.key,
        "generation": coordinator.generation,
        "options": coordinator.options,
        "second_battery_seen": coordinator.has_second,
        "shfw_seen": coordinator.has_shfw,
        "shfw_answer": coordinator.shfw_answer,
        "state": {
            k: values.get(k) for k in ("status", "in_range", "rssi", "failures", "last_success")
        },
        "available_fields": sorted(k for k, v in values.items() if v is not None),
    }

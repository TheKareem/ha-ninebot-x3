"""Shared per-scooter polling settings in whole seconds."""

import probatio as vol
from homeassistant.helpers import selector

from .const import DEFAULTS

INTERVALS = ("parked_seconds", "active_seconds", "detail_seconds")
MAX_SECONDS = 86400


def polling_options(options):
    """Preserve old minute settings, including disabled parked polling."""
    result = dict(options)
    for base in ("parked", "detail"):
        if (minutes := result.pop(f"{base}_minutes", None)) is not None:
            result.setdefault(f"{base}_seconds", int(minutes * 60))
    return {**DEFAULTS, **result}


def polling_fields(options):
    return {
        vol.Required(key, default=options[key]): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=0 if key == "parked_seconds" else 1,
                max=MAX_SECONDS,
                step=1,
                mode=selector.NumberSelectorMode.BOX,
                unit_of_measurement="s",
            )
        )
        for key in INTERVALS
    }


def interval_errors(values):
    # The number selector enforces bounds but uses the step only as a UI hint.
    return {key: "whole_seconds" for key in INTERVALS if not float(values[key]).is_integer()}


def intervals(values):
    return {key: int(values[key]) for key in INTERVALS}

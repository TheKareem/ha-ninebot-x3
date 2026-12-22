"""Validate setup and options intervals with the same Home Assistant selectors."""

import probatio as vol
import pytest

from custom_components.ha_ninebot_x3.polling import (
    interval_errors,
    intervals,
    polling_fields,
    polling_options,
)


def test_second_intervals():
    options = polling_options({"parked_minutes": 0, "detail_minutes": 2, "detail_seconds": 55})
    schema = vol.Schema(polling_fields(options))
    assert intervals(schema({})) == {
        "parked_seconds": 0,
        "active_seconds": 120,
        "detail_seconds": 55,
    }
    assert not interval_errors(schema({"active_seconds": 1, "detail_seconds": 86400}))
    assert interval_errors(schema({"parked_seconds": 1.5})) == {"parked_seconds": "whole_seconds"}
    for invalid in (
        {"parked_seconds": -1},
        {"active_seconds": 0},
        {"detail_seconds": 0},
        {"active_seconds": 86401},
    ):
        with pytest.raises(vol.Invalid):
            schema(invalid)

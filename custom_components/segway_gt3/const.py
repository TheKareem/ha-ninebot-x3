"""Configuration shared by discovery and polling."""

DOMAIN = "segway_gt3"
MODEL = "Segway GT3 D"
DEFAULTS = {
    "parked_minutes": 10,
    "active_seconds": 120,
    "detail_minutes": 60,
    "second_battery": False,
    "charge_sign": "unknown",
}

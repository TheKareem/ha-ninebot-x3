"""X3 read catalogue. See NOTICE.md for sources and calibration notes."""

import struct

BASIC = (
    ("VCU", "rBattery", 0x55, 2),
    ("VCU", "rSpeed", 0x57, 2),
    ("VCU", "rErrorCode", 0x58, 2),
    ("VCU", "rWarnCode", 0x59, 2),
    ("VCU", "rGearMode", 0x5A, 2),
    ("VCU", "rLeftMileage", 0x5F, 2),
    ("VCU", "rMileage", 0x62, 4),
    ("VCU", "rRuntime", 0x64, 4),
    ("VCU", "rRideTime", 0x66, 4),
    ("VCU", "rSingleMileage", 0x68, 2),
    ("VCU", "rSingleRideTime", 0x6A, 2),
    ("VCU", "rAverageSpeed", 0x6D, 2),
    ("VCU", "rBodyTemp", 0x6B, 2),
    ("VCU", "rMaintainCode", 0x78, 2),
    ("BMS1", "rBMSVolt", 0x8C, 2),
    ("BMS1", "rBMSCur", 0x8D, 2),
    ("BMS1", "rBmsSOC", 0x8F, 2),
    ("BMS1", "rBmsRB", 0x5B, 2),
    ("BMS1", "rBmsCycleCountLT", 0x59, 2),
    ("BMS1", "rBmsTmp3", 0xF9, 4),
    ("BMS1", "rBmsCapacity", 0x13, 2),
    ("BMS1", "rTimeFull", 0x94, 2),
    ("BMS1", "rChargeStatus", 0x92, 4),
    ("BMS1", "rBmsTempFrequence", 0x96, 16),
    ("BMS1", "rBmsCellVolFrequence", 0xA0, 26),
)
EXTRA = (
    ("VCU", "rCtrlV", 0x17, 2),
    ("VCU", "rMCUV", 0x18, 2),
    ("VCU", "rBmsV", 0x19, 2),
    ("VCU", "rBms2V", 0x1A, 2),
    ("VCU", "rActDate", 0x40, 2),
    ("VCU", "rFlag", 0xE7, 2),
    ("VCU", "rMCUFlag", 0xC6, 2),
    ("VCU", "rFunDisplayBool", 0x1B, 2),
    ("VCU", "rFunDisplayBool2", 0x30, 2),
    ("VCU", "rFunDisplayBool3", 0x31, 2),
    ("VCU", "rFunDisplayBool4", 0x32, 2),
    ("VCU", "rFunDisplayBool5", 0x33, 2),
    ("VCU", "rBool", 0x1C, 2),
    ("VCU", "rFunBool", 0x1D, 2),
    ("VCU", "rFunBool2", 0x1E, 2),
    ("VCU", "rFunBool3", 0x1F, 2),
    ("VCU", "rFunBool4", 0x2F, 2),
    ("VCU", "rStartSpeed", 0x42, 2),
    ("VCU", "rAutoOffTime", 0x49, 2),
    ("VCU", "rCustomKey", 0x4A, 2),
    ("VCU", "rLedMode", 0x5B, 2),
    ("VCU", "rProjectionLightMode", 0x5C, 2),
    ("VCU", "rTailLightMode", 0x5D, 2),
    ("VCU", "rPreciseMileage", 0x5E, 2),
    ("VCU", "rRunningTime", 0x69, 2),
    ("VCU", "readDecMode", 0x70, 2),
    ("VCU", "rChargeStartTime", 0x4B, 2),
    ("VCU", "rChargeEndTime", 0x4C, 2),
    ("VCU", "rGearED", 0x47, 2),
    ("VCU", "rGearEDMin", 0x43, 2),
    ("VCU", "rGearEDMax", 0x45, 2),
    ("VCU", "rGearSR", 0x48, 2),
    ("VCU", "rGearSRMin", 0x44, 2),
    ("VCU", "rGearSRMax", 0x46, 2),
    ("VCU", "rSupportFoldShutdown", 0x31, 2),
    ("VCU", "rEncryptionFlag", 0xE8, 2),
    ("VCU", "rAlarmLevel", 0x74, 2),
    ("VCU", "rBumpyRoad", 0x75, 2),
    ("VCU", "rVoiceVolume", 0x76, 2),
    ("VCU", "rInstumentKey", 0x2E, 2),
    ("VCU", "rSGear", 0x6E, 2),
    ("VCU", "rDGear", 0x7A, 2),
    ("VCU", "rEGear", 0x79, 2),
    ("BMS1", "rBmsVer", 0x0E, 2),
    ("BMS1", "rBmsNominalVoltage", 0x11, 2),
    ("BMS1", "rMaxPower", 0x82, 2),
    ("BMS1", "rBmsHealth", 0x8E, 2),
    ("BMS1", "rBmsMoreInfoLT", 0xEA, 2),
    ("BMS1", "rBmsRemainCapacityLT", 0x8A, 2),
    ("BMS1", "rBmsManufactureDateLT", 0x0A, 2),
    ("BMS1", "rBmsEnergyThroughputLT", 0xE3, 4),
    ("BMS1", "rBmsCapacityThroughputLT", 0xE1, 4),
    ("BMS1", "rBmsDeepDischargeCountLT", 0x89, 2),
    ("BMS1", "rBmsExtremeUseTimeLT", 0xF5, 4),
    ("BMS1", "rBmsExtremeChargeTimeLT", 0xF7, 4),
    ("BLE", "rBleV", 0x01, 2),
    ("BLE", "rFunSupBool", 0x50, 2),
    ("BLE", "rFindMyStatus", 0x1D, 2),
    ("BLE", "rFindMyEnable", 0x20, 2),
    ("TFT", "rTftV", 0x01, 2),
)
# The GT3 D, MAX G3, F3 and ZT3 Pro share the same BMS firmware image, 4.1.6.8.
BATTERY_DETAILS = {
    "rBmsNominalVoltage",
    "rMaxPower",
    "rBmsHealth",
    "rBmsRemainCapacityLT",
    "rBmsEnergyThroughputLT",
    "rBmsCapacityThroughputLT",
    "rBmsDeepDischargeCountLT",
}
SECOND = tuple(
    ("BMS2", key, idx, n)
    for board, key, idx, n in BASIC + EXTRA
    if board == "BMS1" and idx not in {0x92, 0x94, 0x96, 0xA0}
) + (("BMS2", "rBmsCapacity2", 0x5A, 2),)

# Bezeichnung, Einheit, Teiler, untere und obere Plausibilitätsgrenze.
FIELDS = {
    "rBattery": ("Akkustand VCU", "%", 1, 0, 100),
    "rBmsSOC": ("Akkustand BMS", "%", 1, 0, 100),
    "rBMSVolt": ("Packspannung", "V", 100, 20, 60),
    "rBMSCur": ("Akkustrom", "A", 100, -150, 150),
    "rBmsRB": ("Restkapazität", "Ah", 100, 0, 50),
    "rBmsCapacity": ("Kapazität laut Profil", "Ah", 100, 0.1, 50),
    "rBmsCapacity2": ("Vollkapazität laut Profil", "Ah", 100, 0.1, 50),
    "rBmsCycleCountLT": ("Zyklen", "", 1, 0, 65534),
    "rBmsDeepDischargeCountLT": ("Tiefentladungen", "", 1, 0, 65534),
    "rTimeFull": ("Restladezeit (prüfen)", "min", 1, 0, 1440),
    "rSpeed": ("Geschwindigkeit", "km/h", 10, 0, 120),
    "rErrorCode": ("Fehlercode", "", 1, 0, 65534),
    "rWarnCode": ("Warncode", "", 1, 0, 65534),
    "rMaintainCode": ("Wartungscode", "", 1, 0, 65534),
    "rGearMode": ("Fahrmodus (Code)", "", 1, 0, 65534),
    "rLeftMileage": ("Restreichweite", "km", 100, 0, 500),
    "rMileage": ("Kilometerstand", "km", 10, 0, 1000000),
    "rRuntime": ("Betriebszeit", "s", 1, 0, 0xFFFFFFFE),
    "rRideTime": ("Fahrzeit", "s", 1, 0, 0xFFFFFFFE),
    "rBodyTemp": ("Steuergerät", "°C", 10, 0, 150),
    # Meanings and scales from the firmware. Only models with known firmware read these.
    "rSingleMileage": ("Strecke der Fahrt", "km", 10, 0, 6553.5),
    "rSingleRideTime": ("Fahrzeit der Fahrt", "s", 1, 0, 65535),
    "rAverageSpeed": ("Durchschnitt der Fahrt", "km/h", 1, 0, 120),
    "rPreciseMileage": ("Vorsichtige Restreichweite", "km", 100, 0, 500),
    "rMaxPower": ("Ladegrenze", "%", 1, 80, 100),
    "rBmsRemainCapacityLT": ("Vollkapazität gealtert", "Ah", 100, 0.1, 50),
    "rBmsHealth": ("Akkugesundheit", "%", 1, 80, 100),
    "rBmsNominalVoltage": ("Nennspannung", "V", 10, 40, 60),
    "rBmsCapacityThroughputLT": ("Entladene Kapazität", "Ah", 1000, 0, 4294967),
    "rBmsEnergyThroughputLT": ("Entladene Energie", "Wh", 1, 0, 0xFFFFFFFE),
}
# VCU 0x1C, traced in the MAX G3 and F3 firmware and seen set on a GT3 D: messages from an
# external battery are arriving. The firmware version in VCU 0x1A stays after unplugging it.
EXTERNAL_BATTERY = 1 << 9
# Set in percent. The battery firmware 4.1.6.8 switches its limit off if it is sent any
# other value.
CHARGE_LIMIT = "bms1_rmaxpower"
SECOND_CHARGE_LIMIT = "bms2_rmaxpower"
CHARGE_LIMITS = range(80, 101)
COLDEST = -40  # °C, lower readings are implausible.
# Bits of BMS 0x92 in firmware 4.1.6.8. Bits 11 to 15 are unknown or unconfirmed.
DISCHARGING, CHARGING = 1 << 1, 1 << 2
PROTECTION = {
    "overvoltage": 1 << 3,
    "undervoltage": 1 << 4,
    "overcurrent_charging": 1 << 5,
    "overcurrent_discharging": 1 << 6,
    "too_hot_charging": 1 << 7,
    "too_cold_charging": 1 << 8,
    "too_hot_discharging": 1 << 9,
    "too_cold_discharging": 1 << 10,
}
# Only true at the moment of reading, so never shown without a current measurement.
LIVE = {
    "vcu_rspeed",
    "bms1_rbmscur",
    "bms1_power",
    "bms1_rtimefull",
    "bms1_rchargestatus",
    "bms2_rbmscur",
    "bms2_power",
    "charging",
    "charge_power",
    "discharging",
    "battery_protection",
    "shfw_power_reduction",
    *PROTECTION,
}
VERSIONS = {"rCtrlV", "rMCUV", "rBmsV", "rBms2V", "rBleV", "rBmsVer", "rTftV"}


def decode(key, data, *, cell_count=13, signed_temperatures=False):
    if key in {"rBmsCellVolFrequence", "rBmsTempFrequence"}:
        cells = key == "rBmsCellVolFrequence"
        if cells and (cell_count not in (13, 20) or len(data) != cell_count * 2):
            return None, "V", "unplausibel"
        signed = signed_temperatures and not cells
        values = struct.unpack(f"<{cell_count}H" if cells else "<8h" if signed else "<8H", data)
        if cells:
            vals = [n / 1000 if 1500 <= n <= 4500 else None for n in values]
        else:
            # An empty slot reports 255.
            vals = [n if COLDEST <= n <= 150 else None for n in values]
        status = (
            "profil"
            if None not in vals
            else "teilweise"
            if any(v is not None for v in vals)
            else "unplausibel"
        )
        return vals, "V" if cells else "°C", status
    below_zero = signed_temperatures and key == "rBodyTemp"
    value = int.from_bytes(data, "little", signed=key == "rBMSCur" or below_zero)
    if key in FIELDS:
        _, unit, divisor, low, high = FIELDS[key]
        if below_zero:
            low = COLDEST
        if divisor != 1:
            value /= divisor
        if key == "rBMSVolt" and cell_count == 20:
            low, high = 40, 90
        if not low <= value <= high:
            return None, unit, "unplausibel"
        return value, unit, "profil"
    if key in VERSIONS and value not in (0, 0xFFFF):
        # Auf dem GT3 D entspricht 0x4168 der App-Anzeige 4.1.6.8.
        if key in {"rBmsVer", "rBmsV"} and value >= 0x1000:
            return ".".join(str((value >> n) & 15) for n in (12, 8, 4, 0)), "", "profil"
        return f"{value >> 8}.{(value >> 4) & 15}.{value & 15}", "", "profil"
    return data.hex(" "), "hex", "roh"


def metric_id(board: str, field: str) -> str:
    """Always use stable identifiers independent of translations and device addresses."""
    return f"{board.lower()}_{field.lower()}"


def unpack(board, field, raw, *, cells=13, signed_temperatures=False):
    """Expand arrays in place, keeping positions for absent thermistors."""
    key = metric_id(board, field)
    if raw is None:
        return {}
    val, _, status = decode(field, raw, cell_count=cells, signed_temperatures=signed_temperatures)
    if status == "unplausibel":
        return {}
    if field in VERSIONS and status != "profil":
        return {}
    if field == "rBmsCellVolFrequence":
        out = {f"cell_{i:02}": v for i, v in enumerate(val, 1) if v is not None}
        if len(out) == cells:
            out.update(
                cell_min=min(val),
                cell_max=max(val),
                cell_sum=round(sum(val), 3),
                cell_delta=round(1000 * (max(val) - min(val))),
            )
        return out
    if field == "rBmsTempFrequence":
        out = {f"probe_{i}": v for i, v in enumerate(val, 1) if v is not None}
        if out:
            out.update(temp_min=min(out.values()), temp_max=max(out.values()))
        return out
    return {key: val} if val is not None else {}


# Earlier versions stored some of these as raw text.
NUMERIC = {
    metric_id(board, field) for board, field, _, _ in BASIC + EXTRA + SECOND if field in FIELDS
}


def without_unscaled_energy(values):
    """The energy is only in Wh if the nominal voltage has steps of 0.1 V."""
    for board in ("bms1", "bms2"):
        if f"{board}_rbmsnominalvoltage" not in values:
            values.pop(f"{board}_rbmsenergythroughputlt", None)
    return values


def battery_status(values):
    """Charging, discharging and protection as the battery itself reports them."""
    raw = values.get("bms1_rchargestatus")
    if raw is None:
        return {}
    status = int.from_bytes(bytes.fromhex(raw)[:2], "little")
    result = {key: bool(status & bit) for key, bit in PROTECTION.items()}
    result["battery_protection"] = any(result.values())
    result["discharging"] = bool(status & DISCHARGING)
    # Regenerative braking also sets the charging bit.
    if values.get("vcu_rspeed") == 0:
        result["charging"] = bool(status & CHARGING)
        power = values.get("bms1_rbmsvolt", 0) * values.get("bms1_rbmscur", 0)
        if not result["charging"]:
            result["charge_power"] = 0
        elif power > 0:
            result["charge_power"] = round(power, 2)
    return result


def derived(values, charge_sign, *, reports_status=False):
    """Only combine values from the same poll. Without a status, never guess the direction."""
    result = {}
    for board in ("bms1", "bms2"):
        voltage = values.get(f"{board}_rbmsvolt")
        current = values.get(f"{board}_rbmscur")
        if voltage is None or current is None:
            continue
        result[f"{board}_power"] = round(voltage * current, 2)
        if (
            board == "bms1"
            and not reports_status
            and charge_sign in ("negative", "positive")
            and values.get("vcu_rspeed") == 0
        ):
            into_pack = current * (-1 if charge_sign == "negative" else 1)
            result["charging"] = into_pack > 0.15
            result["charge_power"] = round(voltage * into_pack, 2) if result["charging"] else 0
    if reports_status:
        result.update(battery_status(values))
        if not result.get("charging"):
            result["bms1_rtimefull"] = None  # Only an estimate from the last charge.
    if "cell_sum" in values and "bms1_rbmsvolt" in values:
        result["cell_difference"] = round(1000 * (values["cell_sum"] - values["bms1_rbmsvolt"]))
    for flag, field in (
        ("fault", "vcu_rerrorcode"),
        ("warning", "vcu_rwarncode"),
        ("maintenance", "vcu_rmaintaincode"),
    ):
        if field in values:
            result[flag] = values[field] != 0
    return result

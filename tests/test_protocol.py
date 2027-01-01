"""Check the X3 read plans and the reliability of derived sensors."""

import json
import struct
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from test_integration import SERIAL, Session

from custom_components.ha_ninebot_x3 import protocol, shfw
from custom_components.ha_ninebot_x3.binary_sensor import FLAGS, REPORTED, flags_for
from custom_components.ha_ninebot_x3.profiles import MODELS, NAME, PREFIXES, entry_model, identify
from custom_components.ha_ninebot_x3.registers import (
    BATTERY_DETAILS,
    PROTECTION,
    battery_status,
    derived,
    unpack,
    without_unscaled_energy,
)
from custom_components.ha_ninebot_x3.sensor import (
    MAIN,
    OPTIONAL_PROBES,
    SECONDARY,
    SHFW,
    descriptions_for,
)

KNOWN = {"gt3_d", "gt3", "max_g3", "f3", "zt3_pro"}
ROOT = Path(__file__).parents[1] / "custom_components" / "ha_ninebot_x3"


def test_device_validation():
    assert NAME.fullmatch(SERIAL)
    assert NAME.fullmatch("03SDG1234A1234")
    assert not NAME.fullmatch("03SDH1")
    assert not NAME.fullmatch("03ABC1234A1234")
    with pytest.raises(protocol.NoMeasurements):
        protocol.ensure_target(Session(), "03SDG1234A1234")


def test_partial_arrays():
    cells = unpack("BMS1", "rBmsCellVolFrequence", struct.pack("<13H", *([4100] * 12 + [65535])))
    assert len(cells) == 12 and cells["cell_12"] == 4.1
    assert "cell_delta" not in cells and "cell_sum" not in cells
    probes = unpack(
        "BMS1", "rBmsTempFrequence", struct.pack("<8H", 17, 0, 20, 255, 19, 17, 22, 255)
    )
    assert "probe_4" not in probes and "probe_8" not in probes
    assert probes["temp_min"] == 0 and probes["temp_max"] == 22
    assert unpack("BMS1", "rBmsSOC", bytes([101, 0])) == {}
    assert unpack("BMS1", "rBMSVolt", bytes([0, 0])) == {}
    assert unpack("BMS1", "rBMSCur", struct.pack("<h", -350)) == {"bms1_rbmscur": -3.5}


def test_temperatures_below_zero():
    frost = struct.pack("<8h", -3, 0, -1, 255, 2, 1, -2, 255)
    probes = unpack("BMS1", "rBmsTempFrequence", frost, signed_temperatures=True)
    assert probes["temp_min"] == probes["probe_1"] == -3 and probes["temp_max"] == 2
    assert "probe_4" not in probes and "probe_8" not in probes
    minus_one = struct.pack("<h", -10)
    assert unpack("VCU", "rBodyTemp", minus_one, signed_temperatures=True) == {"vcu_rbodytemp": -1}
    # Models with unknown firmware keep the earlier reading.
    assert unpack("VCU", "rBodyTemp", minus_one) == {}
    assert {key for key, m in MODELS.items() if m.known_firmware} == KNOWN


def test_battery_temperature_name():
    def name(model):
        return next(
            d.translation_key for d in descriptions_for(MODELS[model]) if d.key == "vcu_rbodytemp"
        )

    assert {name(key) for key in KNOWN} == {"vcu_battery_temperature"}
    assert name("gt3_pro") == name("x3") == "vcu_rbodytemp"


def test_status_reported_by_the_battery():
    def read(status, speed=0, current=2.0):
        raw = unpack("BMS1", "rChargeStatus", struct.pack("<HH", status, 0xFFFF))
        values = raw | {"vcu_rspeed": speed, "bms1_rbmsvolt": 50, "bms1_rbmscur": current}
        # The option for the direction has no effect on this model.
        return derived(values | {"bms1_rtimefull": 90}, "negative", reports_status=True)

    charging = read(1 << 2)
    assert charging["charging"] is True and charging["charge_power"] == 100
    assert charging["discharging"] is False and charging["battery_protection"] is False
    assert "bms1_rtimefull" not in charging  # The reading stays as it is.
    parked = read(1 << 0, current=0)
    assert parked["charging"] is False and parked["charge_power"] == 0
    assert parked["bms1_rtimefull"] is None
    # Regenerative braking sets the charging bit as well.
    braking = read(1 << 2, speed=20)
    assert "charging" not in braking and "charge_power" not in braking
    assert braking["bms1_rtimefull"] is None
    assert read(1 << 1, speed=20, current=-9)["discharging"] is True
    for bit, key in enumerate(PROTECTION, 3):
        flags = read(1 << bit)
        assert flags["battery_protection"] is True
        assert [k for k in PROTECTION if flags[k]] == [key]
    # The meaning of the higher bits is not confirmed.
    assert read(0b11111 << 11)["battery_protection"] is False
    assert battery_status({"vcu_rspeed": 0}) == {}


def test_trip_and_battery_health_values():
    def value(board, field, number, size=2):
        return next(iter(unpack(board, field, number.to_bytes(size, "little")).values()), None)

    assert value("VCU", "rSingleMileage", 123) == 12.3
    assert value("VCU", "rSingleRideTime", 1800) == 1800
    assert value("VCU", "rAverageSpeed", 25) == 25
    assert value("VCU", "rPreciseMileage", 2000) == 20
    assert value("BMS1", "rMaxPower", 80) == 80
    assert value("BMS1", "rBmsRemainCapacityLT", 1960) == 19.6
    assert value("BMS1", "rBmsHealth", 98) == 98
    # The firmware never goes below 80 % for these two.
    assert value("BMS1", "rBmsHealth", 0) is value("BMS1", "rMaxPower", 0) is None
    assert value("BMS1", "rBmsCapacityThroughputLT", 61500, 4) == 61.5
    assert value("BMS1", "rBmsEnergyThroughputLT", 2878, 4) == 2878


def test_energy_needs_the_expected_voltage_scale():
    energy = {"bms1_rbmsenergythroughputlt": 2878}
    for raw, shown in ((468, True), (4680, False), (47, False)):
        voltage = unpack("BMS1", "rBmsNominalVoltage", raw.to_bytes(2, "little"))
        values = without_unscaled_energy(energy | voltage)
        assert ("bms1_rbmsenergythroughputlt" in values) is shown


def test_additional_values_need_known_firmware():
    for key, model in MODELS.items():
        flags = set(flags_for(model, "unknown"))
        assert (set(REPORTED) <= flags) is (key in KNOWN)
        assert ("charging" in flags) is (key in KNOWN)
        read = {r[1]: r[3] for r in model.basic + model.extra}
        added = {"rAverageSpeed", "rSingleMileage", "rMaintainCode", *BATTERY_DETAILS}
        assert added <= set(read) if key in KNOWN else not added & set(read)
        if key in KNOWN:
            assert read["rChargeStatus"] == 4
        # The remaining raw registers are only read on the GT3 family.
        assert ("rFlag" in read) is (key in {"gt3_d", "gt3"})
    assert set(flags_for(MODELS["gt3_pro"], "positive")) == set(FLAGS) - {"maintenance"}
    assert set(flags_for(MODELS["e3"], "positive")) == {"in_range", "last_poll_ok"}


def test_the_gt3_offers_the_same_as_the_gt3_d():
    gt3, gt3_d = MODELS["gt3"], MODELS["gt3_d"]
    assert gt3.basic == gt3_d.basic and gt3.extra == gt3_d.extra
    assert descriptions_for(gt3) == descriptions_for(gt3_d)
    assert flags_for(gt3, "unknown") == flags_for(gt3_d, "unknown")


def test_charge_direction():
    values = {"vcu_rspeed": 0, "bms1_rbmsvolt": 51, "bms1_rbmscur": -2}
    assert derived(values, "unknown") == {"bms1_power": -102}
    assert derived(values, "negative")["charge_power"] == 102
    assert derived(values, "positive")["charging"] is False
    assert "charging" not in derived(values | {"vcu_rspeed": 1}, "negative")
    assert derived({"bms1_rbmscur": 0}, "positive") == {}


@pytest.mark.asyncio
async def test_transient_vcu_and_missing_data(monkeypatch):
    session = Session()
    session.data["BMS1:0xA0"] = "0001"
    values = iter([10, 0])
    original = session.read_raw

    async def read(board, index, size):
        if board == 0x16 and index == 0x58:
            return next(values).to_bytes(2, "little")
        return await original(board, index, size)

    session.read_raw = read
    monkeypatch.setattr(protocol.asyncio, "sleep", AsyncMock())
    snapshot = await protocol.read_session(
        session, full=True, secondary=False, charge_sign="unknown"
    )
    assert snapshot.fast["first_error_code"] == 10
    assert snapshot.fast["vcu_rerrorcode"] == 0 and snapshot.fast["fault"] is False
    assert "cell_min" not in snapshot.fast
    assert "tft_rtftv" not in snapshot.detail
    assert session.calls.count("BMS1:0xA0") == 2
    assert session.calls.count("VCU:0x31") == 1
    # Nothing answers at the second address, so one request is enough.
    assert [token for token in session.calls if token.startswith("BMS2")] == ["BMS2:0x02"]


@pytest.mark.asyncio
async def test_silent_boards():
    session = Session()
    session.data = {}
    with pytest.raises(protocol.NoMeasurements):
        await protocol.read_session(session, full=False, secondary=False, charge_sign="unknown")
    assert len(session.calls) == 12


FOUND = {
    "BMS1:0x02": b"BATTERY0000001".hex(),
    "BMS2:0x02": b"BATTERY0000002".hex(),
    "BMS2:0x8C": "d914",
}
ATTACHED, UNPLUGGED = "040a", "0408"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "flags,changes,check,attached",
    [
        # The scooter reports the battery, so any plausible voltage from it is enough.
        (ATTACHED, {}, "found", True),
        (ATTACHED, {"BMS2:0x02": None}, "found", True),
        (ATTACHED, {"BMS2:0x02": FOUND["BMS1:0x02"]}, "mirrored", False),
        (ATTACHED, {"BMS2:0x8C": "0000"}, "no_voltage", None),
        (ATTACHED, {"BMS2:0x02": None, "BMS2:0x8C": None}, "no_answer", None),
        # Without that report, the battery has to identify itself.
        (UNPLUGGED, {}, "found", True),
        (None, {}, "found", True),
        (UNPLUGGED, {"BMS2:0x02": "00" * 14}, "no_serial", False),
        (UNPLUGGED, {"BMS2:0x02": FOUND["BMS1:0x02"]}, "mirrored", False),
        (UNPLUGGED, {"BMS2:0x02": None}, "no_answer", False),
        (UNPLUGGED, {"BMS2:0x8C": "0000"}, "no_voltage", False),
    ],
)
async def test_external_battery_check(flags, changes, check, attached):
    session = Session()
    session.data |= {"VCU:0x55": "5f00", "VCU:0x1C": flags, **FOUND, **changes}
    snapshot = await protocol.read_session(
        session, full=True, secondary=False, charge_sign="unknown"
    )
    assert snapshot.second_check == check and snapshot.secondary is attached
    assert snapshot.second_reported is (None if flags is None else flags == ATTACHED)
    assert ("bms2_rbmsvolt" in snapshot.fast) is (attached is True)
    assert "BATTERY" not in str(snapshot)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "key,flags,full,known,asked",
    [
        ("gt3_d", ATTACHED, False, False, True),
        ("gt3", ATTACHED, False, False, True),
        ("max_g3", ATTACHED, False, False, True),
        ("f3", ATTACHED, False, False, True),
        # Without a sign of a battery, only the rare full poll spends time on it.
        ("gt3_d", UNPLUGGED, False, False, False),
        ("gt3_d", None, False, False, False),
        ("gt3_d", UNPLUGGED, True, False, True),
        ("gt3_d", UNPLUGGED, False, True, True),
        # Segway does not sell the battery for these.
        ("zt3_pro", ATTACHED, True, True, False),
        ("gt3_pro", ATTACHED, True, True, False),
        ("e3", ATTACHED, True, True, False),
        ("x3", ATTACHED, True, True, False),
    ],
)
async def test_when_an_external_battery_is_asked(key, flags, full, known, asked):
    session = Session()
    session.data |= {"VCU:0x55": "5f00", "VCU:0x1C": flags, **FOUND}
    snapshot = await protocol.read_session(
        session, full=full, secondary=known, charge_sign="unknown", model=MODELS[key]
    )
    assert any(token.startswith("BMS2") for token in session.calls) is asked
    assert ("bms2_rbmsvolt" in snapshot.fast) is asked
    assert snapshot.secondary is (True if asked else None)


def test_translations_and_metadata():
    keys = [d.key for d in (*MAIN, *SECONDARY, *SHFW)] + ["charge_power", *OPTIONAL_PROBES]
    keys.extend(f"cell_{i:02}" for i in range(14, 21))
    assert len(set(keys)) == len(keys)
    for name in ("strings.json", "translations/en.json", "translations/de.json"):
        translation = json.loads((ROOT / name).read_text())
        assert translation["title"] == "ha-ninebot-x3"
        content = translation["entity"]
        # Two readings and the charging flag have a proven meaning on the GT3 D only.
        proven = {"vcu_battery_temperature", "time_to_charge_limit"}
        assert set(content["sensor"]) == {*keys, *proven}
        assert set(content["binary_sensor"]) == {*FLAGS, *REPORTED, "battery_charging"}
        assert set(content["button"]) == {"refresh"}
        assert set(content["number"]) == {"charge_limit", "second_charge_limit"}
        assert set(translation["exceptions"]) == {
            "not_connected",
            "charge_limit_failed",
            "charge_limit_rejected",
            "second_battery_missing",
        }
        # Home Assistant looks up the shared pairing texts separately for the options dialog.
        config, options = translation["config"], translation["options"]
        menu = options["step"]["init"]
        assert set(menu["menu_options"]) == set(menu["menu_option_descriptions"])
        assert set(menu["menu_options"]) == {"settings", "reconnect"}
        assert options["step"]["pair_again"] == config["step"]["pair_again"]
        assert options["progress"].items() <= config["progress"].items()
        assert set(config["progress"]) - set(options["progress"]) == {"check_key"}
        assert options["error"].items() <= config["error"].items()
        assert set(config["error"]) - set(options["error"]) == {
            "bad_key",
            "key_rejected",
            "key_not_set",
            "key_failed",
        }
    assert (ROOT / "strings.json").read_bytes() == (ROOT / "translations/en.json").read_bytes()
    manifest = json.loads((ROOT / "manifest.json").read_text())
    assert manifest["domain"] == ROOT.name == "ha_ninebot_x3"
    assert (ROOT / "brand" / "icon.png").is_file()
    hacs = json.loads((ROOT.parents[1] / "hacs.json").read_text())
    assert manifest["name"] == hacs["name"] == "ha-ninebot-x3"
    # Keep this version until the maintainer requests a version change.
    assert manifest["version"] == "1.0.13"
    assert {item["local_name"] for item in manifest["bluetooth"] if "local_name" in item} == {
        p + "*" for p in PREFIXES
    }


@pytest.mark.parametrize("prefix,key", [(prefix, model.key) for prefix, model in PREFIXES.items()])
def test_models(prefix, key):
    model = identify(prefix + "A1234A1234")
    assert model.key == key
    desc = descriptions_for(model)
    assert len({d.key for d in desc}) == len(desc)
    assert sum(d.key.startswith("cell_") and d.key[-2:].isnumeric() for d in desc) == model.cells
    assert model.transport("gen3").crypto.label == "enc2-gen3"
    assert model.transport("gen2").crypto.label == "enc2-gen2"


@pytest.mark.asyncio
async def test_pro_pack():
    session = Session()
    session.data["VCU:0x55"] = "5f00"
    session.data["BMS1:0x8C"] = struct.pack("<H", 8000).hex()
    session.data["BMS1:0xA0"] = struct.pack("<20H", *([4000] * 19 + [4002])).hex()
    data = await protocol.read_session(
        session, full=True, secondary=True, charge_sign="unknown", model=MODELS["gt3_pro"]
    )
    assert data.fast["cell_20"] == 4.002 and data.fast["cell_delta"] == 2
    assert data.fast["bms1_rbmsvolt"] == 80
    assert "BMS2:0x02" not in session.calls and "TFT:0x01" not in session.calls
    assert unpack("BMS1", "rBMSVolt", struct.pack("<H", 8000)) == {}


def test_entry_uses_selected_profile():
    from types import SimpleNamespace

    for key, model in MODELS.items():
        assert entry_model(SimpleNamespace(data={"profile": key})) is model


@pytest.mark.asyncio
async def test_max_g3_other_bms_address():
    session = Session()
    session.data["VCU:0x55"] = "5f00"
    read = session.read_raw

    async def mapped(board, index, size):
        if board == 7:
            assert index == 0x8C
            return None
        return await read(7 if board == 0x22 else board, index, size)

    session.read_raw = mapped
    data = await protocol.read_session(
        session, full=True, secondary=False, charge_sign="unknown", model=MODELS["max_g3"]
    )
    assert data.fast["bms1_rbmsvolt"] == 53.37
    assert data.fast["cell_delta"] == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("key", ["max_g3", "f3", "zt3_pro"])
async def test_values_shared_with_the_gt3_d(key):
    session = Session()
    session.data["VCU:0x55"] = "5f00"
    session.data["VCU:0x6B"] = struct.pack("<h", -40).hex()
    session.data["BMS1:0x8D"] = "c800"
    session.data["BMS1:0x92"] = "04000000"
    data = await protocol.read_session(
        session, full=True, secondary=True, charge_sign="negative", model=MODELS[key]
    )
    fast, detail = data.fast, data.detail
    assert fast["vcu_rbodytemp"] == -4 and fast["vcu_rsinglemileage"] == 12.3
    assert fast["vcu_rsingleridetime"] == 1800 and fast["vcu_raveragespeed"] == 25
    assert fast["charging"] is True and fast["charge_power"] == 106.74
    assert fast["bms1_rbmscyclecountlt"] == 3 and fast["battery_protection"] is False
    assert detail["bms1_rbmshealth"] == 98 and detail["bms1_rmaxpower"] == 80
    assert detail["bms1_rbmsremaincapacitylt"] == 19.6
    assert detail["bms1_rbmsenergythroughputlt"] == 2878
    assert not any(token.startswith("TFT") for token in session.calls)
    created = {d.key for d in descriptions_for(MODELS[key])}
    assert set(detail) <= created


@pytest.mark.asyncio
async def test_e3_only_reads_bms():
    session = Session()
    data = await protocol.read_session(
        session, full=True, secondary=True, charge_sign="positive", model=MODELS["e3"]
    )
    assert all(call.startswith("BMS1:") for call in session.calls)
    assert "cell_min" not in data.fast and "charging" not in data.fast
    assert data.fast["bms1_rbmssoc"] == 95


def test_unrecognized_serial_needs_ble_hints():
    from types import SimpleNamespace

    from custom_components.ha_ninebot_x3.discovery import inspect_advertisements

    info = SimpleNamespace(
        name="1XYZG1234A1234", device=SimpleNamespace(name=None), connectable=True
    )
    assert inspect_advertisements(info).name is None
    info.manufacturer_data = {16974: b""}
    assert not inspect_advertisements(info).strong_hint
    assert inspect_advertisements(info).name == info.name


@pytest.mark.parametrize("name", ["03SDH", "03SDH1234", "03sdh1234"])
def test_shortened_name_is_only_a_hint(name):
    from types import SimpleNamespace

    from custom_components.ha_ninebot_x3.discovery import inspect_advertisements

    info = SimpleNamespace(name=name, device=SimpleNamespace(name=None))
    result = inspect_advertisements(info)
    assert result.hint and not result.strong_hint and result.name is None


def test_prefer_full_scan_response_to_short_name():
    from types import SimpleNamespace

    from custom_components.ha_ninebot_x3.discovery import inspect_advertisements

    info = SimpleNamespace(
        name="03SDH1234A00",
        device=SimpleNamespace(name=None),
        advertisement=SimpleNamespace(local_name="03sdh1234a0001"),
    )
    assert inspect_advertisements(info).name == "03SDH1234A0001"


def shfw_block(motor=451, controller=387, reduction=12, marker=b"cfw.sh"):
    return marker.ljust(shfw.TEMPERATURES, b"\0") + struct.pack("<3h", motor, controller, reduction)


def shfw_session(block, energy="d204"):
    session = Session()
    session.data = {"MCU:0xE4": block.hex(), "VCU:0x4D": energy}
    return session


def test_shfw_descriptions():
    assert tuple(d.key for d in SHFW) == shfw.KEYS
    # No other model offers these, whatever is configured.
    for model in MODELS.values():
        assert not any(d.key.startswith("shfw") for d in descriptions_for(model))
    assert {key for key, model in MODELS.items() if model.may_run_shfw} == {
        "gt3_d",
        "gt3",
        "gt3_pro",
        "max_g3",
        "f3",
        "zt3_pro",
    }


@pytest.mark.asyncio
async def test_shfw_values():
    session = shfw_session(shfw_block())
    assert await shfw.read(session) == (
        True,
        {
            "shfw_motor_temperature": 45.1,
            "shfw_controller_temperature": 38.7,
            "shfw_power_reduction": 12,
            "shfw_trip_energy": 1234,
        },
    )
    assert session.calls == ["MCU:0xE4", "VCU:0x4D"]
    seen, values = await shfw.read(shfw_session(shfw_block(-52, 3000, 101), "ff7f"))
    assert seen and values == {"shfw_motor_temperature": -5.2}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "block,seen",
    [
        (shfw_block(marker=b""), False),
        (shfw_block(marker=b"cfw.sx"), False),
        (bytes(28), False),
        (b"\xff" * 28, False),
        (shfw_block()[:20], None),
        (b"", None),
    ],
)
async def test_no_shfw_values_without_the_marker(block, seen):
    session = shfw_session(block)
    assert await shfw.read(session) == (seen, {})
    assert session.calls == ["MCU:0xE4"]


@pytest.mark.asyncio
async def test_lost_link_while_asking_for_shfw():
    session = Session()
    session.read_raw = AsyncMock(side_effect=protocol.sc.ConnectionFailed("gone"))
    assert await shfw.read(session) == (None, {})

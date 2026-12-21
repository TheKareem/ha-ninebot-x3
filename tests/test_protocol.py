"""Check the GT3 D's read plan and the reliability of derived sensors."""

import base64
import json
import struct
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from test_integration import SERIAL, Session

from custom_components.segway_gt3 import protocol
from custom_components.segway_gt3.binary_sensor import FLAGS
from custom_components.segway_gt3.registers import derived, unpack
from custom_components.segway_gt3.sensor import MAIN, SECONDARY

ROOT = Path(__file__).parents[1] / "custom_components" / "segway_gt3"


def test_key_and_device_validation():
    test_key = bytes(range(16))
    for value in (test_key.hex(), test_key.hex(":"), base64.b64encode(test_key).decode()):
        assert protocol.parse_key(value) == test_key
    for value in ("", "abcd", "{}", "bad*key", bytes(17).hex()):
        with pytest.raises(ValueError):
            protocol.parse_key(value)
    assert protocol.NAME.fullmatch(SERIAL)
    assert protocol.NAME.fullmatch("03SDG1234A1234")
    assert not protocol.NAME.fullmatch("03SDH1")
    assert not protocol.NAME.fullmatch("03ABC1234A1234")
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
    assert not any(token.startswith("BMS2") for token in session.calls)


@pytest.mark.asyncio
async def test_silent_boards():
    session = Session()
    session.data = {}
    with pytest.raises(protocol.NoMeasurements):
        await protocol.read_session(session, full=False, secondary=False, charge_sign="unknown")
    assert len(session.calls) == 12


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mirror,valid_voltage,confirmed",
    [(True, True, False), (False, False, False), (False, True, True)],
)
async def test_second_pack(mirror, valid_voltage, confirmed):
    session = Session()
    session.data["VCU:0x55"] = "5f00"
    session.data["BMS1:0x02"] = b"BATTERY0000001".hex()
    session.data["BMS2:0x02"] = (b"BATTERY0000001" if mirror else b"BATTERY0000002").hex()
    session.data["BMS2:0x8C"] = "d914" if valid_voltage else "0000"
    snapshot = await protocol.read_session(
        session, full=False, secondary=True, charge_sign="unknown"
    )
    assert snapshot.secondary is confirmed
    assert ("bms2_rbmsvolt" in snapshot.fast) is confirmed
    assert "BATTERY" not in str(snapshot)


def test_translations_and_metadata():
    keys = [d.key for d in (*MAIN, *SECONDARY)] + ["charge_power"]
    assert len(set(keys)) == len(keys)
    for name in ("strings.json", "translations/en.json", "translations/de.json"):
        translation = json.loads((ROOT / name).read_text())
        assert translation["title"] == "ninebot-x3-ha"
        content = translation["entity"]
        assert set(content["sensor"]) == set(keys)
        assert set(content["binary_sensor"]) == set(FLAGS)
        assert set(content["button"]) == {"refresh"}
    assert (ROOT / "strings.json").read_bytes() == (ROOT / "translations/en.json").read_bytes()
    manifest = json.loads((ROOT / "manifest.json").read_text())
    assert manifest["domain"] == ROOT.name
    assert (ROOT / "brand" / "icon.png").is_file()
    hacs = json.loads((ROOT.parents[1] / "hacs.json").read_text())
    assert manifest["name"] == hacs["name"] == "ninebot-x3-ha"
    assert manifest["version"] == "1.0.1"

"""One encrypted, read-only client per poll. HA owns discovery and proxy routing."""

import asyncio
import base64
import re
from dataclasses import dataclass

import scootscoot as sc
from scootscoot.profiles.types import (
    ENC2_GEN2,
    NINEBOT_CUSTOM,
    NORDIC_UART,
    Board,
    BoardRole,
    DeviceProfile,
)

from .registers import BASIC, EXTRA, SECOND, decode, derived, unpack

PROFILE = DeviceProfile(
    key="gt3_d",
    name="Segway SuperScooter GT3 D",
    hardware_id=257,
    server_id=10257,
    crypto=ENC2_GEN2,
    transports=(NORDIC_UART, NINEBOT_CUSTOM),
    boards=(Board(BoardRole.BLE, 0x04, True),),
    registers=(),
    poll=(),
    identity=(),
)
ADDRESS = {"VCU": 0x16, "BMS1": 0x07, "BMS2": 0x06, "BLE": 0x04, "TFT": 0x23}
# 03SDG aus dem veröffentlichten Profil, 03SDH vom lokalen GT3 D.
# Nur ein Auswahlhinweis. Erst die Anmeldung bestätigt den Zugriff.
NAME = re.compile(r"(?:03SDG[0-9]{4}[A-Z][0-9]{4}|03SDH[A-Z0-9]{9})")


def parse_key(value):
    clean = "".join(value.split())
    hex_string = clean.removeprefix("0x").removeprefix("0X").replace(":", "")
    if re.fullmatch("[0-9a-fA-F]{32}", hex_string):
        return bytes.fromhex(hex_string)
    try:
        raw = base64.b64decode(clean, validate=True)
        if len(raw) == 16:
            return raw
    except ValueError:
        pass
    raise ValueError("Erwartet werden genau 16 Byte als 32 Hexzeichen oder Base64.")


class NoMeasurements(Exception):
    """Authentication finished but no primary measurement was usable."""


@dataclass(frozen=True)
class Snapshot:
    fast: dict
    detail: dict | None
    secondary: bool | None


def client(device, name, key):
    if not NAME.fullmatch(name):
        raise ValueError("Invalid vehicle name")
    return sc.Scooter(
        device,
        PROFILE,
        sc.Credentials(password=key),
        device_name=name,
        connect_timeout=18,
        read_timeout=2,
    )


async def validate(device, name, key):
    """Prove this credential with a genuine telemetry response. No registration."""
    async with asyncio.timeout(45):
        async with client(device, name, key).session() as session:
            ensure_target(session, name)
            for board, field, index, size in BASIC:
                if field not in {"rBattery", "rBMSVolt", "rBmsSOC"}:
                    continue
                raw = await session.read_raw(ADDRESS[board], index, size)
                if raw is not None and len(raw) == size and unpack(board, field, raw):
                    return
    raise NoMeasurements


def ensure_target(session, name):
    if session.serial != name:
        raise NoMeasurements


async def second_battery(read):
    # Seriennummern dienen nur dem flüchtigen Vergleich.
    ids = []
    for board in ("BMS1", "BMS2"):
        data = await read(board, 0x02, 14)
        sn = (data or b"").rstrip(b"\0 ")
        if not re.fullmatch(rb"[!-~]{5,14}", sn) or not sn.strip(b"0") or not re.search(rb"\d", sn):
            return False
        ids.append(sn)
    if ids[0] == ids[1]:
        return False
    data = await read("BMS2", 0x8C, 2)
    return bool(data and decode("rBMSVolt", data)[0] is not None)


async def read_vehicle(device, name, key, *, full, secondary, charge_sign):
    async with asyncio.timeout(95 if full else 60):
        async with client(device, name, key).session() as session:
            ensure_target(session, name)
            return await read_session(
                session, full=full, secondary=secondary, charge_sign=charge_sign
            )


async def read_session(session, *, full, secondary, charge_sign):
    """Share raw blocks, retry core timeouts and verify transient VCU results."""
    cache = {}
    misses = {}

    async def read(board, index, size, attempts=1):
        token = (board, index, size)
        if token not in cache:
            raw = None
            if misses.get(board, 0) < 3:
                for _ in range(attempts):
                    raw = await session.read_raw(ADDRESS[board], index, size)
                    if raw is not None and len(raw) == size:
                        break
                    raw = None
                misses[board] = 0 if raw is not None else misses.get(board, 0) + 1
            cache[token] = raw
        return cache[token]

    async def block(specs, attempts=1):
        values = {}
        for board, field, index, size in specs:
            raw = await read(board, index, size, attempts)
            values.update(unpack(board, field, raw))
        return values

    fast = await block(BASIC, 2)
    if not any(
        k in fast for k in ("vcu_rbattery", "vcu_rmileage", "bms1_rbmsvolt", "bms1_rbmssoc")
    ):
        raise NoMeasurements
    # Immediately after connection, the VCU can briefly report code 10 and
    # a different state of charge. Retain the first code, then sample again.
    if "vcu_rerrorcode" in fast:
        fast["first_error_code"] = fast["vcu_rerrorcode"]
    if fast.get("vcu_rerrorcode") or (
        "vcu_rbattery" in fast
        and "bms1_rbmssoc" in fast
        and abs(fast["vcu_rbattery"] - fast["bms1_rbmssoc"]) > 5
    ):
        await asyncio.sleep(2)
        verify = [spec for spec in BASIC if spec[1] in {"rBattery", "rLeftMileage", "rErrorCode"}]
        for board, _, index, size in verify:
            cache.pop((board, index, size), None)
        fast.update(await block(verify))
    detail = None
    detected = None
    if full:
        detail = await block(EXTRA)
    if secondary:
        # Never publish a mirrored primary BMS as a second battery.
        detected = await second_battery(read)
        if detected:
            fast.update(await block(SECOND))
    fast.update(derived(fast, charge_sign))
    return Snapshot(fast, detail, detected)

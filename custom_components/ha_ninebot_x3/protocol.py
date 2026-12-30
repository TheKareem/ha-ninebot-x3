"""One encrypted client per poll or change. HA owns discovery and proxy routing.

Polls only read. The charge limit of a battery is the only register that is ever written.
"""

import asyncio
import re
from dataclasses import dataclass, replace

import scootscoot as sc
from scootscoot.framing import CMD_WRITE, build_frame

from . import shfw
from .link import Scooter
from .pairing_log import PairingTrace
from .profiles import GT3_D, SERIAL, identify
from .registers import (
    CHARGE_LIMITS,
    EXTERNAL_BATTERY,
    SECOND,
    decode,
    derived,
    unpack,
    without_unscaled_energy,
)

ADDRESS = {"VCU": 0x16, "BMS1": 0x07, "BMS2": 0x06, "BLE": 0x04, "TFT": 0x23}
SHFW_SECONDS = 10
CHARGE_LIMIT_REGISTER = 0x82


class NoMeasurements(Exception):
    """Authentication finished but no primary measurement was usable."""


class LimitNotAccepted(Exception):
    """The battery still reports another charge limit after the change."""


class SecondBatteryMissing(Exception):
    """The external battery did not identify itself, so nothing was written to it."""


@dataclass(frozen=True)
class Snapshot:
    fast: dict
    detail: dict | None
    # Whether an external battery is attached. None if it was not asked or stayed unclear.
    secondary: bool | None
    # Whether SHFW answered. None if it was not asked or nobody answered.
    shfw: bool | None = None
    shfw_values: dict | None = None
    # For the diagnostics file: what the scooter reports and how the external battery answered.
    second_reported: bool | None = None
    second_check: str | None = None


def client(device, name, key, model=None, generation=None, *, trace=None):
    model = model or identify(name)
    if not model or not SERIAL.fullmatch(name):
        raise ValueError("Invalid vehicle name")
    return Scooter(
        device,
        model.transport(generation or model.generation),
        sc.Credentials(password=key),
        device_name=name,
        connect_timeout=18,
        read_timeout=2,
        trace=trace,
    )


async def validate(
    device, name, key, model=GT3_D, generation=None, *, trace: PairingTrace | None = None
):
    """Prove this credential with a genuine telemetry response. No registration."""
    trace = trace or PairingTrace()
    async with asyncio.timeout(45):
        async with client(device, name, key, model, generation, trace=trace).session() as session:
            trace.step("verify_identity")
            ensure_target(session, name)
            for board, field, index, size in model.basic:
                if field not in {"rBattery", "rBMSVolt", "rBmsSOC"}:
                    continue
                targets = battery_addresses(model) if board == "BMS1" else (ADDRESS[board],)
                for address in targets:
                    if field == "rBattery":
                        trace.step("read_vcu_battery")
                    elif field == "rBMSVolt":
                        trace.step("read_bms_voltage")
                    else:
                        trace.step("read_bms_soc")
                    raw = await session.read_raw(address, index, size)
                    if (
                        raw is not None
                        and len(raw) == size
                        and read_field(model, board, field, raw)
                    ):
                        trace.step("reading_verified")
                        return
                    trace.step("response_missing" if raw is None else "response_invalid")
    raise NoMeasurements


def battery_addresses(model):
    """MAX G3 firmware can route the same BMS registers through 0x22."""
    return (0x07, 0x22) if model.key == "max_g3" else (ADDRESS["BMS1"],)


def read_field(model, board, field, raw):
    return unpack(board, field, raw, cells=model.cells, signed_temperatures=model.known_firmware)


def ensure_target(session, name):
    if session.serial != name:
        raise NoMeasurements


async def check_second(read, reported):
    """Tell a separate battery from a silent address or a mirrored main battery."""
    # Seriennummern dienen nur dem flüchtigen Vergleich.
    ids = []
    for board in ("BMS2", "BMS1"):
        data = await read(board, 0x02, 14)
        sn = (data or b"").rstrip(b"\0 ")
        if not re.fullmatch(rb"[!-~]{5,14}", sn) or not sn.strip(b"0") or not re.search(rb"\d", sn):
            if not reported:
                return "no_answer" if data is None else "no_serial"
            sn = None  # The scooter itself vouches for the battery.
        ids.append(sn)
    if ids[0] and ids[0] == ids[1]:
        return "mirrored"
    data = await read("BMS2", 0x8C, 2)
    if data is None:
        return "no_answer"
    return "found" if decode("rBMSVolt", data)[0] is not None else "no_voltage"


async def read_vehicle(
    device,
    name,
    key,
    *,
    full,
    secondary,
    charge_sign,
    model=GT3_D,
    generation=None,
    has_shfw=False,
):
    async with asyncio.timeout(95 if full else 60) as deadline:
        async with client(device, name, key, model, generation).session() as session:
            ensure_target(session, name)
            snapshot = await read_session(
                session, full=full, secondary=secondary, charge_sign=charge_sign, model=model
            )
            # The motor controller is awake while riding. Without SHFW, ask rarely otherwise.
            if model.may_run_shfw and (has_shfw or full or snapshot.fast.get("vcu_rspeed", 0) > 0):
                # Time for this must not be taken from the regular readings.
                extra = asyncio.get_running_loop().time() + SHFW_SECONDS
                deadline.reschedule(max(deadline.when(), extra))
                seen, values = await shfw.read(session)
                snapshot = replace(snapshot, shfw=seen, shfw_values=values)
            return snapshot


async def read_session(session, *, full, secondary, charge_sign, model=GT3_D):
    """Share raw blocks, retry core timeouts and verify transient VCU results."""
    addresses = ADDRESS.copy()
    cache = {}
    if model.key == "max_g3":
        for address in battery_addresses(model):
            voltage = await session.read_raw(address, 0x8C, 2)
            if voltage and len(voltage) == 2 and decode("rBMSVolt", voltage)[0] is not None:
                addresses["BMS1"] = address
                cache[("BMS1", 0x8C, 2)] = voltage
                break
    misses = {}

    async def read(board, index, size, attempts=1):
        token = (board, index, size)
        if token not in cache:
            raw = None
            if misses.get(board, 0) < 3:
                for _ in range(attempts):
                    raw = await session.read_raw(addresses[board], index, size)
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
            values.update(read_field(model, board, field, raw))
        return values

    fast = await block(model.basic, 2)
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
        verify = [
            spec for spec in model.basic if spec[1] in {"rBattery", "rLeftMileage", "rErrorCode"}
        ]
        for board, _, index, size in verify:
            cache.pop((board, index, size), None)
        fast.update(await block(verify))
    detail = None
    detected = None
    if full:
        detail = without_unscaled_energy(await block(model.extra))
    reported = check = None
    if model.external_battery:
        flags = await read("VCU", 0x1C, 2)
        if flags is not None:
            reported = bool(int.from_bytes(flags, "little") & EXTERNAL_BATTERY)
        # SHFW and unknown firmware may not set the flag, so also ask in every full poll.
        if reported or secondary or full:
            check = await check_second(read, reported)
            detected = check == "found"
            if detected:
                fast.update(without_unscaled_energy(await block(SECOND)))
            elif reported and check != "mirrored":
                detected = None  # Attached, but not readable right now.
    fast.update(derived(fast, charge_sign, reports_status=model.known_firmware))
    return Snapshot(fast, detail, detected, second_reported=reported, second_check=check)


async def set_charge_limit(device, name, key, limit, *, second=False, model=GT3_D, generation=None):
    """Change the charge limit and return only once the battery reports the new value."""
    if limit not in CHARGE_LIMITS:
        raise ValueError("Invalid charge limit")
    async with asyncio.timeout(45):
        async with client(device, name, key, model, generation).session() as session:
            ensure_target(session, name)
            addresses = battery_addresses(model)
            if second:
                await ensure_second(session)
                addresses = (ADDRESS["BMS2"],)
            for address in addresses:
                current = await read_charge_limit(session, address)
                if current is not None:
                    break
            else:
                raise NoMeasurements
            for _ in range(2):
                if current == limit:
                    return
                await write_raw(
                    session, address, CHARGE_LIMIT_REGISTER, limit.to_bytes(2, "little")
                )
                current = await read_charge_limit(session, address)
            if current is None:
                raise NoMeasurements
            if current != limit:
                raise LimitNotAccepted


async def ensure_second(session):
    """Never write to the second address while it is silent or answered by the main battery."""

    async def read(board, index, size):
        return await read_twice(session, ADDRESS[board], index, size)

    flags = await read("VCU", 0x1C, 2)
    reported = bool(flags and int.from_bytes(flags, "little") & EXTERNAL_BATTERY)
    if await check_second(read, reported) != "found":
        raise SecondBatteryMissing


async def read_twice(session, address, index, size):
    for _ in range(2):
        raw = await session.read_raw(address, index, size)
        if raw is not None and len(raw) == size:
            return raw
    return None


async def read_charge_limit(session, address):
    raw = await read_twice(session, address, CHARGE_LIMIT_REGISTER, 2)
    return None if raw is None else decode("rMaxPower", raw)[0]


async def write_raw(session, board, index, data):
    """scootscoot 0.1.2 can only read. Success must be checked by reading the register."""
    session._channel.drain()
    frame = build_frame(board, CMD_WRITE, index, data, sync2=session._sync2)
    await session._channel.send(session._crypto.encrypt(frame))
    try:
        # Take the acknowledgement off the link, so that it is not mistaken for a reading.
        await session._channel.recv(session._timeout)
    except TimeoutError:
        pass

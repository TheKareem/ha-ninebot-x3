"""Extra readings of scooters that run the custom firmware SHFW. Read-only.

Registers and scales come from a static analysis of SHFW 5.0.1. The vehicle
controller was compared for the GT3, ZT3, G3 and F3, the motor controller firmware is
shared. Firmware versions do not identify SHFW, only its own marker does.
"""

import struct

import scootscoot as sc
from bleak.exc import BleakError

MOTOR_CONTROLLER, VEHICLE_CONTROLLER = 0x02, 0x16
# The marker and the live values share one block, so one reply proves and delivers both.
BLOCK, BLOCK_SIZE = 0xE4, 28
MARKER = b"cfw.sh"
TEMPERATURES = 22  # Offset of registers 0xEF to 0xF1.
TRIP_ENERGY = 0x4D
TRIP_ENERGY_LIMIT = 0x7FFF  # SHFW caps larger values here.
# The motor controller sleeps while the scooter is parked. Do not wait long for it.
REPLY_SECONDS = 1

KEYS = (
    "shfw_motor_temperature",
    "shfw_controller_temperature",
    "shfw_power_reduction",
    "shfw_trip_energy",
)
# SHFW never updates the service code, and its cautious range is not 80 % of the range.
STOCK_ONLY = {"vcu_rmaintaincode", "vcu_rprecisemileage", "maintenance"}


def decode(block):
    """Values from a block with the marker. Implausible ones are left out."""
    motor, controller, reduction = struct.unpack_from("<3h", block, TEMPERATURES)
    values = {}
    if -400 <= motor <= 2000:
        values["shfw_motor_temperature"] = motor / 10
    if -400 <= controller <= 1500:
        values["shfw_controller_temperature"] = controller / 10
    if 0 <= reduction <= 100:
        values["shfw_power_reduction"] = reduction
    return values


async def read(session):
    """Return whether SHFW answered, and its values. None means that nobody answered."""
    try:
        block = await session.read_raw(MOTOR_CONTROLLER, BLOCK, BLOCK_SIZE, timeout=REPLY_SECONDS)
        if block is None:
            return None, {}
        if not block.startswith(MARKER):
            return False, {}
        if len(block) != BLOCK_SIZE:
            return None, {}
        values = decode(block)
        # Its meaning without SHFW is unknown, so read it only now.
        energy = await session.read_raw(VEHICLE_CONTROLLER, TRIP_ENERGY, 2, timeout=REPLY_SECONDS)
        if energy is not None and len(energy) == 2:
            energy = int.from_bytes(energy, "little")
            if energy < TRIP_ENERGY_LIMIT:
                values["shfw_trip_energy"] = energy
        return True, values
    except sc.ScootScootError, BleakError, TimeoutError, OSError:
        # The regular readings are already complete and must not be lost.
        return None, {}

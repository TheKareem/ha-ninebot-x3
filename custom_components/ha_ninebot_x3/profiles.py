"""Model-specific BLE defaults. X3 is a vehicle family, not a BLE generation."""

from __future__ import annotations

import re
from dataclasses import dataclass

from scootscoot.profiles.types import (
    ENC2_GEN2,
    ENC2_GEN3,
    NINEBOT_CUSTOM,
    NORDIC_UART,
    Board,
    BoardRole,
    DeviceProfile,
)

from .registers import BASIC, BATTERY_DETAILS, EXTRA


@dataclass(frozen=True)
class ScooterModel:
    key: str
    label: str
    prefixes: tuple[str, ...]
    hardware: int | None
    cells: int
    generation: str = "gen2"
    ble: int = 0x04
    # The meaning of the registers was traced in this model's VCU and BMS firmware, or
    # confirmed to match a model where it was.
    known_firmware: bool = False
    # Read every register in the catalogue, including those only shown as raw values.
    full_catalogue: bool = False
    # SHFW 5.0.1 exists for these models. Others are never asked for it.
    may_run_shfw: bool = False
    # Segway sells its 48 V external battery for these models. Others are never asked for it.
    external_battery: bool = False

    def transport(self, generation):
        gen3 = generation == "gen3"
        return DeviceProfile(
            key=self.key,
            name=self.label,
            hardware_id=self.hardware,
            server_id=None,
            crypto=ENC2_GEN3 if gen3 else ENC2_GEN2,
            transports=(NINEBOT_CUSTOM, NORDIC_UART) if gen3 else (NORDIC_UART, NINEBOT_CUSTOM),
            boards=(Board(BoardRole.BLE, self.ble, True),),
            registers=(),
            poll=(),
            identity=(),
        )

    @property
    def basic(self):
        if self.full_catalogue:
            return BASIC
        result = []
        for board, field, index, size in BASIC:
            if self.key == "e3" and board != "BMS1":
                continue
            if field == "rBmsTmp3":
                continue
            if not self.known_firmware:
                if field in {
                    "rMaintainCode",
                    "rSingleMileage",
                    "rSingleRideTime",
                    "rAverageSpeed",
                }:
                    continue
                if (
                    field in {"rTimeFull", "rChargeStatus", "rBmsCycleCountLT"}
                    and self.key != "gt3_pro"
                ):
                    continue
                if field == "rChargeStatus":
                    size = 2
            if field == "rBmsCellVolFrequence":
                if not self.cells:
                    continue
                size = self.cells * 2
            result.append((board, field, index, size))
        return tuple(result)

    @property
    def extra(self):
        if self.full_catalogue:
            return EXTRA
        if self.key == "e3":
            return ()
        fields = {"rCtrlV", "rMCUV", "rBmsV", "rBmsVer", "rBleV"}
        if self.known_firmware:
            fields |= BATTERY_DETAILS
        return tuple(r for r in EXTRA if r[1] in fields)


GT3_D = ScooterModel(
    "gt3_d",
    "Segway GT3 D",
    ("03SD",),
    257,
    13,
    known_firmware=True,
    full_catalogue=True,
    may_run_shfw=True,
    external_battery=True,
)
MODELS = {
    m.key: m
    for m in (
        GT3_D,
        # Its stock firmware was not available. The maintainer confirmed that it works like the GT3 D.
        ScooterModel(
            "gt3",
            "Segway GT3",
            ("03SE",),
            257,
            13,
            known_firmware=True,
            full_catalogue=True,
            may_run_shfw=True,
            external_battery=True,
        ),
        ScooterModel("gt3_pro", "Segway GT3 Pro", ("03GG",), 257, 20, may_run_shfw=True),
        ScooterModel(
            "max_g3",
            "Ninebot MAX G3 / G3 Plus",
            ("1CGA", "1CGB", "1CGI"),
            258,
            13,
            known_firmware=True,
            may_run_shfw=True,
            external_battery=True,
        ),
        ScooterModel(
            "f3",
            "Ninebot F3 / F3 Pro",
            ("1EFE", "1EFD", "1EFK", "1EFJ"),
            259,
            13,
            known_firmware=True,
            may_run_shfw=True,
            external_battery=True,
        ),
        ScooterModel(
            "zt3_pro",
            "Segway ZT3 Pro",
            ("1K1E", "1K1D", "1K1I"),
            256,
            13,
            known_firmware=True,
            may_run_shfw=True,
        ),
        ScooterModel("e3", "Ninebot E3 / E3 Pro", (), 261, 0, ble=0x21),
        ScooterModel("x3", "Ninebot X3", (), None, 0),
    )
}
PREFIXES = {prefix: m for m in MODELS.values() for prefix in m.prefixes}
SERIAL = re.compile(r"[A-Z0-9]{12,14}")
NAME = re.compile("(?:" + "|".join(PREFIXES) + ")[A-Z0-9]{8,10}")


def identify(name):
    return PREFIXES.get(name[:4]) if name and NAME.fullmatch(name) else None


def entry_model(entry):
    return MODELS[entry.data["profile"]]

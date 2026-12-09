"""Status of a washing machine or washer dryer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .common import (
    MACHINE_STATE_CODES,
    MachineState,
    flag,
    from_code,
    opt_int,
    opt_str,
)


class WashPhase(StrEnum):
    """Phase of the running program. The appliance numbers them from 0."""

    STOPPED = "stopped"
    PREWASH = "prewash"
    WASH = "wash"
    RINSE = "rinse"
    LAST_RINSE = "last_rinse"
    END = "end"
    DRYING = "drying"
    ERROR = "error"
    STEAM = "steam"
    GOOD_NIGHT = "good_night"
    SPIN = "spin"


_PHASE_CODES: dict[int, WashPhase] = dict(enumerate(WashPhase))


@dataclass(frozen=True, slots=True, kw_only=True)
class WashingMachineStatus:
    """One status reading."""

    machine_state: MachineState | None
    phase: WashPhase | None
    program: int | None
    program_code: int | None
    temperature: int | None
    spin_speed: int | None
    remaining_minutes: int | None
    delay_minutes: int | None
    fill_percent: int | None
    remote_control: bool | None
    error_code: str | None
    soil_level: int | None
    # None on a machine without tanks that dose by themselves.
    detergent_auto_dosing: bool | None
    softener_auto_dosing: bool | None
    detergent_tank_empty: bool | None
    softener_tank_empty: bool | None


def parse(data: Mapping[str, Any]) -> WashingMachineStatus:
    """Build a status from the statusLavatrice object."""
    spin = opt_int(data, "SpinSp")
    seconds = opt_int(data, "RemTime")
    return WashingMachineStatus(
        machine_state=from_code(MACHINE_STATE_CODES, data, "MachMd"),
        phase=from_code(_PHASE_CODES, data, "PrPh"),
        program=opt_int(data, "PrNm" if "PrNm" in data else "Pr"),
        program_code=opt_int(data, "PrCode"),
        temperature=opt_int(data, "Temp"),
        spin_speed=None if spin is None else spin * 100,
        remaining_minutes=None if seconds is None else round(seconds / 60),
        delay_minutes=opt_int(data, "DelVal"),
        fill_percent=opt_int(data, "FillR"),
        remote_control=flag(data, "WiFiStatus"),
        error_code=opt_str(data, "Err"),
        soil_level=opt_int(data, "SLevel"),
        detergent_auto_dosing=flag(data, "Det"),
        softener_auto_dosing=flag(data, "Soft"),
        detergent_tank_empty=flag(data, "DetWarn"),
        softener_tank_empty=flag(data, "SoftWarn"),
    )

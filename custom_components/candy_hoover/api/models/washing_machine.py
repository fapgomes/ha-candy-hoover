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

# The function the manufacturer's app offers when a wash has finished, to keep
# the laundry fresh until it is taken out. Read on a Hoover AXI 10 kg.
KEEP_FRESH_PROGRAM = (15, 41)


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
    # The program the manufacturer's app sent in full, in place of one the
    # machine has by number. None while there is none.
    recipe_id: str | None


def parse(data: Mapping[str, Any]) -> WashingMachineStatus:
    """Build a status from the statusLavatrice object."""
    spin = opt_int(data, "SpinSp")
    seconds = opt_int(data, "RemTime")
    machine_state = from_code(MACHINE_STATE_CODES, data, "MachMd")
    phase = from_code(_PHASE_CODES, data, "PrPh")
    program = opt_int(data, "PrNm" if "PrNm" in data else "Pr")
    program_code = opt_int(data, "PrCode")
    temperature = opt_int(data, "Temp")
    recipe_id = opt_str(data, "RecipeId")
    if recipe_id == "0":
        recipe_id = None
    if recipe_id is None and _keeps_fresh(
        machine_state, program, program_code, temperature, spin
    ):
        machine_state = MachineState.KEEP_FRESH
        phase = WashPhase.STOPPED
    return WashingMachineStatus(
        machine_state=machine_state,
        phase=phase,
        program=program,
        program_code=program_code,
        temperature=temperature,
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
        recipe_id=recipe_id,
    )


def is_keep_fresh(
    program: int | None,
    program_code: int | None,
    temperature: int | None,
    spin: int | None,
) -> bool:
    """Return whether these are the numbers and values of Keep Fresh.

    The numbers of a program belong to a model, so one that heats or spins is
    taken for a wash program of another model.
    """
    return (
        (program, program_code) == KEEP_FRESH_PROGRAM
        and temperature == 0
        and spin == 0
    )


def _keeps_fresh(
    machine_state: MachineState | None,
    program: int | None,
    program_code: int | None,
    temperature: int | None,
    spin: int | None,
) -> bool:
    """Return whether the machine is keeping finished laundry fresh.

    The machine reports that as a running program in its last rinse, with a
    minute left for as long as it goes on, which is until it is stopped. A
    recipe of the app is told apart by the caller: it leaves the numbers of
    the program before it.
    """
    return machine_state is MachineState.RUNNING and is_keep_fresh(
        program, program_code, temperature, spin
    )

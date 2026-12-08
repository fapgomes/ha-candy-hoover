"""Status of a dishwasher."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .common import flag, from_code, nonzero, opt_int, opt_str


class DishwasherState(StrEnum):
    """What the dishwasher is doing. The appliance numbers them from 0."""

    IDLE = "idle"
    PREWASH = "prewash"
    WASH = "wash"
    RINSE = "rinse"
    DRYING = "drying"
    FINISHED = "finished"


_STATE_CODES: dict[int, DishwasherState] = dict(enumerate(DishwasherState))
_PROGRAM_SUFFIXES = {"p": "+", "m": "-"}


@dataclass(frozen=True, slots=True, kw_only=True)
class DishwasherStatus:
    """One status reading."""

    machine_state: DishwasherState | None
    program: str | None
    remaining_minutes: int | None
    delay_hours: int | None
    door_open: bool | None
    auto_door_allowed: bool | None
    eco: bool | None
    salt_missing: bool | None
    rinse_aid_missing: bool | None
    remote_control: bool | None
    error_code: str | None


def parse(data: Mapping[str, Any]) -> DishwasherStatus:
    """Build a status from the statusDWash object."""
    return DishwasherStatus(
        machine_state=from_code(_STATE_CODES, data, "StatoDWash"),
        program=_program(data),
        remaining_minutes=opt_int(data, "RemTime"),
        delay_hours=opt_int(data, "DelayStart") or None,
        door_open=nonzero(data, "OpenDoor"),
        auto_door_allowed=flag(data, "OpenDoorOpt"),
        eco=nonzero(data, "Eco"),
        salt_missing=flag(data, "MissSalt"),
        rinse_aid_missing=flag(data, "MissRinse"),
        remote_control=flag(data, "StatoWiFi"),
        error_code=opt_str(data, "CodiceErrore"),
    )


def _program(data: Mapping[str, Any]) -> str | None:
    """Return the program label, such as P2, P2+ or P2-."""
    program = opt_str(data, "Program")
    if program is None:
        return None
    return program + _PROGRAM_SUFFIXES.get(str(data.get("OpzProg")), "")

"""Status of an oven."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .common import flag, from_code, opt_int


class OvenState(StrEnum):
    """What the oven is doing."""

    IDLE = "idle"
    HEATING = "heating"


_STATE_CODES: dict[int, OvenState] = {0: OvenState.IDLE, 1: OvenState.HEATING}


@dataclass(frozen=True, slots=True, kw_only=True)
class OvenStatus:
    """One status reading. The temperature is as reported, in Fahrenheit."""

    machine_state: OvenState | None
    program: int | None
    selector: int | None
    temperature: int | None
    temperature_reached: bool | None
    program_minutes: int | None
    remote_control: bool | None


def parse(data: Mapping[str, Any]) -> OvenStatus:
    """Build a status from the statusForno object."""
    return OvenStatus(
        machine_state=from_code(_STATE_CODES, data, "StartStop"),
        program=opt_int(data, "Program"),
        selector=opt_int(data, "Selettore"),
        temperature=opt_int(data, "TempRead"),
        temperature_reached=flag(data, "TempSetRaggiunta"),
        program_minutes=opt_int(data, "TimeProgr"),
        remote_control=flag(data, "StatoWiFi"),
    )

"""Status of a tumble dryer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .common import MACHINE_STATE_CODES, MachineState, flag, from_code, opt_int


class DryerPhase(StrEnum):
    """Phase of the running program."""

    STOPPED = "stopped"
    RUNNING = "running"
    END = "end"


_PHASE_CODES: dict[int, DryerPhase] = {
    0: DryerPhase.STOPPED,
    2: DryerPhase.RUNNING,
    3: DryerPhase.END,
}


class DryLevel(StrEnum):
    """How dry the load is. The appliance numbers the levels from 0."""

    NONE = "none"
    IRON = "iron"
    HANG = "hang"
    STORE = "store"
    EXTRA_DRY = "extra_dry"


_DRY_LEVEL_CODES: dict[int, DryLevel] = dict(enumerate(DryLevel))


@dataclass(frozen=True, slots=True, kw_only=True)
class TumbleDryerStatus:
    """One status reading."""

    machine_state: MachineState | None
    phase: DryerPhase | None
    dry_level: DryLevel | None
    selected_dry_level: int | None
    program: int | None
    remaining_minutes: int | None
    remote_control: bool | None
    refresh: bool | None
    clean_filter: bool | None
    water_tank_full: bool | None
    door_closed: bool | None


def parse(data: Mapping[str, Any]) -> TumbleDryerStatus:
    """Build a status from the statusTD object."""
    return TumbleDryerStatus(
        machine_state=from_code(MACHINE_STATE_CODES, data, "StatoTD"),
        phase=from_code(_PHASE_CODES, data, "PrPh"),
        dry_level=from_code(_DRY_LEVEL_CODES, data, "DryLev"),
        selected_dry_level=opt_int(data, "DryingManagerLevel"),
        program=opt_int(data, "Pr"),
        remaining_minutes=opt_int(data, "RemTime"),
        remote_control=flag(data, "StatoWiFi"),
        refresh=flag(data, "Refresh"),
        clean_filter=flag(data, "CleanFilter"),
        water_tank_full=flag(data, "WaterTankFull"),
        door_closed=flag(data, "DoorState"),
    )

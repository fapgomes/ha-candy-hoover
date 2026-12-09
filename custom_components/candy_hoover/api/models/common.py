"""Pieces shared by the appliance models."""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
import logging
from typing import Any

_LOGGER = logging.getLogger(__name__)


class MachineState(StrEnum):
    """What a washing machine or tumble dryer is doing."""

    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    DELAYED_START_SELECTION = "delayed_start_selection"
    DELAYED_START_PROGRAMMED = "delayed_start_programmed"
    ERROR = "error"
    FINISHED = "finished"
    # Not a code of its own: a washing machine reports it as a running program.
    KEEP_FRESH = "keep_fresh"


MACHINE_STATE_CODES: dict[int, MachineState] = {
    1: MachineState.IDLE,
    2: MachineState.RUNNING,
    3: MachineState.PAUSED,
    4: MachineState.DELAYED_START_SELECTION,
    5: MachineState.DELAYED_START_PROGRAMMED,
    6: MachineState.ERROR,
    7: MachineState.FINISHED,
    8: MachineState.FINISHED,
}


def opt_int(data: Mapping[str, Any], key: str) -> int | None:
    """Return a field as an integer, or None when missing or not a number."""
    try:
        return int(data[key])
    except (KeyError, TypeError, ValueError):
        return None


def opt_str(data: Mapping[str, Any], key: str) -> str | None:
    """Return a field as text, or None when missing."""
    value = data.get(key)
    return None if value is None else str(value)


def flag(data: Mapping[str, Any], key: str) -> bool | None:
    """Return whether a field is "1", or None when missing."""
    value = data.get(key)
    return None if value is None else str(value) == "1"


def nonzero(data: Mapping[str, Any], key: str) -> bool | None:
    """Return whether a field is anything but "0", or None when missing."""
    value = data.get(key)
    return None if value is None else str(value) != "0"


def from_code[E: StrEnum](
    codes: Mapping[int, E], data: Mapping[str, Any], key: str
) -> E | None:
    """Translate a numeric code field, or None when missing or unknown."""
    if key not in data:
        return None
    code = opt_int(data, key)
    if code is None or code not in codes:
        _LOGGER.debug("Unknown %s code: %r", key, data[key])
        return None
    return codes[code]

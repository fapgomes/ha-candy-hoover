"""Status models, one module per appliance type."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from ..const import STATUS_KEYS, ApplianceType
from ..errors import CandyHooverResponseError
from . import washing_machine
from .washing_machine import WashingMachineStatus

type ApplianceStatus = WashingMachineStatus

_PARSERS: dict[ApplianceType, Callable[[Mapping[str, Any]], ApplianceStatus]] = {
    ApplianceType.WASHING_MACHINE: washing_machine.parse,
}


def detect_appliance_type(payload: Mapping[str, Any]) -> ApplianceType:
    """Return which kind of appliance sent a status response."""
    return _status_object(payload)[0]


def parse_status(payload: Mapping[str, Any]) -> ApplianceStatus:
    """Build the status model for a status response."""
    appliance_type, data = _status_object(payload)
    parser = _PARSERS.get(appliance_type)
    if parser is None:
        raise CandyHooverResponseError(f"No parser for {appliance_type}")
    return parser(data)


def _status_object(
    payload: Mapping[str, Any],
) -> tuple[ApplianceType, Mapping[str, Any]]:
    if isinstance(payload, Mapping):
        for key, appliance_type in STATUS_KEYS.items():
            if key in payload:
                data = payload[key]
                if not isinstance(data, Mapping):
                    raise CandyHooverResponseError(f"{key} is not an object")
                return appliance_type, data
    raise CandyHooverResponseError("Response has no known status key")

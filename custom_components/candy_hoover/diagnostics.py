"""Diagnostics download of the Candy and Hoover Appliances integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from .const import CONF_KEY
from .coordinator import CandyHooverConfigEntry

TO_REDACT = {CONF_HOST, CONF_KEY}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: CandyHooverConfigEntry
) -> dict[str, Any]:
    """Return the entry settings and the last status, as the appliance sent it."""
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "status": entry.runtime_data.raw,
    }

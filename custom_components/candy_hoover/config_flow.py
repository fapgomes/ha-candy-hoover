"""Config flow for the Candy Hoover integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigFlow

from .const import DOMAIN


class CandyHooverConfigFlow(ConfigFlow, domain=DOMAIN):
    """Sets up one appliance."""

    VERSION = 1

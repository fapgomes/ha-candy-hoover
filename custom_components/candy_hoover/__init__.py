"""The Candy and Hoover Appliances integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api.client import CandyHooverClient
from .api.const import Encryption
from .const import CONF_ENCRYPTION, CONF_KEY, DOMAIN
from .coordinator import CandyHooverConfigEntry, CandyHooverCoordinator
from .services import async_setup_services

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions, which exist whether or not an appliance is set up."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CandyHooverConfigEntry) -> bool:
    """Set up one appliance from its config entry."""
    client = CandyHooverClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        Encryption(entry.data[CONF_ENCRYPTION]),
        entry.data.get(CONF_KEY),
    )
    coordinator = CandyHooverCoordinator(hass, entry, client)
    # A switched-off appliance is off the network. Set up anyway: the entities
    # stay unavailable until it answers.
    await coordinator.async_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CandyHooverConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

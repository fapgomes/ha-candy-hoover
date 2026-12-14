"""The Candy and Hoover Appliances integration."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api.client import CandyHooverClient
from .api.const import Encryption
from .card import (
    async_add_card_resource,
    async_remove_card_resource,
    async_serve_card,
)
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
    """Register the actions and serve the dashboard card, for all appliances."""
    async_setup_services(hass)
    await async_serve_card(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CandyHooverConfigEntry) -> bool:
    """Set up one appliance from its config entry."""
    # Also brings the card back after the last appliance took it away.
    await async_add_card_resource(hass)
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


async def async_remove_entry(hass: HomeAssistant, entry: CandyHooverConfigEntry) -> None:
    """Take the dashboard card away with the last appliance."""
    if not any(
        other.entry_id != entry.entry_id
        for other in hass.config_entries.async_entries(DOMAIN)
    ):
        await async_remove_card_resource(hass)

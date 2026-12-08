"""Polls one appliance for its status."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api.client import CandyHooverClient
from .api.const import ApplianceType
from .api.errors import CandyHooverError
from .api.models import ApplianceStatus, detect_appliance_type, parse_status
from .const import CONF_APPLIANCE_TYPE, DOMAIN, UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)

type CandyHooverConfigEntry = ConfigEntry[CandyHooverCoordinator]


class CandyHooverCoordinator(DataUpdateCoordinator[ApplianceStatus]):
    """Keeps the latest status of one appliance."""

    config_entry: CandyHooverConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: CandyHooverConfigEntry,
        client: CandyHooverClient,
    ) -> None:
        """Poll the appliance behind a config entry."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client
        self.appliance_type = ApplianceType(entry.data[CONF_APPLIANCE_TYPE])
        self.raw: dict[str, Any] | None = None

    async def _async_update_data(self) -> ApplianceStatus:
        try:
            raw = await self.client.read()
            answered_as = detect_appliance_type(raw)
            status = parse_status(raw)
        except CandyHooverError as err:
            raise UpdateFailed(str(err)) from err
        # The entities were created for one kind of appliance. If the address
        # now belongs to another, its status would not fit them.
        if answered_as != self.appliance_type:
            raise UpdateFailed(
                f"Expected a {self.appliance_type}, but a {answered_as} answered"
            )
        self.raw = raw
        return status

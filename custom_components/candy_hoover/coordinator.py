"""Polls one appliance for its status."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import commands
from .api.client import CandyHooverClient
from .api.const import ApplianceType
from .api.errors import CandyHooverError
from .api.models import ApplianceStatus, detect_appliance_type, parse_status
from .api.models.washing_machine import is_keep_fresh
from .const import CONF_APPLIANCE_TYPE, DOMAIN, UPDATE_INTERVAL
from .programs import StartSettings, saved_programs

_LOGGER = logging.getLogger(__name__)

# How long a machine is given to report the program it was started with: it
# is read again this many times, this many seconds apart.
START_CHECKS = 5
START_CHECK_INTERVAL = 3.0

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
        self.start_settings = StartSettings(saved_programs(entry))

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

    async def async_send_command(self, params: Mapping[str, int]) -> None:
        """Send a command to the appliance, then read its new status."""
        try:
            await self.client.write(params)
        except CandyHooverError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        await self.async_request_refresh()

    async def async_start_program(self, params: Mapping[str, int]) -> None:
        """Start a program, and cancel it if the machine reports another one.

        A machine was seen to go on with the program it had, whatever it was
        sent. What it reports after a start is the only way to tell, so the
        start is cancelled unless it comes to report the program sent.
        """
        self.check_start(params)
        await self.async_send_command(params)
        for _ in range(START_CHECKS):
            if self._reports(params):
                return
            await asyncio.sleep(START_CHECK_INTERVAL)
            await self.async_refresh()
        if self._reports(params):
            return
        try:
            await self.async_send_command(commands.STOP)
        except HomeAssistantError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="program_not_taken_nor_cancelled",
            ) from err
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="program_not_taken"
        )

    def check_start(self, params: Mapping[str, int]) -> None:
        """Refuse a start that is known to leave a machine out of order.

        After a delayed Keep Fresh was cancelled, a machine took no other
        program, from Home Assistant or from its own app, until it was
        switched off and on: every start armed that Keep Fresh again.
        """
        if params["DelVl"] and is_keep_fresh(
            params["PrNm"], params.get("PrCode"), params["TmpTgt"], params["SpdTgt"]
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="keep_fresh_with_delay"
            )

    def _reports(self, params: Mapping[str, int]) -> bool:
        """Return whether the last reading shows the program of a start command.

        The number alone is compared when there is no code to compare: a
        program saved without one is sent without one, and some machines
        report none.
        """
        status = self.data
        if not self.last_update_success or status is None:
            return False
        if status.program != params["PrNm"]:
            return False
        return (
            "PrCode" not in params
            or not status.program_code
            or status.program_code == params["PrCode"]
        )

"""Switches for the settings a washing machine keeps between programs."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api.commands import auto_dosing
from .api.const import ApplianceType
from .const import DOMAIN
from .coordinator import CandyHooverConfigEntry
from .entity import CandyHooverEntity, async_add_once_status_known

# The key of a switch is also the field of the status it shows.
SWITCHES: tuple[SwitchEntityDescription, ...] = (
    SwitchEntityDescription(
        key="detergent_auto_dosing",
        translation_key="detergent_auto_dosing",
        entity_category=EntityCategory.CONFIG,
    ),
    SwitchEntityDescription(
        key="softener_auto_dosing",
        translation_key="softener_auto_dosing",
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CandyHooverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the auto dosing switches of a washing machine that has the tanks.

    Only the status tells whether it has them, so a machine that is off when
    Home Assistant starts gets its switches when it first answers.
    """
    coordinator = entry.runtime_data
    if coordinator.appliance_type != ApplianceType.WASHING_MACHINE:
        return

    @callback
    def add(status: Any) -> None:
        if status.detergent_auto_dosing is not None:
            async_add_entities(
                CandyHooverAutoDosingSwitch(coordinator, description)
                for description in SWITCHES
            )

    async_add_once_status_known(entry, add)


class CandyHooverAutoDosingSwitch(CandyHooverEntity, SwitchEntity):
    """Switches dosing of detergent or softener from its tank on and off."""

    @property
    def available(self) -> bool:
        """Return whether the machine reports both settings and takes commands.

        Both settings go out in one command, so one that is not reported would
        have to be guessed when the other is changed.
        """
        status = self.coordinator.data
        return (
            super().available
            and status is not None
            and status.remote_control is not False
            and status.detergent_auto_dosing is not None
            and status.softener_auto_dosing is not None
        )

    @property
    def is_on(self) -> bool | None:
        """Return the setting as the machine last reported it."""
        status = self.coordinator.data
        return None if status is None else getattr(status, self.entity_description.key)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Dose from the tank."""
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Stop dosing from the tank."""
        await self._set(False)

    async def _set(self, state: bool) -> None:
        """Send this setting together with the other one, left as it is."""
        status = self.coordinator.data
        settings = {
            "detergent": None if status is None else status.detergent_auto_dosing,
            "softener": None if status is None else status.softener_auto_dosing,
        }
        if None in settings.values():
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="auto_dosing_unknown"
            )
        settings[self.entity_description.key.removesuffix("_auto_dosing")] = state
        await self.coordinator.async_send_command(auto_dosing(**settings))

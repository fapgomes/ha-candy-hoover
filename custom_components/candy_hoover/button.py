"""Buttons that command a washing machine."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api.commands import PAUSE, RESUME, STOP
from .api.const import ApplianceType
from .coordinator import CandyHooverConfigEntry
from .entity import CandyHooverEntity


@dataclass(frozen=True, kw_only=True)
class CandyHooverButtonDescription(ButtonEntityDescription):
    """A button, and the command it sends."""

    params: Mapping[str, int]


BUTTONS: dict[ApplianceType, tuple[CandyHooverButtonDescription, ...]] = {
    ApplianceType.WASHING_MACHINE: (
        CandyHooverButtonDescription(
            key="pause", translation_key="pause", params=PAUSE
        ),
        CandyHooverButtonDescription(
            key="resume", translation_key="resume", params=RESUME
        ),
        CandyHooverButtonDescription(key="stop", translation_key="stop", params=STOP),
    ),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CandyHooverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the buttons of the appliance behind a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        CandyHooverButton(coordinator, description)
        for description in BUTTONS.get(coordinator.appliance_type, ())
    )


class CandyHooverButton(CandyHooverEntity, ButtonEntity):
    """Sends one command when pressed."""

    entity_description: CandyHooverButtonDescription

    async def async_press(self) -> None:
        """Send the command."""
        await self.coordinator.async_send_command(self.entity_description.params)

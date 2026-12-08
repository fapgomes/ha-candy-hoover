"""Buttons that command a washing machine."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api.commands import PAUSE, RESUME, STOP
from .api.const import ApplianceType
from .api.models.common import MachineState
from .coordinator import CandyHooverConfigEntry
from .entity import CandyHooverEntity


@dataclass(frozen=True, kw_only=True)
class CandyHooverButtonDescription(ButtonEntityDescription):
    """A button, the command it sends, and when that command applies."""

    params: Mapping[str, int]
    # The machine states in which the button can be pressed; None for any.
    states: Collection[MachineState] | None = None


BUTTONS: dict[ApplianceType, tuple[CandyHooverButtonDescription, ...]] = {
    ApplianceType.WASHING_MACHINE: (
        CandyHooverButtonDescription(
            key="pause",
            translation_key="pause",
            params=PAUSE,
            states=(MachineState.RUNNING,),
        ),
        # Resume and start are the same command to the machine: sent while it
        # is idle, it starts whatever program is selected on the dial.
        CandyHooverButtonDescription(
            key="resume",
            translation_key="resume",
            params=RESUME,
            states=(MachineState.PAUSED,),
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

    @property
    def available(self) -> bool:
        """Return whether the machine would act on the command right now."""
        status = self.coordinator.data
        if not super().available or status is None:
            return False
        if status.remote_control is False:
            return False
        states = self.entity_description.states
        return states is None or status.machine_state in states

    async def async_press(self) -> None:
        """Send the command."""
        await self.coordinator.async_send_command(self.entity_description.params)

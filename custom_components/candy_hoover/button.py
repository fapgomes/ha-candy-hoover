"""Buttons that command a washing machine."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api.commands import PAUSE, RESUME, STOP, start
from .api.const import ApplianceType
from .api.models.common import MachineState
from .const import DOMAIN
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


START = ButtonEntityDescription(key="start", translation_key="start")

# How long a warning stays answered: pressing Start again within it goes ahead.
CONFIRMATION_WINDOW = timedelta(minutes=1)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CandyHooverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the buttons of the appliance behind a config entry."""
    coordinator = entry.runtime_data
    entities: list[ButtonEntity] = [
        CandyHooverButton(coordinator, description)
        for description in BUTTONS.get(coordinator.appliance_type, ())
    ]
    if coordinator.appliance_type == ApplianceType.WASHING_MACHINE:
        entities.append(CandyHooverStartButton(coordinator, START))
    async_add_entities(entities)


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


class CandyHooverStartButton(CandyHooverEntity, ButtonEntity):
    """Starts the program chosen in Home Assistant, with its settings.

    Like the machine's own app, it first warns when a tank the machine doses
    from is empty. A button cannot ask a question, so the warning is an error
    and pressing again within a minute is the answer to go ahead.
    """

    _warned_at: datetime | None = None

    @property
    def available(self) -> bool:
        """Return whether a program is chosen and the machine can take it."""
        status = self.coordinator.data
        return (
            super().available
            and status is not None
            and status.remote_control is not False
            and status.machine_state == MachineState.IDLE
            and self.coordinator.start_settings.program is not None
        )

    async def async_added_to_hass(self) -> None:
        """Follow the choices, as the button needs a program to be chosen."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.start_settings.async_add_listener(
                self.async_write_ha_state
            )
        )

    async def async_press(self) -> None:
        """Send the chosen program with its settings, after any warning."""
        settings = self.coordinator.start_settings
        program = settings.program
        assert program is not None
        params = start(
            program.program,
            program.program_code,
            temperature=settings.temperature,
            spin_speed=settings.spin_speed,
            delay=settings.delay,
            soil_level=settings.soil_level,
        )
        # Before any warning: confirming one would not make this start sound.
        self.coordinator.check_start(params)
        warning = self._warning()
        now = dt_util.utcnow()
        warned_at, self._warned_at = self._warned_at, None
        if warning and (warned_at is None or now - warned_at > CONFIRMATION_WINDOW):
            self._warned_at = now
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key=warning
            )
        await self.coordinator.async_start_program(params)

    def _warning(self) -> str | None:
        """Return what there is to warn of before starting, if anything."""
        status = self.coordinator.data
        detergent = status.detergent_auto_dosing and status.detergent_tank_empty
        softener = status.softener_auto_dosing and status.softener_tank_empty
        if detergent and softener:
            return "tanks_empty"
        if detergent:
            return "detergent_tank_empty"
        if softener:
            return "softener_tank_empty"
        return None

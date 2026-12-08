"""Selector of the saved program a washing machine is to start."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .api.const import ApplianceType
from .coordinator import CandyHooverConfigEntry
from .entity import CandyHooverStartSettingEntity

PROGRAM = SelectEntityDescription(key="program", translation_key="program")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CandyHooverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the program selector of a washing machine."""
    coordinator = entry.runtime_data
    if coordinator.appliance_type == ApplianceType.WASHING_MACHINE:
        async_add_entities([CandyHooverProgramSelect(coordinator, PROGRAM)])


class CandyHooverProgramSelect(
    CandyHooverStartSettingEntity, SelectEntity, RestoreEntity
):
    """Chooses, among the programs a person saved, the one to start."""

    @property
    def options(self) -> list[str]:
        """Return the names of the saved programs."""
        return list(self.coordinator.start_settings.programs)

    @property
    def current_option(self) -> str | None:
        """Return the name of the chosen program."""
        program = self.coordinator.start_settings.program
        return program.name if program else None

    async def async_select_option(self, option: str) -> None:
        """Choose a program, with the temperature and spin speed it was saved with."""
        self.coordinator.start_settings.choose(option)

    async def async_added_to_hass(self) -> None:
        """Choose again the program chosen before a restart, if it still exists.

        The temperature and the spin speed are restored by their own entities,
        as they may have been changed after the program was chosen.
        """
        await super().async_added_to_hass()
        settings = self.coordinator.start_settings
        last = await self.async_get_last_state()
        if last is not None and last.state in settings.programs:
            settings.choose(last.state, with_its_values=False)

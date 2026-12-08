"""Selector of the saved program a washing machine is to start."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import (
    ExtraStoredData,
    RestoredExtraData,
    RestoreEntity,
)

from .api.const import ApplianceType
from .coordinator import CandyHooverConfigEntry
from .entity import CandyHooverStartSettingEntity

PROGRAM = SelectEntityDescription(key="program", translation_key="program")

# Stored with the chosen program, as they only make sense together with it.
STORED_SETTINGS = ("temperature", "spin_speed", "delay")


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

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        """Return the settings to keep across a restart, next to the program."""
        settings = self.coordinator.start_settings
        return RestoredExtraData(
            {setting: getattr(settings, setting) for setting in STORED_SETTINGS}
        )

    async def async_added_to_hass(self) -> None:
        """Choose again what was chosen before a restart.

        A program that is no longer saved gives way to the first one, with the
        temperature and the spin speed of that one: a selector with nothing
        chosen reads "unknown", which looks broken.
        """
        await super().async_added_to_hass()
        settings = self.coordinator.start_settings
        last = await self.async_get_last_state()
        extra = await self.async_get_last_extra_data()
        stored = {
            setting: value
            for setting, value in (extra.as_dict() if extra else {}).items()
            if setting in STORED_SETTINGS and isinstance(value, int)
        }
        if last is None or last.state not in settings.programs:
            stored = {key: value for key, value in stored.items() if key == "delay"}
        for setting, value in stored.items():
            settings.set(setting, value)
        if last is not None and last.state in settings.programs:
            settings.choose(last.state, with_its_values=False)
        elif settings.programs:
            settings.choose(next(iter(settings.programs)))

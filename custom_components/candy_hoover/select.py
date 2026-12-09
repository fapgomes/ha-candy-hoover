"""Selector of the saved program a washing machine is to start."""

from __future__ import annotations

from typing import Any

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
from .known_programs import known_program_for

PROGRAM = SelectEntityDescription(key="program", translation_key="program")
SOIL_LEVEL = SelectEntityDescription(key="soil_level", translation_key="soil_level")

# The soil levels by the number the machine knows them by.
SOIL_LEVELS = {"light": 1, "normal": 2, "heavy": 3}

# Stored with the chosen program, as they only make sense together with it.
STORED_SETTINGS = ("temperature", "spin_speed", "delay", "soil_level")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CandyHooverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the program and soil level selectors of a washing machine."""
    coordinator = entry.runtime_data
    if coordinator.appliance_type == ApplianceType.WASHING_MACHINE:
        async_add_entities(
            [
                CandyHooverProgramSelect(coordinator, PROGRAM),
                CandyHooverSoilLevelSelect(coordinator, SOIL_LEVEL),
            ]
        )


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

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return what is known of the chosen program beyond what was saved.

        A program is recognised by its number and code, so one saved under
        another name or with other values is still the same program of the
        machine. The description is the key of the program: its text is a
        translation, which the frontend puts in its place.
        """
        chosen = self.coordinator.start_settings.program
        found = chosen and known_program_for(chosen.program, chosen.program_code)
        model, known = found or (None, None)
        return {
            "known_program": known and known.key,
            "known_model": model and model.key,
            "load_capacity": known and known.load_capacity,
            "description": known and known.key,
        }

    async def async_select_option(self, option: str) -> None:
        """Choose a program, with the values it was saved with."""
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
        values of that one: a selector with nothing chosen reads "unknown",
        which looks broken. Only the delay is kept then, as it belongs to no
        program.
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
        if last is not None and last.state in settings.programs:
            settings.choose(last.state)
        else:
            stored = {key: value for key, value in stored.items() if key == "delay"}
            if settings.programs:
                settings.choose(next(iter(settings.programs)))
        if settings.soil_level is None:
            # The program has no soil levels, whatever was stored.
            stored.pop("soil_level", None)
        for setting, value in stored.items():
            settings.set(setting, value)


class CandyHooverSoilLevelSelect(CandyHooverStartSettingEntity, SelectEntity):
    """Chooses how soiled the laundry is, for programs that take it into account.

    It starts on the level the chosen program was saved with. The program
    selector keeps it across a restart, with the other settings.
    """

    _attr_options = list(SOIL_LEVELS)

    @property
    def available(self) -> bool:
        """Return whether the chosen program has soil levels."""
        return self.coordinator.start_settings.soil_level is not None

    @property
    def current_option(self) -> str | None:
        """Return the chosen level, or None for a number without a name."""
        number = self.coordinator.start_settings.soil_level
        return next((name for name, n in SOIL_LEVELS.items() if n == number), None)

    async def async_select_option(self, option: str) -> None:
        """Choose a soil level."""
        self.coordinator.start_settings.set("soil_level", SOIL_LEVELS[option])

"""Settings a washing machine is started with."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntityDescription,
    RestoreNumber,
)
from homeassistant.const import REVOLUTIONS_PER_MINUTE, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api.commands import DELAY_STEP_MINUTES, SPIN_STEP_RPM
from .api.const import ApplianceType
from .const import MAX_DELAY_MINUTES, MAX_SPIN_SPEED, MAX_TEMPERATURE
from .coordinator import CandyHooverConfigEntry
from .entity import CandyHooverStartSettingEntity


@dataclass(frozen=True, kw_only=True)
class CandyHooverNumberDescription(NumberEntityDescription):
    """A number, and the start setting it holds."""

    setting: str


NUMBERS: tuple[CandyHooverNumberDescription, ...] = (
    # Without a translation key the entity takes the name of its device class.
    CandyHooverNumberDescription(
        key="temperature",
        setting="temperature",
        device_class=NumberDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        native_min_value=0,
        native_max_value=MAX_TEMPERATURE,
        native_step=5,
    ),
    CandyHooverNumberDescription(
        key="spin_speed",
        translation_key="spin_speed",
        setting="spin_speed",
        native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
        native_min_value=0,
        native_max_value=MAX_SPIN_SPEED,
        native_step=SPIN_STEP_RPM,
    ),
    CandyHooverNumberDescription(
        key="start_delay",
        translation_key="start_delay",
        setting="delay",
        device_class=NumberDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        native_min_value=0,
        native_max_value=MAX_DELAY_MINUTES,
        native_step=DELAY_STEP_MINUTES,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CandyHooverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the start settings of a washing machine."""
    coordinator = entry.runtime_data
    if coordinator.appliance_type == ApplianceType.WASHING_MACHINE:
        async_add_entities(
            CandyHooverStartNumber(coordinator, description) for description in NUMBERS
        )


class CandyHooverStartNumber(CandyHooverStartSettingEntity, RestoreNumber):
    """Holds the temperature, the spin speed or the delay of the next start."""

    entity_description: CandyHooverNumberDescription

    @property
    def native_value(self) -> int:
        """Return the value the Start button will send."""
        return getattr(self.coordinator.start_settings, self.entity_description.setting)

    async def async_set_native_value(self, value: float) -> None:
        """Keep the value, on the nearest step the machine takes."""
        self._set(value)

    async def async_added_to_hass(self) -> None:
        """Take back the value set before a restart."""
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last is not None and last.native_value is not None:
            self._set(last.native_value)

    def _set(self, value: float) -> None:
        step = int(self.entity_description.native_step or 1)
        self.coordinator.start_settings.set(
            self.entity_description.setting, round(value / step) * step
        )

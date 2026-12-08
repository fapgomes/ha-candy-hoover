"""Settings a washing machine is started with."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api.commands import DELAY_STEP_MINUTES, SPIN_STEP_RPM
from .api.const import ApplianceType
from .const import MAX_DELAY_MINUTES, MAX_SPIN_SPEED, MAX_TEMPERATURE
from .coordinator import CandyHooverConfigEntry
from .entity import CandyHooverStartSettingEntity


@dataclass(frozen=True, kw_only=True)
class CandyHooverNumberDescription(NumberEntityDescription):
    """A slider, and the start setting it holds.

    The device page cuts what does not fit beside a slider, about six
    characters: "500 rpm" lost its last letter. So the spin speed has its unit
    in its name instead, and the delay counts in hours, as "1.5 h".
    """

    setting: str
    # How many units of the setting one unit of the slider stands for.
    scale: int = 1
    mode: NumberMode = NumberMode.SLIDER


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
        native_min_value=0,
        native_max_value=MAX_SPIN_SPEED,
        native_step=SPIN_STEP_RPM,
    ),
    CandyHooverNumberDescription(
        key="start_delay",
        translation_key="start_delay",
        setting="delay",
        scale=60,
        native_unit_of_measurement=UnitOfTime.HOURS,
        native_min_value=0,
        native_max_value=MAX_DELAY_MINUTES / 60,
        native_step=DELAY_STEP_MINUTES / 60,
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


class CandyHooverStartNumber(CandyHooverStartSettingEntity, NumberEntity):
    """Holds the temperature, the spin speed or the delay of the next start.

    The program selector stores the value across restarts, with its own.
    """

    entity_description: CandyHooverNumberDescription

    @property
    def native_value(self) -> float:
        """Return the value the Start button will send."""
        description = self.entity_description
        value = getattr(self.coordinator.start_settings, description.setting)
        return value / description.scale

    async def async_set_native_value(self, value: float) -> None:
        """Keep the value, on the nearest step the machine takes."""
        description = self.entity_description
        step = description.native_step or 1
        self.coordinator.start_settings.set(
            description.setting, round(round(value / step) * step * description.scale)
        )

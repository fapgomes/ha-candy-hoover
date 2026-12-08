"""Sensors of the Candy and Hoover Appliances integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import (
    REVOLUTIONS_PER_MINUTE,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType

from .api.const import ApplianceType
from .api.models.common import MachineState
from .api.models.dishwasher import DishwasherState
from .api.models.oven import OvenState
from .api.models.washing_machine import WashingMachineStatus, WashPhase
from .coordinator import CandyHooverConfigEntry
from .entity import CandyHooverStartSettingEntity
from .entity import CandyHooverEntity


@dataclass(frozen=True, kw_only=True)
class CandyHooverSensorDescription(SensorEntityDescription):
    """A sensor, and how to read its value from a status."""

    value_fn: Callable[[Any], StateType]


def _state_sensor(
    translation_key: str, states: type[StrEnum]
) -> CandyHooverSensorDescription:
    return CandyHooverSensorDescription(
        key="state",
        translation_key=translation_key,
        device_class=SensorDeviceClass.ENUM,
        options=[state.value for state in states],
        value_fn=lambda status: status.machine_state,
    )


def _remaining_time(status: WashingMachineStatus) -> int:
    """Return the minutes left, or 0 when no program is running."""
    if status.machine_state in (MachineState.RUNNING, MachineState.PAUSED):
        return status.remaining_minutes or 0
    return 0


def _delayed_start(status: WashingMachineStatus) -> int:
    """Return the minutes until the program starts, or 0 when no delay is set.

    Outside a delayed start the machine keeps counting the field down, even
    after the delay was cancelled, so its value means nothing then.
    """
    if status.machine_state in (
        MachineState.DELAYED_START_SELECTION,
        MachineState.DELAYED_START_PROGRAMMED,
    ):
        return status.delay_minutes or 0
    return 0


SENSORS: dict[ApplianceType, tuple[CandyHooverSensorDescription, ...]] = {
    ApplianceType.WASHING_MACHINE: (
        _state_sensor("machine_state", MachineState),
        CandyHooverSensorDescription(
            key="phase",
            translation_key="wash_phase",
            device_class=SensorDeviceClass.ENUM,
            options=[phase.value for phase in WashPhase],
            value_fn=lambda status: status.phase,
        ),
        CandyHooverSensorDescription(
            key="remaining_time",
            translation_key="remaining_time",
            device_class=SensorDeviceClass.DURATION,
            native_unit_of_measurement=UnitOfTime.MINUTES,
            value_fn=_remaining_time,
        ),
        CandyHooverSensorDescription(
            key="delayed_start",
            translation_key="delayed_start",
            device_class=SensorDeviceClass.DURATION,
            native_unit_of_measurement=UnitOfTime.MINUTES,
            value_fn=_delayed_start,
        ),
        CandyHooverSensorDescription(
            key="program",
            translation_key="program",
            value_fn=lambda status: status.program,
        ),
        # The temperature of the chosen program, not a measurement. Without a
        # translation key the entity takes the name of its device class.
        CandyHooverSensorDescription(
            key="temperature",
            device_class=SensorDeviceClass.TEMPERATURE,
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            suggested_display_precision=0,
            value_fn=lambda status: status.temperature,
        ),
        CandyHooverSensorDescription(
            key="spin_speed",
            translation_key="spin_speed",
            native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
            value_fn=lambda status: status.spin_speed,
        ),
        CandyHooverSensorDescription(
            key="program_code",
            translation_key="program_code",
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=lambda status: status.program_code,
        ),
        CandyHooverSensorDescription(
            key="error_code",
            translation_key="error_code",
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=lambda status: status.error_code,
        ),
    ),
    ApplianceType.TUMBLE_DRYER: (_state_sensor("machine_state", MachineState),),
    ApplianceType.OVEN: (_state_sensor("oven_state", OvenState),),
    ApplianceType.DISHWASHER: (_state_sensor("dishwasher_state", DishwasherState),),
}


PROGRAM_DURATION = SensorEntityDescription(
    key="program_duration",
    translation_key="program_duration",
    device_class=SensorDeviceClass.DURATION,
    native_unit_of_measurement=UnitOfTime.MINUTES,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CandyHooverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors of the appliance behind a config entry."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        CandyHooverSensor(coordinator, description)
        for description in SENSORS[coordinator.appliance_type]
    ]
    if coordinator.appliance_type == ApplianceType.WASHING_MACHINE:
        entities.append(CandyHooverProgramDurationSensor(coordinator, PROGRAM_DURATION))
    async_add_entities(entities)


class CandyHooverSensor(CandyHooverEntity, SensorEntity):
    """A value read from the appliance status."""

    entity_description: CandyHooverSensorDescription

    @property
    def native_value(self) -> StateType:
        """Return the value, or None before the first successful poll."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)


class CandyHooverProgramDurationSensor(CandyHooverStartSettingEntity, SensorEntity):
    """How long the program chosen in Home Assistant takes.

    It is the duration the machine reported when the program was saved, so it
    is unknown for a program saved without one.
    """

    @property
    def native_value(self) -> int | None:
        """Return the minutes the chosen program was saved with."""
        program = self.coordinator.start_settings.program
        return program.duration if program else None

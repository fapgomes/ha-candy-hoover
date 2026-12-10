"""Sensors of the Candy and Hoover Appliances integration."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    REVOLUTIONS_PER_MINUTE,
    EntityCategory,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import (
    ExtraStoredData,
    RestoredExtraData,
    RestoreEntity,
)
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from .api.const import ApplianceType
from .api.models.common import MachineState
from .api.models.dishwasher import DishwasherState
from .api.models.oven import OvenState
from .api.models.washing_machine import WashingMachineStatus, WashPhase
from .coordinator import CandyHooverConfigEntry
from .coordinator import CandyHooverCoordinator
from .entity import CandyHooverEntity, CandyHooverStartSettingEntity
from .known_programs import async_known_program_names, known_program_for
from .programs import Program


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


REMAINING_TIME = "remaining_time"

# Before a program starts, what the machine reports as left is all of it.
_WAITING = (
    MachineState.DELAYED_START_SELECTION,
    MachineState.DELAYED_START_PROGRAMMED,
)
_IN_A_RUN = (MachineState.RUNNING, MachineState.PAUSED)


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


def _unless_a_recipe(
    value_fn: Callable[[WashingMachineStatus], StateType],
) -> Callable[[WashingMachineStatus], StateType]:
    """Return a reading that is unknown while a recipe of the app is loaded.

    The machine then goes on reporting the values of the program before it,
    which say nothing of what the recipe does.
    """
    return lambda status: None if status.recipe_id else value_fn(status)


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
            key=REMAINING_TIME,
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
            value_fn=_unless_a_recipe(lambda status: status.temperature),
        ),
        CandyHooverSensorDescription(
            key="spin_speed",
            translation_key="spin_speed",
            native_unit_of_measurement=REVOLUTIONS_PER_MINUTE,
            value_fn=_unless_a_recipe(lambda status: status.spin_speed),
        ),
        CandyHooverSensorDescription(
            key="program_code",
            translation_key="program_code",
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=lambda status: status.program_code,
        ),
        # The program the manufacturer's app sent in full, in place of one the
        # machine has by number.
        CandyHooverSensorDescription(
            key="recipe",
            translation_key="recipe",
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=lambda status: status.recipe_id,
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


PROGRAM_NAME = SensorEntityDescription(key="program_name", translation_key="program_name")


CYCLES = SensorEntityDescription(
    key="cycles",
    translation_key="cycles",
    state_class=SensorStateClass.TOTAL_INCREASING,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CandyHooverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors of the appliance behind a config entry."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        (
            CandyHooverRemainingTimeSensor
            if description.key == REMAINING_TIME
            else CandyHooverSensor
        )(coordinator, description)
        for description in SENSORS[coordinator.appliance_type]
    ]
    if coordinator.appliance_type == ApplianceType.WASHING_MACHINE:
        known_names = await async_known_program_names(hass)
        entities.append(CandyHooverProgramDurationSensor(coordinator, PROGRAM_DURATION))
        entities.append(
            CandyHooverProgramNameSensor(coordinator, PROGRAM_NAME, known_names)
        )
        entities.append(CandyHooverCyclesSensor(coordinator, CYCLES, known_names))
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


class CandyHooverRemainingTimeSensor(CandyHooverSensor, RestoreEntity):
    """The minutes left of the running program, and how long all of it takes.

    The machine never reports the total, only what is left. While a delayed
    start waits that is the whole program. Otherwise the total is what was
    left when the program was seen to start, at most a minute late, and it is
    unknown for a program that was already running when Home Assistant started
    without a total kept from before.
    """

    _total: int | None = None
    _previous: WashingMachineStatus | None = None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the total, for whoever shows how far the program is."""
        return {"total_minutes": self._total}

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        """Return the total to keep across a restart, and whose program it is."""
        status = self._previous
        return RestoredExtraData(
            {
                "total_minutes": self._total,
                "program": status and status.program,
                "program_code": status and status.program_code,
            }
        )

    async def async_added_to_hass(self) -> None:
        """Take up the total of a program that ran through a restart."""
        await super().async_added_to_hass()
        status = self.coordinator.data
        if status is None:
            return
        extra = await self.async_get_last_extra_data()
        stored = extra.as_dict() if extra else {}
        total = stored.get("total_minutes")
        if (
            status.machine_state in _IN_A_RUN
            and type(total) is int
            and (stored.get("program"), stored.get("program_code"))
            == (status.program, status.program_code)
        ):
            self._total = total
        self._follow(status)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Follow the program before the new reading is shown."""
        if self.coordinator.last_update_success and self.coordinator.data is not None:
            self._follow(self.coordinator.data)
        super()._handle_coordinator_update()

    @callback
    def _follow(self, status: WashingMachineStatus) -> None:
        """Work out the total from this reading and the one before it."""
        previous, self._previous = self._previous, status
        if status.machine_state in _WAITING:
            # Nothing left is what a program without an end reports.
            self._total = status.remaining_minutes or None
            return
        if status.machine_state not in _IN_A_RUN:
            self._total = None
            return
        # A first reading leaves the total as it is: kept from before the
        # restart, or unknown. So does one in the middle of a run, and the
        # start of the program that was waiting.
        seen_to_start = previous is not None and not (
            previous.machine_state in _IN_A_RUN
            or (
                previous.machine_state in _WAITING
                and (previous.program, previous.program_code)
                == (status.program, status.program_code)
            )
        )
        if seen_to_start:
            self._total = status.remaining_minutes
        if self._total is not None and status.remaining_minutes is not None:
            # The machine may find, on the way, that it needs longer.
            self._total = max(self._total, status.remaining_minutes)


class CandyHooverProgramDurationSensor(CandyHooverStartSettingEntity, SensorEntity):
    """How long the program chosen in Home Assistant takes.

    It is the duration the machine reported when the program was saved, so it
    is unknown for a program saved without one, and once another soil level
    is chosen.
    """

    @property
    def native_value(self) -> int | None:
        """Return the minutes the chosen program was saved with."""
        return self.coordinator.start_settings.duration


class CandyHooverProgramNameSensor(CandyHooverEntity, SensorEntity):
    """The name of the program the machine reports.

    The machine only reports a number and a code. The name is the one its
    owner saved that program under, or failing that the name of the known
    program with those numbers. A recipe of the app has no name here: the
    machine goes on reporting the numbers of the program before it.
    """

    def __init__(
        self,
        coordinator: CandyHooverCoordinator,
        description: SensorEntityDescription,
        known_names: Mapping[str, str],
    ) -> None:
        """Remember the names of the known programs, by key."""
        super().__init__(coordinator, description)
        self._known_names = known_names

    @property
    def native_value(self) -> str | None:
        """Return the name, or None for a program nobody named."""
        status = self.coordinator.data
        if status is None:
            return None
        return _program_name(self.coordinator, self._known_names, status)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return which known program it is, for whoever shows more about it."""
        status = self.coordinator.data
        found = (
            status
            and not status.recipe_id
            and known_program_for(status.program, status.program_code)
        )
        model, known = found or (None, None)
        return {
            "known_program": known and known.key,
            "known_model": model and model.key,
        }


def _program_name(
    coordinator: CandyHooverCoordinator,
    known_names: Mapping[str, str],
    status: WashingMachineStatus,
) -> str | None:
    """Return the name of the program a status reports, or None without one."""
    if status.recipe_id:
        return None
    if saved := _saved(coordinator, status):
        return saved.name
    if found := known_program_for(status.program, status.program_code):
        return known_names[found[1].key]
    return None


def _saved(
    coordinator: CandyHooverCoordinator, status: WashingMachineStatus
) -> Program | None:
    """Return the saved program the machine reports.

    Without a code the number has to do: a finished machine reports code
    0, and a program may be saved without one. Among variants of one
    program, the one saved with the temperature and the spin speed of the
    machine comes first.
    """
    fitting = [
        program
        for program in coordinator.start_settings.programs.values()
        if program.program == status.program
        and (
            not status.program_code
            or program.program_code is None
            or program.program_code == status.program_code
        )
    ]
    with_its_values = [
        program
        for program in fitting
        if (program.temperature, program.spin_speed)
        == (status.temperature, status.spin_speed)
    ]
    return next(iter(with_its_values or fitting), None)


class CandyHooverCyclesSensor(CandyHooverEntity, RestoreEntity, SensorEntity):
    """How many programs were seen to finish, in all and by program.

    The machine has counters of its own, but one that washed every day was
    read with all of them at zero. So the cycles are counted here, from the
    day the sensor was added: a program that was running, or paused, and is
    then found finished. A program that ended while Home Assistant was not
    running is counted when it was running at the last reading before, and
    is missed otherwise. Keep Fresh is no cycle, and neither is a program
    that was stopped.
    """

    def __init__(
        self,
        coordinator: CandyHooverCoordinator,
        description: SensorEntityDescription,
        known_names: Mapping[str, str],
    ) -> None:
        """Start without cycles."""
        super().__init__(coordinator, description)
        self._known_names = known_names
        self._since = dt_util.utcnow().isoformat(timespec="seconds")
        self._programs: list[dict[str, Any]] = []
        self._running: dict[str, Any] | None = None

    @property
    def available(self) -> bool:
        """Return True: the count is kept here, not in the machine."""
        return True

    @property
    def native_value(self) -> int:
        """Return the cycles of all programs."""
        return sum(program["cycles"] for program in self._programs)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the cycles of each program, and since when they are counted."""
        return {"since": self._since, "programs": self._programs}

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        """Return the count, and the program that may end during a restart."""
        return RestoredExtraData(
            {
                "since": self._since,
                "programs": self._programs,
                "running": self._running,
            }
        )

    async def async_added_to_hass(self) -> None:
        """Take up the count from before the restart."""
        await super().async_added_to_hass()
        extra = await self.async_get_last_extra_data()
        stored = extra.as_dict() if extra else {}
        if isinstance(stored.get("since"), str):
            self._since = stored["since"]
        if isinstance(stored.get("programs"), list):
            self._programs = [dict(program) for program in stored["programs"]]
        if isinstance(stored.get("running"), dict):
            self._running = dict(stored["running"])
        if self.coordinator.last_update_success and self.coordinator.data is not None:
            self._follow(self.coordinator.data)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Count before the new reading is shown."""
        if self.coordinator.last_update_success and self.coordinator.data is not None:
            self._follow(self.coordinator.data)
        super()._handle_coordinator_update()

    @callback
    def _follow(self, status: WashingMachineStatus) -> None:
        """Count the program that ran, if this reading finds it finished."""
        if status.machine_state in _IN_A_RUN:
            # Kept from the run itself: once finished, the machine reports
            # code 0.
            recipe = status.recipe_id
            self._running = {
                "program": None if recipe else status.program,
                "program_code": None if recipe else status.program_code,
                "recipe": recipe,
                "name": _program_name(self.coordinator, self._known_names, status),
            }
            return
        ran, self._running = self._running, None
        if ran is None or status.machine_state is not MachineState.FINISHED:
            return
        key = (ran["program"], ran["program_code"], ran["recipe"])
        counted = next(
            (
                program
                for program in self._programs
                if (program["program"], program["program_code"], program["recipe"])
                == key
            ),
            None,
        )
        if counted is None:
            counted = {**ran, "cycles": 0}
            self._programs.append(counted)
        counted["name"] = ran["name"]
        counted["cycles"] += 1
        self._programs = sorted(
            self._programs, key=lambda program: program["cycles"], reverse=True
        )

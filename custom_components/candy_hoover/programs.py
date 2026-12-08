"""The programs a person saved for a washing machine."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, callback

from .const import CONF_PROGRAMS


@dataclass(frozen=True, kw_only=True)
class Program:
    """A program of the machine, under the name its owner gave it.

    The machine does not list its programs. It only reports the number and the
    code of the one selected on it, and both are needed to start that program.
    """

    name: str
    program: int
    program_code: int | None
    temperature: int
    spin_speed: int
    # Not every program has a soil level, and the duration is only what the
    # machine reported when the program was saved: it is not sent.
    soil_level: int | None = None
    duration: int | None = None


def saved_programs(entry: ConfigEntry) -> list[Program]:
    """Return the programs saved for an appliance, in the order they were added."""
    return [Program(**item) for item in entry.options.get(CONF_PROGRAMS, ())]


class StartSettings:
    """The program chosen in Home Assistant, and how it is to be run.

    The entities of the device page set these values and the Start button
    sends them. They live in Home Assistant: the machine only learns of them
    when it is started.
    """

    def __init__(self, programs: Iterable[Program]) -> None:
        """Start with no program chosen."""
        self.programs = {program.name: program for program in programs}
        self.program: Program | None = None
        self.temperature = 0
        self.spin_speed = 0
        self.delay = 0
        self._listeners: list[CALLBACK_TYPE] = []

    @callback
    def choose(self, name: str, *, with_its_values: bool = True) -> None:
        """Choose a saved program, taking on the values it was saved with."""
        program = self.programs[name]
        self.program = program
        if with_its_values:
            self.temperature = program.temperature
            self.spin_speed = program.spin_speed
        self._notify()

    @callback
    def set(self, setting: str, value: int) -> None:
        """Change the temperature, the spin speed or the delay."""
        setattr(self, setting, value)
        self._notify()

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Call listener after every change, until the returned function is called."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

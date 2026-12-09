"""Programs the integration already knows, so that nobody has to type them in.

The machine does not list its programs, and their numbers and codes are not
printed anywhere. Each program here was read from a real machine while the
manufacturer's app scheduled it, so its values are the ones that app starts it
with.

Numbers and codes belong to a model: the same pair may be another program on
another machine. The machine does not report its model either, so its owner
says which one it is.

The program names are the English ones. The translation files carry them in
every language, under selector.known_program, and that is where other
languages go. A program that several models have uses the same key in all.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN
from .programs import Program

TRANSLATION_KEY = "known_program"


@dataclass(frozen=True, kw_only=True)
class KnownProgram:
    """A program as the machine reported it."""

    key: str
    name: str
    program: int
    program_code: int
    temperature: int
    spin_speed: int
    # None where the machine reported no soil level: sent none, it reports
    # the same.
    soil_level: int | None = None
    duration: int
    # The most laundry the program takes, in kg, as the manufacturer's app
    # lists it. None where that app says one thing in its list and another in
    # its text.
    load_capacity: float | None = None


@dataclass(frozen=True, kw_only=True)
class KnownModel:
    """A model and the programs read from it.

    The name is the one printed on the machine, the same in every language.
    """

    key: str
    name: str
    programs: tuple[KnownProgram, ...]


_HOOVER_AXI_10_KG: tuple[KnownProgram, ...] = (
    KnownProgram(
        key="total_care",
        name="Total Care",
        program=10,
        program_code=18,
        temperature=30,
        spin_speed=1000,
        duration=120,
        load_capacity=5,
    ),
    KnownProgram(
        key="eco_20",
        name="Eco 20 °C",
        program=1,
        program_code=11,
        temperature=20,
        spin_speed=1000,
        soil_level=2,
        duration=127,
        load_capacity=10,
    ),
    KnownProgram(
        key="delicates",
        name="Delicates",
        program=2,
        program_code=4,
        temperature=30,
        spin_speed=400,
        duration=56,
        load_capacity=2.5,
    ),
    KnownProgram(
        key="rinse",
        name="Rinse",
        program=3,
        program_code=35,
        temperature=0,
        spin_speed=1000,
        duration=28,
        load_capacity=10,
    ),
    KnownProgram(
        key="drain_spin",
        name="Drain + Spin",
        program=4,
        program_code=129,
        temperature=0,
        spin_speed=1000,
        duration=10,
        load_capacity=10,
    ),
    # Read while it ran, with 27 minutes left: the duration is the one in its
    # name.
    KnownProgram(
        key="rapid_30",
        name="Rapid 30 min",
        program=13,
        program_code=71,
        temperature=30,
        spin_speed=1000,
        duration=30,
        load_capacity=2.5,
    ),
    KnownProgram(
        key="wool",
        name="Wool",
        program=6,
        program_code=5,
        temperature=30,
        spin_speed=800,
        duration=48,
    ),
    KnownProgram(
        key="whites",
        name="Whites",
        program=7,
        program_code=65,
        temperature=60,
        spin_speed=1000,
        soil_level=3,
        duration=174,
        load_capacity=10,
    ),
    KnownProgram(
        key="eco_cottons",
        name="Eco Cottons",
        program=8,
        program_code=2,
        temperature=40,
        spin_speed=1400,
        soil_level=3,
        duration=316,
        load_capacity=10,
    ),
    KnownProgram(
        key="all_in_one_59",
        name="All in one 59 min",
        program=11,
        program_code=135,
        temperature=40,
        spin_speed=1000,
        duration=59,
        load_capacity=10,
    ),
    KnownProgram(
        key="rapid_44",
        name="Rapid 44 min",
        program=12,
        program_code=103,
        temperature=40,
        spin_speed=1000,
        duration=44,
    ),
    KnownProgram(
        key="rapid_14",
        name="Rapid 14 min",
        program=14,
        program_code=39,
        temperature=30,
        spin_speed=1000,
        duration=14,
    ),
    KnownProgram(
        key="hygiene_60",
        name="Hygiene 60 °C",
        program=16,
        program_code=161,
        temperature=60,
        spin_speed=1000,
        duration=174,
        load_capacity=6.5,
    ),
    KnownProgram(
        key="baby_clothes",
        name="Baby Clothes",
        program=17,
        program_code=43,
        temperature=60,
        spin_speed=1000,
        soil_level=2,
        duration=136,
        load_capacity=6.5,
    ),
    KnownProgram(
        key="jeans",
        name="Jeans",
        program=18,
        program_code=8,
        temperature=40,
        spin_speed=1000,
        duration=50,
    ),
    # It has the code of Eco 20 °C, and takes as long: the number is what
    # tells the two apart.
    KnownProgram(
        key="intensive_40",
        name="Intensive 40 °C",
        program=19,
        program_code=11,
        temperature=40,
        spin_speed=1000,
        soil_level=2,
        duration=127,
        load_capacity=6.5,
    ),
    KnownProgram(
        key="synthetics_coloureds",
        name="Synthetics and Coloureds",
        program=5,
        program_code=3,
        temperature=40,
        spin_speed=1000,
        soil_level=3,
        duration=117,
        load_capacity=5,
    ),
)

KNOWN_MODELS: tuple[KnownModel, ...] = (
    KnownModel(
        key="hoover_axi_10_kg_auto_dosing",
        # As on the front of the machine. The code on its rating plate is not
        # known, and other AXI machines may number their programs differently.
        name="Hoover AXI 10 kg with auto dosing",
        programs=_HOOVER_AXI_10_KG,
    ),
)


async def async_known_program_names(hass: HomeAssistant) -> dict[str, str]:
    """Return, by key, the name of every known program.

    Each is in the language of Home Assistant, or in English where that
    language has none.
    """
    texts = await async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )
    prefix = f"component.{DOMAIN}.selector.{TRANSLATION_KEY}.options."
    return {
        known.key: texts.get(prefix + known.key, known.name)
        for model in KNOWN_MODELS
        for known in model.programs
    }


async def async_known_programs_to_add(
    hass: HomeAssistant, model: KnownModel, saved: Iterable[Program]
) -> dict[str, Program]:
    """Return, by key, the programs of a model that are not saved yet.

    Each comes under its name in the language of Home Assistant. A program is
    left out when the same program
    of the machine is saved already, whatever its owner called it, and when its
    name is taken, as names tell programs apart in the selector.
    """
    saved = list(saved)
    numbers = {(program.program, program.program_code) for program in saved}
    names = {program.name.casefold() for program in saved}
    known_names = await async_known_program_names(hass)
    to_add: dict[str, Program] = {}
    for known in model.programs:
        name = known_names[known.key]
        if (known.program, known.program_code) in numbers or name.casefold() in names:
            continue
        to_add[known.key] = Program(
            name=name,
            program=known.program,
            program_code=known.program_code,
            temperature=known.temperature,
            spin_speed=known.spin_speed,
            soil_level=known.soil_level,
            duration=known.duration,
        )
    return to_add


async def async_models_with_programs_to_add(
    hass: HomeAssistant, saved: Iterable[Program]
) -> dict[str, KnownModel]:
    """Return, by key, the models that still have a program to offer."""
    saved = list(saved)
    return {
        model.key: model
        for model in KNOWN_MODELS
        if await async_known_programs_to_add(hass, model, saved)
    }


def known_program_for(
    program: int | None, program_code: int | None
) -> tuple[KnownModel, KnownProgram] | None:
    """Return the known program with these numbers, and the model it is of.

    Without a code the number has to do: a finished machine reports code 0,
    and a program may be saved without one. None when no model has such a
    program, and when more than one program fits, as then there is no telling
    which it is.
    """
    if program is None:
        return None
    fitting = [
        (model, known)
        for model in KNOWN_MODELS
        for known in model.programs
        if known.program == program
        and (not program_code or known.program_code == program_code)
    ]
    return fitting[0] if len(fitting) == 1 else None

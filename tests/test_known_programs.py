"""Tests for the programs the integration already knows, model by model.

They were read from a real machine while its own app scheduled each one,
so these are the values that app starts them with. Numbers and codes belong to
a model, so a person first says which model theirs is.
"""

import re

from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.candy_hoover.const import MAX_SPIN_SPEED, MAX_TEMPERATURE
from custom_components.candy_hoover.known_programs import (
    KNOWN_MODELS,
    known_program_for,
)

from . import ALL_IN_ONE
from .test_options_flow import go, open_menu, set_up, submit

STEP = "add_known_programs"
PROGRAMS_STEP = "add_known_programs_of_model"
# The only model there is so far.
MODEL = KNOWN_MODELS[0]


def saved(name, program, program_code, temperature, spin_speed, soil_level, duration):
    return {
        "name": name,
        "program": program,
        "program_code": program_code,
        "temperature": temperature,
        "spin_speed": spin_speed,
        "soil_level": soil_level,
        "duration": duration,
    }


TOTAL_CARE = saved("Total Care", 10, 18, 30, 1000, None, 120)
ECO_20 = saved("Eco 20 °C", 1, 11, 20, 1000, 2, 127)
DELICATES = saved("Delicates", 2, 4, 30, 400, None, 56)
RINSE = saved("Rinse", 3, 35, 0, 1000, None, 28)
DRAIN_SPIN = saved("Drain + Spin", 4, 129, 0, 1000, None, 10)
RAPID_30 = saved("Rapid 30 min", 13, 71, 30, 1000, None, 30)
WOOL = saved("Wool", 6, 5, 30, 800, None, 48)
WHITES = saved("Whites", 7, 65, 60, 1000, 3, 174)
ECO_COTTONS = saved("Eco Cottons", 8, 2, 40, 1400, 3, 316)
ALL_IN_ONE_59 = saved("All in one 59 min", 11, 135, 40, 1000, None, 59)
RAPID_44 = saved("Rapid 44 min", 12, 103, 40, 1000, None, 44)
RAPID_14 = saved("Rapid 14 min", 14, 39, 30, 1000, None, 14)
HYGIENE_60 = saved("Hygiene 60 °C", 16, 161, 60, 1000, None, 174)
BABY_CLOTHES = saved("Baby Clothes", 17, 43, 60, 1000, 2, 136)
JEANS = saved("Jeans", 18, 8, 40, 1000, None, 50)
# It has the code of Eco 20 °C: only the number and the code together tell a
# program apart.
INTENSIVE_40 = saved("Intensive 40 °C", 19, 11, 40, 1000, 2, 127)
SYNTHETICS = saved("Synthetics and Coloureds", 5, 3, 40, 1000, 3, 117)
EVERY = [
    TOTAL_CARE,
    ECO_20,
    DELICATES,
    RINSE,
    DRAIN_SPIN,
    RAPID_30,
    WOOL,
    WHITES,
    ECO_COTTONS,
    ALL_IN_ONE_59,
    RAPID_44,
    RAPID_14,
    HYGIENE_60,
    BABY_CLOTHES,
    JEANS,
    INTENSIVE_40,
    SYNTHETICS,
]
EVERY_KEY = [
    "total_care",
    "eco_20",
    "delicates",
    "rinse",
    "drain_spin",
    "rapid_30",
    "wool",
    "whites",
    "eco_cottons",
    "all_in_one_59",
    "rapid_44",
    "rapid_14",
    "hygiene_60",
    "baby_clothes",
    "jeans",
    "intensive_40",
    "synthetics_coloureds",
]


def offered(form):
    (field,) = form["data_schema"].schema.values()
    return field.config["options"]


async def programs_of(hass, entry, model=MODEL.key):
    """Open the list of known programs of a model."""
    form = await submit(hass, await go(hass, entry, STEP), model=model)
    assert (form["type"], form["step_id"]) == (FlowResultType.FORM, PROGRAMS_STEP)
    return form


async def test_form_first_asks_for_the_model(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock)
    form = await go(hass, entry, STEP)
    assert [str(key) for key in form["data_schema"].schema] == ["model"]
    # Models go by the name printed on the machine, the same in every language.
    assert offered(form) == [
        {"value": model.key, "label": model.name} for model in KNOWN_MODELS
    ]


async def test_form_then_offers_the_programs_of_that_model_by_translated_name(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    form = await programs_of(hass, entry)
    assert form["description_placeholders"] == {"model": MODEL.name}
    (field,) = form["data_schema"].schema.values()
    assert [str(key) for key in form["data_schema"].schema] == ["programs"]
    assert field.config["options"] == EVERY_KEY
    assert field.config["multiple"] is True
    assert field.config["translation_key"] == "known_program"


async def test_adding_them_all_saves_what_the_machine_reported(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock)
    await submit(hass, await programs_of(hass, entry), programs=EVERY_KEY)
    assert entry.options == {"programs": EVERY}


async def test_chosen_ones_go_after_the_saved_ones_in_the_order_of_the_list(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock, ALL_IN_ONE)
    await submit(hass, await programs_of(hass, entry), programs=["rinse", "eco_20"])
    assert entry.options == {"programs": [ALL_IN_ONE, ECO_20, RINSE]}


async def test_names_are_saved_in_the_language_of_home_assistant(
    hass, aioclient_mock
):
    hass.config.language = "pt"
    entry = await set_up(hass, aioclient_mock)
    await submit(
        hass,
        await programs_of(hass, entry),
        programs=[
            "delicates",
            "rinse",
            "drain_spin",
            "rapid_30",
            "wool",
            "whites",
            "eco_cottons",
            "all_in_one_59",
            "rapid_44",
            "rapid_14",
            "hygiene_60",
            "baby_clothes",
            "jeans",
            "intensive_40",
            "synthetics_coloureds",
        ],
    )
    assert [program["name"] for program in entry.options["programs"]] == [
        "Delicados",
        "Enxaguamento",
        "Descarga + Centrifugação",
        "Rápido 30 min.",
        "Lã",
        "Brancos",
        "Eco Algodões",
        "All in one 59 min.",
        "Rápido 44 min.",
        "Rápido 14 min.",
        "Higiénica 60 °C",
        "Roupa de Bebé",
        "Jeans",
        "Intensiva 40 °C",
        "Sintéticos e coloridos",
    ]
    # Only the name changes with the language.
    assert entry.options["programs"][0] == DELICATES | {"name": "Delicados"}


async def test_names_fall_back_to_english_in_a_language_without_them(
    hass, aioclient_mock
):
    hass.config.language = "de"
    entry = await set_up(hass, aioclient_mock)
    await submit(hass, await programs_of(hass, entry), programs=["rinse"])
    assert entry.options == {"programs": [RINSE]}


@pytest.mark.parametrize(
    "already_saved",
    [
        # The same program of the machine, under a name of the owner's.
        ECO_20 | {"name": "Everyday", "temperature": 40},
        # Another program that took the name: two may not share one.
        ALL_IN_ONE | {"name": "eco 20 °c", "program": 20, "program_code": 200},
    ],
)
async def test_a_program_that_is_already_saved_is_not_offered(
    hass, aioclient_mock, already_saved
):
    entry = await set_up(hass, aioclient_mock, already_saved)
    assert offered(await programs_of(hass, entry)) == [
        "total_care",
        "delicates",
        "rinse",
        "drain_spin",
        "rapid_30",
        "wool",
        "whites",
        "eco_cottons",
        "all_in_one_59",
        "rapid_44",
        "rapid_14",
        "hygiene_60",
        "baby_clothes",
        "jeans",
        "intensive_40",
        "synthetics_coloureds",
    ]


async def test_menu_stops_offering_them_once_all_are_saved(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, *EVERY)
    assert (await open_menu(hass, entry))["menu_options"] == [
        "add_program",
        "edit_program",
        "remove_program",
    ]


def test_models_go_by_what_is_printed_on_the_machine():
    assert [(model.key, model.name) for model in KNOWN_MODELS] == [
        ("hoover_axi_10_kg_auto_dosing", "Hoover AXI 10 kg with auto dosing")
    ]


def test_known_programs_can_be_told_apart_and_saved():
    assert len({model.key for model in KNOWN_MODELS}) == len(KNOWN_MODELS)
    assert [program.key for program in MODEL.programs] == EVERY_KEY
    for model in KNOWN_MODELS:
        assert re.fullmatch(r"[a-z0-9_]+", model.key), model.key
        programs = model.programs
        assert len({program.key for program in programs}) == len(programs)
        numbers = {(program.program, program.program_code) for program in programs}
        assert len(numbers) == len(programs), model.key
        for program in programs:
            assert re.fullmatch(r"[a-z0-9_]+", program.key), program.key
            assert 0 <= program.temperature <= MAX_TEMPERATURE, program.key
            assert 0 <= program.spin_speed <= MAX_SPIN_SPEED, program.key
            assert program.spin_speed % 100 == 0, program.key


def test_a_program_of_the_machine_is_recognised_by_its_number_and_code():
    model, program = known_program_for(2, 4)
    assert (model.key, program.key) == (MODEL.key, "delicates")
    assert program.load_capacity == 2.5


@pytest.mark.parametrize(
    ("program", "program_code"),
    # The number of one program with the code of another, numbers no model
    # has, and a machine that reports nothing.
    [(2, 5), (99, 4), (99, None), (None, None), (None, 4)],
)
def test_other_numbers_are_no_known_program(program, program_code):
    assert known_program_for(program, program_code) is None


@pytest.mark.parametrize("program_code", [None, 0])
def test_without_a_code_the_number_is_enough_while_one_program_has_it(program_code):
    # A finished machine reports code 0, and a program may be saved without one.
    model, program = known_program_for(13, program_code)
    assert (model.key, program.key) == (MODEL.key, "rapid_30")


def test_the_load_is_left_out_where_the_app_contradicts_itself():
    capacities = {program.key: program.load_capacity for program in MODEL.programs}
    assert capacities == {
        "total_care": 5,
        "eco_20": 10,
        "delicates": 2.5,
        "rinse": 10,
        "drain_spin": 10,
        "rapid_30": 2.5,
        "wool": None,
        "whites": 10,
        "eco_cottons": 10,
        "all_in_one_59": 10,
        "rapid_44": None,
        "rapid_14": None,
        "hygiene_60": 6.5,
        "baby_clothes": 6.5,
        "jeans": None,
        "intensive_40": 6.5,
        "synthetics_coloureds": 5,
    }


def test_programs_that_share_a_code_are_told_apart_by_their_number():
    assert known_program_for(1, 11)[1].key == "eco_20"
    assert known_program_for(19, 11)[1].key == "intensive_40"

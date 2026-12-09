"""Tests for the options flow, which keeps the programs of a washing machine."""

import aiohttp
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.candy_hoover import config_flow  # noqa: F401  registers the flow
from custom_components.candy_hoover.api.const import ApplianceType

from . import (
    ALL_IN_ONE,
    DRYING,
    READ0,
    load_fixture,
    make_entry,
    setup_entry,
    washing_machine,
)

NUMBERS = ("program", "program_code", "temperature", "spin_speed", "duration")


async def set_up(hass, aioclient_mock, *programs):
    aioclient_mock.get(READ0, text=washing_machine())
    entry = make_entry(options={"programs": list(programs)} if programs else None)
    await setup_entry(hass, entry)
    return entry


async def open_menu(hass, entry):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert (result["type"], result["step_id"]) == (FlowResultType.MENU, "init")
    return result


async def go(hass, entry, step):
    menu = await open_menu(hass, entry)
    result = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": step}
    )
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, step)
    return result


async def submit(hass, form, **data):
    # A form does not send the fields that were left empty.
    filled = {key: value for key, value in data.items() if value is not None}
    result = await hass.config_entries.options.async_configure(form["flow_id"], filled)
    await hass.async_block_till_done()
    return result


def suggested(form):
    return {
        str(key): (key.description or {}).get("suggested_value")
        for key in form["data_schema"].schema
    }


async def test_menu_only_offers_adding_while_there_are_no_programs(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    assert (await open_menu(hass, entry))["menu_options"] == [
        "add_program",
        "add_known_programs",
    ]


async def test_menu_offers_changing_and_removing_once_there_are_programs(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock, ALL_IN_ONE)
    assert (await open_menu(hass, entry))["menu_options"] == [
        "add_program",
        "add_known_programs",
        "edit_program",
        "remove_program",
    ]


async def test_add_form_shows_the_program_selected_on_the_machine_right_now(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    # The dial was turned after the last poll: the form must not show old values.
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        READ0,
        text=washing_machine(Pr="13", PrCode="71", Temp="0", SpinSp="0", MachMd="1"),
    )
    form = await go(hass, entry, "add_program")
    assert suggested(form) == DRYING | {"name": None}


async def test_add_program(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock)
    form = await go(hass, entry, "add_program")
    assert suggested(form) == ALL_IN_ONE | {"name": None}
    # Number fields of a form come back as floats.
    result = await submit(
        hass,
        form,
        name=" All in one 59' ",
        program=11.0,
        program_code=135.0,
        temperature=40.0,
        spin_speed=800.0,
        duration=23.0,
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options == {"programs": [ALL_IN_ONE]}
    assert all(type(entry.options["programs"][0][key]) is int for key in NUMBERS)


async def test_programs_keep_the_order_they_were_added_in(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, ALL_IN_ONE)
    await submit(hass, await go(hass, entry, "add_program"), **DRYING)
    assert entry.options == {"programs": [ALL_IN_ONE, DRYING]}


async def test_add_program_without_a_code(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock)
    form = await go(hass, entry, "add_program")
    await submit(hass, form, name="Rapid 30'", program=5, temperature=30, spin_speed=1000)
    assert entry.options == {
        "programs": [
            {
                "name": "Rapid 30'",
                "program": 5,
                "program_code": None,
                "temperature": 30,
                "spin_speed": 1000,
                "soil_level": None,
                "duration": None,
            }
        ]
    }


@pytest.mark.parametrize(
    ("changes", "errors"),
    [
        ({"name": "  all in ONE 59' "}, {"name": "name_exists"}),
        ({"name": "   "}, {"name": "name_required"}),
        ({"spin_speed": 850}, {"spin_speed": "spin_speed_step"}),
    ],
)
async def test_add_rejects_what_cannot_be_saved(hass, aioclient_mock, changes, errors):
    entry = await set_up(hass, aioclient_mock, ALL_IN_ONE)
    form = await go(hass, entry, "add_program")
    result = await submit(hass, form, **(DRYING | changes))
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "add_program")
    assert result["errors"] == errors
    # What was typed stays in the form.
    assert suggested(result)["program"] == 13
    assert entry.options == {"programs": [ALL_IN_ONE]}


@pytest.mark.parametrize("changes", [{"temperature": 91}, {"spin_speed": 1700}])
async def test_add_rejects_values_out_of_range(hass, aioclient_mock, changes):
    entry = await set_up(hass, aioclient_mock)
    form = await go(hass, entry, "add_program")
    with pytest.raises(Exception, match="(?i)schema|invalid|value"):
        await submit(hass, form, **(DRYING | changes))
    assert entry.options == {}


async def test_add_form_is_empty_while_the_machine_is_off(hass, aioclient_mock):
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    entry = make_entry()
    await setup_entry(hass, entry)
    form = await go(hass, entry, "add_program")
    assert set(suggested(form).values()) == {None}
    await submit(hass, form, **DRYING)
    assert entry.options == {"programs": [DRYING]}


async def test_edit_program(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, ALL_IN_ONE, DRYING)
    pick = await go(hass, entry, "edit_program")
    form = await submit(hass, pick, selected="Low dry heat")
    assert (form["type"], form["step_id"]) == (
        FlowResultType.FORM,
        "edit_program_details",
    )
    # The saved values, not those of the program selected on the machine.
    assert suggested(form) == DRYING
    changed = DRYING | {"name": "Drying", "program_code": 72}
    result = await submit(hass, form, **changed)
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options == {"programs": [ALL_IN_ONE, changed]}


async def test_edit_can_keep_the_name(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, ALL_IN_ONE, DRYING)
    form = await submit(
        hass, await go(hass, entry, "edit_program"), selected="All in one 59'"
    )
    changed = ALL_IN_ONE | {"temperature": 30}
    await submit(hass, form, **changed)
    assert entry.options == {"programs": [changed, DRYING]}


async def test_edit_rejects_the_name_of_another_program(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, ALL_IN_ONE, DRYING)
    form = await submit(
        hass, await go(hass, entry, "edit_program"), selected="All in one 59'"
    )
    result = await submit(hass, form, **(ALL_IN_ONE | {"name": "low dry heat"}))
    assert (result["step_id"], result["errors"]) == (
        "edit_program_details",
        {"name": "name_exists"},
    )
    assert entry.options == {"programs": [ALL_IN_ONE, DRYING]}


async def test_remove_programs(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, ALL_IN_ONE, DRYING)
    form = await go(hass, entry, "remove_program")
    result = await submit(hass, form, programs=["All in one 59'"])
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options == {"programs": [DRYING]}


async def test_only_washing_machines_have_options(hass, aioclient_mock):
    washer = await set_up(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ0, text=load_fixture("dishwasher.json"))
    dishwasher = make_entry(ApplianceType.DISHWASHER)
    assert (washer.supports_options, dishwasher.supports_options) == (True, False)


async def test_add_form_takes_the_soil_level_and_the_duration_from_the_machine(
    hass, aioclient_mock
):
    # Seen on a real machine: sent no soil level, it runs a shorter wash than
    # the one its own app starts. So the level is saved with the program.
    entry = await set_up(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        READ0,
        text=washing_machine(
            Pr="1", PrCode="11", Temp="20", SpinSp="10", SLevel="2", RemTime="7620"
        ),
    )
    form = await go(hass, entry, "add_program")
    eco = {
        "name": "Eco 20 °C",
        "program": 1,
        "program_code": 11,
        "temperature": 20,
        "spin_speed": 1000,
        "soil_level": 2,
        "duration": 127,
    }
    assert suggested(form) == eco | {"name": None}
    await submit(hass, form, **(eco | {"soil_level": 2.0, "duration": 127.0}))
    assert entry.options == {"programs": [eco]}
    assert type(entry.options["programs"][0]["soil_level"]) is int


async def test_programs_saved_before_these_fields_existed_still_load(
    hass, aioclient_mock
):
    old = {k: v for k, v in ALL_IN_ONE.items() if k not in ("soil_level", "duration")}
    entry = await set_up(hass, aioclient_mock, old)
    form = await submit(
        hass, await go(hass, entry, "edit_program"), selected="All in one 59'"
    )
    assert suggested(form) == old | {"soil_level": None, "duration": None}

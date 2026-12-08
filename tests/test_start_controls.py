"""Tests for choosing a saved program in Home Assistant and starting it."""

import aiohttp
from homeassistant.core import State
import pytest
from pytest_homeassistant_custom_component.common import (
    mock_restore_cache_with_extra_data,
)

from custom_components.candy_hoover.api.const import ApplianceType

from . import (
    ALL_IN_ONE,
    DRYING,
    READ0,
    WRITE,
    entity_id_of,
    load_fixture,
    make_entry,
    setup_entry,
    state_of,
    washing_machine,
)

RAPID = {
    "name": "Rapid 30'",
    "program": 5,
    "program_code": None,
    "temperature": 30,
    "spin_speed": 1000,
}
PROGRAMS = (ALL_IN_ONE, DRYING, RAPID)


async def set_up(hass, aioclient_mock, programs=PROGRAMS, **changes):
    """Set up an idle washing machine with some saved programs."""
    aioclient_mock.get(READ0, text=washing_machine(**({"MachMd": "1"} | changes)))
    aioclient_mock.get(WRITE, text="")
    entry = make_entry(options={"programs": list(programs)})
    await setup_entry(hass, entry)
    return entry


async def choose(hass, entry, name):
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id_of(hass, entry, "select", "program"), "option": name},
        blocking=True,
    )


async def set_number(hass, entry, key, value):
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": entity_id_of(hass, entry, "number", key), "value": value},
        blocking=True,
    )


async def press_start(hass, entry):
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": entity_id_of(hass, entry, "button", "start")},
        blocking=True,
    )
    await hass.async_block_till_done()


def number(hass, entry, key):
    return float(state_of(hass, entry, "number", key).state)


def settings(hass, entry):
    return tuple(
        number(hass, entry, key) for key in ("temperature", "spin_speed", "start_delay")
    )


def writes(aioclient_mock):
    return [
        str(c[1]).split("Write=1&", 1)[1]
        for c in aioclient_mock.mock_calls
        if "http-write" in str(c[1])
    ]


async def test_select_lists_the_saved_programs_and_starts_with_none(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    state = state_of(hass, entry, "select", "program")
    assert state.state == "unknown"
    assert state.attributes["options"] == ["All in one 59'", "Low dry heat", "Rapid 30'"]
    assert settings(hass, entry) == (0, 0, 0)


async def test_choosing_a_program_sets_its_temperature_and_spin_speed(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    await choose(hass, entry, "All in one 59'")
    assert state_of(hass, entry, "select", "program").state == "All in one 59'"
    assert settings(hass, entry) == (40, 800, 0)


async def test_settings_can_be_changed_until_another_program_is_chosen(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    await choose(hass, entry, "All in one 59'")
    await set_number(hass, entry, "temperature", 30)
    await set_number(hass, entry, "spin_speed", 1000)
    await set_number(hass, entry, "start_delay", 90)
    assert settings(hass, entry) == (30, 1000, 90)
    await choose(hass, entry, "Rapid 30'")
    # The delay is not a property of the program, so it stays.
    assert settings(hass, entry) == (30, 1000, 90)
    await choose(hass, entry, "Low dry heat")
    assert settings(hass, entry) == (0, 0, 90)


async def test_spin_speed_and_delay_keep_to_the_steps_the_machine_takes(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    await set_number(hass, entry, "spin_speed", 1040)
    await set_number(hass, entry, "start_delay", 100)
    assert settings(hass, entry) == (0, 1000, 90)


async def test_start_sends_the_chosen_program_with_the_settings(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock)
    await choose(hass, entry, "All in one 59'")
    await set_number(hass, entry, "temperature", 30)
    await set_number(hass, entry, "spin_speed", 1000)
    await set_number(hass, entry, "start_delay", 60)
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [
        "StSt=1&DelVl=2&PrNm=11&PrCode=135&TmpTgt=30&SpdTgt=10"
    ]
    # The status is read again after the command.
    assert str(aioclient_mock.mock_calls[-1][1]) == READ0


@pytest.mark.parametrize(
    ("name", "query"),
    [
        ("Low dry heat", "StSt=1&DelVl=0&PrNm=13&PrCode=71&TmpTgt=0&SpdTgt=0"),
        ("Rapid 30'", "StSt=1&DelVl=0&PrNm=5&TmpTgt=30&SpdTgt=10"),
    ],
)
async def test_start_right_away_with_the_values_of_the_program(
    hass, aioclient_mock, name, query
):
    entry = await set_up(hass, aioclient_mock)
    await choose(hass, entry, name)
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [query]


async def test_start_needs_a_program(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock)
    assert state_of(hass, entry, "button", "start").state == "unavailable"
    await press_start(hass, entry)
    assert writes(aioclient_mock) == []
    await choose(hass, entry, "Rapid 30'")
    assert state_of(hass, entry, "button", "start").state != "unavailable"


@pytest.mark.parametrize(
    "changes",
    [
        {"MachMd": "2"},
        {"MachMd": "3"},
        {"MachMd": "5"},
        {"MachMd": "7"},
        {"WiFiStatus": "0"},
    ],
)
async def test_start_is_unavailable_unless_the_machine_is_idle_and_listening(
    hass, aioclient_mock, changes
):
    entry = await set_up(hass, aioclient_mock, **changes)
    await choose(hass, entry, "Rapid 30'")
    assert state_of(hass, entry, "button", "start").state == "unavailable"
    await press_start(hass, entry)
    assert writes(aioclient_mock) == []


def remembered(select="Low dry heat"):
    def stored(value, low, high, step, unit):
        return {
            "native_value": value,
            "native_min_value": low,
            "native_max_value": high,
            "native_step": step,
            "native_unit_of_measurement": unit,
        }

    return [
        (State("select.washing_machine_program", select), {}),
        (
            State("number.washing_machine_temperature", "30"),
            stored(30, 0, 90, 5, "°C"),
        ),
        (
            State("number.washing_machine_spin_speed", "600"),
            stored(600, 0, 1600, 100, "rpm"),
        ),
        (
            State("number.washing_machine_start_delay", "120"),
            stored(120, 0, 1440, 30, "min"),
        ),
    ]


async def test_choices_survive_a_restart(hass, aioclient_mock):
    mock_restore_cache_with_extra_data(hass, remembered())
    entry = await set_up(hass, aioclient_mock)
    assert state_of(hass, entry, "select", "program").state == "Low dry heat"
    # What was set by hand, not the values the program was saved with.
    assert settings(hass, entry) == (30, 600, 120)
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [
        "StSt=1&DelVl=4&PrNm=13&PrCode=71&TmpTgt=30&SpdTgt=6"
    ]


async def test_a_program_that_was_removed_is_no_longer_chosen(hass, aioclient_mock):
    mock_restore_cache_with_extra_data(hass, remembered("Wool"))
    entry = await set_up(hass, aioclient_mock)
    assert state_of(hass, entry, "select", "program").state == "unknown"
    assert state_of(hass, entry, "button", "start").state == "unavailable"


async def test_choices_can_be_made_while_the_machine_is_off(hass, aioclient_mock):
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    entry = make_entry(options={"programs": list(PROGRAMS)})
    await setup_entry(hass, entry)
    await choose(hass, entry, "All in one 59'")
    assert state_of(hass, entry, "select", "program").state == "All in one 59'"
    assert settings(hass, entry) == (40, 800, 0)
    assert state_of(hass, entry, "button", "start").state == "unavailable"


async def test_saving_a_program_adds_it_to_the_select_and_keeps_the_choice(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock, programs=(ALL_IN_ONE,))
    await choose(hass, entry, "All in one 59'")
    await set_number(hass, entry, "temperature", 30)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    form = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "add_program"}
    )
    await hass.config_entries.options.async_configure(form["flow_id"], DRYING)
    await hass.async_block_till_done()
    state = state_of(hass, entry, "select", "program")
    assert state.attributes["options"] == ["All in one 59'", "Low dry heat"]
    assert state.state == "All in one 59'"
    assert number(hass, entry, "temperature") == 30


async def test_no_start_controls_for_other_appliances(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=load_fixture("dishwasher.json"))
    entry = make_entry(ApplianceType.DISHWASHER)
    await setup_entry(hass, entry)
    assert entity_id_of(hass, entry, "select", "program") is None
    assert entity_id_of(hass, entry, "number", "temperature") is None
    assert entity_id_of(hass, entry, "button", "start") is None

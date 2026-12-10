"""Tests for the sensor that counts the cycles seen to finish."""

from homeassistant.core import State
from pytest_homeassistant_custom_component.common import (
    mock_restore_cache_with_extra_data,
)

from . import ALL_IN_ONE, READ0, make_entry, setup_entry, state_of, washing_machine

# The sample machine runs program 11 with code 135, at 40 °C and 800 rpm.
SAMPLE = {"program": 11, "program_code": 135, "recipe": None}
RAPID = {"Pr": "14", "PrCode": "39"}
KEEP_FRESH = {"Pr": "15", "PrCode": "41", "Temp": "0", "SpinSp": "0"}


async def machine(hass, aioclient_mock, programs=(), **changes):
    aioclient_mock.get(READ0, text=washing_machine(**changes))
    entry = make_entry(options={"programs": list(programs)} if programs else None)
    await setup_entry(hass, entry)
    return entry


async def poll(hass, aioclient_mock, entry, **changes):
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ0, text=washing_machine(**changes))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    return cycles(hass, entry)


def cycles(hass, entry):
    state = state_of(hass, entry, "sensor", "cycles")
    return int(state.state), state.attributes["programs"]


async def test_no_cycle_before_one_is_seen_to_finish(hass, aioclient_mock):
    entry = await machine(hass, aioclient_mock, MachMd="1")
    assert cycles(hass, entry) == (0, [])
    state = state_of(hass, entry, "sensor", "cycles")
    assert state.attributes["state_class"] == "total_increasing"
    assert state.attributes["since"]


async def test_a_program_seen_to_finish_is_a_cycle(hass, aioclient_mock):
    entry = await machine(hass, aioclient_mock, [ALL_IN_ONE], MachMd="2")
    assert cycles(hass, entry) == (0, [])
    # Seen on a real machine: once finished it reports code 0.
    assert await poll(hass, aioclient_mock, entry, MachMd="7", PrCode="0") == (
        1,
        [SAMPLE | {"name": "All in one 59'", "cycles": 1}],
    )
    # It stays finished until the door is opened: still one cycle.
    assert (await poll(hass, aioclient_mock, entry, MachMd="7", PrCode="0"))[0] == 1


async def test_a_program_finished_from_a_pause_is_a_cycle(hass, aioclient_mock):
    entry = await machine(hass, aioclient_mock, MachMd="2")
    await poll(hass, aioclient_mock, entry, MachMd="3")
    assert (await poll(hass, aioclient_mock, entry, MachMd="7"))[0] == 1


async def test_a_reading_that_failed_in_between_loses_no_cycle(hass, aioclient_mock):
    entry = await machine(hass, aioclient_mock, MachMd="2")
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ0, exc=TimeoutError)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert (await poll(hass, aioclient_mock, entry, MachMd="7"))[0] == 1


async def test_a_program_stopped_is_no_cycle(hass, aioclient_mock):
    entry = await machine(hass, aioclient_mock, MachMd="2")
    assert await poll(hass, aioclient_mock, entry, MachMd="1") == (0, [])
    assert await poll(hass, aioclient_mock, entry, MachMd="7") == (0, [])


async def test_a_machine_found_finished_is_no_cycle(hass, aioclient_mock):
    entry = await machine(hass, aioclient_mock, MachMd="7")
    assert cycles(hass, entry) == (0, [])


async def test_keep_fresh_is_no_cycle(hass, aioclient_mock):
    entry = await machine(hass, aioclient_mock, MachMd="2", **KEEP_FRESH)
    assert await poll(hass, aioclient_mock, entry, MachMd="7", **KEEP_FRESH) == (0, [])


async def test_cycles_are_counted_by_program_most_used_first(hass, aioclient_mock):
    entry = await machine(hass, aioclient_mock, MachMd="2")
    await poll(hass, aioclient_mock, entry, MachMd="7")
    for _ in range(2):
        await poll(hass, aioclient_mock, entry, MachMd="2", **RAPID)
        total, programs = await poll(hass, aioclient_mock, entry, MachMd="7", **RAPID)
    assert total == 3
    assert [(p["program"], p["program_code"], p["cycles"]) for p in programs] == [
        (14, 39, 2),
        (11, 135, 1),
    ]


async def test_a_recipe_of_the_app_is_counted_as_itself(hass, aioclient_mock):
    # The numbers the machine reports then are those of the program before it.
    entry = await machine(hass, aioclient_mock, MachMd="2", RecipeId="D_4")
    assert await poll(hass, aioclient_mock, entry, MachMd="7", RecipeId="D_4") == (
        1,
        [{"program": None, "program_code": None, "recipe": "D_4", "name": None, "cycles": 1}],
    )


def remembered(**stored):
    return [(State("sensor.washing_machine_cycles", "4"), stored)]


COUNTED = [SAMPLE | {"name": "All in one 59'", "cycles": 4}]


async def test_cycles_survive_a_restart(hass, aioclient_mock):
    mock_restore_cache_with_extra_data(
        hass, remembered(since="2026-12-01T10:00:00+00:00", programs=COUNTED, running=None)
    )
    entry = await machine(hass, aioclient_mock, MachMd="1")
    assert cycles(hass, entry) == (4, COUNTED)
    state = state_of(hass, entry, "sensor", "cycles")
    assert state.attributes["since"] == "2026-12-01T10:00:00+00:00"
    await poll(hass, aioclient_mock, entry, MachMd="2")
    assert (await poll(hass, aioclient_mock, entry, MachMd="7"))[0] == 5


async def test_a_program_that_finished_during_a_restart_is_a_cycle(
    hass, aioclient_mock
):
    mock_restore_cache_with_extra_data(
        hass,
        remembered(
            since="2026-12-01T10:00:00+00:00",
            programs=COUNTED,
            running=SAMPLE | {"name": "All in one 59'"},
        ),
    )
    entry = await machine(hass, aioclient_mock, MachMd="7", PrCode="0")
    assert cycles(hass, entry)[0] == 5


async def test_cycles_show_while_the_machine_is_off(hass, aioclient_mock):
    mock_restore_cache_with_extra_data(
        hass, remembered(since="2026-12-01T10:00:00+00:00", programs=COUNTED, running=None)
    )
    aioclient_mock.get(READ0, exc=TimeoutError)
    entry = make_entry()
    await setup_entry(hass, entry)
    assert cycles(hass, entry) == (4, COUNTED)

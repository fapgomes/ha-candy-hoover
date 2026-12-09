"""Tests for the sensors."""

import json

import pytest

from homeassistant.const import EntityCategory
from homeassistant.helpers import entity_registry as er

from custom_components.candy_hoover.api.const import ApplianceType

from . import (
    ALL_IN_ONE,
    READ0,
    entity_id_of,
    load_fixture,
    make_entry,
    setup_entry,
    state_of,
    washing_machine,
)

WM = load_fixture("washing_machine.json")


async def test_washing_machine_sensors(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "sensor", "state").state == "running"
    assert state_of(hass, entry, "sensor", "phase").state == "rinse"
    remaining = state_of(hass, entry, "sensor", "remaining_time")
    assert (remaining.state, remaining.attributes["unit_of_measurement"]) == ("23", "min")


async def test_keep_fresh_shows_as_its_own_state(hass, aioclient_mock):
    doc = json.loads(WM)
    doc["statusLavatrice"].update(
        {"MachMd": "2", "Pr": "15", "PrCode": "41", "PrPh": "4", "Temp": "0"}
        | {"SpinSp": "0", "RemTime": "60", "DelVal": "28"}
    )
    aioclient_mock.get(READ0, text=json.dumps(doc))
    entry = make_entry()
    await setup_entry(hass, entry)
    state = state_of(hass, entry, "sensor", "state")
    assert state.state == "keep_fresh"
    assert "keep_fresh" in state.attributes["options"]
    assert state_of(hass, entry, "sensor", "phase").state == "stopped"
    # The machine reports a minute left for as long as the function runs.
    assert state_of(hass, entry, "sensor", "remaining_time").state == "0"
    assert state_of(hass, entry, "sensor", "delayed_start").state == "0"


@pytest.mark.parametrize("changes", [{"MachMd": "1"}, {"MachMd": "7"}, {"MachMd": "5"}])
async def test_remaining_time_is_zero_when_not_running(hass, aioclient_mock, changes):
    doc = json.loads(WM)
    doc["statusLavatrice"].update(changes)
    aioclient_mock.get(READ0, text=json.dumps(doc))
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "sensor", "remaining_time").state == "0"


@pytest.mark.parametrize(
    ("appliance_type", "fixture", "expected"),
    [
        (ApplianceType.TUMBLE_DRYER, "tumble_dryer.json", "running"),
        (ApplianceType.OVEN, "oven.json", "heating"),
        (ApplianceType.DISHWASHER, "dishwasher.json", "wash"),
    ],
)
async def test_other_appliances_expose_only_the_state(
    hass, aioclient_mock, appliance_type, fixture, expected
):
    aioclient_mock.get(READ0, text=load_fixture(fixture))
    entry = make_entry(appliance_type)
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "sensor", "state").state == expected
    assert entity_id_of(hass, entry, "sensor", "phase") is None
    assert entity_id_of(hass, entry, "sensor", "temperature") is None


async def test_unknown_state_code_shows_unknown(hass, aioclient_mock):
    aioclient_mock.get(READ0, text='{"statusLavatrice": {"MachMd": "99"}}')
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "sensor", "state").state == "unknown"


async def test_remaining_time_is_kept_while_paused(hass, aioclient_mock):
    doc = json.loads(WM)
    doc["statusLavatrice"]["MachMd"] = "3"
    aioclient_mock.get(READ0, text=json.dumps(doc))
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "sensor", "state").state == "paused"
    assert state_of(hass, entry, "sensor", "remaining_time").state == "23"


PROGRAM_SENSORS = ("temperature", "spin_speed", "program", "program_code", "error_code")


async def test_washing_machine_program_values(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry()
    await setup_entry(hass, entry)

    def reading(key):
        state = state_of(hass, entry, "sensor", key)
        return state.state, state.attributes.get("unit_of_measurement")

    assert reading("temperature") == ("40", "°C")
    assert reading("spin_speed") == ("800", "rpm")
    assert reading("delayed_start") == ("0", "min")
    assert reading("program") == ("11", None)
    assert reading("error_code") == ("0", None)
    assert reading("program_code") == ("135", None)


async def test_temperature_is_named_after_its_device_class(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry()
    await setup_entry(hass, entry)
    state = state_of(hass, entry, "sensor", "temperature")
    assert state.attributes["friendly_name"] == f"{entry.title} Temperature"


async def test_error_code_is_a_diagnostic_sensor(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry()
    await setup_entry(hass, entry)
    registry = er.async_get(hass)
    entity_id = entity_id_of(hass, entry, "sensor", "error_code")
    assert registry.async_get(entity_id).entity_category is EntityCategory.DIAGNOSTIC
    entity_id = entity_id_of(hass, entry, "sensor", "program_code")
    assert registry.async_get(entity_id).entity_category is EntityCategory.DIAGNOSTIC
    for key in ("temperature", "spin_speed", "delayed_start", "program"):
        entity_id = entity_id_of(hass, entry, "sensor", key)
        assert registry.async_get(entity_id).entity_category is None


async def test_values_the_appliance_does_not_send_show_unknown(hass, aioclient_mock):
    aioclient_mock.get(READ0, text='{"statusLavatrice": {"MachMd": "1"}}')
    entry = make_entry()
    await setup_entry(hass, entry)
    for key in PROGRAM_SENSORS:
        assert state_of(hass, entry, "sensor", key).state == "unknown"


async def test_temperature_is_shown_without_decimals(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry()
    await setup_entry(hass, entry)
    entity_id = entity_id_of(hass, entry, "sensor", "temperature")
    options = er.async_get(hass).async_get(entity_id).options
    assert options["sensor"]["suggested_display_precision"] == 0


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"MachMd": "5", "DelVal": "60"}, "60"),
        ({"MachMd": "4", "DelVal": "90"}, "90"),
        # Seen on a real machine: while idle the field keeps counting down
        # after a delayed start was cancelled, and means nothing.
        ({"MachMd": "1", "DelVal": "89"}, "0"),
        ({"MachMd": "2", "DelVal": "8"}, "0"),
        ({"MachMd": "5"}, "0"),
    ],
)
async def test_delayed_start_only_counts_while_a_delay_is_set(
    hass, aioclient_mock, changes, expected
):
    doc = json.loads(WM)
    doc["statusLavatrice"].pop("DelVal")
    doc["statusLavatrice"].update(changes)
    aioclient_mock.get(READ0, text=json.dumps(doc))
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "sensor", "delayed_start").state == expected


async def program_name(hass, aioclient_mock, programs=(), **changes):
    """Return the program name sensor of a machine with some saved programs."""
    aioclient_mock.get(READ0, text=washing_machine(**changes))
    entry = make_entry(options={"programs": list(programs)})
    await setup_entry(hass, entry)
    return state_of(hass, entry, "sensor", "program_name")


async def test_program_is_named_as_its_owner_saved_it(hass, aioclient_mock):
    # The sample machine runs program 11 with code 135.
    state = await program_name(hass, aioclient_mock, programs=[ALL_IN_ONE])
    assert state.state == "All in one 59'"
    assert (state.attributes["known_program"], state.attributes["known_model"]) == (
        "all_in_one_59",
        "hoover_axi_10_kg_auto_dosing",
    )


@pytest.mark.parametrize(
    ("language", "name"),
    [("en", "All in one 59 min"), ("pt", "All in one 59 min."), ("de", "All in one 59 min")],
)
async def test_program_nobody_saved_takes_the_name_of_the_known_one(
    hass, aioclient_mock, language, name
):
    hass.config.language = language
    assert (await program_name(hass, aioclient_mock)).state == name


async def test_program_that_is_neither_saved_nor_known_has_no_name(
    hass, aioclient_mock
):
    state = await program_name(hass, aioclient_mock, programs=[ALL_IN_ONE], Pr="99")
    assert state.state == "unknown"
    assert (state.attributes["known_program"], state.attributes["known_model"]) == (
        None,
        None,
    )


HOTTER = ALL_IN_ONE | {"name": "Hotter", "temperature": 60}
SLOWER = ALL_IN_ONE | {"name": "Slower", "spin_speed": 400}


@pytest.mark.parametrize(
    ("programs", "changes", "name"),
    [
        # The sample machine is at 40 °C and 800 rpm, as All in one was saved.
        ([HOTTER, ALL_IN_ONE, SLOWER], {}, "All in one 59'"),
        ([HOTTER, ALL_IN_ONE, SLOWER], {"SpinSp": "4"}, "Slower"),
        # With values none was saved with, the first of them names the program.
        ([SLOWER, HOTTER], {"Temp": "20"}, "Slower"),
    ],
)
async def test_among_variants_the_one_with_the_values_of_the_machine_is_named(
    hass, aioclient_mock, programs, changes, name
):
    state = await program_name(hass, aioclient_mock, programs=programs, **changes)
    assert state.state == name


@pytest.mark.parametrize(
    ("programs", "number", "name"),
    [([ALL_IN_ONE], "11", "All in one 59'"), ([], "13", "Rapid 30 min")],
)
async def test_finished_program_is_named_by_its_number_alone(
    hass, aioclient_mock, programs, number, name
):
    # Seen on a real machine: once finished it reports code 0.
    state = await program_name(
        hass, aioclient_mock, programs=programs, MachMd="7", Pr=number, PrCode="0"
    )
    assert state.state == name


async def test_program_saved_without_a_code_is_named_by_its_number(
    hass, aioclient_mock
):
    by_number = ALL_IN_ONE | {"name": "By number", "program_code": None}
    state = await program_name(hass, aioclient_mock, programs=[by_number])
    assert state.state == "By number"


async def test_program_with_another_code_is_another_program(hass, aioclient_mock):
    state = await program_name(
        hass, aioclient_mock, programs=[ALL_IN_ONE], PrCode="136"
    )
    assert state.state == "unknown"

"""Tests for choosing a saved program in Home Assistant and starting it."""

from datetime import timedelta

import aiohttp
from homeassistant.core import State
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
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
    obedient_washing_machine,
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
    "soil_level": 2,
    "duration": None,
}
PROGRAMS = (ALL_IN_ONE, DRYING, RAPID)


async def set_up(hass, aioclient_mock, programs=PROGRAMS, **changes):
    """Set up an idle washing machine with some saved programs."""
    obedient_washing_machine(aioclient_mock, **({"MachMd": "1"} | changes))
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


def what_the_chosen_program_is(hass, entry):
    attributes = state_of(hass, entry, "select", "program").attributes
    return tuple(
        attributes[key]
        for key in ("known_program", "known_model", "load_capacity", "description")
    )


async def test_select_says_which_known_program_the_chosen_one_is(hass, aioclient_mock):
    unknown = RAPID | {"name": "Mine", "program": 99}
    entry = await set_up(hass, aioclient_mock, programs=(ALL_IN_ONE, unknown))
    # Saved under a name of its owner's, it is still that program of the
    # machine. The description is its key: the text is a translation.
    assert what_the_chosen_program_is(hass, entry) == (
        "all_in_one_59",
        "hoover_axi_10_kg_auto_dosing",
        10,
        "all_in_one_59",
    )
    # A number no model is known to have.
    await choose(hass, entry, "Mine")
    assert what_the_chosen_program_is(hass, entry) == (None, None, None, None)


async def test_select_knows_nothing_of_a_program_while_none_is_saved(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock, programs=())
    assert what_the_chosen_program_is(hass, entry) == (None, None, None, None)


async def test_select_lists_the_saved_programs_and_starts_on_the_first(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    state = state_of(hass, entry, "select", "program")
    assert state.attributes["options"] == ["All in one 59'", "Low dry heat", "Rapid 30'"]
    # A selector that says "unknown" looks broken, so one is always chosen,
    # with the temperature and the spin speed it was saved with.
    assert state.state == "All in one 59'"
    assert settings(hass, entry) == (40, 800, 0)


async def test_nothing_is_chosen_while_no_program_is_saved(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, programs=())
    state = state_of(hass, entry, "select", "program")
    assert (state.state, state.attributes["options"]) == ("unknown", [])
    assert state_of(hass, entry, "button", "start").state == "unavailable"
    await press_start(hass, entry)
    assert writes(aioclient_mock) == []


async def test_the_first_program_saved_is_chosen_with_its_values(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, programs=())
    await set_number(hass, entry, "start_delay", 1)
    menu = await hass.config_entries.options.async_init(entry.entry_id)
    form = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "add_program"}
    )
    await hass.config_entries.options.async_configure(
        form["flow_id"], {k: v for k, v in ALL_IN_ONE.items() if v is not None}
    )
    await hass.async_block_till_done()
    assert state_of(hass, entry, "select", "program").state == "All in one 59'"
    assert settings(hass, entry) == (40, 800, 1)


async def test_sliders_show_values_short_enough_not_to_be_cut(hass, aioclient_mock):
    # The device page cuts what does not fit beside a slider: "500 rpm" lost
    # its last letter. So the spin speed has its unit in the name instead, and
    # the delay counts in hours: "1.5 h" rather than "1h 30m".
    entry = await set_up(hass, aioclient_mock)
    for key in ("temperature", "spin_speed", "start_delay"):
        assert state_of(hass, entry, "number", key).attributes["mode"] == "slider"
    spin = state_of(hass, entry, "number", "spin_speed").attributes
    assert "unit_of_measurement" not in spin
    assert spin["friendly_name"] == "Washing machine Spin speed (rpm)"
    delay = state_of(hass, entry, "number", "start_delay").attributes
    assert "device_class" not in delay
    assert (delay["unit_of_measurement"], delay["step"], delay["max"]) == ("h", 0.5, 24)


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
    await set_number(hass, entry, "start_delay", 1.5)
    assert settings(hass, entry) == (30, 1000, 1.5)
    await choose(hass, entry, "Rapid 30'")
    # The delay is not a property of the program, so it stays.
    assert settings(hass, entry) == (30, 1000, 1.5)
    await choose(hass, entry, "Low dry heat")
    assert settings(hass, entry) == (0, 0, 1.5)


async def test_spin_speed_and_delay_keep_to_the_steps_the_machine_takes(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    await set_number(hass, entry, "spin_speed", 1040)
    await set_number(hass, entry, "start_delay", 1.7)
    assert settings(hass, entry) == (40, 1000, 1.5)


async def test_start_sends_the_chosen_program_with_the_settings(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock)
    await choose(hass, entry, "All in one 59'")
    await set_number(hass, entry, "temperature", 30)
    await set_number(hass, entry, "spin_speed", 1000)
    await set_number(hass, entry, "start_delay", 1)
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
        # Rapid was saved with a soil level, which goes along.
        ("Rapid 30'", "StSt=1&DelVl=0&PrNm=5&TmpTgt=30&SpdTgt=10&SLevTgt=2"),
    ],
)
async def test_start_right_away_with_the_values_of_the_program(
    hass, aioclient_mock, name, query
):
    entry = await set_up(hass, aioclient_mock)
    await choose(hass, entry, name)
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [query]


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


def remembered(program, **more):
    """What the selector stored before a restart, settings included."""
    return [
        (
            State("select.washing_machine_program", program),
            {"temperature": 30, "spin_speed": 600, "delay": 120} | more,
        )
    ]


async def test_choices_survive_a_restart(hass, aioclient_mock):
    mock_restore_cache_with_extra_data(hass, remembered("Low dry heat"))
    entry = await set_up(hass, aioclient_mock)
    assert state_of(hass, entry, "select", "program").state == "Low dry heat"
    # What was set by hand, not the values the program was saved with.
    assert settings(hass, entry) == (30, 600, 2)
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [
        "StSt=1&DelVl=4&PrNm=13&PrCode=71&TmpTgt=30&SpdTgt=6"
    ]


async def test_a_removed_program_gives_way_to_the_first_with_its_own_values(
    hass, aioclient_mock
):
    mock_restore_cache_with_extra_data(hass, remembered("Wool"))
    entry = await set_up(hass, aioclient_mock)
    assert state_of(hass, entry, "select", "program").state == "All in one 59'"
    # The temperature and the spin speed belonged to the program that is gone.
    assert settings(hass, entry) == (40, 800, 2)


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
    await hass.config_entries.options.async_configure(
        form["flow_id"], {k: v for k, v in DRYING.items() if v is not None}
    )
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


async def test_duration_sensor_shows_how_long_the_chosen_program_takes(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    duration = lambda: state_of(hass, entry, "sensor", "program_duration")
    assert (duration().state, duration().attributes["unit_of_measurement"]) == (
        "23",
        "min",
    )
    # Rapid was saved without one.
    await choose(hass, entry, "Rapid 30'")
    assert duration().state == "unknown"
    await choose(hass, entry, "Low dry heat")
    assert duration().state == "23"


async def test_no_duration_sensor_for_other_appliances(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=load_fixture("dishwasher.json"))
    entry = make_entry(ApplianceType.DISHWASHER)
    await setup_entry(hass, entry)
    assert entity_id_of(hass, entry, "sensor", "program_duration") is None


ECO = {
    "name": "Eco 20 °C",
    "program": 1,
    "program_code": 11,
    "temperature": 20,
    "spin_speed": 1000,
    "soil_level": 2,
    "duration": 127,
}


def soil_level(hass, entry):
    return state_of(hass, entry, "select", "soil_level")


async def choose_soil_level(hass, entry, option):
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id_of(hass, entry, "select", "soil_level"), "option": option},
        blocking=True,
    )


async def test_soil_level_is_the_one_of_the_chosen_program(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock)
    # All in one was saved without a soil level: it has none to choose.
    assert soil_level(hass, entry).state == "unavailable"
    await choose(hass, entry, "Rapid 30'")
    state = soil_level(hass, entry)
    assert (state.state, state.attributes["options"]) == (
        "normal",
        ["light", "normal", "heavy"],
    )


async def test_start_sends_the_soil_level_that_was_chosen(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock)
    await choose(hass, entry, "Rapid 30'")
    await choose_soil_level(hass, entry, "heavy")
    assert soil_level(hass, entry).state == "heavy"
    await press_start(hass, entry)
    assert writes(aioclient_mock) == ["StSt=1&DelVl=0&PrNm=5&TmpTgt=30&SpdTgt=10&SLevTgt=3"]
    # Choosing a program again brings back the level it was saved with.
    await choose(hass, entry, "All in one 59'")
    await choose(hass, entry, "Rapid 30'")
    assert soil_level(hass, entry).state == "normal"


async def test_a_program_saved_with_soil_level_0_has_none(hass, aioclient_mock):
    # 0 is what the machine reports for a program without soil levels.
    entry = await set_up(hass, aioclient_mock, programs=(RAPID | {"soil_level": 0},))
    assert soil_level(hass, entry).state == "unavailable"
    await press_start(hass, entry)
    assert writes(aioclient_mock) == ["StSt=1&DelVl=0&PrNm=5&TmpTgt=30&SpdTgt=10"]


async def test_duration_is_only_known_for_the_soil_level_it_was_read_with(
    hass, aioclient_mock
):
    # Seen on a real machine: the same program takes 127 minutes at one soil
    # level and 92 at another.
    entry = await set_up(hass, aioclient_mock, programs=(ECO,))
    duration = lambda: state_of(hass, entry, "sensor", "program_duration").state
    assert duration() == "127"
    await choose_soil_level(hass, entry, "light")
    assert duration() == "unknown"
    await choose_soil_level(hass, entry, "normal")
    assert duration() == "127"


async def test_soil_level_survives_a_restart(hass, aioclient_mock):
    mock_restore_cache_with_extra_data(hass, remembered("Rapid 30'", soil_level=3))
    entry = await set_up(hass, aioclient_mock)
    assert soil_level(hass, entry).state == "heavy"
    await press_start(hass, entry)
    assert writes(aioclient_mock) == ["StSt=1&DelVl=4&PrNm=5&TmpTgt=30&SpdTgt=6&SLevTgt=3"]


async def test_choices_stored_before_soil_levels_take_the_one_of_the_program(
    hass, aioclient_mock
):
    mock_restore_cache_with_extra_data(hass, remembered("Rapid 30'"))
    entry = await set_up(hass, aioclient_mock)
    assert soil_level(hass, entry).state == "normal"
    assert settings(hass, entry) == (30, 600, 2)


async def test_a_stored_soil_level_is_dropped_for_a_program_without_one(
    hass, aioclient_mock
):
    mock_restore_cache_with_extra_data(hass, remembered("Low dry heat", soil_level=3))
    entry = await set_up(hass, aioclient_mock)
    assert soil_level(hass, entry).state == "unavailable"
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [
        "StSt=1&DelVl=4&PrNm=13&PrCode=71&TmpTgt=30&SpdTgt=6"
    ]


RAPID_START = "StSt=1&DelVl=0&PrNm=5&TmpTgt=30&SpdTgt=10&SLevTgt=2"


@pytest.mark.parametrize(
    ("status", "warning"),
    [
        ({"Det": "1", "DetWarn": "1", "Soft": "0", "SoftWarn": "0"}, "detergent_tank_empty"),
        ({"Det": "0", "DetWarn": "0", "Soft": "1", "SoftWarn": "1"}, "softener_tank_empty"),
        ({"Det": "1", "DetWarn": "1", "Soft": "1", "SoftWarn": "1"}, "tanks_empty"),
        # A tank the machine is not dosing from does not count.
        ({"Det": "1", "DetWarn": "1", "Soft": "0", "SoftWarn": "1"}, "detergent_tank_empty"),
    ],
)
async def test_start_warns_of_an_empty_tank_and_goes_ahead_when_pressed_again(
    hass, aioclient_mock, status, warning
):
    # The machine's own app asks the same before it starts.
    entry = await set_up(hass, aioclient_mock, programs=(RAPID,), **status)
    with pytest.raises(ServiceValidationError) as raised:
        await press_start(hass, entry)
    assert raised.value.translation_key == warning
    assert writes(aioclient_mock) == []
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [RAPID_START]


@pytest.mark.parametrize(
    "status",
    [
        {"Det": "1", "DetWarn": "0", "Soft": "1", "SoftWarn": "0"},
        # Empty, but the detergent goes in by hand.
        {"Det": "0", "DetWarn": "1", "Soft": "0", "SoftWarn": "1"},
    ],
)
async def test_start_does_not_warn_while_no_dosing_tank_is_empty(
    hass, aioclient_mock, status
):
    entry = await set_up(hass, aioclient_mock, programs=(RAPID,), **status)
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [RAPID_START]


async def test_pressing_again_only_counts_for_a_minute(hass, aioclient_mock, freezer):
    entry = await set_up(
        hass, aioclient_mock, programs=(RAPID,), Det="1", DetWarn="1"
    )
    with pytest.raises(ServiceValidationError):
        await press_start(hass, entry)
    freezer.tick(timedelta(seconds=61))
    with pytest.raises(ServiceValidationError):
        await press_start(hass, entry)
    assert writes(aioclient_mock) == []
    freezer.tick(timedelta(seconds=59))
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [RAPID_START]


async def test_every_start_warns_anew(hass, aioclient_mock):
    entry = await set_up(
        hass, aioclient_mock, programs=(RAPID,), Det="1", DetWarn="1"
    )
    with pytest.raises(ServiceValidationError):
        await press_start(hass, entry)
    await press_start(hass, entry)
    with pytest.raises(ServiceValidationError):
        await press_start(hass, entry)
    assert writes(aioclient_mock) == [RAPID_START]


async def deaf_machine(hass, aioclient_mock, **changes):
    """Set up an idle machine that keeps reporting the program it had."""
    aioclient_mock.get(READ0, text=washing_machine(**({"MachMd": "1"} | changes)))
    aioclient_mock.get(WRITE, text="")
    entry = make_entry(options={"programs": list(PROGRAMS)})
    await setup_entry(hass, entry)
    return entry


CANCEL = "StSt=0&DelMd=0"


async def test_start_is_cancelled_when_the_machine_reports_another_program(
    hass, aioclient_mock
):
    # Seen on a real machine: it went on reporting the program it had, with
    # the delay of that one, whatever it was sent.
    entry = await deaf_machine(hass, aioclient_mock)
    await choose(hass, entry, "Low dry heat")
    with pytest.raises(HomeAssistantError) as raised:
        await press_start(hass, entry)
    assert raised.value.translation_key == "program_not_taken"
    assert writes(aioclient_mock) == [
        "StSt=1&DelVl=0&PrNm=13&PrCode=71&TmpTgt=0&SpdTgt=0",
        CANCEL,
    ]


async def test_start_is_cancelled_when_only_the_code_is_another(hass, aioclient_mock):
    entry = await deaf_machine(hass, aioclient_mock, Pr="13", PrCode="72")
    await choose(hass, entry, "Low dry heat")
    with pytest.raises(HomeAssistantError):
        await press_start(hass, entry)
    assert writes(aioclient_mock)[-1] == CANCEL


async def test_start_of_the_program_the_machine_already_reports_stands(
    hass, aioclient_mock
):
    # The sample machine reports program 11 with code 135, as All in one.
    entry = await deaf_machine(hass, aioclient_mock)
    await choose(hass, entry, "All in one 59'")
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [
        "StSt=1&DelVl=0&PrNm=11&PrCode=135&TmpTgt=40&SpdTgt=8"
    ]


async def test_program_saved_without_a_code_is_checked_by_its_number(
    hass, aioclient_mock
):
    entry = await deaf_machine(hass, aioclient_mock, Pr="5", PrCode="77")
    await choose(hass, entry, "Rapid 30'")
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [RAPID_START]


@pytest.mark.parametrize(("late", "taken"), [(3, True), (30, False)])
async def test_machine_is_given_some_time_to_report_the_program(
    hass, aioclient_mock, late, taken
):
    obedient_washing_machine(aioclient_mock, late=late, MachMd="1")
    entry = make_entry(options={"programs": list(PROGRAMS)})
    await setup_entry(hass, entry)
    await choose(hass, entry, "Low dry heat")
    if taken:
        await press_start(hass, entry)
    else:
        with pytest.raises(HomeAssistantError):
            await press_start(hass, entry)
    assert (CANCEL in writes(aioclient_mock)) is not taken


async def test_machine_that_reports_no_code_is_checked_by_the_number(
    hass, aioclient_mock
):
    # Some machines report a code of 0 for every program.
    entry = await deaf_machine(hass, aioclient_mock, Pr="13", PrCode="0")
    await choose(hass, entry, "Low dry heat")
    await press_start(hass, entry)
    assert CANCEL not in writes(aioclient_mock)


async def test_start_that_cannot_be_cancelled_says_so(hass, aioclient_mock):
    entry = await deaf_machine(hass, aioclient_mock)
    await choose(hass, entry, "Low dry heat")
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ0, text=washing_machine(MachMd="1"))
    aioclient_mock.get(f"{WRITE}?encrypted=0&Write=1&StSt=0&DelMd=0", status=500)
    aioclient_mock.get(WRITE, text="")
    with pytest.raises(HomeAssistantError) as raised:
        await press_start(hass, entry)
    assert raised.value.translation_key == "program_not_taken_nor_cancelled"


# The Keep Fresh of the Hoover AXI 10 kg, saved as any other program.
KEEP_FRESH = {
    "name": "Keep Fresh",
    "program": 15,
    "program_code": 41,
    "temperature": 0,
    "spin_speed": 0,
}
KEEP_FRESH_START = "PrNm=15&PrCode=41&TmpTgt=0&SpdTgt=0"


async def test_keep_fresh_is_not_started_with_a_delay(hass, aioclient_mock):
    # Seen on a real machine: after a delayed Keep Fresh was cancelled, it
    # took no other program until it was switched off and on.
    entry = await set_up(hass, aioclient_mock, programs=[KEEP_FRESH])
    await set_number(hass, entry, "start_delay", 1)
    with pytest.raises(ServiceValidationError) as raised:
        await press_start(hass, entry)
    assert raised.value.translation_key == "keep_fresh_with_delay"
    assert writes(aioclient_mock) == []


async def test_keep_fresh_is_started_without_a_delay(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, programs=[KEEP_FRESH])
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [f"StSt=1&DelVl=0&{KEEP_FRESH_START}"]


async def test_delay_is_refused_before_any_warning_of_an_empty_tank(
    hass, aioclient_mock
):
    entry = await set_up(
        hass, aioclient_mock, programs=[KEEP_FRESH], Det="1", DetWarn="1"
    )
    await set_number(hass, entry, "start_delay", 1)
    for _ in range(2):
        with pytest.raises(ServiceValidationError) as raised:
            await press_start(hass, entry)
        assert raised.value.translation_key == "keep_fresh_with_delay"
    assert writes(aioclient_mock) == []


async def test_wash_program_with_the_numbers_of_keep_fresh_takes_a_delay(
    hass, aioclient_mock
):
    # The numbers of a program belong to a model: one that heats is a wash
    # program of another machine.
    warm = KEEP_FRESH | {"name": "Warm", "temperature": 40, "spin_speed": 800}
    entry = await set_up(hass, aioclient_mock, programs=[warm])
    await set_number(hass, entry, "start_delay", 1)
    await press_start(hass, entry)
    assert writes(aioclient_mock) == [
        "StSt=1&DelVl=2&PrNm=15&PrCode=41&TmpTgt=40&SpdTgt=8"
    ]

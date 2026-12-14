"""Tests for the auto dosing switches of a washing machine."""

from dataclasses import replace

import aiohttp
import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.candy_hoover.api.const import ApplianceType

from . import (
    READ0,
    WRITE,
    entity_id_of,
    load_fixture,
    make_entry,
    setup_entry,
    state_of,
    washing_machine,
)

DETERGENT = "detergent_auto_dosing"
SOFTENER = "softener_auto_dosing"


async def set_up(hass, aioclient_mock, **changes):
    """Set up a washing machine that doses detergent but not softener."""
    status = washing_machine(**({"Det": "1", "Soft": "0"} | changes))
    aioclient_mock.get(READ0, text=status)
    aioclient_mock.get(WRITE, text="")
    entry = make_entry()
    await setup_entry(hass, entry)
    return entry


async def turn(hass, entry, key, state):
    await hass.services.async_call(
        "switch",
        f"turn_{state}",
        {"entity_id": entity_id_of(hass, entry, "switch", key)},
        blocking=True,
    )
    await hass.async_block_till_done()


def writes(aioclient_mock):
    return [
        str(c[1]).split("Write=1&", 1)[1]
        for c in aioclient_mock.mock_calls
        if "http-write" in str(c[1])
    ]


async def test_switches_show_what_the_machine_reports(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock)
    assert state_of(hass, entry, "switch", DETERGENT).state == "on"
    assert state_of(hass, entry, "switch", SOFTENER).state == "off"


@pytest.mark.parametrize(
    ("key", "state", "query"),
    [
        # The machine takes both settings in one command, so the one that is
        # not being changed goes along as it is.
        (SOFTENER, "on", "SetDet=1&SetSoft=1"),
        (DETERGENT, "off", "SetDet=0&SetSoft=0"),
        (DETERGENT, "on", "SetDet=1&SetSoft=0"),
        (SOFTENER, "off", "SetDet=1&SetSoft=0"),
    ],
)
async def test_switching_sends_both_settings_then_reads_again(
    hass, aioclient_mock, key, state, query
):
    entry = await set_up(hass, aioclient_mock)
    await turn(hass, entry, key, state)
    assert writes(aioclient_mock) == [query]
    assert str(aioclient_mock.mock_calls[-1][1]) == READ0


async def test_no_switches_for_a_machine_without_auto_dosing(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=washing_machine())
    entry = make_entry()
    await setup_entry(hass, entry)
    assert entity_id_of(hass, entry, "switch", DETERGENT) is None
    assert entity_id_of(hass, entry, "switch", SOFTENER) is None


async def test_switches_appear_once_a_machine_that_was_off_answers(
    hass, aioclient_mock
):
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    entry = make_entry()
    await setup_entry(hass, entry)
    assert entity_id_of(hass, entry, "switch", DETERGENT) is None
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ0, text=washing_machine(Det="0", Soft="1"))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state_of(hass, entry, "switch", DETERGENT).state == "off"
    assert state_of(hass, entry, "switch", SOFTENER).state == "on"
    # Later readings do not add them a second time.
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state_of(hass, entry, "switch", SOFTENER).state == "on"


async def test_switches_are_unavailable_while_remote_control_is_off(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock, WiFiStatus="0")
    assert state_of(hass, entry, "switch", SOFTENER).state == "unavailable"
    await turn(hass, entry, SOFTENER, "on")
    assert writes(aioclient_mock) == []


async def test_switches_are_unavailable_while_one_setting_is_not_reported(
    hass, aioclient_mock
):
    # Both settings go out in one command: with one of them unknown, either
    # switch would write a guess for the other.
    aioclient_mock.get(READ0, text=washing_machine(Det="1"))
    aioclient_mock.get(WRITE, text="")
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "switch", DETERGENT).state == "unavailable"
    assert state_of(hass, entry, "switch", SOFTENER).state == "unavailable"
    await turn(hass, entry, DETERGENT, "off")
    assert writes(aioclient_mock) == []


async def test_switching_writes_nothing_once_the_other_setting_is_gone(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock)
    switch = hass.data["entity_components"]["switch"].get_entity(
        entity_id_of(hass, entry, "switch", DETERGENT)
    )
    # The latest reading lacks the softener, and the switch is told to turn
    # off before Home Assistant has marked it unavailable.
    coordinator = entry.runtime_data
    coordinator.data = replace(coordinator.data, softener_auto_dosing=None)
    with pytest.raises(HomeAssistantError):
        await switch.async_turn_off()
    assert writes(aioclient_mock) == []


async def test_no_switches_for_other_appliances(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=load_fixture("dishwasher.json"))
    entry = make_entry(ApplianceType.DISHWASHER)
    await setup_entry(hass, entry)
    assert entity_id_of(hass, entry, "switch", DETERGENT) is None

"""Tests for the binary sensors."""

import aiohttp
import pytest

from . import (
    READ0,
    entity_id_of,
    load_fixture,
    make_entry,
    setup_entry,
    state_of,
    washing_machine,
)


@pytest.mark.parametrize(
    ("fixture", "expected"),
    [("washing_machine.json", "on"), ("washing_machine_prnm.json", "off")],
)
async def test_remote_control(hass, aioclient_mock, fixture, expected):
    aioclient_mock.get(READ0, text=load_fixture(fixture))
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "binary_sensor", "remote_control").state == expected


async def test_tank_warnings_show_what_the_machine_reports(hass, aioclient_mock):
    # Seen on a real machine: DetWarn was 1 while its own app warned that the
    # detergent was used up.
    aioclient_mock.get(
        READ0, text=washing_machine(Det="1", Soft="0", DetWarn="1", SoftWarn="0")
    )
    entry = make_entry()
    await setup_entry(hass, entry)
    detergent = state_of(hass, entry, "binary_sensor", "detergent_tank_empty")
    softener = state_of(hass, entry, "binary_sensor", "softener_tank_empty")
    assert (detergent.state, softener.state) == ("on", "off")
    assert detergent.attributes["device_class"] == "problem"
    assert softener.attributes["device_class"] == "problem"


async def test_no_tank_warnings_for_a_machine_without_tanks(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=washing_machine())
    entry = make_entry()
    await setup_entry(hass, entry)
    assert entity_id_of(hass, entry, "binary_sensor", "detergent_tank_empty") is None
    assert entity_id_of(hass, entry, "binary_sensor", "softener_tank_empty") is None
    assert state_of(hass, entry, "binary_sensor", "remote_control").state == "on"


async def test_tank_warnings_appear_once_a_machine_that_was_off_answers(
    hass, aioclient_mock
):
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    entry = make_entry()
    await setup_entry(hass, entry)
    assert entity_id_of(hass, entry, "binary_sensor", "softener_tank_empty") is None
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ0, text=washing_machine(DetWarn="0", SoftWarn="1"))
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state_of(hass, entry, "binary_sensor", "detergent_tank_empty").state == "off"
    assert state_of(hass, entry, "binary_sensor", "softener_tank_empty").state == "on"

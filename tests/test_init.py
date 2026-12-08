"""Tests for setting up and unloading the integration."""

import aiohttp
from homeassistant.config_entries import ConfigEntryState
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.candy_hoover.const import UPDATE_INTERVAL

from . import READ0, load_fixture, make_entry, setup_entry, state_of

WM = load_fixture("washing_machine.json")


async def test_offline_at_startup_then_recovers(hass, aioclient_mock):
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    entry = make_entry()
    await setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert state_of(hass, entry, "sensor", "state").state == "unavailable"
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ0, text=WM)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert state_of(hass, entry, "sensor", "state").state == "running"


async def test_bad_request_marks_unavailable_until_next_good_poll(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry()
    await setup_entry(hass, entry)
    for body, expected in (('{"response":"BAD REQUEST"}', "unavailable"), (WM, "running")):
        aioclient_mock.clear_requests()
        aioclient_mock.get(READ0, text=body)
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert state_of(hass, entry, "sensor", "state").state == expected


async def test_another_appliance_at_the_address_is_unavailable(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=load_fixture("dishwasher.json"))
    entry = make_entry()
    await setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert state_of(hass, entry, "sensor", "phase").state == "unavailable"


async def test_setup_and_polling_never_write(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry()
    await setup_entry(hass, entry)
    await entry.runtime_data.async_refresh()
    assert all("http-write" not in str(call[1]) for call in aioclient_mock.mock_calls)


async def test_unload(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry()
    await setup_entry(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_recovers_on_the_scheduled_poll(hass, aioclient_mock):
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "sensor", "state").state == "unavailable"
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ0, text=WM)
    async_fire_time_changed(hass, dt_util.utcnow() + UPDATE_INTERVAL)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert state_of(hass, entry, "sensor", "state").state == "running"


async def test_unload_then_set_up_again(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry()
    await setup_entry(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert state_of(hass, entry, "sensor", "state").state == "unavailable"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert state_of(hass, entry, "sensor", "state").state == "running"

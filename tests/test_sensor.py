"""Tests for the sensors."""

import json

import pytest

from custom_components.candy_hoover.api.const import ApplianceType

from . import READ0, entity_id_of, load_fixture, make_entry, setup_entry, state_of

WM = load_fixture("washing_machine.json")


async def test_washing_machine_sensors(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "sensor", "state").state == "running"
    assert state_of(hass, entry, "sensor", "phase").state == "rinse"
    remaining = state_of(hass, entry, "sensor", "remaining_time")
    assert (remaining.state, remaining.attributes["unit_of_measurement"]) == ("23", "min")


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

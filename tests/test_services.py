"""Tests for the start_program action."""

import aiohttp
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
import probatio
import pytest

from custom_components.candy_hoover.api.const import ApplianceType
from custom_components.candy_hoover.const import DOMAIN

from . import READ0, WRITE, load_fixture, make_entry, setup_entry


def device_id_of(hass, entry):
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return device.id


async def start_machine(
    hass,
    aioclient_mock,
    fixture="washing_machine.json",
    appliance_type=ApplianceType.WASHING_MACHINE,
):
    aioclient_mock.get(READ0, text=load_fixture(fixture))
    aioclient_mock.get(WRITE, text="")
    entry = make_entry(appliance_type)
    await setup_entry(hass, entry)
    return device_id_of(hass, entry)


async def call(hass, **data):
    await hass.services.async_call(DOMAIN, "start_program", data, blocking=True)


def writes(aioclient_mock):
    return [str(c[1]) for c in aioclient_mock.mock_calls if "http-write" in str(c[1])]


async def test_start_program(hass, aioclient_mock):
    device_id = await start_machine(hass, aioclient_mock)
    await call(hass, device_id=device_id, program=11, program_code=135, delay=60)
    assert writes(aioclient_mock) == [
        f"{WRITE}?encrypted=0&Write=1&StSt=1&DelVal=60&Pr=11&PrCode=135"
    ]


async def test_start_program_on_prnm_machine_with_text_values(hass, aioclient_mock):
    device_id = await start_machine(hass, aioclient_mock, "washing_machine_prnm.json")
    await call(hass, device_id=device_id, program="13", program_code="77", delay="60")
    assert writes(aioclient_mock) == [
        f"{WRITE}?encrypted=0&Write=1&StSt=1&DelVl=60&PrNm=13&PrCode=77"
    ]


async def test_start_program_defaults(hass, aioclient_mock):
    device_id = await start_machine(hass, aioclient_mock)
    await call(hass, device_id=device_id, program=5)
    assert writes(aioclient_mock) == [
        f"{WRITE}?encrypted=0&Write=1&StSt=1&DelVal=0&Pr=5"
    ]


@pytest.mark.parametrize(
    "data",
    [
        {"program": -1},
        {"program": 11, "delay": 1441},
        {"program": 11, "program_code": -1},
        {"program": "abc"},
        {},
    ],
)
async def test_start_program_rejects_bad_input(hass, aioclient_mock, data):
    device_id = await start_machine(hass, aioclient_mock)
    with pytest.raises(probatio.Invalid):
        await call(hass, device_id=device_id, **data)
    assert writes(aioclient_mock) == []


async def test_start_program_unknown_device(hass, aioclient_mock):
    await start_machine(hass, aioclient_mock)
    with pytest.raises(ServiceValidationError) as raised:
        await call(hass, device_id="nope", program=11)
    assert raised.value.translation_key == "device_not_found"


async def test_start_program_on_an_unloaded_entry(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=load_fixture("washing_machine.json"))
    entry = make_entry()
    await setup_entry(hass, entry)
    device_id = device_id_of(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(ServiceValidationError) as raised:
        await call(hass, device_id=device_id, program=11)
    assert raised.value.translation_key == "entry_not_loaded"
    assert writes(aioclient_mock) == []


async def test_start_program_on_a_dishwasher(hass, aioclient_mock):
    device_id = await start_machine(
        hass, aioclient_mock, "dishwasher.json", ApplianceType.DISHWASHER
    )
    with pytest.raises(ServiceValidationError) as raised:
        await call(hass, device_id=device_id, program=1)
    assert raised.value.translation_key == "not_supported"
    assert writes(aioclient_mock) == []


async def test_start_program_while_offline(hass, aioclient_mock):
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    entry = make_entry()
    await setup_entry(hass, entry)
    with pytest.raises(HomeAssistantError) as raised:
        await call(hass, device_id=device_id_of(hass, entry), program=11)
    assert raised.value.translation_key == "appliance_unavailable"
    assert writes(aioclient_mock) == []


async def test_start_program_after_the_appliance_stopped_answering(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=load_fixture("washing_machine.json"))
    entry = make_entry()
    await setup_entry(hass, entry)
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ0, text=load_fixture("dishwasher.json"))
    aioclient_mock.get(WRITE, text="")
    await entry.runtime_data.async_refresh()
    with pytest.raises(HomeAssistantError) as raised:
        await call(hass, device_id=device_id_of(hass, entry), program=11)
    assert raised.value.translation_key == "appliance_unavailable"
    assert writes(aioclient_mock) == []

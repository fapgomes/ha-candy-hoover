"""Tests for the start_program action."""

import aiohttp
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
import probatio
import pytest

from custom_components.candy_hoover.api.const import ApplianceType
from custom_components.candy_hoover.const import DOMAIN

from . import (
    READ0,
    WRITE,
    load_fixture,
    make_entry,
    obedient_washing_machine,
    setup_entry,
)


def device_id_of(hass, entry):
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return device.id


async def start_machine(
    hass,
    aioclient_mock,
    fixture="washing_machine.json",
    appliance_type=ApplianceType.WASHING_MACHINE,
):
    if appliance_type == ApplianceType.WASHING_MACHINE:
        obedient_washing_machine(aioclient_mock, fixture=fixture)
    else:
        aioclient_mock.get(READ0, text=load_fixture(fixture))
        aioclient_mock.get(WRITE, text="")
    entry = make_entry(appliance_type)
    await setup_entry(hass, entry)
    return device_id_of(hass, entry)


async def call(hass, **data):
    await hass.services.async_call(DOMAIN, "start_program", data, blocking=True)


def writes(aioclient_mock):
    return [str(c[1]) for c in aioclient_mock.mock_calls if "http-write" in str(c[1])]


WASH = {"program": 11, "program_code": 135, "temperature": 40, "spin_speed": 800}


async def test_start_program(hass, aioclient_mock):
    device_id = await start_machine(hass, aioclient_mock)
    await call(hass, device_id=device_id, delay=60, **WASH)
    assert writes(aioclient_mock) == [
        f"{WRITE}?encrypted=0&Write=1&StSt=1&DelVl=2&PrNm=11&PrCode=135"
        "&TmpTgt=40&SpdTgt=8"
    ]


async def test_start_program_with_text_values(hass, aioclient_mock):
    device_id = await start_machine(hass, aioclient_mock)
    await call(
        hass,
        device_id=device_id,
        program="13",
        program_code="71",
        temperature="0",
        spin_speed="0",
        delay="30",
    )
    assert writes(aioclient_mock) == [
        f"{WRITE}?encrypted=0&Write=1&StSt=1&DelVl=1&PrNm=13&PrCode=71"
        "&TmpTgt=0&SpdTgt=0"
    ]


async def test_start_program_now_and_without_a_program_code(hass, aioclient_mock):
    device_id = await start_machine(hass, aioclient_mock)
    await call(hass, device_id=device_id, program=5, temperature=30, spin_speed=1000)
    assert writes(aioclient_mock) == [
        f"{WRITE}?encrypted=0&Write=1&StSt=1&DelVl=0&PrNm=5&TmpTgt=30&SpdTgt=10"
    ]


@pytest.mark.parametrize(
    "changes",
    [
        {"program": -1},
        {"program": "abc"},
        {"program": None},
        {"program_code": -1},
        {"delay": 1441},
        {"delay": 45},
        {"delay": -30},
        {"temperature": 91},
        {"temperature": -1},
        {"temperature": None},
        {"spin_speed": 850},
        {"spin_speed": 1700},
        {"spin_speed": None},
        {"soil_level": -1},
        {"soil_level": 10},
    ],
)
async def test_start_program_rejects_bad_input(hass, aioclient_mock, changes):
    device_id = await start_machine(hass, aioclient_mock)
    data = {key: value for key, value in (WASH | changes).items() if value is not None}
    with pytest.raises(probatio.Invalid):
        await call(hass, device_id=device_id, **data)
    assert writes(aioclient_mock) == []


async def test_start_program_with_a_soil_level(hass, aioclient_mock):
    device_id = await start_machine(hass, aioclient_mock)
    await call(hass, device_id=device_id, soil_level="2", **WASH)
    assert writes(aioclient_mock) == [
        f"{WRITE}?encrypted=0&Write=1&StSt=1&DelVl=0&PrNm=11&PrCode=135"
        "&TmpTgt=40&SpdTgt=8&SLevTgt=2"
    ]


async def test_start_program_with_remote_control_off(hass, aioclient_mock):
    device_id = await start_machine(hass, aioclient_mock, "washing_machine_prnm.json")
    with pytest.raises(HomeAssistantError) as raised:
        await call(hass, device_id=device_id, **WASH)
    assert raised.value.translation_key == "remote_control_off"
    assert writes(aioclient_mock) == []


async def test_start_program_unknown_device(hass, aioclient_mock):
    await start_machine(hass, aioclient_mock)
    with pytest.raises(ServiceValidationError) as raised:
        await call(hass, device_id="nope", **WASH)
    assert raised.value.translation_key == "device_not_found"


async def test_start_program_on_an_unloaded_entry(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=load_fixture("washing_machine.json"))
    entry = make_entry()
    await setup_entry(hass, entry)
    device_id = device_id_of(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(ServiceValidationError) as raised:
        await call(hass, device_id=device_id, **WASH)
    assert raised.value.translation_key == "entry_not_loaded"
    assert writes(aioclient_mock) == []


async def test_start_program_on_a_dishwasher(hass, aioclient_mock):
    device_id = await start_machine(
        hass, aioclient_mock, "dishwasher.json", ApplianceType.DISHWASHER
    )
    with pytest.raises(ServiceValidationError) as raised:
        await call(hass, device_id=device_id, **WASH)
    assert raised.value.translation_key == "not_supported"
    assert writes(aioclient_mock) == []


async def test_start_program_while_offline(hass, aioclient_mock):
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    entry = make_entry()
    await setup_entry(hass, entry)
    with pytest.raises(HomeAssistantError) as raised:
        await call(hass, device_id=device_id_of(hass, entry), **WASH)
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
        await call(hass, device_id=device_id_of(hass, entry), **WASH)
    assert raised.value.translation_key == "appliance_unavailable"
    assert writes(aioclient_mock) == []


async def test_start_program_is_cancelled_when_the_machine_reports_another(
    hass, aioclient_mock
):
    aioclient_mock.get(READ0, text=load_fixture("washing_machine.json"))
    aioclient_mock.get(WRITE, text="")
    entry = make_entry()
    await setup_entry(hass, entry)
    with pytest.raises(HomeAssistantError) as raised:
        await call(hass, device_id=device_id_of(hass, entry), **(WASH | {"program": 12}))
    assert raised.value.translation_key == "program_not_taken"
    assert writes(aioclient_mock) == [
        f"{WRITE}?encrypted=0&Write=1&StSt=1&DelVl=0&PrNm=12&PrCode=135"
        "&TmpTgt=40&SpdTgt=8",
        f"{WRITE}?encrypted=0&Write=1&StSt=0&DelMd=0",
    ]


async def test_start_program_refuses_keep_fresh_with_a_delay(hass, aioclient_mock):
    device_id = await start_machine(hass, aioclient_mock)
    keep_fresh = {"program": 15, "program_code": 41, "temperature": 0, "spin_speed": 0}
    with pytest.raises(ServiceValidationError) as raised:
        await call(hass, device_id=device_id, delay=60, **keep_fresh)
    assert raised.value.translation_key == "keep_fresh_with_delay"
    assert writes(aioclient_mock) == []
    await call(hass, device_id=device_id, **keep_fresh)
    assert writes(aioclient_mock) == [
        f"{WRITE}?encrypted=0&Write=1&StSt=1&DelVl=0&PrNm=15&PrCode=41"
        "&TmpTgt=0&SpdTgt=0"
    ]

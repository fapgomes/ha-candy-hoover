"""Tests for the config flow."""

import aiohttp
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.selector import TextSelector, TextSelectorType
import pytest

from custom_components.candy_hoover.api.crypto import xor
from custom_components.candy_hoover.const import DOMAIN

from . import HOST, KEY, READ0, READ1, load_fixture, make_entry

pytestmark = pytest.mark.usefixtures("mock_setup_entry")

WM = load_fixture("washing_machine.json")
BAD = '{"response":"BAD REQUEST"}'
GARBAGE = (bytes([0x80]) * 64).hex()
OTHER = "192.0.2.20"
OTHER_READ0 = f"http://{OTHER}/http-read.json?encrypted=0"


async def start(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "user")
    return result["flow_id"]


async def submit(hass, flow_id, **data):
    return await hass.config_entries.flow.async_configure(flow_id, data)


async def test_user_flow_plain(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    result = await submit(hass, await start(hass), host=HOST)
    assert (result["type"], result["title"]) == (
        FlowResultType.CREATE_ENTRY,
        "Washing machine",
    )
    assert result["data"] == {
        "host": HOST,
        "encryption": "plain",
        "key": None,
        "appliance_type": "washing_machine",
    }


@pytest.mark.parametrize(
    "typed",
    [" 192.0.2.10 ", "http://192.0.2.10/", "192.0.2.10/", "Http://192.0.2.10"],
)
async def test_host_is_normalized(hass, aioclient_mock, typed):
    aioclient_mock.get(READ0, text=WM)
    result = await submit(hass, await start(hass), host=typed)
    assert result["data"]["host"] == HOST


async def test_user_flow_recovers_xor_key(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=BAD)
    aioclient_mock.get(
        READ1, text=xor(load_fixture("dishwasher.json").encode(), KEY.encode()).hex()
    )
    result = await submit(hass, await start(hass), host=HOST)
    assert result["title"] == "Dishwasher"
    assert result["data"] == {
        "host": HOST,
        "encryption": "xor",
        "key": KEY,
        "appliance_type": "dishwasher",
    }


async def test_manual_key_when_recovery_fails(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=BAD)
    aioclient_mock.get(READ1, text=GARBAGE)
    flow_id = await start(hass)
    result = await submit(hass, flow_id, host=HOST)
    assert (result["type"], result["step_id"]) == (FlowResultType.FORM, "key")
    result = await submit(hass, flow_id, key="short")
    assert result["errors"] == {"base": "invalid_key"}
    result = await submit(hass, flow_id, key="0000000000000000")
    assert result["errors"] == {"base": "invalid_key"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ1, text=xor(WM.encode(), KEY.encode()).hex())
    result = await submit(hass, flow_id, key=f" {KEY}\n")
    assert result["data"] == {
        "host": HOST,
        "encryption": "xor",
        "key": KEY,
        "appliance_type": "washing_machine",
    }


async def test_key_is_asked_for_in_a_password_field(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=BAD)
    aioclient_mock.get(READ1, text=GARBAGE)
    flow_id = await start(hass)
    result = await submit(hass, flow_id, host=HOST)
    field = result["data_schema"].schema["key"]
    assert isinstance(field, TextSelector)
    assert field.config["type"] == TextSelectorType.PASSWORD


async def test_key_step_reports_a_connection_error(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=BAD)
    aioclient_mock.get(READ1, text=GARBAGE)
    flow_id = await start(hass)
    await submit(hass, flow_id, host=HOST)
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ1, exc=aiohttp.ClientError)
    result = await submit(hass, flow_id, key=KEY)
    assert (result["step_id"], result["errors"]) == ("key", {"base": "cannot_connect"})


async def test_cannot_connect_then_retry(hass, aioclient_mock):
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    flow_id = await start(hass)
    result = await submit(hass, flow_id, host=HOST)
    assert result["errors"] == {"base": "cannot_connect"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(READ0, text=WM)
    result = await submit(hass, flow_id, host=HOST)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_invalid_response(hass, aioclient_mock):
    aioclient_mock.get(READ0, text="nope")
    aioclient_mock.get(READ1, text="nope")
    result = await submit(hass, await start(hass), host=HOST)
    assert result["errors"] == {"base": "invalid_response"}


async def test_already_configured(hass, aioclient_mock):
    make_entry().add_to_hass(hass)
    result = await submit(hass, await start(hass), host=HOST)
    assert (result["type"], result["reason"]) == (
        FlowResultType.ABORT,
        "already_configured",
    )
    assert aioclient_mock.call_count == 0


async def test_reconfigure_changes_host(hass, aioclient_mock):
    entry = make_entry()
    entry.add_to_hass(hass)
    aioclient_mock.get(OTHER_READ0, text=WM)
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    result = await submit(hass, result["flow_id"], host=OTHER)
    assert (result["type"], result["reason"]) == (
        FlowResultType.ABORT,
        "reconfigure_successful",
    )
    assert entry.data["host"] == OTHER


async def test_reconfigure_rejects_another_appliance(hass, aioclient_mock):
    entry = make_entry()
    entry.add_to_hass(hass)
    aioclient_mock.get(OTHER_READ0, text=load_fixture("dishwasher.json"))
    result = await entry.start_reconfigure_flow(hass)
    result = await submit(hass, result["flow_id"], host=OTHER)
    assert (result["type"], result["reason"]) == (
        FlowResultType.ABORT,
        "wrong_appliance",
    )
    assert entry.data["host"] == HOST


async def test_reconfigure_rejects_the_address_of_another_entry(hass, aioclient_mock):
    entry = make_entry()
    entry.add_to_hass(hass)
    other = make_entry()
    other.add_to_hass(hass)
    hass.config_entries.async_update_entry(other, data={**other.data, "host": OTHER})
    result = await entry.start_reconfigure_flow(hass)
    result = await submit(hass, result["flow_id"], host=OTHER)
    assert (result["type"], result["reason"]) == (
        FlowResultType.ABORT,
        "already_configured",
    )
    assert aioclient_mock.call_count == 0
    assert entry.data["host"] == HOST


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ({"exc": aiohttp.ClientError}, "cannot_connect"),
        ({"text": "nope"}, "invalid_response"),
    ],
)
async def test_reconfigure_reports_errors(hass, aioclient_mock, answer, error):
    entry = make_entry()
    entry.add_to_hass(hass)
    aioclient_mock.get(OTHER_READ0, **answer)
    result = await entry.start_reconfigure_flow(hass)
    result = await submit(hass, result["flow_id"], host=OTHER)
    assert (result["type"], result["errors"]) == (FlowResultType.FORM, {"base": error})
    assert entry.data["host"] == HOST

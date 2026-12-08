"""Tests for the buttons that command a washing machine."""

from homeassistant.exceptions import HomeAssistantError
import pytest

from custom_components.candy_hoover.api.const import ApplianceType

from . import READ0, WRITE, entity_id_of, load_fixture, make_entry, setup_entry

WM = load_fixture("washing_machine.json")


async def press(hass, entry, key):
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": entity_id_of(hass, entry, "button", key)},
        blocking=True,
    )
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("key", "query"),
    [
        ("pause", "Write=1&StSt=3"),
        ("resume", "Write=1&StSt=1"),
        ("stop", "Write=1&StSt=0&DelMd=0"),
    ],
)
async def test_button_sends_command_then_refreshes(hass, aioclient_mock, key, query):
    aioclient_mock.get(READ0, text=WM)
    aioclient_mock.get(WRITE, text="")
    entry = make_entry()
    await setup_entry(hass, entry)
    await press(hass, entry, key)
    urls = [str(call[1]) for call in aioclient_mock.mock_calls]
    assert urls[-2:] == [f"{WRITE}?encrypted=0&{query}", READ0]


async def test_failed_command_raises(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    aioclient_mock.get(WRITE, status=500, text="")
    entry = make_entry()
    await setup_entry(hass, entry)
    with pytest.raises(HomeAssistantError) as raised:
        await press(hass, entry, "pause")
    assert raised.value.translation_key == "command_failed"


async def test_no_buttons_for_other_appliances(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=load_fixture("dishwasher.json"))
    entry = make_entry(ApplianceType.DISHWASHER)
    await setup_entry(hass, entry)
    assert entity_id_of(hass, entry, "button", "pause") is None
    assert entity_id_of(hass, entry, "binary_sensor", "remote_control") is None

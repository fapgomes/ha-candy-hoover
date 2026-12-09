"""Tests for the buttons that command a washing machine."""

from homeassistant.exceptions import HomeAssistantError
import pytest

from custom_components.candy_hoover.api.const import ApplianceType

from . import (
    READ0,
    WRITE,
    entity_id_of,
    load_fixture,
    make_entry,
    setup_entry,
    state_of,
    washing_machine as machine,
)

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
    ("key", "query", "mode"),
    [
        ("pause", "Write=1&StSt=3", "2"),
        ("resume", "Write=1&StSt=1", "3"),
        ("stop", "Write=1&StSt=0&DelMd=0", "2"),
        ("stop", "Write=1&StSt=0&DelMd=0", "5"),
        ("stop", "Write=1&StSt=0&DelMd=0", "1"),
    ],
)
async def test_button_sends_command_then_refreshes(
    hass, aioclient_mock, key, query, mode
):
    aioclient_mock.get(READ0, text=machine(MachMd=mode))
    aioclient_mock.get(WRITE, text="")
    entry = make_entry()
    await setup_entry(hass, entry)
    await press(hass, entry, key)
    urls = [str(call[1]) for call in aioclient_mock.mock_calls]
    assert urls[-2:] == [f"{WRITE}?encrypted=0&{query}", READ0]


@pytest.mark.parametrize(
    ("key", "changes"),
    [
        # A bare StSt=1 starts the selected program on an idle machine, so
        # Resume must only be offered while a program is paused.
        ("resume", {"MachMd": "1"}),
        ("resume", {"MachMd": "2"}),
        ("resume", {"MachMd": "5"}),
        ("resume", {"MachMd": "7"}),
        ("pause", {"MachMd": "1"}),
        ("pause", {"MachMd": "3"}),
        ("pause", {"MachMd": "5"}),
        ("pause", {"MachMd": "2", "WiFiStatus": "0"}),
        ("resume", {"MachMd": "3", "WiFiStatus": "0"}),
        ("stop", {"MachMd": "2", "WiFiStatus": "0"}),
    ],
)
async def test_button_is_unavailable_when_its_command_does_not_apply(
    hass, aioclient_mock, key, changes
):
    aioclient_mock.get(READ0, text=machine(**changes))
    aioclient_mock.get(WRITE, text="")
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "button", key).state == "unavailable"
    await press(hass, entry, key)
    assert not [c for c in aioclient_mock.mock_calls if "http-write" in str(c[1])]


KEEP_FRESH = {
    "MachMd": "2",
    "Pr": "15",
    "PrCode": "41",
    "PrPh": "4",
    "Temp": "0",
    "SpinSp": "0",
    "RemTime": "60",
}


async def test_keep_fresh_can_only_be_stopped(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=machine(**KEEP_FRESH))
    aioclient_mock.get(WRITE, text="")
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "button", "pause").state == "unavailable"
    assert state_of(hass, entry, "button", "resume").state == "unavailable"
    assert state_of(hass, entry, "button", "start").state == "unavailable"
    await press(hass, entry, "stop")
    urls = [str(call[1]) for call in aioclient_mock.mock_calls]
    assert urls[-2:] == [f"{WRITE}?encrypted=0&Write=1&StSt=0&DelMd=0", READ0]


async def test_failed_command_raises(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=machine(MachMd="2"))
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

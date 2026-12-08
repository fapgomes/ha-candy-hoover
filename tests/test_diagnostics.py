"""Tests for the diagnostics download."""

import json

from custom_components.candy_hoover.api.const import Encryption
from custom_components.candy_hoover.api.crypto import xor
from custom_components.candy_hoover.diagnostics import (
    async_get_config_entry_diagnostics,
)

from . import ALL_IN_ONE, HOST, KEY, READ0, READ1, load_fixture, make_entry, setup_entry

WM = load_fixture("washing_machine.json")


async def test_diagnostics_hide_host_and_key(hass, aioclient_mock):
    aioclient_mock.get(READ1, text=xor(WM.encode(), KEY.encode()).hex())
    entry = make_entry(encryption=Encryption.XOR, key=KEY)
    await setup_entry(hass, entry)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["entry"] == {
        "host": "**REDACTED**",
        "encryption": "xor",
        "key": "**REDACTED**",
        "appliance_type": "washing_machine",
    }
    assert diag["status"] == json.loads(WM)
    assert HOST not in json.dumps(diag) and KEY not in json.dumps(diag)


async def test_diagnostics_include_the_saved_programs(hass, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    entry = make_entry(options={"programs": [ALL_IN_ONE]})
    await setup_entry(hass, entry)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["options"] == {"programs": [ALL_IN_ONE]}

"""Tests for the binary sensors."""

import pytest

from . import READ0, load_fixture, make_entry, setup_entry, state_of


@pytest.mark.parametrize(
    ("fixture", "expected"),
    [("washing_machine.json", "on"), ("washing_machine_prnm.json", "off")],
)
async def test_remote_control(hass, aioclient_mock, fixture, expected):
    aioclient_mock.get(READ0, text=load_fixture(fixture))
    entry = make_entry()
    await setup_entry(hass, entry)
    assert state_of(hass, entry, "binary_sensor", "remote_control").state == expected

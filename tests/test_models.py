"""Tests for the appliance status models."""

import json
import logging

import pytest

from custom_components.candy_hoover.api.const import ApplianceType
from custom_components.candy_hoover.api.errors import CandyHooverResponseError
from custom_components.candy_hoover.api.models import (
    detect_appliance_type,
    parse_status,
)
from custom_components.candy_hoover.api.models.common import MachineState
from custom_components.candy_hoover.api.models.washing_machine import (
    WashingMachineStatus,
    WashPhase,
)

from . import load_fixture

WM = load_fixture("washing_machine.json")


def test_parse_running_washing_machine():
    assert parse_status(json.loads(WM)) == WashingMachineStatus(
        machine_state=MachineState.RUNNING,
        phase=WashPhase.RINSE,
        program=11,
        program_code=135,
        temperature=40,
        spin_speed=800,
        remaining_minutes=23,
        delay_minutes=0,
        fill_percent=50,
        remote_control=True,
        error_code="0",
        uses_prnm=False,
    )


def test_parse_prnm_variant_with_missing_optionals():
    s = parse_status(json.loads(load_fixture("washing_machine_prnm.json")))
    assert (s.machine_state, s.phase, s.program, s.uses_prnm) == (
        MachineState.IDLE,
        WashPhase.STOPPED,
        13,
        True,
    )
    assert (s.program_code, s.fill_percent, s.delay_minutes, s.remote_control) == (
        None,
        None,
        None,
        False,
    )


def test_numbers_instead_of_strings_parse_the_same():
    doc = json.loads(WM)
    numeric = {"statusLavatrice": {k: int(v) for k, v in doc["statusLavatrice"].items()}}
    assert parse_status(numeric) == parse_status(doc)


def test_unknown_codes_and_garbage_become_none(caplog):
    caplog.set_level(logging.DEBUG)
    s = parse_status(
        {"statusLavatrice": {"MachMd": "99", "PrPh": "x", "RemTime": "", "WiFiStatus": "1"}}
    )
    assert (s.machine_state, s.phase, s.remaining_minutes, s.program) == (
        None,
        None,
        None,
        None,
    )
    assert s.remote_control is True
    assert "MachMd" in caplog.text and "99" in caplog.text


def test_detect_appliance_type():
    assert detect_appliance_type({"statusLavatrice": {}}) is ApplianceType.WASHING_MACHINE


@pytest.mark.parametrize(
    "payload",
    [{}, {"response": "BAD REQUEST"}, {"statusLavatrice": "oops"}, {"statusFridge": {}}],
)
def test_unknown_payload_raises(payload):
    with pytest.raises(CandyHooverResponseError):
        parse_status(payload)

"""Tests for the appliance status models."""

import json
import logging

import pytest

from custom_components.candy_hoover.api.const import STATUS_KEYS, ApplianceType
from custom_components.candy_hoover.api.errors import CandyHooverResponseError
from custom_components.candy_hoover.api.models import (
    detect_appliance_type,
    parse_status,
)
from custom_components.candy_hoover.api.models.common import MachineState
from custom_components.candy_hoover.api.models.dishwasher import (
    DishwasherState,
    DishwasherStatus,
)
from custom_components.candy_hoover.api.models.oven import OvenState, OvenStatus
from custom_components.candy_hoover.api.models.tumble_dryer import (
    DryerPhase,
    DryLevel,
    TumbleDryerStatus,
)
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
        soil_level=None,
        detergent_auto_dosing=None,
        softener_auto_dosing=None,
        detergent_tank_empty=None,
        softener_tank_empty=None,
        recipe_id=None,
    )


# Read on a real machine while the function the app offers at the end of a
# wash was running: it never ends by itself and always has a minute left.
KEEP_FRESH = {
    "MachMd": "2",
    "Pr": "15",
    "PrCode": "41",
    "PrPh": "4",
    "Temp": "0",
    "SpinSp": "0",
    "RemTime": "60",
    "DelVal": "28",
}


def washing_machine_with(**changes):
    doc = json.loads(WM)
    doc["statusLavatrice"].update(changes)
    return parse_status(doc)


def test_keep_fresh_is_told_apart_from_a_running_program():
    s = washing_machine_with(**KEEP_FRESH)
    assert (s.machine_state, s.phase) == (MachineState.KEEP_FRESH, WashPhase.STOPPED)
    assert (s.program, s.program_code) == (15, 41)


@pytest.mark.parametrize(
    ("changes", "state", "phase"),
    [
        # Stopped by hand, the machine goes idle and still names the program.
        ({"MachMd": "1", "PrPh": "0"}, MachineState.IDLE, WashPhase.STOPPED),
        ({"MachMd": "3"}, MachineState.PAUSED, WashPhase.LAST_RINSE),
        ({"PrCode": "40"}, MachineState.RUNNING, WashPhase.LAST_RINSE),
        ({"Pr": "14"}, MachineState.RUNNING, WashPhase.LAST_RINSE),
        # The numbers were read on one model. On another they could belong to
        # a wash program, which heats or spins.
        ({"Temp": "30"}, MachineState.RUNNING, WashPhase.LAST_RINSE),
        # Seen on a real machine: a recipe of the app leaves the number and
        # the code of the program before it, which was Keep Fresh.
        ({"RecipeId": "D_4"}, MachineState.RUNNING, WashPhase.LAST_RINSE),
        ({"SpinSp": "8"}, MachineState.RUNNING, WashPhase.LAST_RINSE),
    ],
)
def test_keep_fresh_needs_every_sign_of_it(changes, state, phase):
    s = washing_machine_with(**{**KEEP_FRESH, **changes})
    assert (s.machine_state, s.phase) == (state, phase)


def test_keep_fresh_is_recognised_on_a_machine_that_reports_no_recipe():
    s = washing_machine_with(**KEEP_FRESH, RecipeId="0")
    assert s.machine_state == MachineState.KEEP_FRESH


@pytest.mark.parametrize(
    ("fields", "recipe_id"),
    # A machine without a recipe reports 0. Read on a real machine with a
    # program of the app's special care list scheduled: D_4.
    [({}, None), ({"RecipeId": "0"}, None), ({"RecipeId": "D_4"}, "D_4")],
)
def test_recipe_sent_by_the_app_is_told(fields, recipe_id):
    assert washing_machine_with(**fields).recipe_id == recipe_id


def test_parse_prnm_variant_with_missing_optionals():
    s = parse_status(json.loads(load_fixture("washing_machine_prnm.json")))
    assert (s.machine_state, s.phase, s.program) == (
        MachineState.IDLE,
        WashPhase.STOPPED,
        13,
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


def test_parse_tumble_dryer():
    assert parse_status(json.loads(load_fixture("tumble_dryer.json"))) == TumbleDryerStatus(
        machine_state=MachineState.RUNNING,
        phase=DryerPhase.RUNNING,
        dry_level=DryLevel.STORE,
        selected_dry_level=2,
        program=5,
        remaining_minutes=45,
        remote_control=True,
        refresh=False,
        clean_filter=True,
        water_tank_full=False,
        door_closed=True,
    )


def test_parse_oven():
    assert parse_status(json.loads(load_fixture("oven.json"))) == OvenStatus(
        machine_state=OvenState.HEATING,
        program=4,
        selector=3,
        temperature=356,
        temperature_reached=False,
        program_minutes=30,
        remote_control=True,
    )


def test_parse_dishwasher():
    assert parse_status(json.loads(load_fixture("dishwasher.json"))) == DishwasherStatus(
        machine_state=DishwasherState.WASH,
        program="P2+",
        remaining_minutes=68,
        delay_hours=None,
        door_open=False,
        auto_door_allowed=True,
        eco=True,
        salt_missing=True,
        rinse_aid_missing=False,
        remote_control=False,
        error_code="E0",
    )


@pytest.mark.parametrize(
    ("extra", "program", "delay", "auto_door"),
    [
        ({"OpzProg": "m", "DelayStart": "3"}, "P2-", 3, True),
        ({"OpzProg": "0"}, "P2", None, True),
    ],
)
def test_dishwasher_variants(extra, program, delay, auto_door):
    doc = json.loads(load_fixture("dishwasher.json"))
    doc["statusDWash"].update(extra)
    s = parse_status(doc)
    assert (s.program, s.delay_hours, s.auto_door_allowed) == (program, delay, auto_door)


def test_dishwasher_without_optional_fields():
    doc = json.loads(load_fixture("dishwasher.json"))
    del doc["statusDWash"]["OpzProg"], doc["statusDWash"]["OpenDoorOpt"]
    s = parse_status(doc)
    assert (s.program, s.auto_door_allowed) == ("P2", None)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("washing_machine.json", ApplianceType.WASHING_MACHINE),
        ("tumble_dryer.json", ApplianceType.TUMBLE_DRYER),
        ("oven.json", ApplianceType.OVEN),
        ("dishwasher.json", ApplianceType.DISHWASHER),
    ],
)
def test_detect_every_appliance_type(name, expected):
    assert detect_appliance_type(json.loads(load_fixture(name))) is expected


@pytest.mark.parametrize("key", list(STATUS_KEYS))
def test_empty_status_never_raises(key):
    assert parse_status({key: {}}).machine_state is None


def test_parse_auto_dosing():
    doc = json.loads(WM)
    doc["statusLavatrice"].update(Det="1", Soft="0")
    status = parse_status(doc)
    assert (status.detergent_auto_dosing, status.softener_auto_dosing) == (True, False)


def test_parse_soil_level():
    doc = json.loads(WM)
    doc["statusLavatrice"]["SLevel"] = "2"
    assert parse_status(doc).soil_level == 2


def test_parse_tank_warnings():
    doc = json.loads(WM)
    doc["statusLavatrice"].update(DetWarn="1", SoftWarn="0")
    status = parse_status(doc)
    assert (status.detergent_tank_empty, status.softener_tank_empty) == (True, False)

"""Tests for the washing machine command parameters."""

from custom_components.candy_hoover.api.commands import (
    PAUSE,
    RESUME,
    STOP,
    auto_dosing,
    start,
)


def test_start_sends_the_form_a_real_machine_accepted():
    # This exact sequence programmed a delayed start of program 11 at 40 °C and
    # 800 rpm on a real washing machine. Program and delay under their status
    # names (Pr, DelVal) were ignored by it: it started the selected program.
    params = start(11, 135, temperature=40, spin_speed=800, delay=60)
    assert list(params.items()) == [
        ("StSt", 1),
        ("DelVl", 2),
        ("PrNm", 11),
        ("PrCode", 135),
        ("TmpTgt", 40),
        ("SpdTgt", 8),
    ]


def test_start_now_cold_and_without_spin():
    params = start(13, 71, temperature=0, spin_speed=0, delay=0)
    assert (params["DelVl"], params["TmpTgt"], params["SpdTgt"]) == (0, 0, 0)


def test_delay_is_sent_in_half_hours():
    assert start(11, 135, temperature=40, spin_speed=800, delay=90)["DelVl"] == 3


def test_start_without_program_code():
    assert "PrCode" not in start(11, None, temperature=40, spin_speed=800, delay=0)


def test_fixed_commands():
    assert (PAUSE, RESUME, STOP) == ({"StSt": 3}, {"StSt": 1}, {"StSt": 0, "DelMd": 0})


def test_auto_dosing_sends_detergent_and_softener_together():
    assert list(auto_dosing(detergent=True, softener=False).items()) == [
        ("SetDet", 1),
        ("SetSoft", 0),
    ]
    assert auto_dosing(detergent=False, softener=True) == {"SetDet": 0, "SetSoft": 1}


def test_start_with_a_soil_level():
    params = start(1, 11, temperature=20, spin_speed=1000, delay=60, soil_level=2)
    assert list(params.items())[-2:] == [("SpdTgt", 10), ("SLevTgt", 2)]


def test_start_leaves_the_soil_level_out_unless_given():
    assert "SLevTgt" not in start(1, 11, temperature=20, spin_speed=1000, delay=0)

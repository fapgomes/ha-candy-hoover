"""Tests for the washing machine command parameters."""

from custom_components.candy_hoover.api.commands import PAUSE, RESUME, STOP, start


def test_start_default_names():
    assert list(start(11, 135, 60, uses_prnm=False).items()) == [
        ("StSt", 1),
        ("DelVal", 60),
        ("Pr", 11),
        ("PrCode", 135),
    ]


def test_start_prnm_names():
    assert list(start(13, 77, 60, uses_prnm=True).items()) == [
        ("StSt", 1),
        ("DelVl", 60),
        ("PrNm", 13),
        ("PrCode", 77),
    ]


def test_start_without_program_code():
    assert "PrCode" not in start(11, None, 0, uses_prnm=False)


def test_fixed_commands():
    assert (PAUSE, RESUME, STOP) == ({"StSt": 3}, {"StSt": 1}, {"StSt": 0, "DelMd": 0})

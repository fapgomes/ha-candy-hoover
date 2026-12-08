"""Parameters of the write commands a washing machine accepts."""

from __future__ import annotations

PAUSE: dict[str, int] = {"StSt": 3}
RESUME: dict[str, int] = {"StSt": 1}
STOP: dict[str, int] = {"StSt": 0, "DelMd": 0}


def start(
    program: int, program_code: int | None, delay: int, *, uses_prnm: bool
) -> dict[str, int]:
    """Return the parameters that start a program after delay minutes.

    Appliances name the program and delay fields in one of two ways. The
    caller says which, going by what the status response uses.
    """
    delay_field, program_field = ("DelVl", "PrNm") if uses_prnm else ("DelVal", "Pr")
    params = {"StSt": 1, delay_field: delay, program_field: program}
    if program_code is not None:
        params["PrCode"] = program_code
    return params

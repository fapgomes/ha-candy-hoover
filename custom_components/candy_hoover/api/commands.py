"""Parameters of the write commands a washing machine accepts."""

from __future__ import annotations

PAUSE: dict[str, int] = {"StSt": 3}
# On an idle machine this starts the selected program, so only send it to
# resume a paused one.
RESUME: dict[str, int] = {"StSt": 1}
STOP: dict[str, int] = {"StSt": 0, "DelMd": 0}

DELAY_STEP_MINUTES = 30
SPIN_STEP_RPM = 100


def start(
    program: int,
    program_code: int | None,
    *,
    temperature: int,
    spin_speed: int,
    delay: int,
) -> dict[str, int]:
    """Return the parameters that start a program after delay minutes.

    The names differ from those in the status: a machine that reports Pr and
    DelVal ignored them in a command and started the program selected on its
    dial at once. It takes the program as PrNm and the delay as DelVl, in half
    hours. Temperature (°C) and spin speed (rpm) have to be sent as well:
    left out, the machine washes cold and does not spin.
    """
    params = {"StSt": 1, "DelVl": delay // DELAY_STEP_MINUTES, "PrNm": program}
    if program_code is not None:
        params["PrCode"] = program_code
    params["TmpTgt"] = temperature
    params["SpdTgt"] = spin_speed // SPIN_STEP_RPM
    return params

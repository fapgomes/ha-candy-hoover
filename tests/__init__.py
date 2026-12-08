"""Tests for the Candy Hoover integration."""

from pathlib import Path

HOST = "192.0.2.10"
KEY = "AbCdEfGh12345678"
READ0 = f"http://{HOST}/http-read.json?encrypted=0"
READ1 = f"http://{HOST}/http-read.json?encrypted=1"
WRITE = f"http://{HOST}/http-write.json"
HEX_VECTOR = (
    "57726974653d3126537453743d312644656c566c3d3630"
    "2650724e6d3d3133265072436f64653d3737"
)

_FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> str:
    """Return the text of a sample appliance response."""
    return (_FIXTURES / name).read_text(encoding="utf-8")

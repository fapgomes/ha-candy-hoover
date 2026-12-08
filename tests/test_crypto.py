"""Tests for payload encoding and XOR key recovery."""

import json

import pytest

from custom_components.candy_hoover.api import crypto
from custom_components.candy_hoover.api.const import Encryption
from custom_components.candy_hoover.api.crypto import (
    decode_response,
    encode_command,
    recover_key,
    xor,
)
from custom_components.candy_hoover.api.errors import CandyHooverResponseError

from . import HEX_VECTOR, KEY, load_fixture

FIXTURES = ["washing_machine.json", "tumble_dryer.json", "oven.json", "dishwasher.json"]


def test_xor_round_trip():
    assert xor(xor(b"hello world", b"key"), b"key") == b"hello world"


def test_encode_command_plain_is_unchanged():
    assert encode_command("Write=1&StSt=3", Encryption.PLAIN, None) == "Write=1&StSt=3"


def test_encode_command_hex_matches_known_vector():
    command = "Write=1&StSt=1&DelVl=60&PrNm=13&PrCode=77"
    assert encode_command(command, Encryption.HEX, None) == HEX_VECTOR


def test_xor_command_round_trips():
    hexed = encode_command("Write=1&StSt=3", Encryption.XOR, KEY)
    assert hexed != b"Write=1&StSt=3".hex()
    assert decode_response(hexed, Encryption.XOR, KEY) == "Write=1&StSt=3"


@pytest.mark.parametrize("body", ["zz", "abc", "ff"])
def test_decode_response_rejects_bad_hex(body):
    with pytest.raises(CandyHooverResponseError):
        decode_response(body, Encryption.HEX, None)


@pytest.mark.parametrize("name", FIXTURES)
@pytest.mark.parametrize("layout", ["compact", "spaced", "indented"])
def test_recover_key(name, layout):
    doc = json.loads(load_fixture(name))
    text = {
        "compact": json.dumps(doc, separators=(",", ":")),
        "spaced": json.dumps(doc),
        "indented": json.dumps(doc, indent="\t").replace("\n", "\r\n"),
    }[layout]
    assert recover_key(xor(text.encode(), KEY.encode())) == KEY


def test_recover_key_returns_none_for_garbage():
    assert recover_key(bytes([0x80]) * 64) is None


def test_recover_key_is_bounded(monkeypatch):
    monkeypatch.setattr(crypto, "MAX_KEY_ATTEMPTS", 0)
    ciphertext = xor(load_fixture("washing_machine.json").encode(), KEY.encode())
    assert recover_key(ciphertext) is None


def test_recover_key_bound_covers_the_whole_search(monkeypatch):
    tried = []
    monkeypatch.setattr(crypto, "MAX_KEY_ATTEMPTS", 1)
    monkeypatch.setattr(crypto, "_is_status", lambda plaintext: tried.append(plaintext))
    ciphertext = xor(load_fixture("washing_machine.json").encode(), KEY.encode())
    assert recover_key(ciphertext) is None
    assert len(tried) == 1

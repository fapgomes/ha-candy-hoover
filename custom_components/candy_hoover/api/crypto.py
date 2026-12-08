"""Encoding of appliance payloads and recovery of the XOR key."""

from __future__ import annotations

import itertools
import json
import string

from .const import STATUS_KEYS, Encryption
from .errors import CandyHooverResponseError

KEY_LENGTH = 16
MAX_KEY_ATTEMPTS = 100_000

_KEY_CHARS = (string.ascii_letters + string.digits).encode()
# Plaintext alphabets, tried in order: what a status response is normally made
# of, then anything printable.
_ALPHABETS = (
    frozenset((string.ascii_letters + string.digits + '{}":,.-_ \r\n\t').encode()),
    frozenset(string.printable.encode()),
)


def xor(data: bytes, key: bytes) -> bytes:
    """XOR data with a repeating key."""
    return bytes(byte ^ key[index % len(key)] for index, byte in enumerate(data))


def decode_response(body: str, encryption: Encryption, key: str | None) -> str:
    """Turn a response body into the text the appliance meant."""
    if encryption == Encryption.PLAIN:
        return body
    try:
        raw = bytes.fromhex(body)
        if encryption == Encryption.XOR:
            raw = xor(raw, _key_bytes(key))
        return raw.decode()
    except ValueError as err:
        raise CandyHooverResponseError("Response is not hex-encoded text") from err


def encode_command(params: str, encryption: Encryption, key: str | None) -> str:
    """Turn a command string into what goes on the wire."""
    if encryption == Encryption.PLAIN:
        return params
    raw = params.encode()
    if encryption == Encryption.XOR:
        raw = xor(raw, _key_bytes(key))
    return raw.hex()


def recover_key(ciphertext: bytes) -> str | None:
    """Recover the XOR key from an encrypted status response.

    Every status response names its appliance in a known top-level key. The
    search assumes that name at each plausible offset, which pins most key
    positions, and tries what is left. It gives up after MAX_KEY_ATTEMPTS.
    """
    attempts = 0
    for alphabet in _ALPHABETS:
        columns = [
            [
                char
                for char in _KEY_CHARS
                if all((byte ^ char) in alphabet for byte in ciphertext[position::KEY_LENGTH])
            ]
            for position in range(KEY_LENGTH)
        ]
        if not all(columns):
            continue
        for name in STATUS_KEYS:
            crib = f'"{name}"'.encode()
            for offset in range(1, KEY_LENGTH):
                pools = _pools_for_crib(ciphertext, columns, crib, offset)
                if pools is None:
                    continue
                for candidate in itertools.product(*pools):
                    attempts += 1
                    if attempts > MAX_KEY_ATTEMPTS:
                        return None
                    key = bytes(candidate)
                    if _is_status(xor(ciphertext, key)):
                        return key.decode()
    return None


def _key_bytes(key: str | None) -> bytes:
    if not key:
        raise CandyHooverResponseError("XOR encryption needs a key")
    return key.encode()


def _pools_for_crib(
    ciphertext: bytes, columns: list[list[int]], crib: bytes, offset: int
) -> list[list[int]] | None:
    """Return the key bytes left to try if crib sits at offset, else None."""
    if offset + len(crib) > len(ciphertext):
        return None
    fixed: dict[int, int] = {}
    for index, char in enumerate(crib):
        position = (offset + index) % KEY_LENGTH
        key_byte = ciphertext[offset + index] ^ char
        if key_byte not in columns[position]:
            return None
        if fixed.setdefault(position, key_byte) != key_byte:
            return None
    return [
        [fixed[position]] if position in fixed else columns[position]
        for position in range(KEY_LENGTH)
    ]


def _is_status(plaintext: bytes) -> bool:
    try:
        doc = json.loads(plaintext)
    except ValueError:
        return False
    return isinstance(doc, dict) and len(doc) == 1 and next(iter(doc)) in STATUS_KEYS

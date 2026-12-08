"""HTTP client for the local API of one appliance."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
import json
from typing import Any

import aiohttp

from .const import ApplianceType, Encryption
from .crypto import decode_response, encode_command, recover_key
from .errors import (
    CandyHooverConnectionError,
    CandyHooverResponseError,
    KeyNotFoundError,
)
from .models import detect_appliance_type

# The appliances answer BAD REQUEST when asked too often.
MIN_REQUEST_INTERVAL: float = 3.0
REQUEST_TIMEOUT: float = 10.0

_BAD_REQUEST = "BAD REQUEST"
_sleep = asyncio.sleep


class _HostGate:
    """Lets one request at a time reach an appliance, spaced apart."""

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.last_request: float | None = None


# One gate per appliance, shared by every client that talks to it.
_GATES: dict[str, _HostGate] = {}


class CandyHooverClient:
    """Reads the status of an appliance and sends it commands."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        encryption: Encryption,
        key: str | None = None,
    ) -> None:
        """Remember how to reach the appliance and how it encodes payloads."""
        self.host = host
        self._session = session
        self._encryption = encryption
        self._key = key

    async def read(self) -> dict[str, Any]:
        """Return the current status response."""
        return await self._fetch("http-read.json")

    async def statistics(self) -> dict[str, Any]:
        """Return the usage statistics response."""
        return await self._fetch("http-getStatistics.json")

    async def write(self, params: Mapping[str, int | str]) -> None:
        """Send a command. Parameters go out in the order given."""
        command = "&".join(
            ["Write=1", *(f"{name}={value}" for name, value in params.items())]
        )
        payload = encode_command(command, self._encryption, self._key)
        if self._encryption == Encryption.PLAIN:
            query = f"encrypted=0&{payload}"
        else:
            query = f"encrypted=1&data={payload}"
        status, body = await _get(self._session, self.host, f"http-write.json?{query}")
        if status != 200:
            raise CandyHooverResponseError(f"Command refused with HTTP status {status}")
        if _mentions_bad_request(body, self._encryption, self._key):
            raise CandyHooverResponseError("Command refused with BAD REQUEST")

    async def _fetch(self, endpoint: str) -> dict[str, Any]:
        flag = 0 if self._encryption == Encryption.PLAIN else 1
        status, body = await _get(
            self._session, self.host, f"{endpoint}?encrypted={flag}"
        )
        if status != 200:
            raise CandyHooverResponseError(f"Appliance answered HTTP status {status}")
        return _parse_body(body, self._encryption, self._key)


@dataclass(frozen=True, slots=True)
class Detection:
    """How an appliance encodes payloads, and what kind of appliance it is."""

    encryption: Encryption
    key: str | None
    appliance_type: ApplianceType


async def detect(session: aiohttp.ClientSession, host: str) -> Detection:
    """Work out the encryption mode, the key and the appliance type.

    Tries a plain read first, then an encrypted one that may turn out to be
    only hex-encoded, and recovers the XOR key as a last resort.
    """
    status, body = await _get(session, host, "http-read.json?encrypted=0")
    if status == 200:
        try:
            payload = _parse_body(body, Encryption.PLAIN, None)
            return Detection(Encryption.PLAIN, None, detect_appliance_type(payload))
        except CandyHooverResponseError:
            pass

    status, body = await _get(session, host, "http-read.json?encrypted=1")
    if status != 200:
        raise CandyHooverResponseError(f"Appliance answered HTTP status {status}")
    try:
        ciphertext = bytes.fromhex(body)
    except ValueError as err:
        raise CandyHooverResponseError("Encrypted response is not hex") from err
    if not ciphertext:
        raise CandyHooverResponseError("Appliance sent an empty answer")
    try:
        payload = _parse_body(body, Encryption.HEX, None)
    except CandyHooverResponseError:
        # A refusal that reads without a key means the appliance is busy. No
        # key would turn that answer into a status.
        if _mentions_bad_request(body, Encryption.HEX, None):
            raise
    else:
        return Detection(Encryption.HEX, None, detect_appliance_type(payload))

    # The search is CPU-bound, so it runs off the event loop.
    key = await asyncio.to_thread(recover_key, ciphertext)
    if key is None:
        raise KeyNotFoundError("Could not recover the encryption key")
    payload = _parse_body(body, Encryption.XOR, key)
    return Detection(Encryption.XOR, key, detect_appliance_type(payload))


async def _get(
    session: aiohttp.ClientSession, host: str, path_and_query: str
) -> tuple[int, str]:
    """GET a path on an appliance and return the HTTP status and the body."""
    gate = _GATES.setdefault(host, _HostGate())
    async with gate.lock:
        loop = asyncio.get_running_loop()
        if gate.last_request is not None:
            wait = MIN_REQUEST_INTERVAL - (loop.time() - gate.last_request)
            if wait > 0:
                await _sleep(wait)
        # aiohttp itself repeats a GET once, immediately, when the connection
        # drops before an answer arrives, and that repeat is not spaced. It is
        # left on because it also covers a pooled connection the appliance had
        # already closed, where the first attempt never reached it.
        try:
            async with session.get(
                f"http://{host}/{path_and_query}",
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
            ) as response:
                return response.status, await response.text(errors="replace")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CandyHooverConnectionError(f"Cannot reach {host}: {err!r}") from err
        finally:
            gate.last_request = loop.time()


def _parse_body(body: str, encryption: Encryption, key: str | None) -> dict[str, Any]:
    """Decode a response body into the JSON object it carries."""
    text = decode_response(body, encryption, key)
    try:
        payload = json.loads(text)
    except ValueError as err:
        raise CandyHooverResponseError("Response is not JSON") from err
    if not isinstance(payload, dict):
        raise CandyHooverResponseError("Response is not a JSON object")
    if str(payload.get("response", "")).upper() == _BAD_REQUEST:
        raise CandyHooverResponseError("Appliance answered BAD REQUEST")
    return payload


def _mentions_bad_request(body: str, encryption: Encryption, key: str | None) -> bool:
    texts = [body]
    try:
        texts.append(decode_response(body, encryption, key))
    except CandyHooverResponseError:
        pass
    return any(_BAD_REQUEST in text.upper() for text in texts)

"""HTTP client for the local API of one appliance."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import json
from typing import Any

import aiohttp

from .const import Encryption
from .crypto import decode_response, encode_command
from .errors import CandyHooverConnectionError, CandyHooverResponseError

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

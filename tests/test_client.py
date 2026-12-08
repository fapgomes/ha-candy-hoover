"""Tests for the HTTP client."""

import asyncio
import json

import aiohttp
import pytest

from custom_components.candy_hoover.api import client
from custom_components.candy_hoover.api.client import CandyHooverClient, detect
from custom_components.candy_hoover.api.const import Encryption
from custom_components.candy_hoover.api.crypto import xor
from custom_components.candy_hoover.api.errors import (
    CandyHooverConnectionError,
    CandyHooverResponseError,
)

from . import HEX_VECTOR, HOST, KEY, READ0, READ1, WRITE, load_fixture

WM = load_fixture("washing_machine.json")


def make(session, encryption=Encryption.PLAIN, key=None):
    return CandyHooverClient(session, HOST, encryption, key)


def urls(aioclient_mock):
    return [str(call[1]) for call in aioclient_mock.mock_calls]


async def test_read_plain(session, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    assert await make(session).read() == json.loads(WM)


async def test_read_hex(session, aioclient_mock):
    aioclient_mock.get(READ1, text=WM.encode().hex())
    assert await make(session, Encryption.HEX).read() == json.loads(WM)


async def test_read_xor(session, aioclient_mock):
    aioclient_mock.get(READ1, text=xor(WM.encode(), KEY.encode()).hex())
    assert await make(session, Encryption.XOR, KEY).read() == json.loads(WM)


async def test_read_with_wrong_key_is_a_response_error(session, aioclient_mock):
    aioclient_mock.get(READ1, text=xor(WM.encode(), KEY.encode()).hex())
    with pytest.raises(CandyHooverResponseError):
        await make(session, Encryption.XOR, "0000000000000000").read()


@pytest.mark.parametrize("body", ['{"response":"BAD REQUEST"}', "not json", "[1, 2]", ""])
async def test_read_rejects_bad_bodies(session, aioclient_mock, body):
    aioclient_mock.get(READ0, text=body)
    with pytest.raises(CandyHooverResponseError):
        await make(session).read()


async def test_http_error_status(session, aioclient_mock):
    aioclient_mock.get(READ0, status=500, text="")
    with pytest.raises(CandyHooverResponseError):
        await make(session).read()


@pytest.mark.parametrize("exc", [aiohttp.ClientError, TimeoutError])
async def test_network_failures_become_connection_errors(session, aioclient_mock, exc):
    aioclient_mock.get(READ0, exc=exc)
    with pytest.raises(CandyHooverConnectionError):
        await make(session).read()


async def test_statistics(session, aioclient_mock):
    aioclient_mock.get(
        f"http://{HOST}/http-getStatistics.json?encrypted=0",
        text='{"statusCounters": {"Program1": "3"}}',
    )
    assert await make(session).statistics() == {"statusCounters": {"Program1": "3"}}


async def test_write_plain(session, aioclient_mock):
    aioclient_mock.get(WRITE, text="")
    await make(session).write({"StSt": 1, "DelVal": 60, "Pr": 11, "PrCode": 135})
    assert urls(aioclient_mock) == [
        f"{WRITE}?encrypted=0&Write=1&StSt=1&DelVal=60&Pr=11&PrCode=135"
    ]


async def test_write_hex(session, aioclient_mock):
    aioclient_mock.get(WRITE, text="")
    await make(session, Encryption.HEX).write(
        {"StSt": 1, "DelVl": 60, "PrNm": 13, "PrCode": 77}
    )
    assert urls(aioclient_mock) == [f"{WRITE}?encrypted=1&data={HEX_VECTOR}"]


async def test_write_xor(session, aioclient_mock):
    aioclient_mock.get(WRITE, text="")
    await make(session, Encryption.XOR, KEY).write({"StSt": 3})
    expected = xor(b"Write=1&StSt=3", KEY.encode()).hex()
    assert urls(aioclient_mock) == [f"{WRITE}?encrypted=1&data={expected}"]


@pytest.mark.parametrize(("status", "body"), [(500, ""), (200, '{"response":"BAD REQUEST"}')])
async def test_write_failures(session, aioclient_mock, status, body):
    aioclient_mock.get(WRITE, status=status, text=body)
    with pytest.raises(CandyHooverResponseError):
        await make(session).write({"StSt": 3})


async def test_concurrent_requests_are_spaced(session, aioclient_mock, monkeypatch):
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(client, "MIN_REQUEST_INTERVAL", 3.0)
    monkeypatch.setattr(client, "_sleep", fake_sleep)
    aioclient_mock.get(READ0, text=WM)
    c = make(session)
    await asyncio.gather(c.read(), c.read())
    assert len(sleeps) == 1 and 2.5 < sleeps[0] <= 3.0


async def test_different_hosts_do_not_wait_for_each_other(session, aioclient_mock, monkeypatch):
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(client, "MIN_REQUEST_INTERVAL", 3.0)
    monkeypatch.setattr(client, "_sleep", fake_sleep)
    aioclient_mock.get(READ0, text=WM)
    aioclient_mock.get("http://192.0.2.20/http-read.json?encrypted=0", text=WM)
    await make(session).read()
    await CandyHooverClient(session, "192.0.2.20", Encryption.PLAIN).read()
    assert sleeps == []


@pytest.mark.parametrize(("encryption", "key"), [(Encryption.HEX, None), (Encryption.XOR, KEY)])
async def test_write_rejects_an_encoded_bad_request(session, aioclient_mock, encryption, key):
    body = b'{"response":"BAD REQUEST"}'
    if key:
        body = xor(body, key.encode())
    aioclient_mock.get(WRITE, text=body.hex())
    with pytest.raises(CandyHooverResponseError):
        await make(session, encryption, key).write({"StSt": 3})


async def test_requests_have_a_timeout():
    seen = {}

    class Session:
        def get(self, url, **kwargs):
            seen.update(kwargs)
            raise aiohttp.ClientError

    with pytest.raises(CandyHooverConnectionError):
        await CandyHooverClient(Session(), HOST, Encryption.PLAIN).read()
    assert seen["timeout"].total == client.REQUEST_TIMEOUT


async def test_a_failed_request_still_spaces_the_next_one(session, aioclient_mock, monkeypatch):
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(client, "MIN_REQUEST_INTERVAL", 3.0)
    monkeypatch.setattr(client, "_sleep", fake_sleep)
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    c = make(session)
    for _ in range(2):
        with pytest.raises(CandyHooverConnectionError):
            await c.read()
    assert len(sleeps) == 1 and 2.5 < sleeps[0] <= 3.0


async def test_every_request_to_an_appliance_shares_one_queue(session, aioclient_mock, monkeypatch):
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(client, "MIN_REQUEST_INTERVAL", 3.0)
    monkeypatch.setattr(client, "_sleep", fake_sleep)
    aioclient_mock.get(READ0, text=WM)
    aioclient_mock.get(WRITE, text="")
    await make(session).write({"StSt": 3})
    await make(session).read()
    await detect(session, HOST)
    assert len(sleeps) == 2 and all(2.5 < delay <= 3.0 for delay in sleeps)

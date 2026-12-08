"""Tests for detecting how an appliance talks and what it is."""

import threading

import aiohttp
import pytest

from custom_components.candy_hoover.api import client
from custom_components.candy_hoover.api.client import Detection, detect
from custom_components.candy_hoover.api.const import ApplianceType, Encryption
from custom_components.candy_hoover.api.crypto import xor
from custom_components.candy_hoover.api.errors import (
    CandyHooverConnectionError,
    CandyHooverResponseError,
    KeyNotFoundError,
)

from . import HOST, KEY, READ0, READ1, load_fixture

WM = load_fixture("washing_machine.json")
DW = load_fixture("dishwasher.json")
BAD = '{"response":"BAD REQUEST"}'


async def test_detect_plain(session, aioclient_mock):
    aioclient_mock.get(READ0, text=WM)
    assert await detect(session, HOST) == Detection(
        Encryption.PLAIN, None, ApplianceType.WASHING_MACHINE
    )
    assert aioclient_mock.call_count == 1


async def test_detect_hex(session, aioclient_mock):
    aioclient_mock.get(READ0, text=BAD)
    aioclient_mock.get(READ1, text=WM.encode().hex())
    assert await detect(session, HOST) == Detection(
        Encryption.HEX, None, ApplianceType.WASHING_MACHINE
    )


async def test_detect_xor(session, aioclient_mock):
    aioclient_mock.get(READ0, status=400, text="")
    aioclient_mock.get(READ1, text=xor(DW.encode(), KEY.encode()).hex())
    assert await detect(session, HOST) == Detection(
        Encryption.XOR, KEY, ApplianceType.DISHWASHER
    )


async def test_detect_key_not_found(session, aioclient_mock):
    aioclient_mock.get(READ0, text=BAD)
    aioclient_mock.get(READ1, text=(bytes([0x80]) * 64).hex())
    with pytest.raises(KeyNotFoundError):
        await detect(session, HOST)


async def test_detect_not_hex(session, aioclient_mock):
    aioclient_mock.get(READ0, text="nope")
    aioclient_mock.get(READ1, text="nope")
    with pytest.raises(CandyHooverResponseError):
        await detect(session, HOST)


async def test_detect_unreachable(session, aioclient_mock):
    aioclient_mock.get(READ0, exc=aiohttp.ClientError)
    with pytest.raises(CandyHooverConnectionError):
        await detect(session, HOST)
    assert aioclient_mock.call_count == 1


async def test_detect_rejects_an_http_error_on_the_encrypted_read(session, aioclient_mock):
    aioclient_mock.get(READ0, text=BAD)
    aioclient_mock.get(READ1, status=500, text=xor(WM.encode(), KEY.encode()).hex())
    with pytest.raises(CandyHooverResponseError):
        await detect(session, HOST)


@pytest.mark.parametrize("body", [BAD.encode().hex(), "", b'{"statusNew": {}}'.hex()])
async def test_detect_does_not_ask_for_a_key_when_the_answer_is_readable(session, aioclient_mock, body):
    aioclient_mock.get(READ0, text=BAD)
    aioclient_mock.get(READ1, text=body)
    with pytest.raises(CandyHooverResponseError):
        await detect(session, HOST)


async def test_key_recovery_runs_off_the_event_loop(session, aioclient_mock, monkeypatch):
    threads = []
    recover_key = client.recover_key

    def spy(ciphertext):
        threads.append(threading.current_thread())
        return recover_key(ciphertext)

    monkeypatch.setattr(client, "recover_key", spy)
    aioclient_mock.get(READ0, text=BAD)
    aioclient_mock.get(READ1, text=xor(DW.encode(), KEY.encode()).hex())
    assert (await detect(session, HOST)).key == KEY
    assert threads and threading.current_thread() not in threads

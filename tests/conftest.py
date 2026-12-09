"""Fixtures shared by the tests."""

from unittest.mock import patch

import pytest
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.candy_hoover import coordinator
from custom_components.candy_hoover.api import client


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load the integration under test."""
    return


@pytest.fixture(autouse=True)
def fast_client(monkeypatch):
    """Remove the wait between requests and anything another test left behind."""
    monkeypatch.setattr(client, "MIN_REQUEST_INTERVAL", 0.0)
    monkeypatch.setattr(coordinator, "START_CHECK_INTERVAL", 0.0)
    client._GATES.clear()


@pytest.fixture
def session(hass, aioclient_mock):
    """Return the Home Assistant HTTP session, answered by aioclient_mock."""
    return async_get_clientsession(hass)


@pytest.fixture
def mock_setup_entry():
    """Keep a config flow from really setting up the entry it creates."""
    with patch(
        "custom_components.candy_hoover.async_setup_entry", return_value=True
    ) as mock:
        yield mock

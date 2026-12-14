"""Tests for the dashboard card that comes with the integration."""

import json
from pathlib import Path

from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.setup import async_setup_component

from . import READ0, make_entry, setup_entry, washing_machine

INTEGRATION = Path(__file__).parents[1] / "custom_components" / "candy_hoover"
VERSION = json.loads((INTEGRATION / "manifest.json").read_text())["version"]
URL = f"/candy_hoover/card/{VERSION}/ha-candy-hoover-card.js"
OLD_URL = "/candy_hoover/card/0.0.1/ha-candy-hoover-card.js"
OTHER_CARD = "/hacsfiles/some-other-card/some-other-card.js"


async def set_up(hass, aioclient_mock, lovelace=None):
    """Set up the dashboards, if asked, and then one washing machine."""
    if lovelace is not None:
        assert await async_setup_component(hass, "lovelace", {"lovelace": lovelace})
    aioclient_mock.get(READ0, text=washing_machine())
    entry = make_entry()
    await setup_entry(hass, entry)
    return entry


def resources(hass):
    return [
        (item["type"], item["url"])
        for item in hass.data[LOVELACE_DATA].resources.async_items()
    ]


async def test_the_card_is_served_under_the_version_of_the_integration(
    hass, aioclient_mock, hass_client
):
    await set_up(hass, aioclient_mock)
    client = await hass_client()
    for name in ("ha-candy-hoover-card.js", "render.js"):
        response = await client.get(f"/candy_hoover/card/{VERSION}/{name}")
        assert response.status == 200
        assert await response.text() == (INTEGRATION / "www" / name).read_text()


async def test_the_card_is_added_to_the_dashboard_resources(hass, aioclient_mock):
    await set_up(hass, aioclient_mock, lovelace={})
    assert resources(hass) == [("module", URL)]


async def test_the_card_is_added_once(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, lovelace={})
    second = make_entry()
    await setup_entry(hass, second)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert resources(hass) == [("module", URL)]


async def test_the_card_of_an_older_version_is_replaced(hass, aioclient_mock):
    assert await async_setup_component(hass, "lovelace", {"lovelace": {}})
    collection = hass.data[LOVELACE_DATA].resources
    await collection.async_create_item({"res_type": "module", "url": OTHER_CARD})
    await collection.async_create_item({"res_type": "module", "url": OLD_URL})
    await set_up(hass, aioclient_mock)
    assert resources(hass) == [("module", OTHER_CARD), ("module", URL)]


async def test_resources_kept_in_yaml_are_left_alone(hass, aioclient_mock):
    # Home Assistant cannot change them, so the README tells how to add the
    # card by hand.
    entry = await set_up(hass, aioclient_mock, lovelace={"resource_mode": "yaml"})
    assert resources(hass) == []
    assert entry.state.name == "LOADED"


async def test_the_card_leaves_with_the_last_appliance(hass, aioclient_mock):
    entry = await set_up(hass, aioclient_mock, lovelace={})
    second = make_entry()
    await setup_entry(hass, second)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert resources(hass) == [("module", URL)]
    await hass.config_entries.async_remove(second.entry_id)
    await hass.async_block_till_done()
    assert resources(hass) == []


async def test_the_card_comes_back_with_an_appliance_added_later(
    hass, aioclient_mock
):
    entry = await set_up(hass, aioclient_mock, lovelace={})
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    await setup_entry(hass, make_entry())
    assert resources(hass) == [("module", URL)]

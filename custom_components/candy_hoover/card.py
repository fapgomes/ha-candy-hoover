"""The dashboard card that comes with the integration.

Its files are served under the version of the integration, so that a browser
never mixes files of two releases from its cache. In dashboards whose
resources Home Assistant keeps, the card is added as a resource; those kept in
YAML are left to their owner, as Home Assistant cannot change them.
"""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

CARD_PATH = f"/{DOMAIN}/card"
CARD_FILE = "ha-candy-hoover-card.js"
CARD_DIR = Path(__file__).parent / "www"


async def async_register_card(hass: HomeAssistant) -> None:
    """Serve the card and add it to the dashboard resources."""
    version = (await async_get_integration(hass, DOMAIN)).version
    await hass.http.async_register_static_paths(
        [StaticPathConfig(f"{CARD_PATH}/{version}", str(CARD_DIR), True)]
    )
    url = f"{CARD_PATH}/{version}/{CARD_FILE}"
    if (resources := await _stored_resources(hass)) is None:
        _LOGGER.debug("Dashboard resources are not stored; add %s by hand", url)
        return
    for item in resources.async_items():
        if item["url"] == url:
            return
        if item["url"].startswith(f"{CARD_PATH}/"):
            await resources.async_update_item(
                item["id"], {"res_type": "module", "url": url}
            )
            return
    await resources.async_create_item({"res_type": "module", "url": url})


async def async_unregister_card(hass: HomeAssistant) -> None:
    """Take the card out of the dashboard resources."""
    if (resources := await _stored_resources(hass)) is None:
        return
    for item in resources.async_items():
        if item["url"].startswith(f"{CARD_PATH}/"):
            await resources.async_delete_item(item["id"])


async def _stored_resources(
    hass: HomeAssistant,
) -> ResourceStorageCollection | None:
    """Return the resources Home Assistant keeps, loaded, or None."""
    lovelace = hass.data.get(LOVELACE_DATA)
    if lovelace is None:
        return None
    resources = lovelace.resources
    if not isinstance(resources, ResourceStorageCollection):
        return None
    # The collection is read from storage on first use.
    await resources.async_get_info()
    return resources

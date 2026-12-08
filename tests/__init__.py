"""Tests for the Candy and Hoover Appliances integration."""

from pathlib import Path

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.candy_hoover.api.const import ApplianceType, Encryption
from custom_components.candy_hoover.const import (
    APPLIANCE_NAMES,
    CONF_APPLIANCE_TYPE,
    CONF_ENCRYPTION,
    CONF_KEY,
    DOMAIN,
)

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


def make_entry(
    appliance_type: ApplianceType = ApplianceType.WASHING_MACHINE,
    encryption: Encryption = Encryption.PLAIN,
    key: str | None = None,
) -> MockConfigEntry:
    """Return a config entry for an appliance at HOST."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=APPLIANCE_NAMES[appliance_type],
        data={
            CONF_HOST: HOST,
            CONF_ENCRYPTION: encryption,
            CONF_KEY: key,
            CONF_APPLIANCE_TYPE: appliance_type,
        },
    )


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Add a config entry and set it up."""
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def entity_id_of(
    hass: HomeAssistant, entry: MockConfigEntry, platform: str, key: str
) -> str | None:
    """Return the entity id of one of the entry's entities, by its key."""
    return er.async_get(hass).async_get_entity_id(
        platform, DOMAIN, f"{entry.entry_id}_{key}"
    )


def state_of(
    hass: HomeAssistant, entry: MockConfigEntry, platform: str, key: str
) -> State | None:
    """Return the state of one of the entry's entities, by its key."""
    entity_id = entity_id_of(hass, entry, platform, key)
    return hass.states.get(entity_id) if entity_id else None

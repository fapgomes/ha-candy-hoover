"""Tests for the notifications blueprint that the repository offers."""

from pathlib import Path
import shutil
from types import SimpleNamespace
from unittest.mock import patch

import probatio
import pytest
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from . import READ0, entity_id_of, make_entry, setup_entry, washing_machine

BLUEPRINT = Path("candy_hoover") / "washing_machine_notifications.yaml"
SOURCE = Path(__file__).parents[1] / "blueprints" / "automation" / BLUEPRINT


@pytest.fixture
async def machine(hass, aioclient_mock):
    """Set up a washing machine with tanks and return its config entry."""
    aioclient_mock.get(READ0, text=washing_machine(DetWarn="0", SoftWarn="0"))
    entry = make_entry()
    await setup_entry(hass, entry)
    return entry


@pytest.fixture
async def sent(hass, tmp_path, monkeypatch):
    """Yield a function that sets up the blueprint, and the notifications sent."""
    target = tmp_path / "blueprints" / "automation" / BLUEPRINT
    target.parent.mkdir(parents=True)
    shutil.copy(SOURCE, target)
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))

    phone_entry = MockConfigEntry(domain="mobile_app")
    phone_entry.add_to_hass(hass)
    phone = dr.async_get(hass).async_get_or_create(
        config_entry_id=phone_entry.entry_id, identifiers={("mobile_app", "phone")}
    )
    notifications: list[dict[str, str]] = []

    async def notify(hass, config, variables, context):
        assert config["device_id"] == phone.id
        notifications.append(
            {
                "title": config["title"].async_render(variables),
                "message": config["message"].async_render(variables),
            }
        )

    async def use(**inputs):
        assert await async_setup_component(
            hass,
            "automation",
            {
                "automation": {
                    "use_blueprint": {
                        "path": str(BLUEPRINT),
                        "input": {"notify_device": phone.id, **inputs},
                    }
                }
            },
        )
        await hass.async_block_till_done()
        assert len(hass.states.async_entity_ids("automation")) == 1

    # The phone app itself is not installed with the tests. This stands in for
    # its notify action, with the fields that it takes.
    phone_app = SimpleNamespace(
        ACTION_SCHEMA=cv.DEVICE_ACTION_BASE_SCHEMA.extend(
            {
                probatio.Required("type"): "notify",
                probatio.Required("message"): cv.template,
                probatio.Optional("title"): cv.template,
                probatio.Optional("data"): cv.template_complex,
            }
        ),
        async_call_action_from_config=notify,
    )

    async def platform(hass, domain, automation_type):
        assert domain == "mobile_app"
        return phone_app

    device_automation = "homeassistant.components.device_automation"
    with (
        patch(
            f"{device_automation}.helpers.async_get_device_automation_platform",
            platform,
        ),
        patch(
            f"{device_automation}.action.async_get_device_automation_platform",
            platform,
        ),
    ):
        yield use, notifications


async def change(hass, entity_id, *states):
    for state in states:
        hass.states.async_set(entity_id, state)
        await hass.async_block_till_done()


async def test_a_finished_wash_is_announced(hass, machine, sent):
    use, notifications = sent
    state = entity_id_of(hass, machine, "sensor", "state")
    await use(state_sensor=state)
    await change(hass, state, "running", "finished")
    assert notifications == [
        {"title": "Washing machine", "message": "The wash has finished."}
    ]


async def test_a_machine_found_finished_is_not_announced(hass, machine, sent):
    # After a restart of Home Assistant, or when the machine comes back.
    use, notifications = sent
    state = entity_id_of(hass, machine, "sensor", "state")
    await use(state_sensor=state)
    await change(hass, state, "unavailable", "finished", "unknown", "finished")
    assert notifications == []


async def test_an_error_is_announced(hass, machine, sent):
    use, notifications = sent
    state = entity_id_of(hass, machine, "sensor", "state")
    await use(state_sensor=state)
    await change(hass, state, "running", "error")
    assert notifications == [
        {"title": "Washing machine", "message": "The washing machine reports an error."}
    ]


async def test_an_error_is_announced_with_its_code(hass, machine, sent):
    use, notifications = sent
    state = entity_id_of(hass, machine, "sensor", "state")
    code = entity_id_of(hass, machine, "sensor", "error_code")
    await use(state_sensor=state, error_code_sensor=code)
    hass.states.async_set(code, "7")
    await change(hass, state, "running", "error")
    assert notifications[0]["message"] == (
        "The washing machine reports an error. Code: 7."
    )


async def test_an_empty_tank_is_announced_by_its_name(hass, machine, sent):
    use, notifications = sent
    state = entity_id_of(hass, machine, "sensor", "state")
    detergent = entity_id_of(hass, machine, "binary_sensor", "detergent_tank_empty")
    softener = entity_id_of(hass, machine, "binary_sensor", "softener_tank_empty")
    await use(state_sensor=state, tank_sensors=[detergent, softener])
    hass.states.async_set(softener, "off", {"friendly_name": "Softener tank empty"})
    await hass.async_block_till_done()
    hass.states.async_set(softener, "on", {"friendly_name": "Softener tank empty"})
    await hass.async_block_till_done()
    assert notifications == [
        {"title": "Washing machine", "message": "Softener tank empty."}
    ]


async def test_messages_can_be_changed(hass, machine, sent):
    use, notifications = sent
    state = entity_id_of(hass, machine, "sensor", "state")
    await use(
        state_sensor=state,
        title="Máquina de lavar",
        finished_message="A lavagem terminou.",
    )
    await change(hass, state, "running", "finished")
    assert notifications == [
        {"title": "Máquina de lavar", "message": "A lavagem terminou."}
    ]

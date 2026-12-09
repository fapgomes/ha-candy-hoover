"""Actions of the Candy and Hoover Appliances integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr
import probatio

from .api import commands
from .api.const import ApplianceType
from .const import (
    DOMAIN,
    MAX_DELAY_MINUTES,
    MAX_SOIL_LEVEL,
    MAX_SPIN_SPEED,
    MAX_TEMPERATURE,
)
from .coordinator import CandyHooverCoordinator

SERVICE_START_PROGRAM = "start_program"
ATTR_PROGRAM = "program"
ATTR_PROGRAM_CODE = "program_code"
ATTR_TEMPERATURE = "temperature"
ATTR_SPIN_SPEED = "spin_speed"
ATTR_SOIL_LEVEL = "soil_level"
ATTR_DELAY = "delay"

START_PROGRAM_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_DEVICE_ID): cv.string,
        probatio.Required(ATTR_PROGRAM): cv.positive_int,
        probatio.Optional(ATTR_PROGRAM_CODE): cv.positive_int,
        # Both are required: a machine that is sent neither washes cold and
        # does not spin, which nobody means by leaving a field empty.
        probatio.Required(ATTR_TEMPERATURE): probatio.All(
            probatio.Coerce(int), probatio.Range(min=0, max=MAX_TEMPERATURE)
        ),
        probatio.Required(ATTR_SPIN_SPEED): probatio.All(
            probatio.Coerce(int),
            probatio.Range(min=0, max=MAX_SPIN_SPEED),
            probatio.MultipleOf(commands.SPIN_STEP_RPM),
        ),
        probatio.Optional(ATTR_SOIL_LEVEL): probatio.All(
            probatio.Coerce(int), probatio.Range(min=0, max=MAX_SOIL_LEVEL)
        ),
        probatio.Optional(ATTR_DELAY, default=0): probatio.All(
            probatio.Coerce(int),
            probatio.Range(min=0, max=MAX_DELAY_MINUTES),
            probatio.MultipleOf(commands.DELAY_STEP_MINUTES),
        ),
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions of the integration."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_START_PROGRAM,
        _async_start_program,
        schema=START_PROGRAM_SCHEMA,
    )


async def _async_start_program(call: ServiceCall) -> None:
    """Start a program on a washing machine."""
    coordinator = _coordinator_of(call.hass, call.data[ATTR_DEVICE_ID])
    if coordinator.appliance_type != ApplianceType.WASHING_MACHINE:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="not_supported"
        )
    status = coordinator.data
    # Without a fresh status there is no telling that the appliance at this
    # address is still the washing machine, nor that it takes commands.
    if status is None or not coordinator.last_update_success:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="appliance_unavailable"
        )
    if status.remote_control is False:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="remote_control_off"
        )
    await coordinator.async_start_program(
        commands.start(
            call.data[ATTR_PROGRAM],
            call.data.get(ATTR_PROGRAM_CODE),
            temperature=call.data[ATTR_TEMPERATURE],
            spin_speed=call.data[ATTR_SPIN_SPEED],
            delay=call.data[ATTR_DELAY],
            soil_level=call.data.get(ATTR_SOIL_LEVEL),
        )
    )


def _coordinator_of(hass: HomeAssistant, device_id: str) -> CandyHooverCoordinator:
    """Return the coordinator of the appliance a device stands for."""
    device = dr.async_get(hass).async_get(device_id)
    entry = None
    if device is not None:
        for identifier in device.identifiers:
            if identifier[0] == DOMAIN:
                entry = hass.config_entries.async_get_entry(identifier[1])
    if entry is None or entry.domain != DOMAIN:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="device_not_found"
        )
    if entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="entry_not_loaded"
        )
    return entry.runtime_data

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
from .const import DOMAIN
from .coordinator import CandyHooverCoordinator

SERVICE_START_PROGRAM = "start_program"
ATTR_PROGRAM = "program"
ATTR_PROGRAM_CODE = "program_code"
ATTR_DELAY = "delay"

MAX_DELAY_MINUTES = 1440

START_PROGRAM_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_DEVICE_ID): cv.string,
        probatio.Required(ATTR_PROGRAM): cv.positive_int,
        probatio.Optional(ATTR_PROGRAM_CODE): cv.positive_int,
        probatio.Optional(ATTR_DELAY, default=0): probatio.All(
            probatio.Coerce(int), probatio.Range(min=0, max=MAX_DELAY_MINUTES)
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
    # Without a fresh status there is no telling which field names the
    # appliance expects, nor that it is still the one at this address.
    if status is None or not coordinator.last_update_success:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="appliance_unavailable"
        )
    await coordinator.async_send_command(
        commands.start(
            call.data[ATTR_PROGRAM],
            call.data.get(ATTR_PROGRAM_CODE),
            call.data[ATTR_DELAY],
            uses_prnm=status.uses_prnm,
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

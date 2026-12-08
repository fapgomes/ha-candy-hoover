"""Config flow for the Candy and Hoover Appliances integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import probatio

from .api.client import CandyHooverClient, detect
from .api.const import ApplianceType, Encryption
from .api.crypto import KEY_LENGTH
from .api.errors import (
    CandyHooverConnectionError,
    CandyHooverResponseError,
    KeyNotFoundError,
)
from .api.models import detect_appliance_type
from .const import (
    APPLIANCE_NAMES,
    CONF_APPLIANCE_TYPE,
    CONF_ENCRYPTION,
    CONF_KEY,
    DOMAIN,
)

_SCHEMES = ("http://", "https://")

HOST_SCHEMA = probatio.Schema({probatio.Required(CONF_HOST): str})
KEY_SCHEMA = probatio.Schema({probatio.Required(CONF_KEY): str})


def normalize_host(value: str) -> str:
    """Return the bare address out of what a person typed or pasted."""
    host = value.strip()
    for scheme in _SCHEMES:
        if host.lower().startswith(scheme):
            host = host[len(scheme) :]
            break
    return host.split("/", 1)[0].strip()


class CandyHooverConfigFlow(ConfigFlow, domain=DOMAIN):
    """Sets up one appliance."""

    VERSION = 1

    def __init__(self) -> None:
        """Start with no appliance chosen."""
        self._host = ""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address and work out the rest."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = normalize_host(user_input[CONF_HOST])
            self._async_abort_entries_match({CONF_HOST: host})
            try:
                detection = await detect(async_get_clientsession(self.hass), host)
            except KeyNotFoundError:
                self._host = host
                return await self.async_step_key()
            except CandyHooverConnectionError:
                errors["base"] = "cannot_connect"
            except CandyHooverResponseError:
                errors["base"] = "invalid_response"
            else:
                return self._create_entry(
                    host, detection.encryption, detection.key, detection.appliance_type
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(HOST_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_key(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the encryption key when it could not be recovered."""
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_KEY].strip()
            if len(key) != KEY_LENGTH:
                errors["base"] = "invalid_key"
            else:
                client = CandyHooverClient(
                    async_get_clientsession(self.hass), self._host, Encryption.XOR, key
                )
                try:
                    appliance_type = detect_appliance_type(await client.read())
                except CandyHooverConnectionError:
                    errors["base"] = "cannot_connect"
                except CandyHooverResponseError:
                    errors["base"] = "invalid_key"
                else:
                    return self._create_entry(
                        self._host, Encryption.XOR, key, appliance_type
                    )
        return self.async_show_form(
            step_id="key",
            data_schema=self.add_suggested_values_to_schema(KEY_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Point an entry at the new address of the same appliance."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = normalize_host(user_input[CONF_HOST])
            self._async_abort_entries_match({CONF_HOST: host})
            client = CandyHooverClient(
                async_get_clientsession(self.hass),
                host,
                Encryption(entry.data[CONF_ENCRYPTION]),
                entry.data.get(CONF_KEY),
            )
            try:
                appliance_type = detect_appliance_type(await client.read())
            except CandyHooverConnectionError:
                errors["base"] = "cannot_connect"
            except CandyHooverResponseError:
                errors["base"] = "invalid_response"
            else:
                if appliance_type != entry.data[CONF_APPLIANCE_TYPE]:
                    return self.async_abort(reason="wrong_appliance")
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_HOST: host}
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                HOST_SCHEMA, user_input or {CONF_HOST: entry.data[CONF_HOST]}
            ),
            errors=errors,
        )

    def _create_entry(
        self,
        host: str,
        encryption: Encryption,
        key: str | None,
        appliance_type: ApplianceType,
    ) -> ConfigFlowResult:
        return self.async_create_entry(
            title=APPLIANCE_NAMES[appliance_type],
            data={
                CONF_HOST: host,
                CONF_ENCRYPTION: encryption.value,
                CONF_KEY: key,
                CONF_APPLIANCE_TYPE: appliance_type.value,
            },
        )

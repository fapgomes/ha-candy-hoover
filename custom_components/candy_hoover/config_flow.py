"""Config flow for the Candy and Hoover Appliances integration."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import (
    CONF_HOST,
    CONF_NAME,
    REVOLUTIONS_PER_MINUTE,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import probatio

from .api.client import CandyHooverClient, detect
from .api.commands import SPIN_STEP_RPM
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
    CONF_PROGRAMS,
    DOMAIN,
    MAX_SOIL_LEVEL,
    MAX_SPIN_SPEED,
    MAX_TEMPERATURE,
)
from .known_programs import (
    TRANSLATION_KEY,
    KnownModel,
    async_known_programs_to_add,
    async_models_with_programs_to_add,
)
from .programs import Program, saved_programs

_SCHEMES = ("http://", "https://")

HOST_SCHEMA = probatio.Schema({probatio.Required(CONF_HOST): str})
# The key is a secret, so the form does not show it as it is typed.
KEY_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_KEY): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
    }
)

CONF_SELECTED = "selected"
CONF_MODEL = "model"


def _whole_number(**limits: Any) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(min=0, mode=NumberSelectorMode.BOX, **limits)
    )


# The keys are the fields of Program.
PROGRAM_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_NAME): TextSelector(),
        probatio.Required("program"): _whole_number(step=1),
        probatio.Optional("program_code"): _whole_number(step=1),
        probatio.Required("temperature"): _whole_number(
            max=MAX_TEMPERATURE,
            step=1,
            unit_of_measurement=UnitOfTemperature.CELSIUS,
        ),
        probatio.Required("spin_speed"): _whole_number(
            max=MAX_SPIN_SPEED,
            step=SPIN_STEP_RPM,
            unit_of_measurement=REVOLUTIONS_PER_MINUTE,
        ),
        probatio.Optional("soil_level"): _whole_number(max=MAX_SOIL_LEVEL, step=1),
        probatio.Optional("duration"): _whole_number(
            step=1, unit_of_measurement=UnitOfTime.MINUTES
        ),
    }
)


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

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> CandyHooverOptionsFlow:
        """Return the flow that keeps the programs of a washing machine."""
        return CandyHooverOptionsFlow()

    @classmethod
    @callback
    def async_supports_options_flow(cls, config_entry: ConfigEntry) -> bool:
        """Only washing machines can be started, so only they have programs."""
        return config_entry.data[CONF_APPLIANCE_TYPE] == ApplianceType.WASHING_MACHINE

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


class CandyHooverOptionsFlow(OptionsFlowWithReload):
    """Keeps the programs a person saved for a washing machine.

    Every change is saved on its own and reloads the entry, so that the program
    selector shows it.
    """

    def __init__(self) -> None:
        """Start with no program picked for editing and no model chosen."""
        self._editing: Program | None = None
        self._model: KnownModel | None = None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer what can be done with the programs there are."""
        programs = saved_programs(self.config_entry)
        menu = ["add_program"]
        if await async_models_with_programs_to_add(self.hass, programs):
            menu.append("add_known_programs")
        if programs:
            menu += ["edit_program", "remove_program"]
        return self.async_show_menu(step_id="init", menu_options=menu)

    async def async_step_add_program(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Save the program selected on the machine under a name."""
        programs = saved_programs(self.config_entry)
        errors: dict[str, str] = {}
        if user_input is not None:
            program, errors = _validated(user_input, programs)
            if program is not None:
                return self._save([*programs, program])
        return self.async_show_form(
            step_id="add_program",
            data_schema=self.add_suggested_values_to_schema(
                PROGRAM_SCHEMA, user_input or await self._selected_on_the_machine()
            ),
            errors=errors,
        )

    async def async_step_add_known_programs(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask which model the machine is, as it does not say."""
        models = await async_models_with_programs_to_add(
            self.hass, saved_programs(self.config_entry)
        )
        if user_input is not None:
            self._model = models[user_input[CONF_MODEL]]
            return await self.async_step_add_known_programs_of_model()
        return self.async_show_form(
            step_id="add_known_programs",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_MODEL): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=key, label=model.name)
                                for key, model in models.items()
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_add_known_programs_of_model(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Save the chosen ones of the programs known for the model."""
        model = self._model
        assert model is not None
        programs = saved_programs(self.config_entry)
        to_add = await async_known_programs_to_add(self.hass, model, programs)
        if user_input is not None:
            chosen = set(user_input[CONF_PROGRAMS])
            return self._save(
                [*programs, *(p for key, p in to_add.items() if key in chosen)]
            )
        return self.async_show_form(
            step_id="add_known_programs_of_model",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_PROGRAMS): SelectSelector(
                        SelectSelectorConfig(
                            options=list(to_add),
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                            translation_key=TRANSLATION_KEY,
                        )
                    )
                }
            ),
            description_placeholders={"model": model.name},
        )

    async def async_step_edit_program(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask which program to change."""
        programs = {program.name: program for program in saved_programs(self.config_entry)}
        if user_input is not None:
            self._editing = programs[user_input[CONF_SELECTED]]
            return await self.async_step_edit_program_details()
        return self.async_show_form(
            step_id="edit_program",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_SELECTED): SelectSelector(
                        SelectSelectorConfig(
                            options=list(programs), mode=SelectSelectorMode.DROPDOWN
                        )
                    )
                }
            ),
        )

    async def async_step_edit_program_details(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the program that was picked."""
        editing = self._editing
        assert editing is not None
        programs = saved_programs(self.config_entry)
        errors: dict[str, str] = {}
        if user_input is not None:
            others = [program for program in programs if program != editing]
            changed, errors = _validated(user_input, others)
            if changed is not None:
                return self._save(
                    [changed if program == editing else program for program in programs]
                )
        return self.async_show_form(
            step_id="edit_program_details",
            data_schema=self.add_suggested_values_to_schema(
                PROGRAM_SCHEMA, user_input or asdict(editing)
            ),
            errors=errors,
        )

    async def async_step_remove_program(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask which programs to remove."""
        programs = saved_programs(self.config_entry)
        if user_input is not None:
            removed = set(user_input[CONF_PROGRAMS])
            return self._save([p for p in programs if p.name not in removed])
        return self.async_show_form(
            step_id="remove_program",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_PROGRAMS): SelectSelector(
                        SelectSelectorConfig(
                            options=[program.name for program in programs],
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
        )

    async def _selected_on_the_machine(self) -> dict[str, int]:
        """Return the program the machine has selected at this moment.

        It is read again rather than taken from the last poll, which may be
        from before the person turned the dial. Nothing is returned while the
        machine does not answer.
        """
        entry = self.config_entry
        if entry.state is not ConfigEntryState.LOADED:
            return {}
        coordinator = entry.runtime_data
        await coordinator.async_refresh()
        status = coordinator.data
        if not coordinator.last_update_success or status is None:
            return {}
        reported = {
            "program": status.program,
            "program_code": status.program_code,
            "temperature": status.temperature,
            "spin_speed": status.spin_speed,
            "soil_level": status.soil_level,
            # An idle machine reports the duration of the program selected on
            # it as its remaining time; 0 is no duration at all.
            "duration": status.remaining_minutes or None,
        }
        return {key: value for key, value in reported.items() if value is not None}

    def _save(self, programs: list[Program]) -> ConfigFlowResult:
        return self.async_create_entry(
            data={
                **self.config_entry.options,
                CONF_PROGRAMS: [asdict(program) for program in programs],
            }
        )


def _validated(
    user_input: dict[str, Any], others: list[Program]
) -> tuple[Program | None, dict[str, str]]:
    """Return the program a form describes, or what is wrong with it.

    The numbers of a form arrive as floats. Names tell programs apart in the
    selector, so two may not differ only in case or in spaces around them.
    """
    errors: dict[str, str] = {}
    name = user_input[CONF_NAME].strip()
    if not name:
        errors[CONF_NAME] = "name_required"
    elif name.casefold() in {other.name.casefold() for other in others}:
        errors[CONF_NAME] = "name_exists"
    spin_speed = int(user_input["spin_speed"])
    if spin_speed % SPIN_STEP_RPM:
        errors["spin_speed"] = "spin_speed_step"
    if errors:
        return None, errors

    def optional(key: str) -> int | None:
        value = user_input.get(key)
        return None if value is None else int(value)

    program = Program(
        name=name,
        program=int(user_input["program"]),
        program_code=optional("program_code"),
        temperature=int(user_input["temperature"]),
        spin_speed=spin_speed,
        soil_level=optional("soil_level"),
        duration=optional("duration"),
    )
    return program, {}

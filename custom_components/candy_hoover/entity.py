"""Base class of the Candy and Hoover Appliances entities."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import CandyHooverCoordinator


class CandyHooverEntity(CoordinatorEntity[CandyHooverCoordinator]):
    """An entity of one appliance, fed by its coordinator."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: CandyHooverCoordinator, description: EntityDescription
    ) -> None:
        """Attach the entity to the appliance's device."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
        )


class CandyHooverStartSettingEntity(CandyHooverEntity):
    """An entity that holds one of the choices the Start button sends.

    The choice is kept in Home Assistant, so it can be made whether or not the
    appliance is answering.
    """

    @property
    def available(self) -> bool:
        """Return True: nothing has to be asked of the appliance."""
        return True

    async def async_added_to_hass(self) -> None:
        """Follow the choices, which other entities change as well."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.start_settings.async_add_listener(
                self.async_write_ha_state
            )
        )

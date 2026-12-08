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

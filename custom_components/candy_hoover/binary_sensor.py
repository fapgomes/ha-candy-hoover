"""Binary sensors of the Candy and Hoover Appliances integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api.const import ApplianceType
from .coordinator import CandyHooverConfigEntry
from .entity import CandyHooverEntity


@dataclass(frozen=True, kw_only=True)
class CandyHooverBinarySensorDescription(BinarySensorEntityDescription):
    """A binary sensor, and how to read its value from a status."""

    value_fn: Callable[[Any], bool | None]


BINARY_SENSORS: dict[
    ApplianceType, tuple[CandyHooverBinarySensorDescription, ...]
] = {
    ApplianceType.WASHING_MACHINE: (
        CandyHooverBinarySensorDescription(
            key="remote_control",
            translation_key="remote_control",
            entity_category=EntityCategory.DIAGNOSTIC,
            value_fn=lambda status: status.remote_control,
        ),
    ),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CandyHooverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the binary sensors of the appliance behind a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        CandyHooverBinarySensor(coordinator, description)
        for description in BINARY_SENSORS.get(coordinator.appliance_type, ())
    )


class CandyHooverBinarySensor(CandyHooverEntity, BinarySensorEntity):
    """A yes/no value read from the appliance status."""

    entity_description: CandyHooverBinarySensorDescription

    @property
    def is_on(self) -> bool | None:
        """Return the value, or None before the first successful poll."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

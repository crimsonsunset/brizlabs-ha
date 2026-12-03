"""Numeric BrizLabs DPs: countdown, speed, sensitivity, pixels, scenes."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .codec import as_int
from .const import DOMAIN, NUMBER_DPS
from .coordinator import BrizlabsCoordinator
from .entity import BrizlabsEntity, async_add_per_device


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add a number for each known DP the device actually reports."""
    coordinator: BrizlabsCoordinator = hass.data[DOMAIN][entry.entry_id]

    def _factory(device_id: str, dps: dict[str, Any]) -> list[BrizlabsNumber]:
        return [
            BrizlabsNumber(coordinator, device_id, spec)
            for spec in NUMBER_DPS
            if spec["key"] in dps
        ]

    async_add_per_device(coordinator, async_add_entities, _factory)


class BrizlabsNumber(BrizlabsEntity, NumberEntity):
    """One integer DP with a fixed range."""

    def __init__(self, coordinator: BrizlabsCoordinator, device_id: str, spec: dict[str, Any]) -> None:
        super().__init__(coordinator, device_id, spec["key"], spec["name"])
        self._attr_native_min_value = spec["min"]
        self._attr_native_max_value = spec["max"]
        self._attr_native_step = 1
        if spec["unit"]:
            self._attr_native_unit_of_measurement = spec["unit"]

    @property
    def native_value(self) -> float | None:
        """Current DP value."""
        return as_int(self.dp())

    async def async_set_native_value(self, value: float) -> None:
        """Write the DP as an int."""
        await self.async_issue({self._dp_key: int(value)})

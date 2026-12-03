"""Read-only pixel count reported by the string."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .codec import as_int
from .const import DOMAIN, DP_PIXELS
from .coordinator import BrizlabsCoordinator
from .entity import BrizlabsEntity, async_add_per_device


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the reported pixel count when the device has `light_pixel`."""
    coordinator: BrizlabsCoordinator = hass.data[DOMAIN][entry.entry_id]

    def _factory(device_id: str, dps: dict[str, Any]) -> list[BrizlabsPixelSensor]:
        if DP_PIXELS not in dps:
            return []
        return [BrizlabsPixelSensor(coordinator, device_id)]

    async_add_per_device(coordinator, async_add_entities, _factory)


class BrizlabsPixelSensor(BrizlabsEntity, SensorEntity):
    """Actual LED count. The settable count is the number entity."""

    def __init__(self, coordinator: BrizlabsCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, DP_PIXELS, "Pixels")

    @property
    def native_value(self) -> int | None:
        """Reported pixel count."""
        return as_int(self.dp())

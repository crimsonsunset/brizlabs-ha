"""Music preset select for BrizLabs."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .codec import as_int
from .const import DOMAIN, DP_MUSIC, MUSIC_OPTIONS
from .coordinator import BrizlabsCoordinator
from .entity import BrizlabsEntity, async_add_per_device


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the music preset when the device reports `device_music`."""
    coordinator: BrizlabsCoordinator = hass.data[DOMAIN][entry.entry_id]

    def _factory(device_id: str, dps: dict[str, Any]) -> list[BrizlabsMusicSelect]:
        if DP_MUSIC not in dps:
            return []
        return [BrizlabsMusicSelect(coordinator, device_id)]

    async_add_per_device(coordinator, async_add_entities, _factory)


class BrizlabsMusicSelect(BrizlabsEntity, SelectEntity):
    """`device_music` 0-7."""

    _attr_options = list(MUSIC_OPTIONS)

    def __init__(self, coordinator: BrizlabsCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, DP_MUSIC, "Music")

    @property
    def current_option(self) -> str | None:
        """The preset index as a string option."""
        raw = as_int(self.dp())
        if raw is None:
            return None
        option = str(raw)
        if option not in self._attr_options:
            return None
        return option

    async def async_select_option(self, option: str) -> None:
        """Send the preset index."""
        await self.async_issue({DP_MUSIC: int(option)})

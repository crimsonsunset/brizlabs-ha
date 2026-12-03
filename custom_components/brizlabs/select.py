"""Music preset and scene selects for BrizLabs."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .codec import as_int, build_scene_command
from .const import (
    DOMAIN,
    DP_MUSIC,
    DP_SCENE,
    DP_SCENE_COLOURS,
    DP_SPEED,
    MUSIC_OPTIONS,
    SCENES,
)
from .coordinator import BrizlabsCoordinator
from .entity import BrizlabsEntity, async_add_per_device


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the music preset and scene picker for the DPs each device reports."""
    coordinator: BrizlabsCoordinator = hass.data[DOMAIN][entry.entry_id]

    def _factory(device_id: str, dps: dict[str, Any]) -> list[SelectEntity]:
        entities: list[SelectEntity] = []
        if DP_MUSIC in dps:
            entities.append(BrizlabsMusicSelect(coordinator, device_id))
        if DP_SCENE in dps:
            entities.append(BrizlabsSceneSelect(coordinator, device_id))
        return entities

    async_add_per_device(coordinator, async_add_entities, _factory)


class BrizlabsSceneSelect(BrizlabsEntity, SelectEntity):
    """`fixed_scene_1` 1-20, shown by the Rino app's scene names."""

    _attr_options = list(SCENES)

    def __init__(self, coordinator: BrizlabsCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, DP_SCENE, "Scene")

    @property
    def current_option(self) -> str | None:
        """Name of the scene index the cloud last held."""
        index = as_int(self.dp())
        if index is None or not 1 <= index <= len(SCENES):
            return None
        return SCENES[index - 1]

    async def async_select_option(self, option: str) -> None:
        """Switch to the scene, keeping the current scene colours and speed."""
        await self.async_issue(
            build_scene_command(
                SCENES.index(option) + 1,
                self.dp(DP_SCENE_COLOURS) or None,
                as_int(self.dp(DP_SPEED)),
            )
        )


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

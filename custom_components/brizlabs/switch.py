"""Direction switch for BrizLabs animations."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .codec import dp_bool
from .const import DOMAIN, DP_DIRECTION, DP_SWITCH

DIRECTION_REPOWER_DELAY_SECONDS = 3
from .coordinator import BrizlabsCoordinator
from .entity import BrizlabsEntity, async_add_per_device


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the direction switch when the device reports `isForward`."""
    coordinator: BrizlabsCoordinator = hass.data[DOMAIN][entry.entry_id]

    def _factory(device_id: str, dps: dict[str, Any]) -> list[BrizlabsDirectionSwitch]:
        if DP_DIRECTION not in dps:
            return []
        return [BrizlabsDirectionSwitch(coordinator, device_id)]

    async_add_per_device(coordinator, async_add_entities, _factory)


class BrizlabsDirectionSwitch(BrizlabsEntity, SwitchEntity):
    """On means the animation runs forward."""

    def __init__(self, coordinator: BrizlabsCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, DP_DIRECTION, "Forward")

    @property
    def is_on(self) -> bool:
        """Cloud `isForward`."""
        state = dp_bool(self.dp())
        if state is None:
            return False
        return state

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Run the animation forward."""
        await self._set_direction(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Run the animation in reverse."""
        await self._set_direction(False)

    async def _set_direction(self, is_forward: bool) -> None:
        """Write `isForward`, then power back on if the lights were on.

        The controller switches itself off on any `isForward` write, even with
        `switch_led: True` in the same body. A separate power-on a few seconds
        later sticks (tested live Dec 3, 2026).
        """
        was_on = dp_bool(self.dp(DP_SWITCH)) is True
        await self.async_issue({DP_DIRECTION: is_forward})
        if not was_on:
            return
        await asyncio.sleep(DIRECTION_REPOWER_DELAY_SECONDS)
        await self.async_issue({DP_SWITCH: True})

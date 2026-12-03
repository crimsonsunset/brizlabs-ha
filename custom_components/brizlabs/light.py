"""BrizLabs light: power, brightness, HSV, and work mode."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_HS_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .codec import as_int, build_light_command, cloud_brightness_to_ha, colour_from_hex, dp_bool
from .const import DP_BRIGHTNESS, DP_COLOUR, DP_SWITCH, DP_WORK_MODE, DOMAIN, WORK_MODES
from .coordinator import BrizlabsCoordinator
from .entity import BrizlabsEntity, async_add_per_device


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """One light per device that reports `switch_led`."""
    coordinator: BrizlabsCoordinator = hass.data[DOMAIN][entry.entry_id]

    def _factory(device_id: str, dps: dict[str, Any]) -> list[BrizlabsLight]:
        if DP_SWITCH not in dps:
            return []
        return [BrizlabsLight(coordinator, device_id)]

    async_add_per_device(coordinator, async_add_entities, _factory)


class BrizlabsLight(BrizlabsEntity, LightEntity):
    """Power, brightness, colour, and effect on one propsIssue."""

    def __init__(self, coordinator: BrizlabsCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "light", None)

    def _reported_dps(self) -> set[str]:
        """DP keys from the last successful poll for this device."""
        return set((self._bucket().get("dps") or {}).keys())

    @property
    def supported_color_modes(self) -> set[ColorMode]:
        """Only advertise modes the device actually reports."""
        dps = self._reported_dps()
        if DP_COLOUR in dps:
            return {ColorMode.HS}
        if DP_BRIGHTNESS in dps:
            return {ColorMode.BRIGHTNESS}
        return {ColorMode.ONOFF}

    @property
    def color_mode(self) -> ColorMode | None:
        """Active mode among the supported set."""
        modes = self.supported_color_modes
        if ColorMode.HS in modes:
            return ColorMode.HS
        if ColorMode.BRIGHTNESS in modes:
            return ColorMode.BRIGHTNESS
        if ColorMode.ONOFF in modes:
            return ColorMode.ONOFF
        return None

    @property
    def available(self) -> bool:
        """Unavailable when the switch DP is missing or the poll failed."""
        dps = self._bucket().get("dps") or {}
        if DP_SWITCH not in dps:
            return False
        return super().available

    @property
    def is_on(self) -> bool:
        """Cloud `switch_led`."""
        state = dp_bool(self.dp(DP_SWITCH))
        if state is None:
            return False
        return state

    @property
    def brightness(self) -> int | None:
        """Cloud percent scaled to 0-255."""
        if DP_BRIGHTNESS not in self._reported_dps():
            return None
        raw = as_int(self.dp(DP_BRIGHTNESS))
        if raw is None:
            return None
        return cloud_brightness_to_ha(raw)

    @property
    def hs_color(self) -> tuple[float, float] | None:
        """Hue and saturation from `colour_data`."""
        if DP_COLOUR not in self._reported_dps():
            return None
        return colour_from_hex(self.dp(DP_COLOUR))

    @property
    def effect_list(self) -> list[str] | None:
        """Work modes, when the device reports that DP."""
        if DP_WORK_MODE not in self._reported_dps():
            return None
        return list(WORK_MODES)

    @property
    def supported_features(self) -> LightEntityFeature:
        """Effects only when the device reports `work_mode`."""
        if self.effect_list:
            return LightEntityFeature.EFFECT
        return LightEntityFeature(0)

    @property
    def effect(self) -> str | None:
        """Current `work_mode` when it is one we know."""
        if DP_WORK_MODE not in self._reported_dps():
            return None
        mode = self.dp(DP_WORK_MODE)
        if isinstance(mode, str) and mode in WORK_MODES:
            return mode
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on, and apply brightness, color, or effect in the same call."""
        current = as_int(self.dp(DP_BRIGHTNESS)) if DP_BRIGHTNESS in self._reported_dps() else None
        data = build_light_command(
            brightness=kwargs.get(ATTR_BRIGHTNESS) if DP_BRIGHTNESS in self._reported_dps() else None,
            hs_color=kwargs.get(ATTR_HS_COLOR) if DP_COLOUR in self._reported_dps() else None,
            effect=kwargs.get(ATTR_EFFECT) if DP_WORK_MODE in self._reported_dps() else None,
            current_brightness_pct=current,
            current_colour=self.dp(DP_COLOUR) if DP_COLOUR in self._reported_dps() and isinstance(self.dp(DP_COLOUR), str) else None,
            allowed_keys=self._reported_dps(),
        )
        await self.async_issue(data)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the string off."""
        await self.async_issue({DP_SWITCH: False})
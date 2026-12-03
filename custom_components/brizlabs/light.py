"""BrizLabs light: power, brightness, HSV, and work mode."""

from __future__ import annotations

import asyncio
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
from homeassistant.util.color import color_hs_to_RGB, color_RGB_to_hs

from .codec import (
    as_int,
    build_light_command,
    build_scene_command,
    cloud_brightness_to_ha,
    colour_from_hex,
    dp_bool,
    set_scene_colour,
)
from .const import (
    DOMAIN,
    DP_BRIGHTNESS,
    DP_COLOUR,
    DP_MUSIC,
    DP_SCENE,
    DP_SCENE_COLOURS,
    DP_SPEED,
    DP_SWITCH,
    DP_WORK_MODE,
    SCENE_COLOUR_SLOTS,
    WORK_MODES,
)
from .coordinator import BrizlabsCoordinator
from .entity import BrizlabsEntity, async_add_per_device

POWER_SETTLE_SECONDS = 2


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """One light per device that reports `switch_led`."""
    coordinator: BrizlabsCoordinator = hass.data[DOMAIN][entry.entry_id]

    def _factory(device_id: str, dps: dict[str, Any]) -> list[LightEntity]:
        if DP_SWITCH not in dps:
            return []
        lights: list[LightEntity] = [BrizlabsLight(coordinator, device_id)]
        if DP_SCENE_COLOURS in dps:
            lights.extend(BrizlabsSceneColour(coordinator, device_id, slot) for slot in range(SCENE_COLOUR_SLOTS))
        return lights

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
        """Power on when off, then apply brightness, color, or effect as a separate write."""
        reported = self._reported_dps()
        current = as_int(self.dp(DP_BRIGHTNESS)) if DP_BRIGHTNESS in reported else None
        data = build_light_command(
            brightness=kwargs.get(ATTR_BRIGHTNESS) if DP_BRIGHTNESS in reported else None,
            hs_color=kwargs.get(ATTR_HS_COLOR) if DP_COLOUR in reported else None,
            effect=kwargs.get(ATTR_EFFECT) if DP_WORK_MODE in reported else None,
            current_brightness_pct=current,
            current_colour=self.dp(DP_COLOUR) if DP_COLOUR in reported and isinstance(self.dp(DP_COLOUR), str) else None,
            current_scene=as_int(self.dp(DP_SCENE)),
            current_music=as_int(self.dp(DP_MUSIC)),
            scene_colours=self.dp(DP_SCENE_COLOURS) or None,
            speed=as_int(self.dp(DP_SPEED)),
            allowed_keys=reported,
        )
        if not self.is_on:
            await self.async_issue({DP_SWITCH: True})
            if data:
                await asyncio.sleep(POWER_SETTLE_SECONDS)
        if data:
            await self.async_issue(data)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the string off."""
        await self.async_issue({DP_SWITCH: False})


class BrizlabsSceneColour(BrizlabsEntity, LightEntity):
    """One colour slot of the current scene (`fixed_scene_3`), shown as a colour wheel.

    On = the slot holds a colour. Off = the slot is dropped and later slots shift down.
    Any change switches the string into scene mode on its current scene.
    """

    _attr_color_mode = ColorMode.HS

    def __init__(self, coordinator: BrizlabsCoordinator, device_id: str, slot: int) -> None:
        super().__init__(coordinator, device_id, DP_SCENE_COLOURS, f"Scene colour {slot + 1}")
        self._slot = slot
        self._attr_supported_color_modes = {ColorMode.HS}
        self._attr_unique_id = f"{device_id}_{DP_SCENE_COLOURS}_{slot}"

    def _colour(self) -> str | None:
        """This slot's RRGGBB, or None when the list is shorter."""
        value = self.dp()
        parts = value.split(",") if isinstance(value, str) else []
        if self._slot >= len(parts) or len(parts[self._slot]) != 6:
            return None
        return parts[self._slot]

    @property
    def is_on(self) -> bool:
        """The slot holds a colour."""
        return self._colour() is not None

    @property
    def hs_color(self) -> tuple[float, float] | None:
        """The slot colour as hue and saturation."""
        colour = self._colour()
        if colour is None:
            return None
        try:
            red, green, blue = bytes.fromhex(colour)
        except ValueError:
            return None
        return color_RGB_to_hs(red, green, blue)

    async def _write(self, colour: str | None) -> None:
        """Write the colour list with this slot changed, keeping scene and speed."""
        await self.async_issue(
            build_scene_command(
                as_int(self.dp(DP_SCENE)) or 1,
                set_scene_colour(self.dp(), self._slot, colour),
                as_int(self.dp(DP_SPEED)),
            )
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Set the slot to the picked colour, or white when none was picked and the slot is empty."""
        hs = kwargs.get(ATTR_HS_COLOR)
        if hs is None:
            colour = self._colour() or "ffffff"
        else:
            colour = "".join(f"{channel:02x}" for channel in color_hs_to_RGB(*hs))
        await self._write(colour)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Drop the slot from the list."""
        await self._write(None)
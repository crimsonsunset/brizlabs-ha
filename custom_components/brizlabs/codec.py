"""DP packing and response parsing. No network, no Home Assistant."""

from __future__ import annotations

import base64
from typing import Any

from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

try:
    from .const import (
        DP_BRIGHTNESS,
        DP_COLOUR,
        DP_MUSIC,
        DP_SCENE,
        DP_SCENE_COLOURS,
        DP_SPEED,
        DP_WORK_MODE,
        LOGIN_PASSWORD_AES_KEY,
        SCENES_WITHOUT_COLOURS,
    )
except ImportError:  # self_check.py loads this file without the HA package
    from const import (
        DP_BRIGHTNESS,
        DP_COLOUR,
        DP_MUSIC,
        DP_SCENE,
        DP_SCENE_COLOURS,
        DP_SPEED,
        DP_WORK_MODE,
        LOGIN_PASSWORD_AES_KEY,
        SCENES_WITHOUT_COLOURS,
    )


def encrypt_login_password(plain_password: str, millis: int | None = None) -> str:
    """AES-ECB-PKCS5 of `<password>:<millis>`, matching the Rino Android login."""
    if millis is None:
        import time

        millis = int(time.time() * 1000)
    payload = f"{plain_password}:{millis}".encode("utf-8")
    cipher = AES.new(LOGIN_PASSWORD_AES_KEY.encode("utf-8"), AES.MODE_ECB)
    encrypted = cipher.encrypt(pad(payload, AES.block_size))
    return base64.b64encode(encrypted).decode("ascii")


def cloud_brightness_to_ha(value: int | float) -> int:
    """Map a cloud brightness percent (0-100) to Home Assistant 0-255."""
    clamped = max(0, min(100, int(value)))
    return max(0, min(255, round(clamped * 255 / 100)))


def ha_brightness_to_cloud(value: int | float) -> int:
    """Map a Home Assistant brightness (0-255) to a cloud percent (0-100)."""
    clamped = max(0, min(255, int(value)))
    converted = round(clamped * 100 / 255)
    if clamped > 0 and converted < 1:
        return 1
    return max(0, min(100, converted))


def colour_to_hex(hue: float, saturation: float, brightness_pct: int) -> str:
    """Pack HA hue (0-360) and saturation (0-100) into `HHHHSSSSVVVV`.

    V is the cloud brightness percent times 10 (0-1000), not a separate HA channel.
    """
    hue_int = max(0, min(360, int(round(hue))))
    sat_int = max(0, min(1000, int(round(saturation * 10))))
    value_int = max(0, min(1000, int(round(brightness_pct * 10))))
    return f"{hue_int:04x}{sat_int:04x}{value_int:04x}"


def colour_from_hex(raw: str) -> tuple[float, float] | None:
    """Unpack `HHHHSSSSVVVV` into `(hue, saturation 0-100)`.

    Brightness is read from `bright_value`, so V is ignored here.
    """
    if not isinstance(raw, str) or len(raw) != 12:
        return None
    try:
        hue = int(raw[0:4], 16)
        saturation = int(raw[4:8], 16)
    except ValueError:
        return None
    return float(max(0, min(360, hue))), max(0.0, min(100.0, saturation / 10))


def as_bool(value: Any) -> bool:
    """Coerce a DP value to bool. The cloud sends real bools and sometimes strings."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "on"}
    return False


def dp_bool(value: Any) -> bool | None:
    """Return None when the DP is missing so the entity can go unavailable."""
    if value is None:
        return None
    return as_bool(value)


def as_int(value: Any) -> int | None:
    """Coerce a DP value to int, or None when it is missing or junk."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            return int(value)
        except (ValueError, OverflowError):
            return None
    if isinstance(value, str):
        try:
            return int(float(value))
        except (ValueError, OverflowError):
            return None
    return None


def build_light_command(
    *,
    brightness: int | None = None,
    hs_color: tuple[float, float] | None = None,
    effect: str | None = None,
    current_brightness_pct: int | None = None,
    current_colour: str | None = None,
    current_scene: int | None = None,
    current_music: int | None = None,
    scene_colours: str | None = None,
    speed: int | None = None,
    allowed_keys: set[str] | None = None,
) -> dict[str, Any]:
    """DP payload for the attributes of one light turn-on. Never includes `switch_led`.

    The scene effect goes through `build_scene_command` with `scene_colours` and `speed`.

    Power goes in its own write: `switch_led: true` bundled with a mode change
    switches a lit controller off (tested live Dec 3, 2026).
    `work_mode` alone is ignored; each mode only switches with its own DP
    (`colour_data`, `fixed_scene_1`, `device_music`), so an effect carries the current one.
    Colour falls back to white and music to pattern 1 when nothing is known.
    A color write also sets `work_mode` to colour unless the caller passed an effect.
    A brightness-only write re-packs the current colour so V tracks the new percent.
    """
    data: dict[str, Any] = {}
    if effect == "scene":
        data.update(build_scene_command(current_scene or 1, scene_colours, speed))
    elif effect is not None:
        data[DP_WORK_MODE] = effect
        if effect == "music":
            data[DP_MUSIC] = current_music or 1
        if effect == "colour" and hs_color is None:
            hs_color = colour_from_hex(current_colour or "") or (0.0, 0.0)
    if brightness is not None:
        brightness_pct = ha_brightness_to_cloud(brightness)
        data[DP_BRIGHTNESS] = brightness_pct
    elif current_brightness_pct is None:
        brightness_pct = 100
    else:
        brightness_pct = current_brightness_pct
    if hs_color is not None:
        hue, saturation = hs_color
        data[DP_COLOUR] = colour_to_hex(hue, saturation, brightness_pct)
        data.setdefault(DP_WORK_MODE, "colour")
    elif brightness is not None and current_colour:
        parsed = colour_from_hex(current_colour)
        if parsed is not None:
            data[DP_COLOUR] = colour_to_hex(parsed[0], parsed[1], brightness_pct)
    if allowed_keys is not None:
        return {key: value for key, value in data.items() if key in allowed_keys}
    return data


def set_scene_colour(colours: str | None, slot: int, colour: str | None) -> str:
    """Return `colours` (comma-separated RRGGBB) with slot `slot` (0-based) set to `colour`, or removed when None.

    A slot past the end appends, so the list stays packed with no gaps.
    """
    parts = [part for part in (colours or "").split(",") if part]
    if colour is None:
        if slot < len(parts):
            del parts[slot]
    elif slot < len(parts):
        parts[slot] = colour
    else:
        parts.append(colour)
    return ",".join(parts)


def build_scene_command(scene: int, colours: str | None, speed: int | None) -> dict[str, Any]:
    """DP payload that switches to scene `scene` (1-20) with its colours and speed.

    `colours` is comma-separated RRGGBB and is skipped for scenes that take none.
    Speed rides along because a scene switch resets it to 50 on the controller.
    A cloud speed of 0 is the never-set default, so it is not sent.
    """
    data: dict[str, Any] = {DP_WORK_MODE: "scene", DP_SCENE: scene}
    if colours and scene not in SCENES_WITHOUT_COLOURS:
        data[DP_SCENE_COLOURS] = colours
    if speed:
        data[DP_SPEED] = speed
    return data


def merge_written(cloud_dps: dict[str, Any], written: dict[str, tuple[Any, Any]]) -> dict[str, Any]:
    """Overlay values HA wrote onto a cloud DP snapshot.

    The cloud never echoes most writes (brightness, colour stay at defaults), so a
    written value wins until the cloud value moves off what it was at write time.
    `written` is `{key: (value, cloud_value_at_write)}` and stale keys are removed in place.
    """
    merged = dict(cloud_dps)
    for key, (value, cloud_at_write) in list(written.items()):
        if cloud_dps.get(key) != cloud_at_write:
            del written[key]
            continue
        merged[key] = value
    return merged


def data_centers(rows: Any) -> list[dict[str, str]]:
    """Usable regions from `getDataCenterList`: `{code, app_id, base}`.

    Rows without an app id or an https API url are dropped, since the password
    would be sent to that host.
    """
    centers: list[dict[str, str]] = []
    if not isinstance(rows, list):
        return centers
    for row in rows:
        if not isinstance(row, dict):
            continue
        code = str(row.get("dataCenterCode") or "").strip().lower()
        app_id = str(row.get("appId") or "").strip()
        api_url = str(row.get("apiUrl") or "").strip().rstrip("/")
        if not code or not app_id or not api_url.startswith("https://"):
            continue
        centers.append({"code": code, "app_id": app_id, "base": f"{api_url}/api/"})
    return centers


def asset_ids(nodes: Any) -> list[str]:
    """Collect home ids from an asset tree. The app field is `childrens`."""
    found: list[str] = []
    _asset_ids(nodes, found)
    return found


def _asset_ids(nodes: Any, found: list[str]) -> None:
    """Walk `childrens` (and `children`) for ids."""
    if not isinstance(nodes, list):
        return
    for node in nodes:
        if not isinstance(node, dict):
            continue
        asset_id = node.get("id")
        if asset_id:
            found.append(str(asset_id))
        children = node.get("childrens")
        if children is None:
            children = node.get("children")
        _asset_ids(children, found)


def devices_from_group(group: Any) -> list[dict[str, Any]]:
    """Flatten `deviceList` and `shareList` into device dicts that have an id."""
    if not isinstance(group, dict):
        return []
    devices: list[dict[str, Any]] = []
    seen: set[str] = set()
    for key in ("deviceList", "shareList"):
        rows = group.get(key) or []
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict) or not row.get("id"):
                continue
            device_id = str(row["id"])
            if device_id in seen:
                continue
            seen.add(device_id)
            devices.append(row)
    return devices

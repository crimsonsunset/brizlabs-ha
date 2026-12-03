"""Local checks for login crypto, colour packing, and the banned endpoint.

Run: python3 custom_components/brizlabs/self_check.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Running this file puts its directory on sys.path[0], which shadows stdlib
# `select` with the HA platform. Drop that entry, import the stdlib module,
# then put the directory back so api.py can load.
_HERE = str(Path(__file__).resolve().parent)
sys.path = [entry for entry in sys.path if str(Path(entry).resolve()) != _HERE]
import select  # noqa: E402,F401

sys.path.insert(0, _HERE)
from api import BrizlabsClient, BrizlabsError  # noqa: E402
from codec import (  # noqa: E402
    build_light_command,
    cloud_brightness_to_ha,
    colour_from_hex,
    colour_to_hex,
    data_centers,
    encrypt_login_password,
    ha_brightness_to_cloud,
    merge_written,
)
from const import BANNED_PATH_PART  # noqa: E402


def check_login_vector() -> None:
    """The ciphertext must match the script that already toggled the lights."""
    cipher = encrypt_login_password("test-password", 1700000000000)
    expected = "QoSUcPTRDNbVuU+bSjXbWSS9BI+n+6GVpelgdcssZ80="
    if cipher != expected:
        raise SystemExit(f"login ciphertext {cipher} != {expected}")


def check_colour_and_brightness() -> None:
    """Hue 120, sat 50, brightness 100 packs and unpacks. 255 maps to 100."""
    packed = colour_to_hex(120, 50, 100)
    if packed != "007801f403e8":
        raise SystemExit(f"colour pack {packed}")
    unpacked = colour_from_hex(packed)
    if unpacked != (120.0, 50.0):
        raise SystemExit(f"colour unpack {unpacked}")
    if ha_brightness_to_cloud(255) != 100 or cloud_brightness_to_ha(100) != 255:
        raise SystemExit("brightness scale broke at the ends")
    if ha_brightness_to_cloud(0) != 0 or cloud_brightness_to_ha(0) != 0:
        raise SystemExit("brightness scale broke at zero")


def check_light_command() -> None:
    """A color + brightness turn-on writes the four light DPs in one payload."""
    payload = build_light_command(
        brightness=255,
        hs_color=(120, 50),
        effect=None,
        current_brightness_pct=10,
    )
    if payload["switch_led"] is not True:
        raise SystemExit(payload)
    if payload["bright_value"] != 100:
        raise SystemExit(payload)
    if payload["colour_data"] != "007801f403e8":
        raise SystemExit(payload)
    if payload["work_mode"] != "colour":
        raise SystemExit(payload)
    off_effect = build_light_command(effect="music", current_brightness_pct=40)
    if off_effect.get("work_mode") != "music" or "colour_data" in off_effect:
        raise SystemExit(off_effect)


def check_dim_floor_and_colour_v() -> None:
    """Brightness 1 must not become 0, and a brightness change rewrites colour V."""
    if ha_brightness_to_cloud(1) != 1:
        raise SystemExit("brightness 1 collapsed to 0")
    payload = build_light_command(
        brightness=128,
        current_colour="007801f403e8",
        current_brightness_pct=10,
    )
    if payload.get("bright_value") != 50:
        raise SystemExit(payload)
    if payload.get("colour_data") != colour_to_hex(120, 50, 50):
        raise SystemExit(payload)


def check_merge_written() -> None:
    """A written DP overrides a cloud value that never moved, and drops once the cloud changes."""
    written = {"bright_value": (10, 0), "switch_led": (False, True)}
    merged = merge_written({"bright_value": 0, "switch_led": True}, written)
    if merged != {"bright_value": 10, "switch_led": False}:
        raise SystemExit(f"merge {merged}")
    merged = merge_written({"bright_value": 0, "switch_led": False}, written)
    if merged["bright_value"] != 10 or "switch_led" in written:
        raise SystemExit(f"merge after echo {merged} {written}")


def check_data_centers() -> None:
    """The live US row parses, and a row with a non-https url or no app id is dropped."""
    rows = [
        {"dataCenterCode": "us", "appId": "ushh5zxrtuubi5", "apiUrl": "https://service.brizlabs.com"},
        {"dataCenterCode": "eu", "appId": "x", "apiUrl": "http://evil.example"},
        {"dataCenterCode": "cn", "appId": "", "apiUrl": "https://cn.example"},
    ]
    expected = [{"code": "us", "app_id": "ushh5zxrtuubi5", "base": "https://service.brizlabs.com/api/"}]
    if data_centers(rows) != expected:
        raise SystemExit(f"data_centers {data_centers(rows)}")
    if data_centers(None) != []:
        raise SystemExit("data_centers(None) should be empty")


def check_banned_path() -> None:
    """The guard raises before a session exists, and only the client names the call."""
    client = BrizlabsClient("user", "password")
    try:
        client._guard(f"business-app/v1/foo/{BANNED_PATH_PART}")
    except BrizlabsError:
        pass
    else:
        raise SystemExit("banned path did not raise")

    root = Path(__file__).resolve().parent
    allowed = {"api.py", "const.py", "self_check.py"}
    for path in root.glob("*.py"):
        if path.name in allowed:
            continue
        text = path.read_text(encoding="utf-8")
        if BANNED_PATH_PART in text:
            raise SystemExit(f"{path.name} mentions {BANNED_PATH_PART}")


def main() -> None:
    """Run every local check."""
    check_login_vector()
    check_colour_and_brightness()
    check_light_command()
    check_dim_floor_and_colour_v()
    check_merge_written()
    check_data_centers()
    check_banned_path()
    print("ok")


if __name__ == "__main__":
    main()

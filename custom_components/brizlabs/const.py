"""Constants for the BrizLabs cloud integration.

No Home Assistant imports. The self-check and the client both load this module.
"""

from __future__ import annotations

DOMAIN = "brizlabs"

PROD_BASE = "https://service.brizlabs.com/api/"
CHANNEL_IDENTIFIER = "hh5zxrtu"
CLIENT_ID_B64 = "cmlub2lvdC1pb3QtYXBwOm9sQURKQ21XbEZJVlhZMXExbHgwd1VyVWJ6ZTdYd2VS"
LOGIN_PASSWORD_AES_KEY = "olADJCmWlFIVXY1q1lx0wUrUbze7XweR"

DEFAULT_APP_ID = "ushh5zxrtuubi5"
DEFAULT_DATA_CENTER = "us"
DEFAULT_AREA_CODE = "1"
POLL_INTERVAL_SECONDS = 30

CONF_AREA_CODE = "area_code"
CONF_APP_ID = "app_id"
CONF_DATA_CENTER = "data_center_code"
CONF_API_URL = "api_url"

# Startup call that returns BrizLabs' Firebase admin private key. Never request it.
BANNED_PATH_PART = "getAppMobilePushConfig"

PATH_DATA_CENTERS = "business-app/v1/common/getDataCenterList"
PATH_TOKEN = "auth/oauth/token"
PATH_ASSET_TREE = "business-app/v1/asset/assetTree"
PATH_DEVICE_LIST = "business-app/v1/device/getHomeDeviceAndGroupList"
PATH_DP_INFOS = "business-app/v1/device/getDpInfos/{device_id}"
PATH_PROPS_ISSUE = "business-app/v1/device/command/propsIssue"

DP_SWITCH = "switch_led"
DP_BRIGHTNESS = "bright_value"
DP_COLOUR = "colour_data"
DP_WORK_MODE = "work_mode"
DP_SCENE = "fixed_scene_1"
DP_SCENE_COLOURS = "fixed_scene_3"
DP_SPEED = "speed"
DP_MUSIC = "device_music"
DP_DIRECTION = "isForward"
DP_PIXELS = "light_pixel"

# ponytail: "customize" and "schedule" also exist but we haven't probed which DPs switch
# them (schedule tables, per-pixel paint). paint_colour_data's layout is known (docs/design.md).
WORK_MODES = ("colour", "scene", "music")
MUSIC_OPTIONS = tuple(str(index) for index in range(8))

# `fixed_scene_1` value N is SCENES[N - 1], the Rino app's Scenes tab in grid order
# (mapped live Dec 3, 2026). Each scene's colours go in `fixed_scene_3` as comma-separated
# RRGGBB ("ff0000,0000ff"). Switching scenes in the app resets speed to 50 and rewrites
# `fixed_scene_3` with that scene's default colours.
SCENES = (
    "Dual Flowing",
    "Filling",
    "Flash",
    "Chasing",
    "UpDown",
    "Flowing",
    "White Flash",
    "Pile Up",
    "Rainbow",
    "Twinkle",
    "Gradient",
    "Breath",
    "Alternate Flashing",
    "Alternate Flowing",
    "Random Flash",
    "Sparkle",
    "Random Flow",
    "Stripe Flow",
    "Wave",
    "Color Chasing",
)
# ponytail: only 9, 10, 19 were seen writing no colours; 11-13, 15-18, 20 are untested and
# assumed to take them. A scene that ignores colours just ignores the write.
SCENES_WITHOUT_COLOURS = frozenset({9, 10, 19})
# ponytail: 4 slots is a guess; Alternate Flowing only uses the first 2. Raise it if a scene shows more.
SCENE_COLOUR_SLOTS = 4

NUMBER_DPS = (
    {"key": "countdown", "name": "Countdown", "min": 0, "max": 86400, "unit": "s"},
    {"key": "speed", "name": "Speed", "min": 0, "max": 100, "unit": None},
    {"key": "sensitivity", "name": "Sensitivity", "min": 0, "max": 100, "unit": None},
    {"key": "lightpixel_number_set", "name": "Pixel count", "min": 1, "max": 400, "unit": None},
    {"key": "fixed_scene_2", "name": "Scene 2", "min": 1, "max": 255, "unit": None},
)

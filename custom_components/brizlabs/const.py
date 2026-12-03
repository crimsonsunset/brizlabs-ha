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
DP_MUSIC = "device_music"
DP_DIRECTION = "isForward"
DP_PIXELS = "light_pixel"

WORK_MODES = ("colour", "scene", "customize", "music", "schedule")
MUSIC_OPTIONS = tuple(str(index) for index in range(8))

NUMBER_DPS = (
    {"key": "countdown", "name": "Countdown", "min": 0, "max": 86400, "unit": "s"},
    {"key": "speed", "name": "Speed", "min": 0, "max": 100, "unit": None},
    {"key": "sensitivity", "name": "Sensitivity", "min": 0, "max": 100, "unit": None},
    {"key": "lightpixel_number_set", "name": "Pixel count", "min": 1, "max": 400, "unit": None},
    {"key": "fixed_scene_1", "name": "Scene 1", "min": 1, "max": 255, "unit": None},
    {"key": "fixed_scene_2", "name": "Scene 2", "min": 1, "max": 255, "unit": None},
)

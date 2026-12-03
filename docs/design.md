# BrizLabs Rino cloud integration

A `brizlabs` custom integration so Home Assistant can drive any Rino device on a BrizLabs account through the BrizLabs cloud API. On, off, brightness, HSV color, and effect go out as one `propsIssue`. The other DPs become select, number, switch, and one read-only sensor.

This is not a BLE proxy and not MQTT. Cloud only.

## Decisions

| # | Decision | Rationale |
|---|---|---|
| 1 | Cloud only. `iot_class: cloud_polling`. Poll `getDpInfos` every 30s | Cloud `propsIssue` is the proven path. BLE and MQTT are out of scope. |
| 2 | One hub config entry per account. Discover devices, do not hardcode ids | Any Rino device on the account shows up. |
| 3 | Static DP map, applied only when `getDpInfos` returns that key | Same idea as `tuya_ble` mappings. A device without `colour_data` does not get a color light. |
| 4 | `DataUpdateCoordinator` | Standard HA polling shape. |
| 5 | Store email, password, area code, `app_id`, `data_center` on the config entry. Keep the access token in memory and log in again on HTTP 401 | The login has no refresh grant. Re-login needs the password. |
| 6 | US defaults: `app_id=ushh5zxrtuubi5`, `data_center_code=us`, `area_code=1`. Region comes from `getDataCenterList`, falling back to US | Captured values. |
| 7 | Light speaks HS. `bright_value` 0-100 maps to HA 0-255. `colour_data` is `HHHHSSSSVVVV` (H 0-360, S/V 0-1000) | `work_mode` is the effect list. |
| 8 | Every business-app call is POST, including `assetTree` and `getDpInfos` | They share the Retrofit method annotation with `propsIssue`, a proven POST. Bodies are plaintext JSON. The POST interceptor does not AES-wrap. |
| 9 | Never request `getAppMobilePushConfig` | That response contains BrizLabs' Firebase admin private key. The client raises if a path contains it. |

## Scope

**In:** config flow (email, password, area code). Login, asset tree, home device list, dp poll, `propsIssue`. Light, scene and music selects, scene colour slots, numbers (countdown, speed, sensitivity, pixel count, scene 2), direction switch, read-only `light_pixel` sensor. Token re-login on 401. Self-check for AES login, colour packing, brightness scale, scene payloads, and the banned path.

**Out:**

| Item | Why |
|---|---|
| BLE / Rlink / ESP32 proxy | Different stack. |
| MQTT `rlink/v2/.../issue` and LAN UDP | Not proven. Cloud `propsIssue` is. |
| `paint_colour_data`, `customize` and `schedule` work modes | Not decoded yet. |
| Options flow for the poll interval | Fixed at 30s. |

## API

Base `https://service.brizlabs.com/api/`. Headers: channel, client id, `app_id`, `data_center_code`, bearer.

| Call | Path | Body |
|---|---|---|
| Login | `POST /auth/oauth/token` | form: `username`, AES-ECB password `"<password>:<millis>"` key `olADJCmWlFIVXY1q1lx0wUrUbze7XweR`, `area_code`, `grant_type=password`, `app_id` |
| Homes | `POST /business-app/v1/asset/assetTree` | `{}` |
| Devices | `POST /business-app/v1/device/getHomeDeviceAndGroupList` | `{"assetIds": ["<home id>", ...]}` |
| State | `POST /business-app/v1/device/getDpInfos/{deviceId}` | `{}` |
| Command | `POST /business-app/v1/device/command/propsIssue` | `{"deviceId","data":{<dp>: <value>}}` |

Asset tree nodes use `id` and nested `childrens`. Device list is `deviceList` plus `shareList`. Each device has `id`, `name`, `productId`. DP rows have `key` and `value`. Wrapper is `{code, data, message}`. Treat `code` `200` or `0` as success. HTTP 401 logs in again once and retries. A later `invalid_auth` raises `ConfigEntryAuthFailed` so HA asks for the password again.

Tested product: `E074iNpx792F5s` (SLRGB025 RGB string lights).

## Entities

| Platform | DP | Notes |
|---|---|---|
| light | `switch_led`, `bright_value`, `colour_data`, `work_mode` | One `propsIssue` per service call. Effect list: colour, scene, music. Each effect also sends its mode DP (see quirks). Setting a color also sets `work_mode=colour`. |
| light ×4 | `fixed_scene_3` | "Scene colour 1-4": one colour wheel per slot. Off drops the slot and later slots shift down. Any change switches to scene mode on the current scene. |
| select | `fixed_scene_1` | The 20 Rino app scene names (`const.SCENES`, value N = `SCENES[N-1]`) |
| select | `device_music` | Options `0` through `7` |
| number | `countdown` | 0-86400 seconds |
| number | `speed`, `sensitivity` | 0-100 |
| number | `lightpixel_number_set` | 1-400 |
| number | `fixed_scene_2` | 1-255 |
| switch | `isForward` | on = true (forward) |
| sensor | `light_pixel` | read-only, 1-400 |

Brightness: `ha = round(cloud * 255 / 100)`, `cloud = round(ha * 100 / 255)`. Colour V tracks brightness (`bright_value * 10`) when we send a color. S is HA saturation (0-100) times 10.

## Live quirks (tested Dec 3, 2026)

- **The cloud never echoes most writes.** After a `propsIssue` that the lights obey, `getDpInfos` still reports `bright_value: 0`, `colour_data: ""`, and stale values for the other DPs. Only `switch_led` (and `work_mode`) track reality. `getDeviceShadow?uuid=` is no better (it holds `switch_led` and two scene keys). The coordinator keeps each written value and shows it until the cloud value moves off what it was at write time (`codec.merge_written`). This memory does not survive an HA restart.
- **Any `isForward` write turns the lights off**, even with `switch_led: true` in the same body. The direction switch sends a separate `switch_led: true` 3s later when the lights were on.
- **A bare `work_mode` write is ignored.** The mode only changes when its DP rides along: `colour_data` for colour, `fixed_scene_1` for scene, `device_music` for music.
- **Scene colours are comma-separated RRGGBB** in `fixed_scene_3` (`ff0000,0000ff`). Concatenated hex with no commas is ignored. Rainbow (9), Twinkle (10) and Wave (19) take no colours. Extra colours are ignored: Alternate Flowing (14) given 4 shows only the first 2. Per-scene slot counts are unmapped.
- **A scene switch resets speed to 50** on the controller, so every scene write resends the current `speed`.

## Files

| Path | Purpose |
|---|---|
| `custom_components/brizlabs/manifest.json` | `config_flow`, `cloud_polling`, `pycryptodome`, hub |
| `custom_components/brizlabs/const.py` | Paths, defaults, DP map. No Home Assistant imports |
| `custom_components/brizlabs/codec.py` | AES login, colour packing, light and scene payloads, device-list parsing |
| `custom_components/brizlabs/api.py` | aiohttp client, 401 re-login, banned-path guard |
| `custom_components/brizlabs/self_check.py` | Runnable asserts. Not imported by HA |
| `custom_components/brizlabs/strings.json` | Flow copy |
| `custom_components/brizlabs/config_flow.py` | Login + device list, then create the entry |
| `custom_components/brizlabs/coordinator.py` | 30s poll |
| `custom_components/brizlabs/__init__.py` | Setup, unload, forward platforms |
| `custom_components/brizlabs/entity.py` | Device info + dp read |
| `custom_components/brizlabs/hot_reload.py` | `brizlabs.reload_code` dev action |
| `custom_components/brizlabs/light.py` | Power, brightness, HS, effect; scene colour slots |
| `custom_components/brizlabs/select.py` | Scene, music preset |
| `custom_components/brizlabs/number.py` | Countdown, speed, sensitivity, pixels, scene 2 |
| `custom_components/brizlabs/switch.py` | Direction |
| `custom_components/brizlabs/sensor.py` | Reported pixel count |

## Acceptance

- Light on/off, brightness, color, and effect call `propsIssue` with the matching DPs.
- Extra DPs exist as select, number, and switch. `light_pixel` is a sensor.
- HTTP 401 logs in again and retries once.
- The integration never calls `getAppMobilePushConfig`.

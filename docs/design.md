# BrizLabs Rino cloud integration

*Planned Dec 3, 2026 for [joe-hassio#28](https://github.com/crimsonsunset/joe-hassio/issues/28).*

**Status:** Ships the `brizlabs` custom integration in [PR #29](https://github.com/crimsonsunset/joe-hassio/pull/29). Cloud read against the live account passed on Dec 3, 2026 (Right Fence Lights, product `E074iNpx792F5s`, `switch_led` present). Helm has not loaded the component. No `propsIssue` write was sent. This repo has no PR checks. CodeRabbit, if it runs, is owned by the Windmill pipeline.
**Branch:** `feature/28-brizlabs-rino-rgb-light-control` off `origin/main` @ `b411f03`
**Effort:** one sitting. Client and entities are the work. Live HA reload is the check.
**Touches:** `custom_components/brizlabs/` (new), this doc
**Related:** jsg-tech-check `docs/setup/brizlabs-rino-ha.md` · [git-workflow.md](../git-workflow.md)

## Flow state

| Field | Value |
|---|---|
| Gate | 6 (in review, docs final) |
| Ticket | joe-hassio#28 |
| Branch | feature/28-brizlabs-rino-rgb-light-control |
| Repos | joe-hassio |
| Isolation | worktree |
| Base | origin/main @ b411f03 |
| QA mode | lets-qa |
| Gates | none |
| Updated | 2026-12-03 |

## Overview

A first-party `brizlabs` custom integration so Home Assistant can drive the Right Fence Lights, and any other Rino device on the same account, through the BrizLabs cloud API. On, off, brightness, HSV color, and effect go out as one `propsIssue`. The other DPs in the issue table become select, number, switch, and one read-only sensor.

This is not a BLE proxy, not MQTT, and not a `shell_command` wrapper around `brizlabs_cloud_send.py`. That CLI stays where it is until this integration is actually loaded on Helm.

## Decisions

| # | Decision | Rationale |
|---|---|---|
| 1 | Cloud only. `iot_class: cloud_polling`. Poll `getDpInfos` every 30s | Issue scope. BLE and MQTT stay in the setup doc. |
| 2 | One hub config entry per account. Discover devices, do not hardcode the fence id | Issue says any Rino device on the account. Fence id `<device id>` is just the known one. |
| 3 | Static DP map from the issue table, applied only when `getDpInfos` returns that key | Same idea as `tuya_ble` mappings. A device without `colour_data` does not get a color light. |
| 4 | `DataUpdateCoordinator`, not the hubspace library-poll shape | Issue asks for the coordinator. Govee is the in-repo coordinator example. Hubspace has no `coordinator.py`. |
| 5 | Store email, password, area code, `app_id`, `data_center` on the config entry. Keep the access token in memory and log in again on HTTP 401 | The proven client has no refresh grant. Re-login needs the password. |
| 6 | US defaults: `app_id=ushh5zxrtuubi5`, `data_center_code=us`, `area_code=1`. Advanced options in the flow | Captured values. Desktop `getDataCenterList` is not required. |
| 7 | Light speaks HS. `bright_value` 0-100 maps to HA 0-255. `colour_data` is `HHHHSSSSVVVV` (H 0-360, S/V 0-1000) | Issue table. `work_mode` is the effect list. |
| 8 | Every business-app call we make is POST, including `assetTree` and `getDpInfos` | They share the Retrofit method annotation with `propsIssue`, and `propsIssue` is a proven POST. Bodies are plaintext JSON. POST interceptor does not AES-wrap. |
| 9 | Never request `getAppMobilePushConfig` | That response contains BrizLabs' Firebase admin private key. The client raises if a path contains it. |
| 10 | No new GitHub workflow | This repo has no CI for `custom_components/`. Proof is a local self-check plus a live account call. |

## Scope

**In:** config flow (email, password, area code, advanced app id and data center). Login, asset tree, home device list, dp poll, `propsIssue`. Light, select (`device_music`), numbers (countdown, speed, sensitivity, pixel count, two scene presets), direction switch, read-only `light_pixel` sensor. Token re-login on 401. Self-check for AES login, colour packing, brightness scale, and the banned path.

**Out:**

| Item | Why |
|---|---|
| BLE / Rlink / ESP32 proxy | Different stack. Setup doc already tracks it. This issue is the cloud integration. |
| MQTT `rlink/v2/.../issue` and LAN UDP | Not proven from the CLI. Cloud `propsIssue` is. |
| `paint_colour_data`, `fixed_scene_3` | In the setup doc, not in the issue entity table. |
| Options flow for the poll interval | Issue fixes it at ~30s. |
| Removing the jsg-tech-check `shell_command` CLI | Different repo. It still works until Helm is running this component. |
| Publishing to HACS | Instance loads `custom_components/` from git. |
| A quality workflow for custom components | None exists. Adding one is a separate chore. |

## API

Base `https://service.brizlabs.com/api/`. Headers match `brizlabs_cloud_common.default_api_headers` (channel, client id, `app_id`, `data_center_code`, bearer).

| Call | Path | Body |
|---|---|---|
| Login | `POST /auth/oauth/token` | form: `username`, AES-ECB password `"<password>:<millis>"` key `olADJCmWlFIVXY1q1lx0wUrUbze7XweR`, `area_code`, `grant_type=password`, `app_id` |
| Homes | `POST /business-app/v1/asset/assetTree` | `{}` |
| Devices | `POST /business-app/v1/device/getHomeDeviceAndGroupList` | `{"assetIds": ["<home id>", ...]}` |
| State | `POST /business-app/v1/device/getDpInfos/{deviceId}` | `{}` |
| Command | `POST /business-app/v1/device/command/propsIssue` | `{"deviceId","data":{<dp>: <value>}}` |

Asset tree nodes use `id` and nested `childrens`. Device list is `deviceList` plus `shareList`. Each device has `id`, `name`, `productId`. DP rows have `key` and `value`. Wrapper is `{code, data, message}`. Treat `code` `200` or `0` as success. HTTP 401 logs in again once and retries. A later `invalid_auth` raises `ConfigEntryAuthFailed` so HA asks for the password again.

Known device: id `<device id>`, product `E074iNpx792F5s`.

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
| `custom_components/brizlabs/codec.py` | AES login, colour packing, light command payload, device-list parsing |
| `custom_components/brizlabs/api.py` | aiohttp client, 401 re-login, banned-path guard |
| `custom_components/brizlabs/self_check.py` | Runnable asserts. Not imported by HA |
| `custom_components/brizlabs/strings.json` | Flow copy |
| `custom_components/brizlabs/config_flow.py` | Login + device list, then create the entry |
| `custom_components/brizlabs/coordinator.py` | 30s poll |
| `custom_components/brizlabs/__init__.py` | Setup, unload, forward platforms |
| `custom_components/brizlabs/entity.py` | Device info + dp read |
| `custom_components/brizlabs/light.py` | Power, brightness, HS, effect; scene colour slots |
| `custom_components/brizlabs/select.py` | Scene, music preset |
| `custom_components/brizlabs/number.py` | Countdown, speed, sensitivity, pixels, scene 2 |
| `custom_components/brizlabs/switch.py` | Direction |
| `custom_components/brizlabs/sensor.py` | Reported pixel count |

## Phases

### Phase 1: Client (~1 hour)

- Port login crypto and headers from `brizlabs_cloud_common.py`.
- Implement the five calls above. Refuse any URL containing `getAppMobilePushConfig`.
- `self_check.py`: frozen ciphertext for `test-password` at millis `1700000000000` is `QoSUcPTRDNbVuU+bSjXbWSS9BI+n+6GVpelgdcssZ80=`. Colour roundtrip. Brightness scale. Banned path raises.

**Outcome:** `python3 custom_components/brizlabs/self_check.py` printed `ok` on Dec 3, 2026. No network.

### Phase 2: Flow, coordinator, platforms (~2 hours)

- Config flow validates by logging in and listing devices. An empty list redisplays the form with `no_devices` and does not create an entry. Unique id is the email. The manifest also sets `single_config_entry` because this instance has one account.
- Coordinator polls every device's dp infos.
- Platforms from the table. Commands call `propsIssue` then request a refresh.

**Outcome:** Manifest, config flow, coordinator, and the five platforms are in `custom_components/brizlabs/`. `build_light_command` is what the light calls, and the self-check covers a color plus brightness payload. Not loaded on Helm.

### Phase 3: Live account check (~30 min)

- One login plus device list plus `getDpInfos` for the fence id, using the existing `BRIZLABS_*` env. No secrets written into git.
- If the account answers, send nothing unless the check is explicitly a toggle. Reading state is enough to prove discovery. A power toggle is the QA step, not this phase.

**Outcome:** Dec 3, 2026, using the saved session token (no password in the environment, so re-login was not exercised). `assetTree` and `getHomeDeviceAndGroupList` returned one device: `<device id>`, name Right Fence Lights, product `E074iNpx792F5s`. `getDpInfos` returned `switch_led`, `bright_value`, `colour_data`, `work_mode`, and the extra DPs in the table. No command was sent.

## Key files read

| Path | Note |
|---|---|
| `custom_components/hubspace/` | Hub, config flow, multi-platform. Polling lives in `aioafero`, so we do not copy `bridge.py` |
| `custom_components/govee/light.py` | Small `DataUpdateCoordinator` |
| `custom_components/tuya_ble/switch.py` | DP map to entities |
| `jsg-tech-check/projects/brizlabs-cloud/` | Proven login and `propsIssue` |
| jadx `DeviceApiService` / `FamilyApiService` | Paths and POST annotation shared with `propsIssue` |

## Acceptance (from the issue)

- Light on/off, brightness, color, and effect call `propsIssue` with the matching DPs.
- Extra DPs exist as select, number, and switch. `light_pixel` is a sensor.
- HTTP 401 logs in again and retries once.
- The integration never calls `getAppMobilePushConfig`.

# Changelog

## Unreleased

- Docs: record verified login response, refresh grant, `paint_colour_data` layout, and BLE secret endpoint in `docs/design.md`. No code change.

## 0.1.0 - 2026-12-03

- Initial cloud-polling integration (30s): light (power, brightness, HS colour, effect), scene select, 4 scene colour pickers, music select, numbers, direction switch, pixel sensor.
- Login with AES-ECB password, token kept in memory, re-login on 401.
- Region picked from `getDataCenterList`, falls back to US.
- Written brightness and colour kept in state, since the cloud never echoes them.
- Power back on after a direction write.
- `brizlabs.reload_code` dev action.

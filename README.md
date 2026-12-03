# brizlabs-ha

Home Assistant custom integration for BrizLabs (Rino) cloud lights. Cloud polling, 30s.

- Light: on/off, brightness, HS colour, effect (`work_mode`)
- Select, number, switch, and read-only pixel sensor for the other DPs the device reports

## Install

Copy `custom_components/brizlabs` into your HA config, restart, then add **BrizLabs** under Integrations. Needs `pycryptodome` (HA installs it from the manifest). HACS users can add this repo as a custom repository (category Integration).

The cloud doesn't report brightness or colour back, so HA shows what it last sent. See [Live quirks](docs/design.md#live-quirks-tested-dec-3-2026).

## Check

`python3 custom_components/brizlabs/self_check.py` prints `ok`. Design notes in [docs/design.md](docs/design.md).

## Notes

`const.py` holds the BrizLabs (Rino) Android app's shared client id and password-encryption key. They are the same for every user and ship inside the public APK. No personal credentials live in this repo. Unofficial, not affiliated with BrizLabs.

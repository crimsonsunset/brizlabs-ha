# brizlabs-ha

Home Assistant custom integration for BrizLabs (Rino) cloud lights. Cloud polling, 30s.

- Light: on/off, brightness, HS colour, effect (`work_mode`)
- Select, number, switch, and read-only pixel sensor for the other DPs the device reports

## Install

Copy `custom_components/brizlabs` into your HA config, restart, then add **BrizLabs** under Integrations. Needs `pycryptodome` (HA installs it from the manifest).

## Check

`python3 custom_components/brizlabs/self_check.py` prints `ok`. Design notes in [docs/design.md](docs/design.md).

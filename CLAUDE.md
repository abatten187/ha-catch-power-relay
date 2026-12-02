# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Home Assistant custom integration for the CATCH Power Relay Bluetooth device. Enables HA to automatically discover and register CATCH relay devices via Bluetooth Low Energy (BLE) advertisements.

Installed by placing `custom_components/catch_power_relay/` into the HA config directory, or via HACS.

## Architecture

Standard HA custom component pattern with Bluetooth passive discovery:

- `manifest.json` - Integration metadata and BT advertisement matcher (manufacturer ID `0`, data prefix `[0x27, 0x14]`)
- `__init__.py` - Entry setup/teardown (`async_setup_entry` / `async_unload_entry`)
- `config_flow.py` - Bluetooth auto-discovery and user confirmation UI flow
- `const.py` - Shared constants (`DOMAIN`)
- `strings.json` - UI text strings for config flow

**Device discovery flow:**
1. HA Bluetooth stack detects an advertisement matching the manufacturer data pattern in `manifest.json`
2. `async_step_bluetooth` validates the device name matches `^\d+-SRWe/CATCH$`
3. User confirms setup; device is registered in HA's device registry using BT MAC as unique ID

Currently the integration only claims/registers devices — no entity platforms (switch, sensor, etc.) are implemented yet.

## Development

Tests use `pytest-homeassistant-custom-component`, which needs Python 3.14:

```sh
uv venv -p 3.14 .venv
uv pip install -p .venv -r requirements_test.txt
.venv/bin/python scripts/ha_requirements.py > ha_requirements.txt
uv pip install -p .venv -r ha_requirements.txt
.venv/bin/pytest
```

`scripts/ha_requirements.py` installs the pinned requirements of HA's `bluetooth` stack, which the test package leaves out.

## HA Integration Conventions

- `domain` in `manifest.json` must match the directory name under `custom_components/`
- `strings.json` provides config flow UI text; `translations/en.json` is needed for HA to serve translations in production
- Bluetooth matchers in `manifest.json` route BLE discoveries to this integration before `config_flow.py` runs
- `iot_class: local_push` — device pushes state via BLE advertisements rather than being polled

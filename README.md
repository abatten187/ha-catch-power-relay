# Catch Power Relay for Home Assistant

A Home Assistant custom integration for the CATCH Power Relay. It talks to the relay locally over Bluetooth Low Energy; no cloud account is needed.

This is an unofficial integration and is not affiliated with or endorsed by CATCH Power.

## Features

- Automatic Bluetooth discovery of CATCH Power Relay devices
- Live readings for both channels: voltage, current, power, power factor, apparent and reactive power, frequency, imported and exported energy
- Device state: control mode, runtime, duty cycle, module type, serial number and firmware version
- Diagnostics: RS485 link statistics, WiFi/server status and cloud tethering
- Configuration entities that write back to the device:
  - four schedule override slots (on/off, type, start and stop time)
  - export control thresholds, response times and minimum on time

The device is polled every 60 seconds over a persistent BLE connection.

## Requirements

- Home Assistant 2026.3 or later
- A Bluetooth adapter or ESPHome Bluetooth proxy within range of the relay

## Installation

### HACS

1. In HACS, open the menu and choose **Custom repositories**.
2. Add `https://github.com/abatten187/ha-catch-power-relay` with the category **Integration**.
3. Install **Catch Power Relay** and restart Home Assistant.

### Manual

Copy `custom_components/catch_power_relay` into your Home Assistant `config/custom_components` directory and restart Home Assistant.

## Setup

Once installed, Home Assistant discovers the relay automatically and shows it under **Settings → Devices & services**. Select it to add the relay.

## Caution

The configuration entities change settings on the relay itself. Each write is read back from the device to verify it, but check your changes in the CATCH app if you are unsure.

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

## Licence

[MIT](LICENSE)

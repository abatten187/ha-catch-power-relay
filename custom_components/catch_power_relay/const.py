"""Constants for the Catch Power Relay integration."""

DOMAIN = "catch_power_relay"

# BLE Service and Characteristic UUIDs
SERVICE_UUID = "49535343-FE7D-4AE5-8FA9-9FAFD205E455"
CHARACTERISTIC_UUID = "49535343-1e4d-4bd9-ba61-23c647249616"

# Protocol
BUFFER_LEN = 255
OPCODE_READ_CONFIG = 0x01
OPCODE_SAVE_CONFIG = 0x02
OPCODE_LIVE_DATA = 0x03

# Config byte offsets: Export control (bytes 64-77)
CONFIG_EXPORT_MIN_ON_TIME_OFFSET = 64
CONFIG_EXPORT_ABOVE_THRESHOLD_OFFSET = 66
CONFIG_EXPORT_ABOVE_TIME_OFFSET = 70
CONFIG_EXPORT_BELOW_THRESHOLD_OFFSET = 72
CONFIG_EXPORT_BELOW_TIME_OFFSET = 76

# Schedule override slot offsets (7 bytes each)
SCHEDULE_OVERRIDE_OFFSETS = (84, 91, 98, 105)

# Override type mapping (value -> display name)
OVERRIDE_TYPES: dict[int, str] = {
    1: "Export Control",
    2: "Turn On",
    3: "Turn Off",
    4: "Top Up",
}

# Control mode mapping (live data byte 56)
CONTROL_MODES: dict[int, str] = {
    0: "Default",
    1: "Export",
    2: "On",
    3: "Off",
    4: "Top Up",
    5: "Voltage",
    6: "Frequency",
}

# Server/WiFi status mapping (live data offset 86)
SERVER_STATUS_MODES: dict[int, str] = {
    0: "No WiFi",
    1: "WiFi",
    2: "IP Assigned",
    3: "IP Conflict",
    4: "Server Good",
}

# Polling
UPDATE_INTERVAL_SECONDS = 30
DEVICE_TIMEOUT_SECONDS = 15

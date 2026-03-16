"""CATCH Power BLE protocol: packet building, CRC, and response parsing.

Ported from catchcode/catch_protocol.py — Modbus CRC-16 with 255-byte
fixed-size packets.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from .const import (
    BUFFER_LEN,
    OPCODE_LIVE_DATA,
    OPCODE_READ_CONFIG,
    OPCODE_SAVE_CONFIG,
    SCHEDULE_OVERRIDE_OFFSETS,
)

# Modbus CRC-16 lookup tables (from the CATCH Configurator Android app)
_CRC_HI_TABLE = [
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x00, 0xC1, 0x81, 0x40,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x00, 0xC1, 0x81, 0x40,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x00, 0xC1, 0x81, 0x40,
    0x01, 0xC0, 0x80, 0x41, 0x01, 0xC0, 0x80, 0x41, 0x00, 0xC1, 0x81, 0x40,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x00, 0xC1, 0x81, 0x40,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41,
    0x01, 0xC0, 0x80, 0x41, 0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x00, 0xC1, 0x81, 0x40,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40, 0x01, 0xC0, 0x80, 0x41, 0x01, 0xC0, 0x80, 0x41,
    0x00, 0xC1, 0x81, 0x40,
]

_CRC_LO_TABLE = [
    0x00, 0xC0, 0xC1, 0x01, 0xC3, 0x03, 0x02, 0xC2, 0xC6, 0x06, 0x07, 0xC7,
    0x05, 0xC5, 0xC4, 0x04, 0xCC, 0x0C, 0x0D, 0xCD, 0x0F, 0xCF, 0xCE, 0x0E,
    0x0A, 0xCA, 0xCB, 0x0B, 0xC9, 0x09, 0x08, 0xC8, 0xD8, 0x18, 0x19, 0xD9,
    0x1B, 0xDB, 0xDA, 0x1A, 0x1E, 0xDE, 0xDF, 0x1F, 0xDD, 0x1D, 0x1C, 0xDC,
    0x14, 0xD4, 0xD5, 0x15, 0xD7, 0x17, 0x16, 0xD6, 0xD2, 0x12, 0x13, 0xD3,
    0x11, 0xD1, 0xD0, 0x10, 0xF0, 0x30, 0x31, 0xF1, 0x33, 0xF3, 0xF2, 0x32,
    0x36, 0xF6, 0xF7, 0x37, 0xF5, 0x35, 0x34, 0xF4, 0x3C, 0xFC, 0xFD, 0x3D,
    0xFF, 0x3F, 0x3E, 0xFE, 0xFA, 0x3A, 0x3B, 0xFB, 0x39, 0xF9, 0xF8, 0x38,
    0x28, 0xE8, 0xE9, 0x29, 0xEB, 0x2B, 0x2A, 0xEA, 0xEE, 0x2E, 0x2F, 0xEF,
    0x2D, 0xED, 0xEC, 0x2C, 0xE4, 0x24, 0x25, 0xE5, 0x27, 0xE7, 0xE6, 0x26,
    0x22, 0xE2, 0xE3, 0x23, 0xE1, 0x21, 0x20, 0xE0, 0xA0, 0x60, 0x61, 0xA1,
    0x63, 0xA3, 0xA2, 0x62, 0x66, 0xA6, 0xA7, 0x67, 0xA5, 0x65, 0x64, 0xA4,
    0x6C, 0xAC, 0xAD, 0x6D, 0xAF, 0x6F, 0x6E, 0xAE, 0xAA, 0x6A, 0x6B, 0xAB,
    0x69, 0xA9, 0xA8, 0x68, 0x78, 0xB8, 0xB9, 0x79, 0xBB, 0x7B, 0x7A, 0xBA,
    0xBE, 0x7E, 0x7F, 0xBF, 0x7D, 0xBD, 0xBC, 0x7C, 0xB4, 0x74, 0x75, 0xB5,
    0x77, 0xB7, 0xB6, 0x76, 0x72, 0xB2, 0xB3, 0x73, 0xB1, 0x71, 0x70, 0xB0,
    0x50, 0x90, 0x91, 0x51, 0x93, 0x53, 0x52, 0x92, 0x96, 0x56, 0x57, 0x97,
    0x55, 0x95, 0x94, 0x54, 0x9C, 0x5C, 0x5D, 0x9D, 0x5F, 0x9F, 0x9E, 0x5E,
    0x5A, 0x9A, 0x9B, 0x5B, 0x99, 0x59, 0x58, 0x98, 0x88, 0x48, 0x49, 0x89,
    0x4B, 0x8B, 0x8A, 0x4A, 0x4E, 0x8E, 0x8F, 0x4F, 0x8D, 0x4D, 0x4C, 0x8C,
    0x44, 0x84, 0x85, 0x45, 0x87, 0x47, 0x46, 0x86, 0x82, 0x42, 0x43, 0x83,
    0x41, 0x81, 0x80, 0x40,
]


def _calculate_modbus_crc(data: bytes) -> tuple[int, int]:
    """Calculate Modbus CRC-16. Returns (crc_hi, crc_lo)."""
    crc_hi = 0xFF
    crc_lo = 0xFF
    for byte in data:
        index = crc_lo ^ byte
        crc_lo = crc_hi ^ _CRC_HI_TABLE[index]
        crc_hi = _CRC_LO_TABLE[index]
    return crc_hi, crc_lo


def build_command_packet(opcode: int, data: bytes = b"") -> bytes:
    """Build a 255-byte command packet with Modbus CRC-16."""
    packet = bytearray(BUFFER_LEN)
    packet[0] = opcode
    if data:
        packet[1 : 1 + len(data)] = data
    crc_hi, crc_lo = _calculate_modbus_crc(packet[:253])
    packet[253] = crc_hi
    packet[254] = crc_lo
    return bytes(packet)


def _verify_response_crc(response: bytes) -> bool:
    """Verify the CRC of a 255-byte response packet."""
    if len(response) != BUFFER_LEN:
        return False
    expected_hi, expected_lo = _calculate_modbus_crc(response[:253])
    return response[253] == expected_hi and response[254] == expected_lo


@dataclass(frozen=True)
class LiveData:
    """Parsed live data from opcode 0x03."""

    # Phase R (Channel 1)
    voltage_r: float  # V
    current_r: float  # A
    power_r: float  # W
    power_factor_r: float
    apparent_power_r: float  # VA
    reactive_power_r: float  # VAR
    frequency_r: float  # Hz
    energy_export_r: int  # Wh
    energy_import_r: int  # Wh

    # Phase S (Channel 2) — included for future use
    current_s: float
    power_s: float
    power_factor_s: float
    apparent_power_s: float
    reactive_power_s: float
    energy_export_s: int
    energy_import_s: int

    # Device state
    runtime_minutes: int
    duty_cycle: int  # %
    control_mode: int  # 0=Default, 1=Export, 2=On, 3=Off, 4=TopUp, 5=Voltage, 6=Frequency

    # RS485 stats
    rs485_inverterlock: int
    rs485_signalfound: int
    rs485_rcv_packets: int
    rs485_crc_errors: int
    rs485_timeout: int
    rs485_notmymessage: int

    # Device identity
    module_type: int
    serial_number: int
    fw_version: int

    # WiFi/server state
    server_status: int
    my_ip: str
    server_ip: str

    # Cloud tethering
    cloud_power: float  # W
    cloud_tethered: int
    tether_msg_count: int


def parse_live_data(response: bytes) -> LiveData:
    """Parse a 255-byte live data response.

    Raises ValueError on invalid data.
    """
    if len(response) != BUFFER_LEN:
        raise ValueError(f"Expected {BUFFER_LEN} bytes, got {len(response)}")
    if not _verify_response_crc(response):
        raise ValueError("CRC verification failed")
    if response[0] != OPCODE_LIVE_DATA:
        raise ValueError(f"Expected opcode 0x{OPCODE_LIVE_DATA:02X}, got 0x{response[0]:02X}")

    # Byte offsets are from the start of the 255-byte packet (byte 0 = opcode).
    # Power fields: raw_value * 0.001 = kW, i.e. raw_value = W.
    return LiveData(
        voltage_r=struct.unpack_from("<H", response, 1)[0] * 0.1,
        current_r=struct.unpack_from("<H", response, 3)[0] * 0.1,
        power_r=float(struct.unpack_from("<i", response, 5)[0]),
        power_factor_r=struct.unpack_from("<h", response, 9)[0] * 0.01,
        apparent_power_r=float(struct.unpack_from("<i", response, 11)[0]),
        reactive_power_r=float(struct.unpack_from("<i", response, 15)[0]),
        frequency_r=struct.unpack_from("<H", response, 19)[0] * 0.001,
        energy_export_r=struct.unpack_from("<i", response, 21)[0],
        energy_import_r=struct.unpack_from("<i", response, 25)[0],
        current_s=struct.unpack_from("<H", response, 29)[0] * 0.1,
        power_s=float(struct.unpack_from("<i", response, 31)[0]),
        power_factor_s=struct.unpack_from("<h", response, 35)[0] * 0.01,
        apparent_power_s=float(struct.unpack_from("<i", response, 37)[0]),
        reactive_power_s=float(struct.unpack_from("<i", response, 41)[0]),
        energy_export_s=struct.unpack_from("<i", response, 45)[0],
        energy_import_s=struct.unpack_from("<i", response, 49)[0],
        runtime_minutes=struct.unpack_from("<H", response, 53)[0],
        duty_cycle=response[55],
        control_mode=response[56],
        # RS485 stats
        rs485_inverterlock=response[57],
        rs485_signalfound=struct.unpack_from("<H", response, 58)[0],
        rs485_rcv_packets=struct.unpack_from("<H", response, 60)[0],
        rs485_crc_errors=struct.unpack_from("<H", response, 137)[0],
        rs485_timeout=struct.unpack_from("<H", response, 139)[0],
        rs485_notmymessage=struct.unpack_from("<H", response, 143)[0],
        # Device identity
        module_type=struct.unpack_from("<H", response, 62)[0],
        serial_number=struct.unpack_from("<H", response, 64)[0],
        fw_version=struct.unpack_from("<H", response, 66)[0],
        # WiFi/server state
        server_status=struct.unpack_from("<H", response, 86)[0],
        my_ip=response[88:104].split(b"\x00")[0].decode("ascii", errors="replace"),
        server_ip=response[104:120].split(b"\x00")[0].decode("ascii", errors="replace"),
        # Cloud tethering
        cloud_power=float(struct.unpack_from("<i", response, 120)[0]),
        cloud_tethered=response[124],
        tether_msg_count=struct.unpack_from("<H", response, 135)[0],
    )


@dataclass(frozen=True)
class ScheduleOverride:
    """Parsed schedule override slot."""

    active: bool
    override_type: int  # 1=Export Control, 2=Turn On, 3=Turn Off, 4=Top Up
    start: int  # minutes from midnight
    stop: int  # minutes from midnight


@dataclass(frozen=True)
class ExportControl:
    """Parsed export control settings."""

    min_on_time: int  # minutes
    above_threshold: int  # watts
    above_time: int  # minutes
    below_threshold: int  # watts
    below_time: int  # minutes


@dataclass
class DeviceConfig:
    """Full device config with raw bytes preserved for round-trip writes."""

    raw: bytes
    export_control: ExportControl
    schedule_overrides: tuple[
        ScheduleOverride, ScheduleOverride, ScheduleOverride, ScheduleOverride
    ]


def parse_device_config(response: bytes) -> DeviceConfig:
    """Parse a 255-byte config response (opcode 0x01).

    Raises ValueError on invalid data.
    """
    if len(response) != BUFFER_LEN:
        raise ValueError(f"Expected {BUFFER_LEN} bytes, got {len(response)}")
    if not _verify_response_crc(response):
        raise ValueError("CRC verification failed")
    if response[0] != OPCODE_READ_CONFIG:
        raise ValueError(
            f"Expected opcode 0x{OPCODE_READ_CONFIG:02X}, got 0x{response[0]:02X}"
        )

    export_control = ExportControl(
        min_on_time=struct.unpack_from("<H", response, 64)[0],
        above_threshold=struct.unpack_from("<i", response, 66)[0],
        above_time=struct.unpack_from("<H", response, 70)[0],
        below_threshold=struct.unpack_from("<i", response, 72)[0],
        below_time=struct.unpack_from("<H", response, 76)[0],
    )

    overrides: list[ScheduleOverride] = []
    for offset in SCHEDULE_OVERRIDE_OFFSETS:
        overrides.append(
            ScheduleOverride(
                active=bool(response[offset]),
                override_type=struct.unpack_from("<H", response, offset + 1)[0],
                start=struct.unpack_from("<H", response, offset + 3)[0],
                stop=struct.unpack_from("<H", response, offset + 5)[0],
            )
        )

    return DeviceConfig(
        raw=response,
        export_control=export_control,
        schedule_overrides=tuple(overrides),  # type: ignore[arg-type]
    )


def build_save_config_packet(raw: bytes) -> bytes:
    """Build a save config packet from modified config raw bytes.

    Changes opcode to SAVE_CONFIG and recalculates CRC.
    """
    if len(raw) != BUFFER_LEN:
        raise ValueError(f"Expected {BUFFER_LEN} bytes, got {len(raw)}")
    packet = bytearray(raw)
    packet[0] = OPCODE_SAVE_CONFIG
    crc_hi, crc_lo = _calculate_modbus_crc(packet[:253])
    packet[253] = crc_hi
    packet[254] = crc_lo
    return bytes(packet)

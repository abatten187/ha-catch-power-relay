"""Builders for device response packets used across the tests."""

from __future__ import annotations

import struct

from custom_components.catch_power_relay.const import (
    BUFFER_LEN,
    OPCODE_LIVE_DATA,
    OPCODE_READ_CONFIG,
    SCHEDULE_OVERRIDE_OFFSETS,
)


def modbus_crc(data: bytes) -> int:
    """Bitwise CRC-16/MODBUS, independent of the integration's table lookup."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def with_crc(packet: bytearray) -> bytes:
    packet[253:255] = modbus_crc(bytes(packet[:253])).to_bytes(2, "big")
    return bytes(packet)


def live_data_packet() -> bytes:
    packet = bytearray(BUFFER_LEN)
    packet[0] = OPCODE_LIVE_DATA
    struct.pack_into("<H", packet, 1, 2401)
    struct.pack_into("<H", packet, 3, 52)
    struct.pack_into("<i", packet, 5, -1234)
    struct.pack_into("<h", packet, 9, 98)
    struct.pack_into("<i", packet, 11, 1250)
    struct.pack_into("<i", packet, 15, 75)
    struct.pack_into("<H", packet, 19, 50012)
    struct.pack_into("<i", packet, 21, 100000)
    struct.pack_into("<i", packet, 25, 200000)
    struct.pack_into("<H", packet, 29, 31)
    struct.pack_into("<i", packet, 31, 700)
    struct.pack_into("<h", packet, 35, -95)
    struct.pack_into("<i", packet, 37, 740)
    struct.pack_into("<i", packet, 41, 30)
    struct.pack_into("<i", packet, 45, 1000)
    struct.pack_into("<i", packet, 49, 2000)
    struct.pack_into("<H", packet, 53, 90)
    packet[55] = 45
    packet[56] = 1
    packet[57] = 1
    struct.pack_into("<H", packet, 58, 3)
    struct.pack_into("<H", packet, 60, 500)
    struct.pack_into("<H", packet, 62, 7)
    struct.pack_into("<H", packet, 64, 4321)
    struct.pack_into("<H", packet, 66, 112)
    struct.pack_into("<H", packet, 86, 4)
    packet[88:98] = b"192.0.2.10"
    packet[104:114] = b"192.0.2.99"
    struct.pack_into("<i", packet, 120, 650)
    packet[124] = 1
    struct.pack_into("<H", packet, 135, 77)
    struct.pack_into("<H", packet, 137, 2)
    struct.pack_into("<H", packet, 139, 5)
    struct.pack_into("<H", packet, 143, 9)
    return with_crc(packet)


def config_packet() -> bytes:
    packet = bytearray(BUFFER_LEN)
    packet[0] = OPCODE_READ_CONFIG
    struct.pack_into("<H", packet, 64, 30)
    struct.pack_into("<i", packet, 66, -500)
    struct.pack_into("<H", packet, 70, 5)
    struct.pack_into("<i", packet, 72, 200)
    struct.pack_into("<H", packet, 76, 10)
    slot = SCHEDULE_OVERRIDE_OFFSETS[0]
    packet[slot] = 1
    struct.pack_into("<H", packet, slot + 1, 2)
    struct.pack_into("<H", packet, slot + 3, 600)
    struct.pack_into("<H", packet, slot + 5, 720)
    return with_crc(packet)

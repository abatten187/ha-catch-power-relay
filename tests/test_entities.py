"""Tests for the configuration entities that write to the device."""

from __future__ import annotations

import struct
from dataclasses import dataclass

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.catch_power_relay.const import (
    OPCODE_READ_CONFIG,
    OPCODE_SAVE_CONFIG,
    SCHEDULE_OVERRIDE_OFFSETS,
)

from .conftest import FakeCatchDevice, entity_id
from .packets import config_packet, modbus_crc

SLOT_1 = SCHEDULE_OVERRIDE_OFFSETS[0]
SLOT_2 = SCHEDULE_OVERRIDE_OFFSETS[1]


@pytest.mark.parametrize(
    ("platform", "key", "expected"),
    [
        ("switch", "schedule_override_1_active", "on"),
        ("switch", "schedule_override_2_active", "off"),
        ("select", "schedule_override_1_type", "Turn On"),
        ("time", "schedule_override_1_start", "10:00:00"),
        ("time", "schedule_override_1_stop", "12:00:00"),
        ("number", "export_above_threshold", "-500"),
        ("number", "export_min_on_time", "30"),
    ],
)
async def test_entity_reports_device_config(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    platform: str,
    key: str,
    expected: str,
) -> None:
    assert hass.states.get(entity_id(hass, platform, key)).state == expected


@dataclass(frozen=True)
class WriteCase:
    platform: str
    key: str
    service: str
    data: dict
    offset: int
    expected: bytes


WRITE_CASES = [
    WriteCase("switch", "schedule_override_2_active", "turn_on", {}, SLOT_2, b"\x01"),
    WriteCase("switch", "schedule_override_1_active", "turn_off", {}, SLOT_1, b"\x00"),
    WriteCase(
        "select",
        "schedule_override_2_type",
        "select_option",
        {"option": "Top Up"},
        SLOT_2 + 1,
        struct.pack("<H", 4),
    ),
    WriteCase(
        "time",
        "schedule_override_2_start",
        "set_value",
        {"time": "06:30:00"},
        SLOT_2 + 3,
        struct.pack("<H", 390),
    ),
    WriteCase(
        "time",
        "schedule_override_2_stop",
        "set_value",
        {"time": "23:59:00"},
        SLOT_2 + 5,
        struct.pack("<H", 1439),
    ),
    WriteCase(
        "number",
        "export_below_threshold",
        "set_value",
        {"value": -1500},
        72,
        struct.pack("<i", -1500),
    ),
    WriteCase(
        "number",
        "export_above_time",
        "set_value",
        {"value": 15},
        70,
        struct.pack("<H", 15),
    ),
]


class TestWritingConfig:
    @pytest.fixture(params=WRITE_CASES, ids=lambda case: f"{case.key}-{case.service}")
    def case(self, request: pytest.FixtureRequest) -> WriteCase:
        return request.param

    @pytest.fixture
    async def save_packet(
        self,
        hass: HomeAssistant,
        loaded_entry: MockConfigEntry,
        device: FakeCatchDevice,
        case: WriteCase,
    ) -> bytes:
        device.written.clear()
        await hass.services.async_call(
            case.platform,
            case.service,
            {"entity_id": entity_id(hass, case.platform, case.key), **case.data},
            blocking=True,
        )
        return device.written[0]

    async def test_sends_save_then_read(
        self, save_packet: bytes, device: FakeCatchDevice
    ) -> None:
        assert [packet[0] for packet in device.written] == [
            OPCODE_SAVE_CONFIG,
            OPCODE_READ_CONFIG,
        ]

    async def test_writes_value_at_its_offset(
        self, save_packet: bytes, case: WriteCase
    ) -> None:
        end = case.offset + len(case.expected)
        assert save_packet[case.offset : end] == case.expected

    async def test_leaves_other_bytes_unchanged(
        self, save_packet: bytes, case: WriteCase
    ) -> None:
        original = config_packet()
        changed = {i for i in range(1, 253) if save_packet[i] != original[i]}
        assert changed <= set(range(case.offset, case.offset + len(case.expected)))

    async def test_signs_packet_with_crc(self, save_packet: bytes) -> None:
        assert save_packet[253:] == modbus_crc(save_packet[:253]).to_bytes(2, "big")

    async def test_keeps_config_read_back_from_device(
        self,
        save_packet: bytes,
        loaded_entry: MockConfigEntry,
        device: FakeCatchDevice,
    ) -> None:
        coordinator = loaded_entry.runtime_data.coordinator
        assert coordinator.device_config.raw == device.config

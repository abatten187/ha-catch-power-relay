"""Tests for packet building and parsing."""

from __future__ import annotations

import pytest

from custom_components.catch_power_relay.const import (
    BUFFER_LEN,
    OPCODE_LIVE_DATA,
    OPCODE_SAVE_CONFIG,
)
from custom_components.catch_power_relay.protocol import (
    ExportControl,
    ScheduleOverride,
    build_command_packet,
    build_save_config_packet,
    parse_device_config,
    parse_live_data,
)

from .packets import config_packet, live_data_packet, modbus_crc


class TestBuildCommandPacket:
    def test_is_fixed_length(self) -> None:
        assert len(build_command_packet(OPCODE_LIVE_DATA)) == BUFFER_LEN

    def test_places_opcode_and_data(self) -> None:
        packet = build_command_packet(0x07, b"\x01\x02\x03")
        assert packet[:4] == b"\x07\x01\x02\x03"

    def test_pads_with_zeros(self) -> None:
        packet = build_command_packet(0x07, b"\x01")
        assert set(packet[2:253]) == {0}

    def test_appends_modbus_crc(self) -> None:
        packet = build_command_packet(OPCODE_LIVE_DATA)
        assert packet[253:] == modbus_crc(packet[:253]).to_bytes(2, "big")


class TestParseLiveData:
    @pytest.fixture
    def data(self):
        return parse_live_data(live_data_packet())

    @pytest.mark.parametrize(
        ("field", "expected"),
        [
            ("voltage_r", 240.1),
            ("current_r", 5.2),
            ("power_r", -1234.0),
            ("power_factor_r", 0.98),
            ("apparent_power_r", 1250.0),
            ("reactive_power_r", 75.0),
            ("frequency_r", 50.012),
            ("energy_export_r", 100000),
            ("energy_import_r", 200000),
            ("current_s", 3.1),
            ("power_s", 700.0),
            ("power_factor_s", -0.95),
            ("apparent_power_s", 740.0),
            ("reactive_power_s", 30.0),
            ("energy_export_s", 1000),
            ("energy_import_s", 2000),
            ("runtime_minutes", 90),
            ("duty_cycle", 45),
            ("control_mode", 1),
            ("rs485_inverterlock", 1),
            ("rs485_signalfound", 3),
            ("rs485_rcv_packets", 500),
            ("rs485_crc_errors", 2),
            ("rs485_timeout", 5),
            ("rs485_notmymessage", 9),
            ("module_type", 7),
            ("serial_number", 4321),
            ("fw_version", 112),
            ("server_status", 4),
            ("my_ip", "192.0.2.10"),
            ("server_ip", "192.0.2.99"),
            ("cloud_power", 650.0),
            ("cloud_tethered", 1),
            ("tether_msg_count", 77),
        ],
    )
    def test_decodes_field(self, data, field: str, expected) -> None:
        assert getattr(data, field) == pytest.approx(expected)

    def test_rejects_wrong_length(self) -> None:
        with pytest.raises(ValueError, match="Expected 255 bytes"):
            parse_live_data(live_data_packet()[:-1])

    def test_rejects_bad_crc(self) -> None:
        packet = bytearray(live_data_packet())
        packet[1] ^= 0xFF
        with pytest.raises(ValueError, match="CRC"):
            parse_live_data(bytes(packet))

    def test_rejects_wrong_opcode(self) -> None:
        with pytest.raises(ValueError, match="opcode"):
            parse_live_data(config_packet())


class TestParseDeviceConfig:
    @pytest.fixture
    def config(self):
        return parse_device_config(config_packet())

    def test_decodes_export_control(self, config) -> None:
        assert config.export_control == ExportControl(
            min_on_time=30,
            above_threshold=-500,
            above_time=5,
            below_threshold=200,
            below_time=10,
        )

    def test_decodes_active_override(self, config) -> None:
        assert config.schedule_overrides[0] == ScheduleOverride(
            active=True, override_type=2, start=600, stop=720
        )

    def test_decodes_empty_override(self, config) -> None:
        assert config.schedule_overrides[3] == ScheduleOverride(
            active=False, override_type=0, start=0, stop=0
        )

    def test_keeps_raw_bytes(self, config) -> None:
        assert config.raw == config_packet()

    def test_rejects_wrong_opcode(self) -> None:
        with pytest.raises(ValueError, match="opcode"):
            parse_device_config(live_data_packet())


class TestBuildSaveConfigPacket:
    @pytest.fixture
    def packet(self) -> bytes:
        return build_save_config_packet(config_packet())

    def test_sets_save_opcode(self, packet: bytes) -> None:
        assert packet[0] == OPCODE_SAVE_CONFIG

    def test_keeps_config_body(self, packet: bytes) -> None:
        assert packet[1:253] == config_packet()[1:253]

    def test_recalculates_crc(self, packet: bytes) -> None:
        assert packet[253:] == modbus_crc(packet[:253]).to_bytes(2, "big")

    def test_rejects_wrong_length(self) -> None:
        with pytest.raises(ValueError, match="Expected 255 bytes"):
            build_save_config_packet(b"\x01" * 10)

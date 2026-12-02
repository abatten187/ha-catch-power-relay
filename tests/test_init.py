"""Tests for setting up, polling and unloading the integration."""

from __future__ import annotations

from datetime import timedelta

import pytest
from bleak.exc import BleakError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.catch_power_relay.const import (
    DEVICE_TIMEOUT_SECONDS,
    OPCODE_LIVE_DATA,
    OPCODE_READ_CONFIG,
    UPDATE_INTERVAL_SECONDS,
)

from .conftest import FakeCatchDevice, entity_id


async def poll(hass: HomeAssistant) -> None:
    async_fire_time_changed(
        hass, dt_util.utcnow() + timedelta(seconds=UPDATE_INTERVAL_SECONDS + 1)
    )
    await hass.async_block_till_done()


async def poll_without_reply(hass: HomeAssistant) -> None:
    await poll(hass)
    async_fire_time_changed(
        hass,
        dt_util.utcnow()
        + timedelta(seconds=UPDATE_INTERVAL_SECONDS + DEVICE_TIMEOUT_SECONDS + 2),
    )
    await hass.async_block_till_done()


async def test_setup_loads_entry(loaded_entry: MockConfigEntry) -> None:
    assert loaded_entry.state is ConfigEntryState.LOADED


async def test_first_refresh_reads_live_data_and_config(
    loaded_entry: MockConfigEntry, device: FakeCatchDevice
) -> None:
    assert [packet[0] for packet in device.written] == [
        OPCODE_LIVE_DATA,
        OPCODE_READ_CONFIG,
    ]


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("voltage_r", "240.1"),
        ("power_r", "-1234.0"),
        ("control_mode", "Export"),
        ("server_status", "Server Good"),
        ("cloud_tethered", "Yes"),
        ("my_ip", "192.0.2.10"),
    ],
)
async def test_sensor_reports_live_data(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, key: str, expected: str
) -> None:
    assert hass.states.get(entity_id(hass, "sensor", key)).state == expected


async def test_later_polls_read_live_data_only(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeCatchDevice
) -> None:
    device.written.clear()
    await poll(hass)
    assert [packet[0] for packet in device.written] == [OPCODE_LIVE_DATA]


async def test_polls_reuse_the_connection(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, mock_ble
) -> None:
    await poll(hass)
    assert mock_ble.call_count == 1


async def test_reconnects_after_disconnect(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    device: FakeCatchDevice,
    mock_ble,
) -> None:
    device.is_connected = False
    await poll(hass)
    assert mock_ble.call_count == 2


async def test_unanswered_poll_marks_sensors_unavailable(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeCatchDevice
) -> None:
    device.silent = True
    await poll_without_reply(hass)
    assert hass.states.get(entity_id(hass, "sensor", "voltage_r")).state == (
        STATE_UNAVAILABLE
    )


async def test_unanswered_poll_drops_the_connection(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeCatchDevice
) -> None:
    device.silent = True
    await poll_without_reply(hass)
    assert device.is_connected is False


async def test_setup_retries_when_device_unreachable(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_ble
) -> None:
    mock_ble.side_effect = BleakError("out of range")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload_disconnects(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, device: FakeCatchDevice
) -> None:
    await hass.config_entries.async_unload(loaded_entry.entry_id)
    await hass.async_block_till_done()
    assert (loaded_entry.state, device.is_connected) == (
        ConfigEntryState.NOT_LOADED,
        False,
    )

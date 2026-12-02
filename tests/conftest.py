"""Fixtures for the Catch Power Relay tests."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Generator
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.catch_power_relay.const import (
    BUFFER_LEN,
    DOMAIN,
    OPCODE_LIVE_DATA,
    OPCODE_READ_CONFIG,
    OPCODE_SAVE_CONFIG,
)

from .packets import config_packet, live_data_packet, with_crc

ADDRESS = "AA:BB:CC:DD:EE:FF"
NAME = "1234-SRWe/CATCH"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Allow the integration under test to load."""


@pytest.fixture(autouse=True)
def bluetooth_mocked(mock_bluetooth: None) -> None:
    """Stop HA's bluetooth stack from touching real adapters."""


class FakeCatchDevice:
    """A BLE client that answers like a CATCH relay, in two notification chunks."""

    def __init__(self) -> None:
        self.is_connected = True
        self.live_data = live_data_packet()
        self.config = config_packet()
        self.written: list[bytes] = []
        self.silent = False
        self._notify: Callable[[int, bytearray], None] | None = None

    async def start_notify(
        self, _uuid: str, callback: Callable[[int, bytearray], None]
    ) -> None:
        self._notify = callback

    async def write_gatt_char(self, _uuid: str, data: bytes, response: bool) -> None:
        self.written.append(bytes(data))
        if self.silent:
            return
        reply = self._reply(data)
        loop = asyncio.get_running_loop()
        loop.call_soon(self._notify, 0, bytearray(reply[:128]))
        loop.call_soon(self._notify, 0, bytearray(reply[128:]))

    async def disconnect(self) -> None:
        self.is_connected = False

    def _reply(self, data: bytes) -> bytes:
        if data[0] == OPCODE_SAVE_CONFIG:
            saved = bytearray(data[:BUFFER_LEN])
            saved[0] = OPCODE_READ_CONFIG
            self.config = with_crc(saved)
            return self.config
        if data[0] == OPCODE_READ_CONFIG:
            return self.config
        assert data[0] == OPCODE_LIVE_DATA
        return self.live_data


@pytest.fixture
def device() -> FakeCatchDevice:
    return FakeCatchDevice()


@pytest.fixture
def mock_ble(device: FakeCatchDevice) -> Generator[MagicMock]:
    """Route the coordinator's BLE connection to the fake device."""

    async def connect(*_args, **_kwargs) -> FakeCatchDevice:
        device.is_connected = True
        return device

    with (
        patch(
            "custom_components.catch_power_relay.coordinator.bluetooth.async_ble_device_from_address",
            return_value=MagicMock(),
        ),
        patch(
            "custom_components.catch_power_relay.coordinator.establish_connection",
            side_effect=connect,
        ) as establish,
    ):
        yield establish


@pytest.fixture
def config_entry() -> MockConfigEntry:
    return MockConfigEntry(domain=DOMAIN, unique_id=ADDRESS, title=NAME, data={})


@pytest.fixture
async def loaded_entry(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_ble
) -> MockConfigEntry:
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


def entity_id(hass: HomeAssistant, platform: str, key: str) -> str:
    found = er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{ADDRESS}_{key}")
    assert found is not None
    return found

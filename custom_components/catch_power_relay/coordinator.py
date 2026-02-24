"""Coordinator that polls the CATCH device for live data over BLE."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from bleak import BleakClient
from bleak.exc import BleakError

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    BUFFER_LEN,
    CHARACTERISTIC_UUID,
    DEVICE_TIMEOUT_SECONDS,
    DOMAIN,
    OPCODE_LIVE_DATA,
    UPDATE_INTERVAL_SECONDS,
)
from .protocol import LiveData, build_command_packet, parse_live_data

_LOGGER = logging.getLogger(__name__)


class CatchPowerRelayCoordinator(DataUpdateCoordinator[LiveData]):
    """Polls a CATCH Power Relay for live data via BLE."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialise the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=UPDATE_INTERVAL_SECONDS),
        )
        self._address: str = entry.unique_id  # BT MAC address

    async def _async_update_data(self) -> LiveData:
        """Connect to the device and fetch live data."""
        ble_device = bluetooth.async_ble_device_from_address(
            self.hass, self._address, connectable=True
        )
        if not ble_device:
            raise UpdateFailed(
                f"Could not find CATCH device with address {self._address}"
            )

        response_data = bytearray()
        response_event = asyncio.Event()

        def _notification_handler(_sender: int, data: bytearray) -> None:
            response_data.extend(data)
            if len(response_data) >= BUFFER_LEN:
                response_event.set()

        try:
            async with BleakClient(ble_device) as client:
                await client.start_notify(CHARACTERISTIC_UUID, _notification_handler)
                packet = build_command_packet(OPCODE_LIVE_DATA)
                await client.write_gatt_char(
                    CHARACTERISTIC_UUID, packet, response=False
                )
                async with asyncio.timeout(DEVICE_TIMEOUT_SECONDS):
                    await response_event.wait()
                await client.stop_notify(CHARACTERISTIC_UUID)
        except TimeoutError as err:
            raise UpdateFailed("Timeout waiting for device response") from err
        except BleakError as err:
            raise UpdateFailed(f"BLE communication error: {err}") from err

        try:
            return parse_live_data(bytes(response_data[:BUFFER_LEN]))
        except ValueError as err:
            raise UpdateFailed(f"Failed to parse response: {err}") from err

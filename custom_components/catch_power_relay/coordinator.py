"""Coordinator that polls the CATCH device for live data over BLE."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from bleak import BleakClient
from bleak.exc import BleakError
from bleak_retry_connector import (
    BleakClientWithServiceCache,
    establish_connection,
)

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
    OPCODE_READ_CONFIG,
    UPDATE_INTERVAL_SECONDS,
)
from .protocol import (
    DeviceConfig,
    LiveData,
    build_command_packet,
    build_save_config_packet,
    parse_device_config,
    parse_live_data,
)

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
        self._ble_lock = asyncio.Lock()
        self._client: BleakClient | None = None
        self._response_data = bytearray()
        self._response_event = asyncio.Event()
        self.device_config: DeviceConfig | None = None

    def _notification_handler(self, _sender: int, data: bytearray) -> None:
        self._response_data.extend(data)
        if len(self._response_data) >= BUFFER_LEN:
            self._response_event.set()

    def _on_disconnect(self, _client: BleakClient) -> None:
        _LOGGER.debug("BLE disconnected from %s", self._address)
        self._client = None

    async def _ensure_connected(self) -> BleakClient:
        if self._client is not None and self._client.is_connected:
            return self._client

        ble_device = bluetooth.async_ble_device_from_address(
            self.hass, self._address, connectable=True
        )
        if not ble_device:
            raise UpdateFailed(
                f"Could not find CATCH device with address {self._address}"
            )

        _LOGGER.debug("Connecting to %s", self._address)
        client = await establish_connection(
            BleakClientWithServiceCache,
            ble_device,
            self._address,
            disconnected_callback=self._on_disconnect,
        )
        await client.start_notify(
            CHARACTERISTIC_UUID, self._notification_handler
        )
        self._client = client
        return client

    async def _close_client(self) -> None:
        client = self._client
        self._client = None
        if client is None:
            return
        try:
            await client.disconnect()
        except BleakError as err:
            _LOGGER.debug("Error during disconnect: %s", err)

    async def _ble_session(self, commands: list[bytes]) -> list[bytes]:
        """Send commands over a persistent BLE connection, return responses."""
        try:
            client = await self._ensure_connected()
        except BleakError as err:
            _LOGGER.debug("BLE connect error: %s", err)
            await self._close_client()
            raise UpdateFailed(f"BLE connect error: {err}") from err

        responses: list[bytes] = []
        try:
            for i, command in enumerate(commands):
                opcode = command[0]
                _LOGGER.debug(
                    "Sending command %d/%d (opcode 0x%02X)",
                    i + 1,
                    len(commands),
                    opcode,
                )
                self._response_data.clear()
                self._response_event.clear()
                await client.write_gatt_char(
                    CHARACTERISTIC_UUID, command, response=False
                )
                async with asyncio.timeout(DEVICE_TIMEOUT_SECONDS):
                    await self._response_event.wait()
                resp = bytes(self._response_data[:BUFFER_LEN])
                _LOGGER.debug(
                    "Response received: %d bytes, opcode 0x%02X",
                    len(self._response_data),
                    resp[0],
                )
                responses.append(resp)
        except TimeoutError as err:
            _LOGGER.debug(
                "Timeout after sending opcode 0x%02X; received %d bytes so far",
                commands[len(responses)][0] if len(responses) < len(commands) else 0,
                len(self._response_data),
            )
            await self._close_client()
            raise UpdateFailed("Timeout waiting for device response") from err
        except BleakError as err:
            _LOGGER.debug("BLE error: %s", err)
            await self._close_client()
            raise UpdateFailed(f"BLE communication error: {err}") from err

        return responses

    async def _async_update_data(self) -> LiveData:
        """Connect to the device and fetch live data.

        On the first successful connection (when device_config is None),
        also reads config in the same BLE session to avoid a second
        round trip.
        """
        commands = [build_command_packet(OPCODE_LIVE_DATA)]
        need_config = self.device_config is None
        if need_config:
            _LOGGER.debug("Config not loaded, will read in same session")
            commands.append(build_command_packet(OPCODE_READ_CONFIG))

        async with self._ble_lock:
            responses = await self._ble_session(commands)

        if need_config and len(responses) > 1:
            try:
                self.device_config = parse_device_config(responses[1])
                _LOGGER.debug("Config parsed successfully")
            except ValueError as err:
                _LOGGER.warning("Failed to parse config response: %s", err)

        try:
            return parse_live_data(responses[0])
        except ValueError as err:
            raise UpdateFailed(f"Failed to parse response: {err}") from err

    async def async_read_config(self) -> None:
        """Read device config over BLE."""
        _LOGGER.debug("Reading device config")
        async with self._ble_lock:
            responses = await self._ble_session(
                [build_command_packet(OPCODE_READ_CONFIG)]
            )
        try:
            self.device_config = parse_device_config(responses[0])
            _LOGGER.debug("Config parsed successfully")
        except ValueError as err:
            _LOGGER.debug("Config parse failed: %s", err)
            raise UpdateFailed(f"Failed to parse config: {err}") from err

    async def async_save_config(self, modified_raw: bytearray) -> None:
        """Save modified config to device and re-read to verify."""
        async with self._ble_lock:
            save_packet = build_save_config_packet(bytes(modified_raw))
            read_packet = build_command_packet(OPCODE_READ_CONFIG)
            responses = await self._ble_session([save_packet, read_packet])
            try:
                self.device_config = parse_device_config(responses[1])
            except ValueError as err:
                raise UpdateFailed(
                    f"Failed to parse config after save: {err}"
                ) from err
            self.async_update_listeners()

    async def async_close(self) -> None:
        """Close the BLE connection. Call on integration unload."""
        async with self._ble_lock:
            await self._close_client()

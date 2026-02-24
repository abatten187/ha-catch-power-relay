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
        self.device_config: DeviceConfig | None = None

    async def _ble_session(self, commands: list[bytes]) -> list[bytes]:
        """Send multiple commands in one BLE connection, return responses."""
        ble_device = bluetooth.async_ble_device_from_address(
            self.hass, self._address, connectable=True
        )
        if not ble_device:
            raise UpdateFailed(
                f"Could not find CATCH device with address {self._address}"
            )

        responses: list[bytes] = []
        response_data = bytearray()
        response_event = asyncio.Event()

        def _notification_handler(_sender: int, data: bytearray) -> None:
            _LOGGER.debug(
                "Notification chunk: %d bytes (total buffered: %d)",
                len(data),
                len(response_data) + len(data),
            )
            response_data.extend(data)
            if len(response_data) >= BUFFER_LEN:
                response_event.set()

        try:
            _LOGGER.debug("Connecting to %s", self._address)
            async with BleakClient(ble_device) as client:
                _LOGGER.debug("Connected, starting notifications")
                await client.start_notify(
                    CHARACTERISTIC_UUID, _notification_handler
                )
                for i, command in enumerate(commands):
                    opcode = command[0]
                    _LOGGER.debug(
                        "Sending command %d/%d (opcode 0x%02X)",
                        i + 1,
                        len(commands),
                        opcode,
                    )
                    response_data.clear()
                    response_event.clear()
                    await client.write_gatt_char(
                        CHARACTERISTIC_UUID, command, response=False
                    )
                    _LOGGER.debug("Command sent, waiting for response")
                    async with asyncio.timeout(DEVICE_TIMEOUT_SECONDS):
                        await response_event.wait()
                    resp = bytes(response_data[:BUFFER_LEN])
                    _LOGGER.debug(
                        "Response received: %d bytes, opcode 0x%02X",
                        len(response_data),
                        resp[0],
                    )
                    responses.append(resp)
                await client.stop_notify(CHARACTERISTIC_UUID)
        except TimeoutError as err:
            _LOGGER.debug(
                "Timeout after sending opcode 0x%02X; received %d bytes so far",
                commands[len(responses)][0] if len(responses) < len(commands) else 0,
                len(response_data),
            )
            raise UpdateFailed("Timeout waiting for device response") from err
        except BleakError as err:
            _LOGGER.debug("BLE error: %s", err)
            raise UpdateFailed(f"BLE communication error: {err}") from err

        return responses

    async def _async_update_data(self) -> LiveData:
        """Connect to the device and fetch live data.

        On the first successful connection (when device_config is None),
        also reads config in the same BLE session to avoid a second
        connection that the device may reject.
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
        responses = await self._ble_session(
            [build_command_packet(OPCODE_READ_CONFIG)]
        )
        _LOGGER.debug(
            "Config response: opcode=0x%02X, first 20 bytes=%s",
            responses[0][0],
            responses[0][:20].hex(),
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

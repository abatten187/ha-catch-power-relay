"""The Catch Power Relay integration."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import CatchPowerRelayCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.SELECT,
    Platform.TIME,
    Platform.NUMBER,
]

type CatchPowerRelayConfigEntry = ConfigEntry[CatchPowerRelayData]


@dataclass
class CatchPowerRelayData:
    """Runtime data for the Catch Power Relay integration."""

    coordinator: CatchPowerRelayCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Catch Power Relay from a config entry."""
    coordinator = CatchPowerRelayCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = CatchPowerRelayData(coordinator=coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.coordinator.async_close()
    return unload_ok

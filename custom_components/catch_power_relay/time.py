"""Time platform for schedule override start/stop times."""

from __future__ import annotations

import struct
from datetime import time as dt_time

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import SCHEDULE_OVERRIDE_OFFSETS
from .coordinator import CatchPowerRelayCoordinator

NUM_SLOTS = 4


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up schedule override time entities."""
    coordinator: CatchPowerRelayCoordinator = entry.runtime_data.coordinator
    entities: list[CatchScheduleOverrideTime] = []
    for slot in range(NUM_SLOTS):
        entities.append(
            CatchScheduleOverrideTime(coordinator, entry, slot, is_start=True)
        )
        entities.append(
            CatchScheduleOverrideTime(coordinator, entry, slot, is_start=False)
        )
    async_add_entities(entities)


class CatchScheduleOverrideTime(
    CoordinatorEntity[CatchPowerRelayCoordinator], TimeEntity
):
    """Start or stop time for a schedule override slot."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: CatchPowerRelayCoordinator,
        entry: ConfigEntry,
        slot: int,
        *,
        is_start: bool,
    ) -> None:
        """Initialise the time entity."""
        super().__init__(coordinator)
        self._slot = slot
        self._is_start = is_start
        suffix = "start" if is_start else "stop"
        self._attr_unique_id = (
            f"{entry.unique_id}_schedule_override_{slot + 1}_{suffix}"
        )
        self._attr_translation_key = f"schedule_override_{slot + 1}_{suffix}"
        self._attr_icon = "mdi:clock-start" if is_start else "mdi:clock-end"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, entry.unique_id)},
            name=entry.title,
        )

    @property
    def available(self) -> bool:
        """Return True if config has been loaded."""
        return super().available and self.coordinator.device_config is not None

    @property
    def native_value(self) -> dt_time | None:
        """Return the time as hours:minutes."""
        config = self.coordinator.device_config
        if config is None:
            return None
        override = config.schedule_overrides[self._slot]
        minutes = override.start if self._is_start else override.stop
        return dt_time(hour=minutes // 60, minute=minutes % 60)

    async def async_set_value(self, value: dt_time) -> None:
        """Write the time to the device."""
        config = self.coordinator.device_config
        if config is None:
            return
        minutes = value.hour * 60 + value.minute
        raw = bytearray(config.raw)
        # start at +3, stop at +5 within the slot
        field_offset = 3 if self._is_start else 5
        offset = SCHEDULE_OVERRIDE_OFFSETS[self._slot] + field_offset
        struct.pack_into("<H", raw, offset, minutes)
        await self.coordinator.async_save_config(raw)

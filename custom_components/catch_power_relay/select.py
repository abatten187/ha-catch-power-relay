"""Select platform for schedule override type selectors."""

from __future__ import annotations

import struct

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import OVERRIDE_TYPES, SCHEDULE_OVERRIDE_OFFSETS
from .coordinator import CatchPowerRelayCoordinator

NUM_SLOTS = 4

# Reverse mapping: display name -> protocol value
_NAME_TO_VALUE: dict[str, int] = {v: k for k, v in OVERRIDE_TYPES.items()}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up schedule override type select entities."""
    coordinator: CatchPowerRelayCoordinator = entry.runtime_data.coordinator
    async_add_entities(
        CatchScheduleOverrideTypeSelect(coordinator, entry, slot)
        for slot in range(NUM_SLOTS)
    )


class CatchScheduleOverrideTypeSelect(
    CoordinatorEntity[CatchPowerRelayCoordinator], SelectEntity
):
    """Selector for a schedule override slot's type."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = list(OVERRIDE_TYPES.values())

    def __init__(
        self,
        coordinator: CatchPowerRelayCoordinator,
        entry: ConfigEntry,
        slot: int,
    ) -> None:
        """Initialise the select."""
        super().__init__(coordinator)
        self._slot = slot
        self._attr_unique_id = (
            f"{entry.unique_id}_schedule_override_{slot + 1}_type"
        )
        self._attr_translation_key = f"schedule_override_{slot + 1}_type"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, entry.unique_id)},
            name=entry.title,
        )

    @property
    def available(self) -> bool:
        """Return True if config has been loaded."""
        return super().available and self.coordinator.device_config is not None

    @property
    def current_option(self) -> str | None:
        """Return the current override type name."""
        config = self.coordinator.device_config
        if config is None:
            return None
        return OVERRIDE_TYPES.get(
            config.schedule_overrides[self._slot].override_type
        )

    async def async_select_option(self, option: str) -> None:
        """Write the selected override type to the device."""
        config = self.coordinator.device_config
        if config is None:
            return
        type_value = _NAME_TO_VALUE[option]
        raw = bytearray(config.raw)
        offset = SCHEDULE_OVERRIDE_OFFSETS[self._slot] + 1  # type at +1
        struct.pack_into("<H", raw, offset, type_value)
        await self.coordinator.async_save_config(raw)

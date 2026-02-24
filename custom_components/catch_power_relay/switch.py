"""Switch platform for schedule override active toggles."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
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
    """Set up schedule override switch entities."""
    coordinator: CatchPowerRelayCoordinator = entry.runtime_data.coordinator
    async_add_entities(
        CatchScheduleOverrideSwitch(coordinator, entry, slot)
        for slot in range(NUM_SLOTS)
    )


class CatchScheduleOverrideSwitch(
    CoordinatorEntity[CatchPowerRelayCoordinator], SwitchEntity
):
    """Toggle for a schedule override slot's active state."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: CatchPowerRelayCoordinator,
        entry: ConfigEntry,
        slot: int,
    ) -> None:
        """Initialise the switch."""
        super().__init__(coordinator)
        self._slot = slot
        self._attr_unique_id = (
            f"{entry.unique_id}_schedule_override_{slot + 1}_active"
        )
        self._attr_translation_key = f"schedule_override_{slot + 1}_active"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, entry.unique_id)},
            name=entry.title,
        )

    @property
    def available(self) -> bool:
        """Return True if config has been loaded."""
        return super().available and self.coordinator.device_config is not None

    @property
    def is_on(self) -> bool | None:
        """Return whether this schedule override slot is active."""
        config = self.coordinator.device_config
        if config is None:
            return None
        return config.schedule_overrides[self._slot].active

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Activate the schedule override slot."""
        await self._set_active(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Deactivate the schedule override slot."""
        await self._set_active(False)

    async def _set_active(self, active: bool) -> None:
        """Write the active state to the device."""
        config = self.coordinator.device_config
        if config is None:
            return
        raw = bytearray(config.raw)
        raw[SCHEDULE_OVERRIDE_OFFSETS[self._slot]] = 1 if active else 0
        await self.coordinator.async_save_config(raw)

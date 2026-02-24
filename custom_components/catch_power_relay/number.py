"""Number platform for export control settings."""

from __future__ import annotations

import struct
from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfPower, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONFIG_EXPORT_ABOVE_THRESHOLD_OFFSET,
    CONFIG_EXPORT_ABOVE_TIME_OFFSET,
    CONFIG_EXPORT_BELOW_THRESHOLD_OFFSET,
    CONFIG_EXPORT_BELOW_TIME_OFFSET,
    CONFIG_EXPORT_MIN_ON_TIME_OFFSET,
)
from .coordinator import CatchPowerRelayCoordinator
from .protocol import ExportControl


@dataclass(frozen=True, kw_only=True)
class CatchNumberEntityDescription(NumberEntityDescription):
    """Describes a CATCH export control number entity."""

    config_offset: int
    struct_format: str
    value_fn: Callable[[ExportControl], int]


EXPORT_CONTROL_NUMBERS: tuple[CatchNumberEntityDescription, ...] = (
    CatchNumberEntityDescription(
        key="export_above_threshold",
        translation_key="export_above_threshold",
        icon="mdi:flash",
        native_unit_of_measurement=UnitOfPower.WATT,
        native_min_value=-100000,
        native_max_value=100000,
        native_step=1,
        mode=NumberMode.BOX,
        config_offset=CONFIG_EXPORT_ABOVE_THRESHOLD_OFFSET,
        struct_format="<i",
        value_fn=lambda ec: ec.above_threshold,
    ),
    CatchNumberEntityDescription(
        key="export_below_threshold",
        translation_key="export_below_threshold",
        icon="mdi:flash",
        native_unit_of_measurement=UnitOfPower.WATT,
        native_min_value=-100000,
        native_max_value=100000,
        native_step=1,
        mode=NumberMode.BOX,
        config_offset=CONFIG_EXPORT_BELOW_THRESHOLD_OFFSET,
        struct_format="<i",
        value_fn=lambda ec: ec.below_threshold,
    ),
    CatchNumberEntityDescription(
        key="export_above_time",
        translation_key="export_above_time",
        icon="mdi:timer",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        native_min_value=0,
        native_max_value=65535,
        native_step=1,
        mode=NumberMode.BOX,
        config_offset=CONFIG_EXPORT_ABOVE_TIME_OFFSET,
        struct_format="<H",
        value_fn=lambda ec: ec.above_time,
    ),
    CatchNumberEntityDescription(
        key="export_below_time",
        translation_key="export_below_time",
        icon="mdi:timer",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        native_min_value=0,
        native_max_value=65535,
        native_step=1,
        mode=NumberMode.BOX,
        config_offset=CONFIG_EXPORT_BELOW_TIME_OFFSET,
        struct_format="<H",
        value_fn=lambda ec: ec.below_time,
    ),
    CatchNumberEntityDescription(
        key="export_min_on_time",
        translation_key="export_min_on_time",
        icon="mdi:timer-outline",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        native_min_value=0,
        native_max_value=65535,
        native_step=1,
        mode=NumberMode.BOX,
        config_offset=CONFIG_EXPORT_MIN_ON_TIME_OFFSET,
        struct_format="<H",
        value_fn=lambda ec: ec.min_on_time,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up export control number entities."""
    coordinator: CatchPowerRelayCoordinator = entry.runtime_data.coordinator
    async_add_entities(
        CatchExportControlNumber(coordinator, description, entry)
        for description in EXPORT_CONTROL_NUMBERS
    )


class CatchExportControlNumber(
    CoordinatorEntity[CatchPowerRelayCoordinator], NumberEntity
):
    """A number entity for an export control setting."""

    entity_description: CatchNumberEntityDescription
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: CatchPowerRelayCoordinator,
        description: CatchNumberEntityDescription,
        entry: ConfigEntry,
    ) -> None:
        """Initialise the number entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.unique_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, entry.unique_id)},
            name=entry.title,
        )

    @property
    def available(self) -> bool:
        """Return True if config has been loaded."""
        return super().available and self.coordinator.device_config is not None

    @property
    def native_value(self) -> int | None:
        """Return the current value."""
        config = self.coordinator.device_config
        if config is None:
            return None
        return self.entity_description.value_fn(config.export_control)

    async def async_set_native_value(self, value: float) -> None:
        """Write the value to the device."""
        config = self.coordinator.device_config
        if config is None:
            return
        raw = bytearray(config.raw)
        struct.pack_into(
            self.entity_description.struct_format,
            raw,
            self.entity_description.config_offset,
            int(value),
        )
        await self.coordinator.async_save_config(raw)

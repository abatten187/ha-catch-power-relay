"""Sensor platform for the Catch Power Relay integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.config_entries import ConfigEntry

from .coordinator import CatchPowerRelayCoordinator
from .protocol import LiveData


@dataclass(frozen=True, kw_only=True)
class CatchSensorEntityDescription(SensorEntityDescription):
    """Describes a Catch Power Relay sensor."""

    value_fn: Callable[[LiveData], float | int | None]


PHASE_R_SENSORS: tuple[CatchSensorEntityDescription, ...] = (
    CatchSensorEntityDescription(
        key="voltage_r",
        translation_key="voltage_r",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda data: data.voltage_r,
    ),
    CatchSensorEntityDescription(
        key="current_r",
        translation_key="current_r",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda data: data.current_r,
    ),
    CatchSensorEntityDescription(
        key="power_r",
        translation_key="power_r",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda data: data.power_r,
    ),
    CatchSensorEntityDescription(
        key="power_factor_r",
        translation_key="power_factor_r",
        device_class=SensorDeviceClass.POWER_FACTOR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda data: data.power_factor_r,
    ),
    CatchSensorEntityDescription(
        key="frequency_r",
        translation_key="frequency_r",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda data: data.frequency_r,
    ),
    CatchSensorEntityDescription(
        key="energy_export_r",
        translation_key="energy_export_r",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda data: data.energy_export_r,
    ),
    CatchSensorEntityDescription(
        key="energy_import_r",
        translation_key="energy_import_r",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda data: data.energy_import_r,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Catch Power Relay sensor entities."""
    coordinator: CatchPowerRelayCoordinator = entry.runtime_data.coordinator

    async_add_entities(
        CatchPowerRelaySensor(coordinator, description, entry)
        for description in PHASE_R_SENSORS
    )


class CatchPowerRelaySensor(
    CoordinatorEntity[CatchPowerRelayCoordinator], SensorEntity
):
    """A sensor reading from a Catch Power Relay device."""

    entity_description: CatchSensorEntityDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: CatchPowerRelayCoordinator,
        description: CatchSensorEntityDescription,
        entry: ConfigEntry,
    ) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.unique_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, entry.unique_id)},
            name=entry.title,
        )

    @property
    def native_value(self) -> float | int | None:
        """Return the sensor value."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

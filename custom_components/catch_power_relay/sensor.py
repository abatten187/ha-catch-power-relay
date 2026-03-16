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
    PERCENTAGE,
    EntityCategory,
    UnitOfApparentPower,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfReactivePower,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.config_entries import ConfigEntry

from .const import CONTROL_MODES, SERVER_STATUS_MODES
from .coordinator import CatchPowerRelayCoordinator
from .protocol import LiveData


@dataclass(frozen=True, kw_only=True)
class CatchSensorEntityDescription(SensorEntityDescription):
    """Describes a Catch Power Relay sensor."""

    value_fn: Callable[[LiveData], float | int | str | None]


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
        key="apparent_power_r",
        translation_key="apparent_power_r",
        device_class=SensorDeviceClass.APPARENT_POWER,
        native_unit_of_measurement=UnitOfApparentPower.VOLT_AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda data: data.apparent_power_r,
    ),
    CatchSensorEntityDescription(
        key="reactive_power_r",
        translation_key="reactive_power_r",
        device_class=SensorDeviceClass.REACTIVE_POWER,
        native_unit_of_measurement=UnitOfReactivePower.VOLT_AMPERE_REACTIVE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda data: data.reactive_power_r,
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
        value_fn=lambda data: abs(data.energy_export_r),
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

PHASE_S_SENSORS: tuple[CatchSensorEntityDescription, ...] = (
    CatchSensorEntityDescription(
        key="current_s",
        translation_key="current_s",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda data: data.current_s,
    ),
    CatchSensorEntityDescription(
        key="power_s",
        translation_key="power_s",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda data: data.power_s,
    ),
    CatchSensorEntityDescription(
        key="power_factor_s",
        translation_key="power_factor_s",
        device_class=SensorDeviceClass.POWER_FACTOR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda data: data.power_factor_s,
    ),
    CatchSensorEntityDescription(
        key="apparent_power_s",
        translation_key="apparent_power_s",
        device_class=SensorDeviceClass.APPARENT_POWER,
        native_unit_of_measurement=UnitOfApparentPower.VOLT_AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda data: data.apparent_power_s,
    ),
    CatchSensorEntityDescription(
        key="reactive_power_s",
        translation_key="reactive_power_s",
        device_class=SensorDeviceClass.REACTIVE_POWER,
        native_unit_of_measurement=UnitOfReactivePower.VOLT_AMPERE_REACTIVE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda data: data.reactive_power_s,
    ),
    CatchSensorEntityDescription(
        key="energy_export_s",
        translation_key="energy_export_s",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda data: abs(data.energy_export_s),
    ),
    CatchSensorEntityDescription(
        key="energy_import_s",
        translation_key="energy_import_s",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda data: data.energy_import_s,
    ),
)

DEVICE_STATE_SENSORS: tuple[CatchSensorEntityDescription, ...] = (
    CatchSensorEntityDescription(
        key="control_mode",
        translation_key="control_mode",
        device_class=SensorDeviceClass.ENUM,
        options=list(CONTROL_MODES.values()),
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: CONTROL_MODES.get(data.control_mode, f"Unknown ({data.control_mode})"),
    ),
    CatchSensorEntityDescription(
        key="runtime_minutes",
        translation_key="runtime_minutes",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.runtime_minutes,
    ),
    CatchSensorEntityDescription(
        key="duty_cycle",
        translation_key="duty_cycle",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.duty_cycle,
    ),
)

DEVICE_IDENTITY_SENSORS: tuple[CatchSensorEntityDescription, ...] = (
    CatchSensorEntityDescription(
        key="module_type",
        translation_key="module_type",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.module_type,
    ),
    CatchSensorEntityDescription(
        key="serial_number",
        translation_key="serial_number",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.serial_number,
    ),
    CatchSensorEntityDescription(
        key="fw_version",
        translation_key="fw_version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.fw_version,
    ),
)

RS485_SENSORS: tuple[CatchSensorEntityDescription, ...] = (
    CatchSensorEntityDescription(
        key="rs485_signalfound",
        translation_key="rs485_signalfound",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.rs485_signalfound,
    ),
    CatchSensorEntityDescription(
        key="rs485_inverterlock",
        translation_key="rs485_inverterlock",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.rs485_inverterlock,
    ),
    CatchSensorEntityDescription(
        key="rs485_rcv_packets",
        translation_key="rs485_rcv_packets",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.rs485_rcv_packets,
    ),
    CatchSensorEntityDescription(
        key="rs485_crc_errors",
        translation_key="rs485_crc_errors",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.rs485_crc_errors,
    ),
    CatchSensorEntityDescription(
        key="rs485_timeout",
        translation_key="rs485_timeout",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.rs485_timeout,
    ),
    CatchSensorEntityDescription(
        key="rs485_notmymessage",
        translation_key="rs485_notmymessage",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.rs485_notmymessage,
    ),
)

WIFI_SENSORS: tuple[CatchSensorEntityDescription, ...] = (
    CatchSensorEntityDescription(
        key="server_status",
        translation_key="server_status",
        device_class=SensorDeviceClass.ENUM,
        options=list(SERVER_STATUS_MODES.values()),
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: SERVER_STATUS_MODES.get(data.server_status, f"Unknown ({data.server_status})"),
    ),
    CatchSensorEntityDescription(
        key="my_ip",
        translation_key="my_ip",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.my_ip or None,
    ),
)

CLOUD_SENSORS: tuple[CatchSensorEntityDescription, ...] = (
    CatchSensorEntityDescription(
        key="cloud_power",
        translation_key="cloud_power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.cloud_power,
    ),
    CatchSensorEntityDescription(
        key="cloud_tethered",
        translation_key="cloud_tethered",
        device_class=SensorDeviceClass.ENUM,
        options=["Yes", "No"],
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: "Yes" if data.cloud_tethered else "No",
    ),
    CatchSensorEntityDescription(
        key="tether_msg_count",
        translation_key="tether_msg_count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.tether_msg_count,
    ),
)

ALL_SENSORS = (
    PHASE_R_SENSORS
    + PHASE_S_SENSORS
    + DEVICE_STATE_SENSORS
    + DEVICE_IDENTITY_SENSORS
    + RS485_SENSORS
    + WIFI_SENSORS
    + CLOUD_SENSORS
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
        for description in ALL_SENSORS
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
    def native_value(self) -> float | int | str | None:
        """Return the sensor value."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

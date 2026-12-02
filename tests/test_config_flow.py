"""Tests for the config flow."""

from __future__ import annotations

import time

import pytest
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.config_entries import SOURCE_BLUETOOTH, SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.catch_power_relay.const import DOMAIN

from .conftest import ADDRESS, NAME


def discovery(name: str) -> BluetoothServiceInfoBleak:
    manufacturer_data = {0: b"\x27\x14"}
    return BluetoothServiceInfoBleak(
        name=name,
        address=ADDRESS,
        rssi=-60,
        manufacturer_data=manufacturer_data,
        service_data={},
        service_uuids=[],
        source="local",
        device=BLEDevice(ADDRESS, name, None),
        advertisement=AdvertisementData(
            local_name=name,
            manufacturer_data=manufacturer_data,
            service_data={},
            service_uuids=[],
            tx_power=None,
            rssi=-60,
            platform_data=(),
        ),
        connectable=True,
        time=time.monotonic(),
        tx_power=None,
    )


async def start_bluetooth_flow(hass: HomeAssistant, name: str = NAME):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=discovery(name)
    )


async def test_discovery_asks_for_confirmation(hass: HomeAssistant) -> None:
    result = await start_bluetooth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "bluetooth_confirm"


async def test_confirming_discovery_creates_entry(
    hass: HomeAssistant, mock_ble
) -> None:
    flow = await start_bluetooth_flow(hass)
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert (result["title"], result["result"].unique_id) == (NAME, ADDRESS)


@pytest.mark.parametrize("name", ["CATCH", "1234-SRWe", "abc-SRWe/CATCH"])
async def test_discovery_rejects_other_devices(hass: HomeAssistant, name: str) -> None:
    result = await start_bluetooth_flow(hass, name)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_supported"


async def test_discovery_aborts_when_already_configured(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    result = await start_bluetooth_flow(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_manual_setup_is_not_supported(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_devices_found"

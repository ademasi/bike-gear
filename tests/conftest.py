"""Fixtures for Bike Gear tests."""

from __future__ import annotations

import time

import pytest
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from homeassistant.components.bluetooth import BluetoothServiceInfoBleak

ION_ADDRESS = "DC:5E:72:81:1F:65"
RADAR_ADDRESS = "E1:23:45:67:89:AB"
SRAP = "8ce5cc01-0a4d-11e9-ab14-d663bd873d93"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    yield


@pytest.fixture(autouse=True)
def bluetooth_ready(enable_bluetooth):
    """Every test runs with a (mocked) Bluetooth stack."""
    yield


def service_info(name: str | None, address: str, uuids: list[str] | None = None) -> BluetoothServiceInfoBleak:
    """An advertisement as Home Assistant hands it to integrations."""
    adv = AdvertisementData(
        local_name=name,
        manufacturer_data={},
        service_data={},
        service_uuids=uuids or [],
        tx_power=None,
        rssi=-70,
        platform_data=(),
    )
    return BluetoothServiceInfoBleak(
        name=name or address,
        address=address,
        rssi=-70,
        manufacturer_data={},
        service_data={},
        service_uuids=uuids or [],
        source="local",
        device=BLEDevice(address, name, None),
        advertisement=adv,
        connectable=True,
        time=time.monotonic(),
        tx_power=None,
    )


ION_INFO = service_info("Ion 200 RT", ION_ADDRESS, ["0000180f-0000-1000-8000-00805f9b34fb"])
RADAR_INFO = service_info("47127-5", RADAR_ADDRESS, [SRAP])
OTHER_INFO = service_info("Polar H10 1234", "AA:BB:CC:DD:EE:FF", ["0000180d-0000-1000-8000-00805f9b34fb"])

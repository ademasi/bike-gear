"""Constants for the Bike Gear integration."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "bike_gear"

CONF_MODEL = "model"

# Standard GATT characteristics (Bluetooth SIG assigned numbers).
BATTERY_LEVEL_CHAR = "00002a19-0000-1000-8000-00805f9b34fb"
DEVICE_INFO_CHARS = {
    "model": "00002a24-0000-1000-8000-00805f9b34fb",
    "serial_number": "00002a25-0000-1000-8000-00805f9b34fb",
    "sw_version": "00002a26-0000-1000-8000-00805f9b34fb",  # Firmware Revision String
    "hw_version": "00002a27-0000-1000-8000-00805f9b34fb",  # Hardware Revision String
}

# Magene SRAP (Smart Radar Active Protocol) service, advertised by the L508 radar.
MAGENE_SRAP_SERVICE = "8ce5cc01-0a4d-11e9-ab14-d663bd873d93"

# Battery is read over a short GATT connection, only when the device is heard.
POLL_INTERVAL = timedelta(minutes=15)
RETRY_INTERVAL = timedelta(minutes=2)

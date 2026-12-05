"""Diagnostics: the device's raw advertisement and what was read from it.

Handy for adding devices: the advertisement shows the manufacturer and
service data the device broadcasts without a connection.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant

from .coordinator import BikeGearConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: BikeGearConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    advertisement: dict[str, Any] | None = None
    if info := bluetooth.async_last_service_info(hass, coordinator.address, connectable=False):
        advertisement = {
            "name": info.name,
            "rssi": info.rssi,
            "connectable": info.connectable,
            "source": info.source,
            "service_uuids": info.service_uuids,
            "manufacturer_data": {str(k): v.hex() for k, v in info.manufacturer_data.items()},
            "service_data": {k: v.hex() for k, v in info.service_data.items()},
            "tx_power": info.tx_power,
        }
    return {
        "entry": dict(entry.data),
        "model": coordinator.model.key,
        "battery": coordinator.data.battery,
        "battery_read": coordinator.data.battery_read,
        "device_information": coordinator.device_info,
        "polls": coordinator.polls,
        "poll_failures": coordinator.poll_failures,
        "last_error": coordinator.last_error,
        "advertisement": advertisement,
    }

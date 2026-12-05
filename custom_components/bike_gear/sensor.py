"""Sensors for Bike Gear: battery level and when it was last read."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import BikeGearConfigEntry, BikeGearCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BikeGearConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities([BatterySensor(coordinator), BatteryReadSensor(coordinator)])


class BikeGearEntity(CoordinatorEntity[BikeGearCoordinator], RestoreSensor):
    """Keeps its last value while the device is off or away, and across restarts."""

    _attr_has_entity_name = True
    _restored: datetime | int | float | str | None = None

    def __init__(self, coordinator: BikeGearCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_{key}"
        model = coordinator.model
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.address)},
            connections={(CONNECTION_BLUETOOTH, coordinator.address)},
            name=coordinator.device_name,
            manufacturer=model.manufacturer,
            model=model.model or coordinator.device_name,
        )

    async def async_added_to_hass(self) -> None:
        """Restore the last value."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_sensor_data()) is not None:
            self._restored = last.native_value

    def _live_value(self) -> datetime | int | None:
        raise NotImplementedError

    @property
    def native_value(self) -> datetime | int | float | str | None:
        """Live value, else the restored one."""
        live = self._live_value()
        return live if live is not None else self._restored

    @property
    def available(self) -> bool:
        """Available as soon as there is a value to show."""
        return self.native_value is not None


class BatterySensor(BikeGearEntity):
    """Battery level, from the standard Battery Service."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: BikeGearCoordinator) -> None:
        """Initialize the battery sensor."""
        super().__init__(coordinator, "battery")

    def _live_value(self) -> int | None:
        return self.coordinator.data.battery


class BatteryReadSensor(BikeGearEntity):
    """When the battery level was last read (it stays put while the device is away)."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "battery_read"

    def __init__(self, coordinator: BikeGearCoordinator) -> None:
        """Initialize the timestamp sensor."""
        super().__init__(coordinator, "battery_read")

    def _live_value(self) -> datetime | None:
        return self.coordinator.data.battery_read

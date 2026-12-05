"""Battery polling for bike gear that is only around now and then.

Lights and radars spend most of their life switched off, out of range, or on a
ride. Nothing is polled on a timer: when Home Assistant hears the device, and the
last read is older than POLL_INTERVAL (RETRY_INTERVAL after a failure), it opens
a short GATT connection, reads the standard Battery Level, and disconnects. The
last value is kept while the device is away.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, replace
from datetime import datetime

from bleak import BleakClient
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.core import CALLBACK_TYPE, CoreState, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    BATTERY_LEVEL_CHAR,
    CONF_MODEL,
    DEVICE_INFO_CHARS,
    DOMAIN,
    POLL_INTERVAL,
    RETRY_INTERVAL,
)
from .devices import MODELS, GearModel

_LOGGER = logging.getLogger(__name__)

type BikeGearConfigEntry = ConfigEntry[BikeGearCoordinator]


@dataclass(frozen=True, slots=True)
class GearData:
    """What we know about the device."""

    battery: int | None = None
    battery_read: datetime | None = None  # time of the last successful read


class BikeGearCoordinator(DataUpdateCoordinator[GearData]):
    """Reads the battery whenever the device is heard and a read is due."""

    def __init__(self, hass: HomeAssistant, entry: BikeGearConfigEntry) -> None:
        """Initialize the coordinator."""
        self.address: str = entry.data[CONF_ADDRESS]
        self.device_name: str = entry.data[CONF_NAME]
        self.model: GearModel = MODELS[entry.data[CONF_MODEL]]
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {self.device_name}",
            update_interval=None,  # driven by advertisements, never by a timer
        )
        self.data = GearData()
        self.device_info: dict[str, str] = {}
        self.polls = 0
        self.poll_failures = 0
        self.last_error: str | None = None
        self._last_attempt: float | None = None
        self._failures_in_a_row = 0
        self._polling = False

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Listen for the device's advertisements."""
        return bluetooth.async_register_callback(
            self.hass,
            self._async_advertisement,
            bluetooth.BluetoothCallbackMatcher(address=self.address, connectable=True),
            bluetooth.BluetoothScanningMode.PASSIVE,
        )

    @callback
    def _async_advertisement(
        self,
        info: bluetooth.BluetoothServiceInfoBleak,
        change: bluetooth.BluetoothChange,
    ) -> None:
        """Start a battery read if one is due."""
        if self._polling or self.hass.state is not CoreState.running:
            return
        now = time.monotonic()
        if self._last_attempt is not None and now - self._last_attempt < self._interval():
            return
        self._last_attempt = now
        self._polling = True
        self.config_entry.async_create_background_task(
            self.hass, self._async_poll(info), f"{DOMAIN} battery read {self.address}"
        )

    def _interval(self) -> float:
        """Seconds between reads: POLL_INTERVAL, or a backoff after failures.

        A device heard at the edge of range (-100 dBm and below) fails most
        connections; doubling the wait (2, 4, 8, then 15 min) keeps it from
        tying up a Bluetooth proxy all day.
        """
        if not self._failures_in_a_row:
            return POLL_INTERVAL.total_seconds()
        backoff = RETRY_INTERVAL.total_seconds() * 2 ** (self._failures_in_a_row - 1)
        return min(backoff, POLL_INTERVAL.total_seconds())

    async def _async_poll(self, info: bluetooth.BluetoothServiceInfoBleak) -> None:
        """Connect, read the battery (and once the device information), disconnect."""
        try:
            device = (
                bluetooth.async_ble_device_from_address(self.hass, self.address, connectable=True)
                or info.device
            )
            client = await establish_connection(
                BleakClientWithServiceCache, device, self.device_name, max_attempts=2
            )
            try:
                raw = await client.read_gatt_char(BATTERY_LEVEL_CHAR)
                if not self.device_info:
                    await self._async_read_device_info(client)
            finally:
                await client.disconnect()
        except (BleakError, TimeoutError, OSError) as err:
            # Expected: the device went quiet, is busy with a bike computer, or is out of range.
            self._failures_in_a_row += 1
            self.poll_failures += 1
            self.last_error = f"{type(err).__name__}: {err}"
            _LOGGER.debug("%s: battery read failed: %s", self.device_name, self.last_error)
            return
        finally:
            self._polling = False

        self._failures_in_a_row = 0
        self.polls += 1
        self.last_error = None
        if not raw or raw[0] > 100:
            _LOGGER.debug("%s: ignoring battery payload %s", self.device_name, raw.hex())
            return
        _LOGGER.debug("%s: battery %d%%", self.device_name, raw[0])
        self.async_set_updated_data(replace(self.data, battery=raw[0], battery_read=dt_util.utcnow()))

    async def _async_read_device_info(self, client: BleakClient) -> None:
        """Read the Device Information service once and put it on the device."""
        for key, uuid in DEVICE_INFO_CHARS.items():
            if client.services.get_characteristic(uuid) is None:
                continue
            try:
                value = (await client.read_gatt_char(uuid)).decode(errors="replace")
            except BleakError:
                continue
            if value := value.strip("\x00 \r\n"):
                self.device_info[key] = value
        if not self.device_info:
            self.device_info["none"] = "no Device Information service"
            return
        registry = dr.async_get(self.hass)
        for device in dr.async_entries_for_config_entry(registry, self.config_entry.entry_id):
            registry.async_update_device(
                device.id,
                sw_version=self.device_info.get("sw_version"),
                hw_version=self.device_info.get("hw_version"),
                serial_number=self.device_info.get("serial_number"),
                model_id=self.device_info.get("model"),
            )

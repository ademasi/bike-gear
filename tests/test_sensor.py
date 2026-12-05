"""Battery reading, keeping and restoring."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from bleak.exc import BleakError
from homeassistant.components.bluetooth import BluetoothChange
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache_with_extra_data,
)

from custom_components.bike_gear.const import (
    BATTERY_LEVEL_CHAR,
    DEVICE_INFO_CHARS,
    DOMAIN,
    RETRY_INTERVAL,
)

from .conftest import ION_ADDRESS, ION_INFO, RADAR_ADDRESS, RADAR_INFO

CONNECT = "custom_components.bike_gear.coordinator.establish_connection"
BATTERY = "sensor.ion_200_rt_battery"
BATTERY_READ = "sensor.ion_200_rt_battery_read"


def fake_client(battery: int, info: dict[str, bytes] | None = None) -> MagicMock:
    """A connected GATT client with a battery level and optional Device Information."""
    values = {BATTERY_LEVEL_CHAR: bytes([battery])}
    values.update({DEVICE_INFO_CHARS[k]: v for k, v in (info or {}).items()})
    client = MagicMock()
    client.read_gatt_char = AsyncMock(side_effect=lambda uuid: values[uuid])
    client.services.get_characteristic = lambda uuid: object() if uuid in values else None
    client.disconnect = AsyncMock()
    return client


async def setup_entry(hass: HomeAssistant, address=ION_ADDRESS, name="Ion 200 RT", model="bontrager_ion"):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=address,
        title=name,
        data={"address": address, "name": name, "model": model},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def advertise(hass: HomeAssistant, entry, info=ION_INFO) -> None:
    entry.runtime_data._async_advertisement(info, BluetoothChange.ADVERTISEMENT)
    await hass.async_block_till_done()


async def test_setup_without_device(hass: HomeAssistant) -> None:
    """Setup never waits for the device; no value yet means unavailable, not an error."""
    entry = await setup_entry(hass)
    assert entry.state.value == "loaded"
    assert hass.states.get(BATTERY).state == STATE_UNAVAILABLE


async def test_read_keep_and_retry(hass: HomeAssistant) -> None:
    """Read when heard, keep the value through failures, retry sooner after one."""
    entry = await setup_entry(hass)
    client = fake_client(75)
    with patch(CONNECT, AsyncMock(return_value=client)) as connect:
        await advertise(hass, entry)
        assert hass.states.get(BATTERY).state == "75"
        assert hass.states.get(BATTERY_READ).state != STATE_UNAVAILABLE
        client.disconnect.assert_awaited()
        # heard again right away: no new connection
        await advertise(hass, entry)
        assert connect.await_count == 1

    coordinator = entry.runtime_data
    coordinator._last_attempt -= 3600  # an hour later
    with patch(CONNECT, AsyncMock(side_effect=BleakError("busy"))) as connect:
        await advertise(hass, entry)
        assert connect.await_count == 1
    assert hass.states.get(BATTERY).state == "75"  # kept
    assert coordinator.poll_failures == 1

    coordinator._last_attempt -= RETRY_INTERVAL.total_seconds() + 1
    with patch(CONNECT, AsyncMock(return_value=fake_client(50))):
        await advertise(hass, entry)
    assert hass.states.get(BATTERY).state == "50"


async def test_radar_device_information(hass: HomeAssistant) -> None:
    """The L508's Device Information lands on the device, read once."""
    entry = await setup_entry(hass, RADAR_ADDRESS, "Magene L508", "magene_l508")
    client = fake_client(
        91, {"model": b"320", "serial_number": b"223201558", "sw_version": b"0.116", "hw_version": b"1"}
    )
    with patch(CONNECT, AsyncMock(return_value=client)):
        await advertise(hass, entry, RADAR_INFO)
    assert hass.states.get("sensor.magene_l508_battery").state == "91"
    (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert (device.manufacturer, device.model, device.model_id) == ("Magene", "L508", "320")
    assert (device.sw_version, device.hw_version, device.serial_number) == ("0.116", "1", "223201558")


async def test_ignores_bogus_battery(hass: HomeAssistant) -> None:
    """A value above 100 is not a percentage."""
    entry = await setup_entry(hass)
    with patch(CONNECT, AsyncMock(return_value=fake_client(0xFF))):
        await advertise(hass, entry)
    assert hass.states.get(BATTERY).state == STATE_UNAVAILABLE


async def test_restored_after_restart(hass: HomeAssistant) -> None:
    """The last battery value survives a restart while the light is off."""
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State(BATTERY, "60"),
                {"native_value": 60, "native_unit_of_measurement": "%"},
            )
        ],
    )
    await setup_entry(hass)
    assert hass.states.get(BATTERY).state == "60"


async def test_diagnostics(hass: HomeAssistant) -> None:
    """Diagnostics include what was read."""
    from custom_components.bike_gear.diagnostics import async_get_config_entry_diagnostics

    entry = await setup_entry(hass)
    with patch(CONNECT, AsyncMock(return_value=fake_client(75))):
        await advertise(hass, entry)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["battery"] == 75
    assert diag["model"] == "bontrager_ion"
    assert diag["polls"] == 1


async def test_backoff_after_failures(hass: HomeAssistant) -> None:
    """Weak signal: wait 2, then 4 min between failed attempts."""
    entry = await setup_entry(hass)
    coordinator = entry.runtime_data
    retry = RETRY_INTERVAL.total_seconds()
    with patch(CONNECT, AsyncMock(side_effect=BleakError("timeout"))) as connect:
        await advertise(hass, entry)  # 1st failure
        coordinator._last_attempt -= retry + 1
        await advertise(hass, entry)  # 2nd failure, after 2 min
        assert connect.await_count == 2
        coordinator._last_attempt -= retry + 1
        await advertise(hass, entry)  # only 2 min later: too soon now
        assert connect.await_count == 2
        coordinator._last_attempt -= retry
        await advertise(hass, entry)  # 4 min: try again
        assert connect.await_count == 3
    with patch(CONNECT, AsyncMock(return_value=fake_client(25))):
        coordinator._last_attempt -= 4 * retry + 1
        await advertise(hass, entry)
    assert hass.states.get(BATTERY).state == "25"
    assert coordinator._interval() == 15 * 60

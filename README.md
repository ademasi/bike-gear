<p align="center">
  <img src="https://raw.githubusercontent.com/ademasi/bike-gear/main/custom_components/bike_gear/brand/logo@2x.png" alt="Bike Gear" height="96">
</p>

# Bike Gear

Home Assistant integration that shows the **battery level of Bluetooth bike lights and radars**,
so you know what needs charging before a ride.

| Device | Found by | Reads |
|---|---|---|
| Bontrager **Ion 200 RT**, Ion Pro RT (front lights) | advertised name `Ion …` | Battery Service |
| Magene **L508** radar tail light | Magene SRAP service `8ce5cc01-0a4d-11e9-ab14-d663bd873d93` (it advertises a serial-like name such as `47127-5`) | Battery Service, Device Information (model, serial, firmware, hardware) |

## How it works

Bike gear is off, out of range or out on a ride most of the time, so nothing is polled on a timer.
When Home Assistant **hears** the device (switched on, charging or waking up near a Bluetooth
adapter or an ESPHome Bluetooth proxy), and the last read is older than 15 minutes, it opens a
short connection, reads the standard Battery Level, and disconnects. A failed read is retried
2 minutes later, quietly.

The **last value is kept** while the device is away and across Home Assistant restarts, so the
battery sensor does not flip to *unavailable* every time the light is switched off.

## Entities

| Entity | Example | Notes |
|---|---|---|
| Battery | `sensor.ion_200_rt_battery` | %, kept while the device is away |
| Battery read | `sensor.ion_200_rt_battery_read` | diagnostic: when the value above was read |

Diagnostics (device page → *Download diagnostics*) include the raw advertisement (manufacturer and
service data), which helps when adding support for a new device.

## Installation

<!-- ha-marketplace:exclude-start -->
**Marketplace (Home Assistant 2026.11+):** Settings → Marketplace → ⋮ → *Add repository* →
`https://github.com/ademasi/bike-gear` (category Integration), install **Bike Gear**, restart.

**HACS (older versions):** HACS → ⋮ → *Custom repositories* → same URL, category Integration.
<!-- ha-marketplace:exclude-end -->

**Manual:** copy `custom_components/bike_gear/` into your `custom_components/` folder and restart.

## Setup

- **Discovered:** switch the device on near Home Assistant; a *Discovered* card appears under
  Settings → Devices & services.
- **By hand:** Add integration → *Bike Gear*. Pick a device Home Assistant has heard, or enter the
  Bluetooth address of one that is switched off; its battery is read the next time it is heard.

## Moving from "Cycling BLE Sensors"

Version 0.2.0 renamed the integration (domain `cycling_ble_sensors` → `bike_gear`). Remove the old
*Cycling BLE Sensors* entry and its `custom_components/cycling_ble_sensors` folder, install Bike
Gear and add the device again. The battery entity gets the same id (`sensor.<device>_battery`), so
its history carries on.

## Adding a device

Add a `GearModel` and a match rule in
[`devices.py`](custom_components/bike_gear/devices.py), and a Bluetooth matcher in
[`manifest.json`](custom_components/bike_gear/manifest.json). Any device exposing the standard
Battery Service (`0x180F` / `0x2A19`) works without more code.

## Development

```sh
uv sync --group test
uv run pytest
```

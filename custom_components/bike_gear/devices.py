"""Supported bike gear and how to recognise it from its advertisement."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.bluetooth import BluetoothServiceInfoBleak

from .const import MAGENE_SRAP_SERVICE


@dataclass(frozen=True, slots=True)
class GearModel:
    """A family of supported devices."""

    key: str  # stored in the config entry
    label: str  # shown in the manual setup form
    manufacturer: str
    model: str | None  # None: the advertised name is the model ("Ion 200 RT")

    def device_name(self, advertised_name: str | None) -> str:
        """Name for the Home Assistant device."""
        if self.model is None and advertised_name:
            return advertised_name
        return f"{self.manufacturer} {self.model or self.label}"

    def title(self, advertised_name: str | None) -> str:
        """Config entry title: the device name, plus the radar's serial-like name."""
        name = self.device_name(advertised_name)
        if advertised_name and advertised_name != name:
            return f"{name} ({advertised_name})"
        return name


BONTRAGER_ION = GearModel(
    key="bontrager_ion",
    label="Bontrager Ion light (Ion 200 RT, Ion Pro RT, ...)",
    manufacturer="Bontrager",
    model=None,
)
MAGENE_L508 = GearModel(
    key="magene_l508",
    label="Magene L508 radar tail light",
    manufacturer="Magene",
    model="L508",
)

MODELS: dict[str, GearModel] = {m.key: m for m in (BONTRAGER_ION, MAGENE_L508)}


def identify(info: BluetoothServiceInfoBleak) -> GearModel | None:
    """Return the model behind an advertisement, or None if unsupported."""
    if MAGENE_SRAP_SERVICE in {uuid.lower() for uuid in info.service_uuids}:
        # The L508 advertises a serial-like name ("47127-5"), never "L508".
        return MAGENE_L508
    if (info.name or "").startswith("Ion "):
        return BONTRAGER_ION
    return None

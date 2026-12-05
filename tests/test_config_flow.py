"""Config flow tests."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.bike_gear.const import DOMAIN

from .conftest import ION_INFO, OTHER_INFO, RADAR_INFO

SETUP = "custom_components.bike_gear.async_setup_entry"


async def test_discovered_ion(hass: HomeAssistant) -> None:
    """The Ion light is found by name and keeps it."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_BLUETOOTH}, data=ION_INFO
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "bluetooth_confirm"
    with patch(SETUP, return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Ion 200 RT"
    assert result["data"] == {"address": ION_INFO.address, "name": "Ion 200 RT", "model": "bontrager_ion"}
    assert result["result"].unique_id == ION_INFO.address


async def test_discovered_radar(hass: HomeAssistant) -> None:
    """The L508 is found by its SRAP service, not by its serial-like name."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_BLUETOOTH}, data=RADAR_INFO
    )
    with patch(SETUP, return_value=True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Magene L508 (47127-5)"
    assert result["data"]["name"] == "Magene L508"
    assert result["data"]["model"] == "magene_l508"


async def test_unsupported(hass: HomeAssistant) -> None:
    """Anything else is turned away."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_BLUETOOTH}, data=OTHER_INFO
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_supported"


async def test_user_picks_discovered(hass: HomeAssistant) -> None:
    """The user step lists heard devices plus a manual option."""
    with patch(
        "custom_components.bike_gear.config_flow.async_discovered_service_info",
        return_value=[ION_INFO, RADAR_INFO, OTHER_INFO],
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
    assert result["step_id"] == "user"
    choices = result["data_schema"].schema["address"].container
    assert set(choices) == {ION_INFO.address, RADAR_INFO.address, "manual"}
    with patch(SETUP, return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"address": RADAR_INFO.address}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Magene L508 (47127-5)"


async def test_manual_when_nothing_heard(hass: HomeAssistant) -> None:
    """A device that is switched off can be added by address."""
    with patch(
        "custom_components.bike_gear.config_flow.async_discovered_service_info",
        return_value=[],
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
    assert result["step_id"] == "manual"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"model": "bontrager_ion", "address": "nope"}
    )
    assert result["errors"] == {"address": "invalid_address"}
    with patch(SETUP, return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"model": "bontrager_ion", "address": "dc-5e-72-81-1f-65", "name": "Ion 200 RT"},
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {"address": "DC:5E:72:81:1F:65", "name": "Ion 200 RT", "model": "bontrager_ion"}

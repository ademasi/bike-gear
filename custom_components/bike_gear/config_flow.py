"""Config flow for Bike Gear."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ADDRESS, CONF_NAME

from .const import CONF_MODEL, DOMAIN
from .devices import MODELS, GearModel, identify

MANUAL = "manual"
ADDRESS_RE = re.compile(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$")


class BikeGearConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a light or radar, discovered or by hand."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._discovered: dict[str, tuple[GearModel, BluetoothServiceInfoBleak]] = {}
        self._confirm: tuple[GearModel, BluetoothServiceInfoBleak] | None = None

    def _entry(self, model: GearModel, address: str, advertised: str | None) -> ConfigFlowResult:
        return self.async_create_entry(
            title=model.title(advertised),
            data={
                CONF_ADDRESS: address,
                CONF_NAME: model.device_name(advertised),
                CONF_MODEL: model.key,
            },
        )

    async def async_step_bluetooth(self, discovery_info: BluetoothServiceInfoBleak) -> ConfigFlowResult:
        """A supported device was heard."""
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        if (model := identify(discovery_info)) is None:
            return self.async_abort(reason="not_supported")
        self._confirm = (model, discovery_info)
        self.context["title_placeholders"] = {"name": model.title(discovery_info.name)}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm a discovered device."""
        assert self._confirm is not None
        model, info = self._confirm
        if user_input is not None:
            return self._entry(model, info.address, info.name)
        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={"name": model.title(info.name)},
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick a device Home Assistant has heard, or enter one by hand."""
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            if address == MANUAL:
                return await self.async_step_manual()
            model, info = self._discovered[address]
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self._entry(model, address, info.name)

        configured = self._async_current_ids(include_ignore=False)
        for info in async_discovered_service_info(self.hass, connectable=True):
            if info.address not in configured and (model := identify(info)):
                self._discovered[info.address] = (model, info)
        if not self._discovered:
            return await self.async_step_manual()

        choices = {
            address: f"{model.title(info.name)} ({address})"
            for address, (model, info) in self._discovered.items()
        }
        choices[MANUAL] = "Enter the Bluetooth address by hand"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ADDRESS): vol.In(choices)}),
        )

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Add a device that is switched off right now."""
        errors: dict[str, str] = {}
        if user_input is not None:
            address = user_input[CONF_ADDRESS].strip().upper().replace("-", ":")
            if not ADDRESS_RE.match(address):
                errors[CONF_ADDRESS] = "invalid_address"
            else:
                await self.async_set_unique_id(address, raise_on_progress=False)
                self._abort_if_unique_id_configured()
                model = MODELS[user_input[CONF_MODEL]]
                name = user_input.get(CONF_NAME, "").strip() or None
                return self._entry(model, address, name)

        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MODEL): vol.In({m.key: m.label for m in MODELS.values()}),
                    vol.Required(CONF_ADDRESS): str,
                    vol.Optional(CONF_NAME): str,
                }
            ),
            errors=errors,
        )

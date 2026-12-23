"""Config flow for WPM RTU."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    CONF_ALLOW_WRITES,
    CONF_SCAN_INTERVAL,
    CONF_TRANSPORT,
    CONF_UNIT,
    DEFAULT_ALLOW_WRITES,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_UNIT,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    TRANSPORT_TCP,
    TRANSPORTS,
)
from .modbus import ModbusClient, ModbusConnectionError, ModbusError, ModbusTimeout


async def _probe(host: str, port: int, unit: int, transport: str) -> None:
    client = ModbusClient(host, port, unit, transport, timeout=3.0, retries=0)
    try:
        await client.read_holding_registers(1, 1)
    finally:
        await client.close()


class WpmRtuConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the UI setup."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = str(user_input[CONF_HOST]).strip()
            port = int(user_input[CONF_PORT])
            unit = int(user_input[CONF_UNIT])
            transport = str(user_input[CONF_TRANSPORT])
            await self.async_set_unique_id(f"{host}:{port}:{unit}")
            self._abort_if_unique_id_configured()
            try:
                await _probe(host, port, unit, transport)
            except ModbusConnectionError:
                errors["base"] = "cannot_connect"
            except ModbusTimeout:
                errors["base"] = "no_response"
            except ModbusError:
                errors["base"] = "invalid_response"
            else:
                return self.async_create_entry(
                    title=f"WPM {host}",
                    data={
                        CONF_HOST: host,
                        CONF_PORT: port,
                        CONF_UNIT: unit,
                        CONF_TRANSPORT: transport,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
                vol.Required(CONF_UNIT, default=DEFAULT_UNIT): int,
                vol.Required(CONF_TRANSPORT, default=TRANSPORT_TCP): SelectSelector(
                    SelectSelectorConfig(
                        options=list(TRANSPORTS),
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key="transport",
                    )
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return WpmRtuOptionsFlow()


class WpmRtuOptionsFlow(OptionsFlow):
    """Scan interval."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        allow_writes = self.config_entry.options.get(
            CONF_ALLOW_WRITES, DEFAULT_ALLOW_WRITES
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL,
                        max=MAX_SCAN_INTERVAL,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(CONF_ALLOW_WRITES, default=allow_writes): BooleanSelector(),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

"""Polling coordinator for one WPM."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN
from .modbus import ModbusClient, ModbusError, ModbusExceptionResponse
from .registers import COILS, OPERATING_MODES, REGISTERS, blocks

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class WpmData:
    """Latest decoded values."""

    registers: dict[str, float | int | None] = field(default_factory=dict)
    raw_registers: dict[int, int] = field(default_factory=dict)
    coils: dict[str, bool] = field(default_factory=dict)
    raw_coils: dict[int, bool] = field(default_factory=dict)


WpmConfigEntry = ConfigEntry["WpmCoordinator"]


class WpmCoordinator(DataUpdateCoordinator[WpmData]):
    """Reads the L20.3 profile in a few block requests."""

    config_entry: WpmConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: WpmConfigEntry, client: ModbusClient
    ) -> None:
        interval = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {client.host}",
            update_interval=timedelta(seconds=interval),
        )
        self.client = client
        self.last_error: str | None = None

    async def _async_update_data(self) -> WpmData:
        try:
            raw_registers = await self._read_registers()
            raw_coils = await self._read_coils()
        except ModbusError as err:
            self.last_error = str(err)
            raise UpdateFailed(f"Could not read the heat pump: {err}") from err
        self.last_error = None
        registers: dict[str, float | int | None] = {}
        for item in REGISTERS:
            raw = raw_registers.get(item.address)
            registers[item.key] = None if raw is None else item.decode(raw)
        coils = {
            item.key: raw_coils[item.address]
            for item in COILS
            if item.address in raw_coils
        }
        return WpmData(
            registers=registers,
            raw_registers=raw_registers,
            coils=coils,
            raw_coils=raw_coils,
        )

    async def _read_registers(self) -> dict[int, int]:
        values: dict[int, int] = {}
        addresses = [item.address for item in REGISTERS]
        for start, count in blocks(addresses):
            try:
                block = await self.client.read_holding_registers(start, count)
            except ModbusExceptionResponse:
                await self._read_registers_singly(start, count, values)
                continue
            for index, value in enumerate(block):
                values[start + index] = value
        return values

    async def _read_registers_singly(
        self, start: int, count: int, values: dict[int, int]
    ) -> None:
        wanted = {item.address for item in REGISTERS}
        for address in range(start, start + count):
            if address not in wanted:
                continue
            try:
                values[address] = (await self.client.read_holding_registers(address, 1))[0]
            except ModbusExceptionResponse as err:
                _LOGGER.info("Register %s is not available: %s", address, err)

    async def _read_coils(self) -> dict[int, bool]:
        values: dict[int, bool] = {}
        addresses = [item.address for item in COILS]
        start = min(addresses)
        count = max(addresses) - start + 1
        try:
            block = await self.client.read_coils(start, count)
        except ModbusExceptionResponse:
            for address in addresses:
                try:
                    values[address] = (await self.client.read_coils(address, 1))[0]
                except ModbusExceptionResponse as err:
                    _LOGGER.info("Coil %s is not available: %s", address, err)
            return values
        for address in addresses:
            values[address] = block[address - start]
        return values

    async def async_write_operating_mode(self, option: str) -> None:
        codes = {name: code for code, name in OPERATING_MODES.items()}
        if option not in codes:
            raise ValueError(f"unknown operating mode {option}")
        await self.client.write_holding_register(142, codes[option])
        raw = (await self.client.read_holding_registers(142, 1))[0]
        if raw != codes[option]:
            raise ModbusError(f"operating mode stayed {raw}, expected {codes[option]}")
        await self.async_request_refresh()

    def diagnostics(self) -> dict[str, Any]:
        data = self.data
        return {
            "host": self.client.host,
            "port": self.client.port,
            "unit": self.client.unit,
            "transport": self.client.transport,
            "connected": self.client.connected,
            "stats": dict(self.client.stats),
            "last_error": self.last_error,
            "raw_registers": dict(data.raw_registers) if data else {},
            "raw_coils": {str(key): value for key, value in (data.raw_coils.items() if data else [])},
        }

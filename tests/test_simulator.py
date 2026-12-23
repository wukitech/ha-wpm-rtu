"""Client reads against the local L20.3 simulator."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components" / "wpm_rtu"))
sys.path.insert(0, str(ROOT / "tools"))

from modbus import ModbusClient, ModbusExceptionResponse  # noqa: E402
from registers import REGISTERS_BY_KEY  # noqa: E402
from simulator import HOLDING  # noqa: E402


@pytest.fixture
async def tcp_port():
    server = await asyncio.start_server(
        lambda reader, writer: __import__("simulator")._tcp_handler(reader, writer, False),
        "127.0.0.1",
        0,
    )
    port = server.sockets[0].getsockname()[1]
    task = asyncio.create_task(server.serve_forever())
    try:
        yield port
    finally:
        task.cancel()
        server.close()
        await server.wait_closed()
        with pytest.raises(asyncio.CancelledError):
            await task


@pytest.mark.asyncio
async def test_holding_temperatures_and_mode(tcp_port: int) -> None:
    client = ModbusClient("127.0.0.1", tcp_port, 1, "tcp", pause=0)
    try:
        raw = (await client.read_holding_registers(1, 1))[0]
        assert REGISTERS_BY_KEY["outdoor_temperature"].decode(raw) == 6.9
        return_setpoint = (await client.read_holding_registers(53, 1))[0]
        assert REGISTERS_BY_KEY["return_setpoint"].decode(return_setpoint) == 24.8
        mode = (await client.read_holding_registers(142, 1))[0]
        assert mode == 1
        setpoint = (await client.read_holding_registers(174, 1))[0]
        assert setpoint == 50
        coils = await client.read_coils(41, 1)
        assert coils == [True]
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_unknown_register_is_exception(tcp_port: int) -> None:
    client = ModbusClient("127.0.0.1", tcp_port, 1, "tcp", pause=0, retries=0)
    try:
        with pytest.raises(ModbusExceptionResponse) as err:
            await client.read_holding_registers(303, 1)
        assert err.value.code == 2
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_write_operating_mode_echoes_and_reads_back(tcp_port: int) -> None:
    client = ModbusClient("127.0.0.1", tcp_port, 1, "tcp", pause=0)
    previous = HOLDING[142]
    try:
        await client.write_holding_register(142, 1)
        assert (await client.read_holding_registers(142, 1))[0] == 1
        await client.write_holding_register(142, 0)
        assert (await client.read_holding_registers(142, 1))[0] == 0
    finally:
        HOLDING[142] = previous
        await client.close()

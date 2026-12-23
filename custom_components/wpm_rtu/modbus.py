"""Modbus client for a WPM behind an RS485 gateway.

Two transports share one TCP connection:

* ``tcp``: Modbus TCP, for a real gateway such as Waveshare RS485 TO ETH (B).
* ``rtuovertcp``: RTU frames with CRC, for a transparent converter.

Reads use function 03. Writes use function 06 and stay unused until the
integration option for writes is on. The module has no Home Assistant imports
so the tools can run with a plain Python interpreter.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import struct
import time

_LOGGER = logging.getLogger(__name__)

READ_COILS = 0x01
READ_HOLDING_REGISTERS = 0x03
READ_INPUT_REGISTERS = 0x04
WRITE_SINGLE_REGISTER = 0x06
MAX_READ_COUNT = 125

TRANSPORT_RTU_OVER_TCP = "rtuovertcp"
TRANSPORT_TCP = "tcp"
TRANSPORTS = (TRANSPORT_RTU_OVER_TCP, TRANSPORT_TCP)

EXCEPTION_NAMES = {
    1: "illegal function",
    2: "illegal data address",
    3: "illegal data value",
    4: "server device failure",
    5: "acknowledge",
    6: "server device busy",
    10: "gateway path unavailable",
    11: "gateway target device failed to respond",
}


class ModbusError(Exception):
    """Base class for bus errors."""


class ModbusConnectionError(ModbusError):
    """TCP connection failed or dropped."""


class ModbusTimeout(ModbusError):
    """No complete answer arrived in time."""


class ModbusFrameError(ModbusError):
    """Answer was malformed."""


class ModbusExceptionResponse(ModbusError):
    """Controller answered with a Modbus exception."""

    def __init__(self, function: int, code: int) -> None:
        self.function = function
        self.code = code
        name = EXCEPTION_NAMES.get(code, "unknown")
        super().__init__(f"exception {code} ({name}) for function {function:#04x}")


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def with_crc(frame: bytes) -> bytes:
    return frame + struct.pack("<H", crc16(frame))


def read_request_pdu(function: int, address: int, count: int) -> bytes:
    if function not in (READ_COILS, READ_HOLDING_REGISTERS, READ_INPUT_REGISTERS):
        raise ValueError(f"unsupported function {function:#04x}")
    if not 0 <= address <= 0xFFFF:
        raise ValueError(f"address {address} out of range")
    max_count = 2000 if function == READ_COILS else MAX_READ_COUNT
    if not 1 <= count <= max_count or address + count > 0x10000:
        raise ValueError(f"count {count} out of range")
    return struct.pack(">BHH", function, address, count)


def write_request_pdu(address: int, value: int) -> bytes:
    if not 0 <= address <= 0xFFFF:
        raise ValueError(f"address {address} out of range")
    if not 0 <= value <= 0xFFFF:
        raise ValueError(f"value {value} out of range")
    return struct.pack(">BHH", WRITE_SINGLE_REGISTER, address, value)


def rtu_frame(unit: int, pdu: bytes) -> bytes:
    return with_crc(bytes([unit]) + pdu)


def tcp_frame(transaction: int, unit: int, pdu: bytes) -> bytes:
    return struct.pack(">HHHB", transaction, 0, len(pdu) + 1, unit) + pdu


def check_response_pdu(request: bytes, response: bytes) -> bytes:
    function = request[0]
    if not response:
        raise ModbusFrameError("empty response")
    if response[0] == function | 0x80:
        if len(response) != 2:
            raise ModbusFrameError("malformed exception response")
        raise ModbusExceptionResponse(function, response[1])
    if response[0] != function:
        raise ModbusFrameError(f"function {response[0]:#04x} in answer to {function:#04x}")
    if function == WRITE_SINGLE_REGISTER:
        if len(response) != 5 or response != request:
            raise ModbusFrameError("write response does not echo the request")
        return response
    count = struct.unpack(">H", request[3:5])[0]
    if function == READ_COILS:
        byte_count = (count + 7) // 8
        if len(response) != 2 + byte_count or response[1] != byte_count:
            raise ModbusFrameError("wrong length in coil response")
    elif function in (READ_HOLDING_REGISTERS, READ_INPUT_REGISTERS):
        if len(response) != 2 + 2 * count or response[1] != 2 * count:
            raise ModbusFrameError("wrong length in register response")
    return response


def decode_registers(response: bytes) -> list[int]:
    count = response[1] // 2
    return list(struct.unpack(f">{count}H", response[2:]))


def decode_coils(response: bytes, count: int) -> list[bool]:
    data = response[2:]
    bits: list[bool] = []
    for index in range(count):
        bits.append(bool(data[index // 8] & (1 << (index % 8))))
    return bits


async def read_rtu_response(reader: asyncio.StreamReader, unit: int) -> bytes:
    head = await reader.readexactly(2)
    function = head[1]
    if function & 0x80:
        rest = await reader.readexactly(3)
    elif function in (READ_COILS, READ_HOLDING_REGISTERS, READ_INPUT_REGISTERS):
        length = await reader.readexactly(1)
        rest = length + await reader.readexactly(length[0] + 2)
    elif function == WRITE_SINGLE_REGISTER:
        rest = await reader.readexactly(6)
    else:
        raise ModbusFrameError(f"unexpected function {function:#04x}")
    frame = head + rest
    if crc16(frame[:-2]) != struct.unpack("<H", frame[-2:])[0]:
        raise ModbusFrameError("CRC mismatch")
    if frame[0] != unit:
        raise ModbusFrameError(f"answer from unit {frame[0]}, expected {unit}")
    return frame[1:-2]


async def read_tcp_response(
    reader: asyncio.StreamReader, transaction: int, unit: int
) -> bytes:
    header = await reader.readexactly(7)
    got_transaction, protocol, length, got_unit = struct.unpack(">HHHB", header)
    if protocol != 0 or not 2 <= length <= 254:
        raise ModbusFrameError("invalid MBAP header")
    pdu = await reader.readexactly(length - 1)
    if got_transaction != transaction:
        raise ModbusFrameError(f"transaction {got_transaction}, expected {transaction}")
    if got_unit != unit:
        raise ModbusFrameError(f"answer from unit {got_unit}, expected {unit}")
    return pdu


class ModbusClient:
    """One connection to the gateway, one request at a time."""

    def __init__(
        self,
        host: str,
        port: int,
        unit: int = 1,
        transport: str = TRANSPORT_TCP,
        *,
        timeout: float = 4.0,
        connect_timeout: float = 5.0,
        pause: float = 0.1,
        retries: int = 1,
    ) -> None:
        if transport not in TRANSPORTS:
            raise ValueError(f"unknown transport {transport!r}")
        self.host = host
        self.port = port
        self.unit = unit
        self.transport = transport
        self.timeout = timeout
        self.connect_timeout = connect_timeout
        self.pause = pause
        self.retries = retries
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._lock: asyncio.Lock | None = None
        self._last_io = 0.0
        self._transaction = 0
        self.stats = {"requests": 0, "errors": 0, "timeouts": 0, "connects": 0}

    @property
    def connected(self) -> bool:
        return self._writer is not None and not self._writer.is_closing()

    async def read_holding_registers(self, address: int, count: int = 1) -> list[int]:
        request = read_request_pdu(READ_HOLDING_REGISTERS, address, count)
        response = await self._request(request)
        return decode_registers(response)

    async def read_input_registers(self, address: int, count: int = 1) -> list[int]:
        request = read_request_pdu(READ_INPUT_REGISTERS, address, count)
        response = await self._request(request)
        return decode_registers(response)

    async def read_coils(self, address: int, count: int = 1) -> list[bool]:
        request = read_request_pdu(READ_COILS, address, count)
        response = await self._request(request)
        return decode_coils(response, count)

    async def write_holding_register(self, address: int, value: int) -> None:
        request = write_request_pdu(address, value)
        await self._request(request)

    async def close(self) -> None:
        writer, self._reader, self._writer = self._writer, None, None
        if writer is not None:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    async def _request(self, pdu: bytes) -> bytes:
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            for attempt in range(self.retries + 1):
                try:
                    return await self._attempt(pdu)
                except ModbusExceptionResponse:
                    raise
                except ModbusError as err:
                    self.stats["errors"] += 1
                    await self.close()
                    if attempt < self.retries:
                        _LOGGER.debug("Retrying after %s", err)
                        continue
                    raise
            raise AssertionError("unreachable")

    async def _attempt(self, pdu: bytes) -> bytes:
        await self._connect()
        wait = self._last_io + self.pause - time.monotonic()
        if wait > 0:
            await asyncio.sleep(wait)
        self.stats["requests"] += 1
        try:
            response = await asyncio.wait_for(self._exchange(pdu), self.timeout)
        except asyncio.TimeoutError as err:
            self.stats["timeouts"] += 1
            raise ModbusTimeout(f"no answer from {self.host}:{self.port}") from err
        except asyncio.IncompleteReadError as err:
            raise ModbusConnectionError("connection closed by the gateway") from err
        except OSError as err:
            raise ModbusConnectionError(str(err) or type(err).__name__) from err
        finally:
            self._last_io = time.monotonic()
        return check_response_pdu(pdu, response)

    async def _connect(self) -> None:
        if self.connected:
            return
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port), self.connect_timeout
            )
        except asyncio.TimeoutError as err:
            raise ModbusConnectionError(
                f"connecting to {self.host}:{self.port} timed out"
            ) from err
        except OSError as err:
            raise ModbusConnectionError(
                f"cannot connect to {self.host}:{self.port}: {err.strerror or err}"
            ) from err
        self.stats["connects"] += 1

    async def _exchange(self, pdu: bytes) -> bytes:
        reader, writer = self._reader, self._writer
        assert reader is not None and writer is not None
        if self.transport == TRANSPORT_TCP:
            self._transaction = (self._transaction + 1) & 0xFFFF
            writer.write(tcp_frame(self._transaction, self.unit, pdu))
            await writer.drain()
            return await read_tcp_response(reader, self._transaction, self.unit)
        writer.write(rtu_frame(self.unit, pdu))
        await writer.drain()
        return await read_rtu_response(reader, self.unit)

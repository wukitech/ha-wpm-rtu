#!/usr/bin/env python3
"""Modbus TCP/RTU simulator for the L20.3 WPM profile. No hardware needed."""

from __future__ import annotations

import argparse
import asyncio
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components" / "wpm_rtu"))

from modbus import (  # noqa: E402
    READ_COILS,
    READ_HOLDING_REGISTERS,
    READ_INPUT_REGISTERS,
    crc16,
    with_crc,
)

# Live snapshot style defaults, scaled as raw register values.
HOLDING: dict[int, int] = {
    1: 69,
    2: 236,
    3: 391,
    53: 248,
    5: 281,
    7: 102,
    58: 391,
    72: 4359,
    75: 0,
    76: 14699,
    78: 0,
    103: 2,
    104: 0,
    105: 0,
    142: 1,
    174: 50,
}

COILS: dict[int, bool] = {
    41: True,
    43: True,
    44: False,
    45: True,
    50: False,
}


def _exception(function: int, code: int) -> bytes:
    return bytes([function | 0x80, code])


def handle_pdu(pdu: bytes) -> bytes:
    if len(pdu) < 5:
        return _exception(pdu[0] if pdu else 0, 3)
    function, address, count = struct.unpack(">BHH", pdu[:5])
    if function == 0x06:
        if address not in (142, 174):
            return _exception(function, 2)
        if address == 142 and not 0 <= count <= 5:
            return _exception(function, 3)
        if address == 174 and not 10 <= count <= 85:
            return _exception(function, 3)
        HOLDING[address] = count
        return pdu[:5]
    if function in (READ_HOLDING_REGISTERS, READ_INPUT_REGISTERS):
        values: list[int] = []
        for offset in range(count):
            current = address + offset
            if current not in HOLDING:
                return _exception(function, 2)
            values.append(HOLDING[current])
        payload = struct.pack(f">{count}H", *values)
        return bytes([function, count * 2]) + payload
    if function == READ_COILS:
        bits = []
        for offset in range(count):
            current = address + offset
            if current not in COILS and not (41 <= current <= 50):
                return _exception(function, 2)
            bits.append(COILS.get(current, False))
        byte_count = (count + 7) // 8
        data = bytearray(byte_count)
        for index, bit in enumerate(bits):
            if bit:
                data[index // 8] |= 1 << (index % 8)
        return bytes([function, byte_count]) + bytes(data)
    return _exception(function, 1)


async def _tcp_handler(
    reader: asyncio.StreamReader, writer: asyncio.StreamWriter, rtu: bool
) -> None:
    try:
        while True:
            if rtu:
                header = await reader.readexactly(6)
                crc_bytes = await reader.readexactly(2)
                frame = header + crc_bytes
                if crc16(frame[:-2]) != struct.unpack("<H", frame[-2:])[0]:
                    break
                unit = frame[0]
                pdu = handle_pdu(frame[1:-2])
                writer.write(with_crc(bytes([unit]) + pdu))
            else:
                header = await reader.readexactly(7)
                transaction, protocol, length, unit = struct.unpack(">HHHB", header)
                pdu = await reader.readexactly(length - 1)
                if protocol != 0:
                    break
                response = handle_pdu(pdu)
                writer.write(
                    struct.pack(">HHHB", transaction, 0, len(response) + 1, unit) + response
                )
            await writer.drain()
    except (asyncio.IncompleteReadError, ConnectionError):
        pass
    finally:
        writer.close()
        await writer.wait_closed()


async def serve(host: str, port: int, rtu: bool) -> None:
    server = await asyncio.start_server(
        lambda r, w: _tcp_handler(r, w, rtu), host, port
    )
    sockets = ", ".join(str(sock.getsockname()) for sock in server.sockets or [])
    print(f"simulator on {sockets} transport={'rtuovertcp' if rtu else 'tcp'}")
    async with server:
        await server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5020)
    parser.add_argument("--rtu", action="store_true", help="speak RTU over TCP")
    args = parser.parse_args()
    asyncio.run(serve(args.host, args.port, args.rtu))


if __name__ == "__main__":
    main()

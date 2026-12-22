#!/usr/bin/env python3
"""Read the L20.3 WPM profile. Never writes.

  python tools/probe.py 192.168.1.10 --transport tcp
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components" / "wpm_rtu"))

from modbus import ModbusClient, ModbusError  # noqa: E402
from registers import (  # noqa: E402
    COILS,
    FAULT_CODES,
    LOCK_CODES,
    OPERATING_MODES,
    REGISTERS,
    STATUS_CODES,
    code_text,
)

TABLES = {
    "status": STATUS_CODES,
    "lock": LOCK_CODES,
    "fault": FAULT_CODES,
    "operating_mode": OPERATING_MODES,
}


async def probe(args: argparse.Namespace) -> int:
    client = ModbusClient(
        args.host, args.port, args.unit, args.transport, timeout=3.0, pause=0.15
    )
    try:
        print(f"Gateway {args.host}:{args.port} transport={args.transport} unit={args.unit}")
        print(f"{'key':<32} {'addr':>5} {'raw':>6} value")
        for register in REGISTERS:
            try:
                raw = (await client.read_holding_registers(register.address, 1))[0]
            except ModbusError as err:
                print(f"{register.key:<32} {register.address:5d} {'-':>6} {err}")
                continue
            value = register.decode(raw)
            extra = ""
            if register.key in TABLES and value is not None:
                extra = f" {code_text(TABLES[register.key], int(value))}"
            print(f"{register.key:<32} {register.address:5d} {raw:6d} {value}{extra}")
        print()
        for coil in COILS:
            try:
                bit = (await client.read_coils(coil.address, 1))[0]
            except ModbusError as err:
                print(f"{coil.key:<32} {coil.address:5d} {err}")
                continue
            print(f"{coil.key:<32} {coil.address:5d} {'on' if bit else 'off'}")
    finally:
        await client.close()
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host")
    parser.add_argument("--port", type=int, default=502)
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--transport", choices=("tcp", "rtuovertcp"), default="tcp")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(probe(args)))


if __name__ == "__main__":
    main()

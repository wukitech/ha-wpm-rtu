"""Decode checks for the L20.3 profile."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_components" / "wpm_rtu"))

from registers import (  # noqa: E402
    OPERATING_MODES,
    REGISTERS_BY_KEY,
    STATUS_CODES,
    blocks,
    code_text,
)


def test_temperature_scale() -> None:
    outdoor = REGISTERS_BY_KEY["outdoor_temperature"]
    assert outdoor.decode(69) == 6.9
    assert outdoor.decode(0xFF9C) == -10.0  # -100 * 0.1, int16 0xFF9C = -100


def test_return_setpoint_is_l20_register_53() -> None:
    setpoint = REGISTERS_BY_KEY["return_setpoint"]
    assert setpoint.address == 53
    assert setpoint.decode(248) == 24.8
    assert 28 not in {item.address for item in REGISTERS_BY_KEY.values()}


def test_hot_water_setpoint_is_whole_degrees() -> None:
    setpoint = REGISTERS_BY_KEY["hot_water_setpoint"]
    assert setpoint.address == 174
    assert setpoint.decode(50) == 50


def test_operating_mode_is_l20_register_142() -> None:
    mode = REGISTERS_BY_KEY["operating_mode"]
    assert mode.address == 142
    assert code_text(OPERATING_MODES, 1) == "auto"
    assert 222 not in {item.address for item in REGISTERS_BY_KEY.values()}


def test_status_heating() -> None:
    assert code_text(STATUS_CODES, 2) == "heating"


def test_blocks_keep_gaps() -> None:
    assert blocks([1, 2, 3, 5, 7]) == [(1, 3), (5, 1), (7, 1)]

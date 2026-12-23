"""Enum states must have a translation in every shipped language."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "wpm_rtu"
sys.path.insert(0, str(COMPONENT))

from registers import (  # noqa: E402
    COILS,
    FAULT_CODES,
    LOCK_CODES,
    OPERATING_MODES,
    REGISTERS,
    STATUS_CODES,
)

TABLES = {
    "status": STATUS_CODES,
    "lock": LOCK_CODES,
    "fault": FAULT_CODES,
    "operating_mode": OPERATING_MODES,
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_english_matches_strings() -> None:
    assert _load(COMPONENT / "translations" / "en.json") == _load(
        COMPONENT / "strings.json"
    )


def test_enum_states_are_translated() -> None:
    files = (
        COMPONENT / "strings.json",
        COMPONENT / "translations" / "en.json",
        COMPONENT / "translations" / "de.json",
    )
    for path in files:
        sensors = _load(path)["entity"]["sensor"]
        for key, table in TABLES.items():
            expected = set(table.values()) | {"other"}
            translated = set(sensors[key]["state"])
            missing = expected - translated
            extra = translated - expected
            assert not missing, f"{path.name} {key} missing {sorted(missing)}"
            assert not extra, f"{path.name} {key} extra {sorted(extra)}"


def test_register_and_coil_keys_are_translated() -> None:
    files = (
        COMPONENT / "strings.json",
        COMPONENT / "translations" / "en.json",
        COMPONENT / "translations" / "de.json",
    )
    sensor_keys = {item.key for item in REGISTERS}
    coil_keys = {item.key for item in COILS}
    for path in files:
        data = _load(path)
        missing_sensors = sensor_keys - set(data["entity"]["sensor"])
        missing_coils = coil_keys - set(data["entity"]["binary_sensor"])
        assert not missing_sensors, f"{path.name} missing sensors {sorted(missing_sensors)}"
        assert not missing_coils, f"{path.name} missing coils {sorted(missing_coils)}"


def test_diagnostic_entities_are_translated() -> None:
    files = (
        COMPONENT / "strings.json",
        COMPONENT / "translations" / "en.json",
        COMPONENT / "translations" / "de.json",
    )
    for path in files:
        data = _load(path)
        sensors = data["entity"]["sensor"]
        binary_sensors = data["entity"]["binary_sensor"]
        assert sensors["last_error"]["name"]
        assert sensors["timeouts"]["name"]
        assert binary_sensors["connection"]["name"]
        select = data["entity"]["select"]["operating_mode"]
        assert select["name"]
        assert set(select["state"]) == set(OPERATING_MODES.values())

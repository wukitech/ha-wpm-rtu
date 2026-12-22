"""Stable entity unique ids and legacy migration."""

from __future__ import annotations

from const import migrated_unique_id, stable_entity_unique_id


def test_stable_unique_id_uses_gateway_and_slave() -> None:
    assert (
        stable_entity_unique_id("192.168.20.14", 502, 1, "flow_temperature")
        == "192.168.20.14:502:1_flow_temperature"
    )


def test_legacy_unique_id_migrates_to_stable_prefix() -> None:
    migrated = migrated_unique_id(
        "entry123_flow_temperature",
        "entry123",
        "192.168.20.14:502:1",
    )
    assert migrated == "192.168.20.14:502:1_flow_temperature"


def test_stable_unique_id_is_left_unchanged() -> None:
    assert (
        migrated_unique_id(
            "192.168.20.14:502:1_flow_temperature",
            "entry123",
            "192.168.20.14:502:1",
        )
        is None
    )

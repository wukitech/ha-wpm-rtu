"""Constants for the WPM RTU integration."""

from __future__ import annotations

DOMAIN = "wpm_rtu"

CONF_UNIT = "unit"
CONF_TRANSPORT = "transport"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_ALLOW_WRITES = "allow_writes"

DEFAULT_ALLOW_WRITES = False

DEFAULT_PORT = 502
DEFAULT_UNIT = 1
DEFAULT_SCAN_INTERVAL = 30
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 300

TRANSPORT_TCP = "tcp"
TRANSPORT_RTU_OVER_TCP = "rtuovertcp"
TRANSPORTS = (TRANSPORT_TCP, TRANSPORT_RTU_OVER_TCP)

MANUFACTURER = "Dimplex"
MODEL = "WPM"


def stable_entity_prefix(host: str, port: int, unit: int) -> str:
    """Return the stable unique-id prefix for one gateway and slave."""
    return f"{host}:{int(port)}:{int(unit)}"


def stable_entity_unique_id(host: str, port: int, unit: int, key: str) -> str:
    """Return the stable entity unique id."""
    return f"{stable_entity_prefix(host, port, unit)}_{key}"


def migrated_unique_id(unique_id: str, entry_id: str, stable_prefix: str) -> str | None:
    """Map a legacy entry-id unique id onto the stable prefix.

    Returns None when the unique id is already stable or does not belong
    to this entry.
    """
    legacy_prefix = f"{entry_id}_"
    if not unique_id.startswith(legacy_prefix):
        return None
    key = unique_id[len(legacy_prefix) :]
    if not key:
        return None
    return f"{stable_prefix}_{key}"

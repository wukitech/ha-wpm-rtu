"""Constants for the WPM RTU integration."""

from __future__ import annotations

DOMAIN = "wpm_rtu"

CONF_UNIT = "unit"
CONF_TRANSPORT = "transport"
CONF_SCAN_INTERVAL = "scan_interval"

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

"""Diagnostics for WPM RTU."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import WpmConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: WpmConfigEntry
) -> dict[str, Any]:
    return entry.runtime_data.diagnostics()

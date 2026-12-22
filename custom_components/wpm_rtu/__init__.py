"""WPM RTU integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant

from .const import CONF_TRANSPORT, CONF_UNIT, TRANSPORT_TCP
from .coordinator import WpmCoordinator
from .modbus import ModbusClient

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]

WpmConfigEntry = ConfigEntry[WpmCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: WpmConfigEntry) -> bool:
    client = ModbusClient(
        entry.data[CONF_HOST],
        int(entry.data[CONF_PORT]),
        int(entry.data[CONF_UNIT]),
        entry.data.get(CONF_TRANSPORT, TRANSPORT_TCP),
    )
    coordinator = WpmCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WpmConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.client.close()
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: WpmConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)

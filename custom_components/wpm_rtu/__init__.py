"""WPM RTU integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_TRANSPORT,
    CONF_UNIT,
    DOMAIN,
    TRANSPORT_TCP,
    migrated_unique_id,
    stable_entity_prefix,
)
from .coordinator import WpmCoordinator
from .modbus import ModbusClient

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SELECT, Platform.SENSOR]

WpmConfigEntry = ConfigEntry[WpmCoordinator]


def _async_migrate_unique_ids(hass: HomeAssistant, entry: WpmConfigEntry) -> None:
    """Rename legacy unique ids so existing entity ids stay in place."""
    registry = er.async_get(hass)
    prefix = stable_entity_prefix(
        str(entry.data[CONF_HOST]),
        int(entry.data[CONF_PORT]),
        int(entry.data[CONF_UNIT]),
    )
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        new_unique_id = migrated_unique_id(entity.unique_id, entry.entry_id, prefix)
        if new_unique_id is None or new_unique_id == entity.unique_id:
            continue
        conflict = registry.async_get_entity_id(entity.domain, DOMAIN, new_unique_id)
        if conflict is not None and conflict != entity.entity_id:
            continue
        registry.async_update_entity(entity.entity_id, new_unique_id=new_unique_id)


async def async_setup_entry(hass: HomeAssistant, entry: WpmConfigEntry) -> bool:
    _async_migrate_unique_ids(hass, entry)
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

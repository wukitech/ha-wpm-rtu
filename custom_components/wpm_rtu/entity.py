"""Shared entity helpers."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_UNIT, DOMAIN, MANUFACTURER, MODEL, stable_entity_unique_id
from .coordinator import WpmCoordinator


class WpmEntity(CoordinatorEntity[WpmCoordinator]):
    """Base entity bound to one config entry."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: WpmCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._key = key
        entry = coordinator.config_entry
        self._attr_unique_id = stable_entity_unique_id(
            str(entry.data[CONF_HOST]),
            int(entry.data[CONF_PORT]),
            int(entry.data[CONF_UNIT]),
            key,
        )
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            manufacturer=MANUFACTURER,
            model=MODEL,
            name=entry.title,
        )

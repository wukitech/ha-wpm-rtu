"""Binary sensors for WPM RTU."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import WpmConfigEntry
from .entity import WpmEntity

RUNNING = (
    "compressor",
    "fan",
    "second_heat_generator",
    "heating_pump",
    "flange_heater",
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WpmConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = [
        WpmRunningSensor(coordinator, key) for key in RUNNING
    ]
    entities.append(WpmProblemSensor(coordinator, "lock_active", "lock"))
    entities.append(WpmProblemSensor(coordinator, "fault_active", "fault"))
    entities.append(WpmConnectionSensor(coordinator))
    async_add_entities(entities)


class WpmRunningSensor(WpmEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._attr_translation_key = key

    @property
    def is_on(self) -> bool | None:
        if self._key not in self.coordinator.data.coils:
            return None
        return self.coordinator.data.coils[self._key]

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None


class WpmProblemSensor(WpmEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator, key: str, source: str) -> None:
        super().__init__(coordinator, key)
        self._source = source
        self._attr_translation_key = key

    @property
    def is_on(self) -> bool | None:
        value = self.coordinator.data.registers.get(self._source)
        if value is None:
            return None
        return int(value) != 0

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None


class WpmConnectionSensor(WpmEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "connection")
        self._attr_translation_key = "connection"

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.last_update_success)

    @property
    def available(self) -> bool:
        return True

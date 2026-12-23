"""Sensors for WPM RTU."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import WpmConfigEntry
from .entity import WpmEntity
from .registers import (
    FAULT_CODES,
    LOCK_CODES,
    OPERATING_MODES,
    STATUS_CODES,
    code_text,
)

TEMPERATURES = (
    "outdoor_temperature",
    "return_temperature",
    "return_setpoint",
    "hot_water_temperature",
    "flow_temperature",
    "heat_source_outlet_temperature",
    "hot_water_setpoint_active",
    "hot_water_setpoint",
)

RUNTIMES = (
    "runtime_compressor",
    "runtime_second_heat_generator",
    "runtime_heating_pump",
    "runtime_flange_heater",
)

CODE_SENSORS = {
    "status": STATUS_CODES,
    "lock": LOCK_CODES,
    "fault": FAULT_CODES,
    "operating_mode": OPERATING_MODES,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WpmConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        WpmTemperatureSensor(coordinator, key) for key in TEMPERATURES
    ]
    entities.extend(WpmRuntimeSensor(coordinator, key) for key in RUNTIMES)
    entities.extend(WpmCodeSensor(coordinator, key) for key in CODE_SENSORS)
    entities.append(WpmLastErrorSensor(coordinator))
    entities.append(WpmTimeoutSensor(coordinator))
    async_add_entities(entities)


class WpmTemperatureSensor(WpmEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._attr_translation_key = key

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.registers.get(self._key)
        return None if value is None else float(value)

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None


class WpmRuntimeSensor(WpmEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._attr_translation_key = key

    @property
    def native_value(self) -> int | None:
        value = self.coordinator.data.registers.get(self._key)
        return None if value is None else int(value)

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None


class WpmCodeSensor(WpmEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._attr_translation_key = key
        table = CODE_SENSORS[key]
        options = sorted(set(table.values()) | {"other"})
        self._attr_options = options

    @property
    def native_value(self) -> str | None:
        raw = self.coordinator.data.raw_registers.get(
            {
                "status": 103,
                "lock": 104,
                "fault": 105,
                "operating_mode": 142,
            }[self._key]
        )
        if raw is None:
            return None
        return code_text(CODE_SENSORS[self._key], raw)

    @property
    def extra_state_attributes(self) -> dict[str, int]:
        raw = self.coordinator.data.raw_registers.get(
            {
                "status": 103,
                "lock": 104,
                "fault": 105,
                "operating_mode": 142,
            }[self._key]
        )
        return {} if raw is None else {"code": raw}

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None


class WpmLastErrorSensor(WpmEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "last_error")
        self._attr_translation_key = "last_error"

    @property
    def native_value(self) -> str:
        return self.coordinator.last_error or "none"

    @property
    def available(self) -> bool:
        return True


class WpmTimeoutSensor(WpmEntity, SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "timeouts")
        self._attr_translation_key = "timeouts"

    @property
    def native_value(self) -> int:
        return int(self.coordinator.client.stats.get("timeouts", 0))

    @property
    def available(self) -> bool:
        return True

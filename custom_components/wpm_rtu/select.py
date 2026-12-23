"""Operating-mode select for WPM RTU."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_ALLOW_WRITES, DEFAULT_ALLOW_WRITES
from .coordinator import WpmConfigEntry
from .entity import WpmEntity
from .modbus import ModbusError
from .registers import OPERATING_MODES, UNKNOWN_CODE, code_text


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WpmConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([WpmOperatingModeSelect(entry.runtime_data)])


class WpmOperatingModeSelect(WpmEntity, SelectEntity):
    """Write the L20.3 operating mode on register 142."""

    _attr_translation_key = "operating_mode"
    _attr_options = [
        OPERATING_MODES[code] for code in sorted(OPERATING_MODES)
    ]

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "operating_mode_control")

    @property
    def available(self) -> bool:
        if not self.coordinator.config_entry.options.get(
            CONF_ALLOW_WRITES, DEFAULT_ALLOW_WRITES
        ):
            return False
        return super().available and self.current_option is not None

    @property
    def current_option(self) -> str | None:
        raw = self.coordinator.data.raw_registers.get(142)
        if raw is None:
            return None
        option = code_text(OPERATING_MODES, raw)
        return None if option == UNKNOWN_CODE else option

    async def async_select_option(self, option: str) -> None:
        if not self.coordinator.config_entry.options.get(
            CONF_ALLOW_WRITES, DEFAULT_ALLOW_WRITES
        ):
            raise HomeAssistantError("Writes are disabled for this heat pump")
        try:
            await self.coordinator.async_write_operating_mode(option)
        except (ModbusError, ValueError) as err:
            raise HomeAssistantError(str(err)) from err

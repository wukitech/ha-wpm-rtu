"""L20.3 register profile for Dimplex WPM software J/L.

Addresses are the documented numbers. Live checks on software L20.3 showed
that holding and input registers return the same values for the points below.
This integration reads holding registers (FC03) and coils (FC01).

Do not use the L23 map (operating mode 222, hot water setpoint 254).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class DataType(str, Enum):
    INT16 = "int16"
    UINT16 = "uint16"


@dataclass(frozen=True)
class Register:
    key: str
    address: int
    description: str
    data_type: DataType = DataType.UINT16
    scale: float = 1.0
    valid_min: float | None = None
    valid_max: float | None = None

    def decode(self, raw: int) -> float | int | None:
        value: float | int = raw
        if self.data_type is DataType.INT16 and raw >= 0x8000:
            value = raw - 0x10000
        if self.scale != 1:
            value = round(value * self.scale, 3)
        if self.valid_min is not None and value < self.valid_min:
            return None
        if self.valid_max is not None and value > self.valid_max:
            return None
        return value


@dataclass(frozen=True)
class Coil:
    key: str
    address: int
    description: str


def _temperature(key: str, address: int, description: str) -> Register:
    return Register(
        key,
        address,
        description,
        DataType.INT16,
        0.1,
        valid_min=-50.0,
        valid_max=100.0,
    )


REGISTERS: tuple[Register, ...] = (
    _temperature("outdoor_temperature", 1, "Outdoor temperature (R1)"),
    _temperature("return_temperature", 2, "Return temperature (R2)"),
    _temperature("return_setpoint", 53, "Return setpoint"),
    _temperature("hot_water_temperature", 3, "Hot water temperature, bottom sensor (R3)"),
    _temperature("flow_temperature", 5, "Flow temperature (R9)"),
    _temperature("heat_source_outlet_temperature", 7, "Heat source outlet (R6)"),
    _temperature("hot_water_setpoint_active", 58, "Active hot water setpoint"),
    Register(
        "hot_water_setpoint",
        174,
        "Hot water setpoint",
        valid_min=10,
        valid_max=85,
    ),
    Register("status", 103, "Status message"),
    Register("lock", 104, "Lock message"),
    Register("fault", 105, "Fault message"),
    Register(
        "operating_mode",
        142,
        "Operating mode",
        valid_min=0,
        valid_max=5,
    ),
    Register("runtime_compressor", 72, "Compressor runtime"),
    Register("runtime_second_heat_generator", 75, "Second heat generator runtime (E10)"),
    Register("runtime_heating_pump", 76, "Heating pump runtime (M13)"),
    Register("runtime_flange_heater", 78, "Flange heater runtime (E9)"),
)

COILS: tuple[Coil, ...] = (
    Coil("compressor", 41, "Compressor running"),
    Coil("fan", 43, "Fan running"),
    Coil("second_heat_generator", 44, "Second heat generator (E10)"),
    Coil("heating_pump", 45, "Heating pump (M13)"),
    Coil("flange_heater", 50, "Flange heater (E9)"),
)

REGISTERS_BY_KEY = {item.key: item for item in REGISTERS}
COILS_BY_KEY = {item.key: item for item in COILS}

STATUS_CODES: dict[int, str] = {
    0: "off",
    1: "off",
    2: "heating",
    3: "pool",
    4: "hot_water",
    5: "cooling",
    10: "defrost",
    11: "flow_monitoring",
    24: "mode_change_delay",
    30: "locked",
}

LOCK_CODES: dict[int, str] = {
    0: "none",
    2: "volume_flow",
    5: "function_check",
    6: "operating_limit_high_temperature",
    7: "system_check",
    8: "cooling_changeover_delay",
    9: "pump_prerun",
    10: "minimum_standstill",
    11: "grid_load",
    12: "switching_cycle_lock",
    13: "hot_water_reheating",
    14: "renewable",
    15: "utility_lock",
    16: "soft_starter",
    17: "flow",
    18: "heat_pump_operating_limit",
    19: "high_pressure",
    20: "low_pressure",
    21: "heat_source_operating_limit",
    23: "system_limit",
    24: "primary_circuit_load",
    25: "external_lock",
    29: "inverter",
    31: "warm_up",
    33: "eev_initialisation",
    34: "second_heat_generator_released",
    35: "fault",
}

FAULT_CODES: dict[int, str] = {
    0: "none",
    1: "n17_1",
    2: "n17_2",
    3: "n17_3",
    4: "n17_4",
    6: "electronic_expansion_valve",
    10: "wpio",
    12: "inverter",
    13: "wqif",
    15: "sensor_fault",
    16: "brine_low_pressure",
    19: "primary_circuit_alarm",
    20: "defrost_alarm",
    21: "brine_low_pressure_alarm",
    22: "hot_water_alarm",
    23: "compressor_load_alarm",
    24: "coding_alarm",
    25: "low_pressure_alarm",
    26: "frost_protection_alarm",
    28: "high_pressure_alarm",
    29: "temperature_difference_alarm",
    30: "hot_gas_thermostat_alarm",
    31: "flow_alarm",
    32: "warm_up_alarm",
}

OPERATING_MODES: dict[int, str] = {
    0: "summer",
    1: "auto",
    2: "holiday",
    3: "party",
    4: "second_heat_generator",
    5: "cooling",
}

UNKNOWN_CODE = "other"


def code_text(table: dict[int, str], raw: int) -> str:
    return table.get(raw, UNKNOWN_CODE)


def blocks(addresses: list[int]) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    for address in sorted(set(addresses)):
        if runs and runs[-1][0] + runs[-1][1] == address:
            runs[-1] = (runs[-1][0], runs[-1][1] + 1)
        else:
            runs.append((address, 1))
    return runs

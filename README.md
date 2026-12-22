# WPM RTU

Home Assistant integration for heat pumps with a **Dimplex WPM** manager, a
**Carel PCOS004850** RS485 card, and an RS485-to-Ethernet gateway.

The integration is local and **read-only**. It creates one device with
temperatures, status, operating mode, outputs and runtime hours.

This is an unofficial community project. It is not affiliated with Dimplex,
Buderus or any OEM that uses the WPM.

## Why this profile

WPM software around **L20** uses a different map from later L23 units:

| Point | L20.3 (this integration) | L23 map used elsewhere |
| --- | --- | --- |
| Operating mode | holding/input **142**, value `1` = Auto | holding **222** |
| Hot water setpoint | holding **174** | holding **254** |
| Heat amounts | not available on the tested L20.3 unit | holding 303… |

On the tested L20.3 controller, holding and input registers returned the same
values. This integration reads holding registers and coils.

Compare every value with the WPM display once after setup.

## Hardware

- Carel **PCOS004850** in the WPM BMS slot. Do not use J11 / pLAN.
- Card imprint: **1 GND · 2 +/A · 3 −/B**
- RS485 gateway, for example Waveshare **RS485 TO ETH (B)** as Modbus TCP on port 502
- Transparent converters without Modbus TCP need transport **Modbus RTU over TCP**

Serial settings belong on the gateway and must match the WPM. The tested plant
runs with the values configured on that gateway. Dimplex documentation for
software before L23 often names 8N1; some installations use 19200 8N2. Use the
setting that already answers on your bus.

At the WPM: network menu, protocol **Modbus RTU** or **Modbus extended**, address 1.

## Installation

Repository: <https://github.com/wukitech/ha-wpm-rtu>

Requires Home Assistant **2025.3** or newer.

### Marketplace (Home Assistant 2026.11 and newer)

1. Settings → Marketplace → **Add from link**
2. Enter `https://github.com/wukitech/ha-wpm-rtu`
3. Download **WPM RTU** and restart if asked

### HACS (Home Assistant 2026.10 and older)

1. HACS → Custom repositories → `https://github.com/wukitech/ha-wpm-rtu`, category Integration
2. Download **WPM RTU**
3. Restart Home Assistant

### Manual

Copy `custom_components/wpm_rtu` to `/config/custom_components/` and restart.

## Setup

Settings → Devices & services → Add integration → **WPM RTU**

| Field | Meaning |
| --- | --- |
| Host | IP address of the gateway |
| Port | Usually 502 |
| Modbus address | Usually 1 |
| Transport | Modbus TCP, or Modbus RTU over TCP |

The setup check reads outdoor temperature register 1. A reachable gateway with
no heat-pump answer usually means baud rate, address or swapped A/B.

Only one poller should talk to a simple gateway at a time.

## Entities

| Entity | Register / coil |
| --- | --- |
| Outdoor, return, flow, heat source outlet | 1, 2, 5, 7 (0.1 °C) |
| Hot water temperature | 3, bottom tank sensor (0.1 °C) |
| Active hot water setpoint | 58 (0.1 °C) |
| Hot water setpoint | 174 (°C) |
| Status, lock, fault | 103, 104, 105 |
| Operating mode | 142: summer, auto, holiday, party, second heat generator, cooling |
| Compressor, fan, second heat generator, heating pump, flange heater | coils 41, 43, 44, 45, 50 |
| Runtime hours | 72, 75, 76, 78 |

Hot water is the lower tank sensor. Upper tank temperature is not measured here.

## Check with tools/probe.py

On a computer that can reach the gateway, with Home Assistant polling paused if
the gateway allows only one client:

```bash
python tools/probe.py <gateway-ip> --transport tcp
```

The script only reads.

## Development

```bash
python tools/simulator.py --port 5020
python tools/probe.py 127.0.0.1 --port 5020 --transport tcp
pip install -r requirements-dev.txt
python -m pytest
```

## Not included

- Writes (operating mode, setpoints, clock)
- L23 registers 222 and 254
- Heat-amount counters
- Cloud, NWPM Touch, SG-Ready

## License

MIT

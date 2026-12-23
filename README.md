# WPM RTU

Home Assistant integration for heat pumps with a **Dimplex WPM** manager, a
**Carel PCOS004850** RS485 card, and an RS485-to-Ethernet gateway.

The integration is local. It reads temperatures, status, operating mode,
outputs, runtime hours and communication diagnostics. Writing the operating
mode stays off until you enable it in the integration options.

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

## Wiring

1. Power the heat pump down before opening the manager.
2. Fit the Carel **PCOS004850** in the WPM **BMS** slot. Do not use **J11 / pLAN**.
3. Wire the RS485 pair from the card imprint:
   - **1 GND**
   - **2 +/A**
   - **3 −/B**
4. Connect the other end to the gateway terminals **A**, **B** and **GND**.
   If the bus stays silent, swap A and B once.
5. Keep only one master on a simple gateway. Pause other pollers while you test.

At the WPM, open the network menu and set protocol **Modbus RTU** or
**Modbus extended**, address **1**. The serial settings on the gateway must
match the controller.

## Waveshare RS485 TO ETH (B)

Use the gateway as a Modbus TCP server. Configure it with VirCom or the
device web page:

1. Give the gateway a fixed IP address on the same network as Home Assistant.
2. Set **Work Mode** to **TCP Server**.
3. Set **Transfer Protocol** to **Modbus TCP** (Modbus TCP to RTU).
   The listening port then becomes **502**.
4. Set baud rate, data bits, parity and stop bits to the values that already
   answer on the WPM bus.
5. Save and restart the gateway.

Home Assistant then connects to that IP on port 502 with transport
**Modbus TCP**.

Dimplex documentation for software before L23 often names **8N1**. Some
installations use **19200 8N2**. Use the setting that already answers.
A transparent converter without Modbus TCP needs transport
**Modbus RTU over TCP** instead.

## Installation

Repository: <https://github.com/wukitech/ha-wpm-rtu>

Requires Home Assistant **2025.3** or newer.

### Marketplace (Home Assistant 2026.11 and newer)

1. Settings → Marketplace → **Add from link**
2. Enter `https://github.com/wukitech/ha-wpm-rtu`
3. Download **WPM RTU**
4. Restart Home Assistant

### HACS (Home Assistant 2026.10 and older)

1. HACS → Custom repositories → `https://github.com/wukitech/ha-wpm-rtu`, category Integration
2. Download **WPM RTU**
3. Restart Home Assistant

### Manual

1. Copy `custom_components/wpm_rtu` to `/config/custom_components/wpm_rtu`
2. Restart Home Assistant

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

## Registers

Holding registers, function 03. Temperatures are signed and scaled by 0.1.

| Address | Entity | Scale | Unit | Meaning |
| --- | --- | --- | --- | --- |
| 1 | Outdoor temperature | 0.1 | °C | Outdoor sensor R1 |
| 2 | Return temperature | 0.1 | °C | Return sensor R2 |
| 53 | Return setpoint | 0.1 | °C | Calculated return setpoint of heating circuit 1 |
| 3 | Hot water temperature | 0.1 | °C | Bottom tank sensor R3 |
| 5 | Flow temperature | 0.1 | °C | Flow sensor R9 |
| 7 | Heat source outlet | 0.1 | °C | Heat source outlet R6 |
| 58 | Active hot water setpoint | 0.1 | °C | Currently active hot water setpoint |
| 72 | Compressor runtime | 1 | h | Compressor operating hours |
| 75 | Second heat generator runtime | 1 | h | Second heat generator E10 |
| 76 | Heating pump runtime | 1 | h | Heating pump M13 |
| 78 | Flange heater runtime | 1 | h | Flange heater E9 |
| 103 | Status | 1 | code | Operating status |
| 104 | Lock | 1 | code | Lock reason, 0 = none |
| 105 | Fault | 1 | code | Fault code, 0 = none |
| 142 | Operating mode | 1 | code | 0 summer, 1 auto, 2 holiday, 3 party, 4 second heat generator, 5 cooling |
| 174 | Hot water setpoint | 1 | °C | Configured hot water setpoint |

Coils, function 01:

| Address | Entity | Meaning |
| --- | --- | --- |
| 41 | Compressor | Compressor running |
| 43 | Fan | Fan running |
| 44 | Second heat generator | Second heat generator E10 |
| 45 | Heating pump | Heating pump M13 |
| 50 | Flange heater | Flange heater E9 |

Hot water is the lower tank sensor. Upper tank temperature is not measured here.

The integration also creates diagnostic entities for the gateway connection,
the last communication error and the timeout count since the last start.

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

The operating-mode select writes holding register 142 with function 06.
Leave writes off unless you need the remote. After a write, compare the mode
with the WPM display.

## Not included

- Writes of setpoints and clock
- L23 registers 222 and 254
- Heat-amount counters
- Cloud, NWPM Touch, SG-Ready

## License

MIT

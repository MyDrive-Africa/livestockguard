# 5. Devices and Simulators

## 5.1 Real hardware (design targets)

| Device | Chip | Role | Link | Notes from the design specs |
|--------|------|------|------|-----------------------------|
| GPS collar | Nordic nRF9160 | Full tracker | LTE-M / NB-IoT | On-device geofencing, store-and-forward ring buffer, adaptive GPS duty cycle, 2 to 5 year battery target |
| BLE ear tag | Nordic nRF52840 | Passive beacon | BLE 5.0 | Broadcasts MAC every 1 to 2 s, coin cell, 3 to 5 year target, about 70 to 100 m range |
| Gateway (phone) | Samsung Galaxy XCover 7 (suggested) | Herdsman scanner | BLE 5.3 + cellular | Identified by a `gateway_serial` such as `GW-LV-001` |
| Gateway (dedicated) | ESP32-S3 | Scanner with LTE | BLE 5.0 | Alternative to a phone |
| Beam sensor | Fixed break-beam unit | Perimeter crossing | REST | Placed at gates and fence gaps |
| Herding robot | Mobile robot | Shepherds animals | MQTT | Takes intent commands, streams telemetry |

Prices and battery life are spec figures, not measured values. See `docs/FIRMWARE_SPEC.md`, `docs/HARDWARE_AND_DRONE_SPEC.md` and `docs/CONNECTIVITY_SPEC.md`.

### Firmware layout (`firmware/`)

C11 on Zephyr RTOS with the nRF Connect SDK, built with CMake.

- `hal/include/`: hardware abstraction (`hal_gnss`, `hal_radio`, `hal_accel`, `hal_power`).
- `src/app/`: state machine, sleep then fix then transmit then sleep.
- `src/services/`: GNSS, comms, power, sensors, remote configuration.
- `lib/geofence/`: winding-number point-in-polygon on the device.
- `lib/protocol/`: binary encoder matching the cloud decoder.
- `lib/collections/`: ring buffer and linked list.
- `platforms/nrf9160_collar/`, `platforms/nrf52840_eartag/`: board configs.

Public functions use the `lg_` prefix.

## 5.2 Simulators

Hardware is not required for development. Python simulators in `tools/simulator/` reproduce every device type. They use the virtual environment at `tools/simulator/.venv`.

| Script | Simulates | Transport |
|--------|-----------|-----------|
| `simulator.py` | GPS collars | Binary MQTT with CRC-16 |
| `gateway_simulator.py` | Herdsman phone and BLE tags (simple loop) | REST batch |
| `gateway_daily_sim.py` | Realistic Loch Vaal herdsman day | REST batch |
| `sibanyoni_daily_sim.py` | Realistic Sibanyoni day, 50 cattle | REST batch |
| `beam_simulator.py` | Perimeter beam sensors | REST events |
| `robot_simulator.py` | Herding robot fleet | MQTT telemetry and commands |
| `lostcow_sim.py` | Search for and recovery of an unseen cow | REST batch |

All simulators accept `--seed` for repeatable runs. The daily simulators accept `--speed` (a multiplier on real time), `--scenario`, `--offline` (print only, no API) and `--loop` (restart with a random day forever).

## 5.3 Scenario catalogue

Scenarios on the **same farm are mutually exclusive**. Running normal and theft against the same cattle at once makes them overwrite each other. Different farms and different device types can run together.

### GPS collar (`simulator.py`, Boschhoek)

| Scenario | What happens | Expected alert |
|----------|--------------|----------------|
| `normal` | Animals random-walk inside the paddock | none |
| `theft` | One animal accelerates to 60 km/h or more and leaves | `theft_detected`, critical |
| `breach` | One animal drifts out of the geofence | `geofence_breach` |
| `night` | Movement during quiet hours | unusual activity |
| `low_battery` | Battery drains | `low_battery` |

### Herdsman day (`gateway_daily_sim.py`, Loch Vaal; `sibanyoni_daily_sim.py`)

Follows a realistic schedule:

| Time (simulated) | Activity |
|------------------|----------|
| Night | Cattle asleep in the kraal (about 15 m cluster) |
| 08:30 | Gate opens, cattle go to the feeding troughs |
| 09:20 | Walk to the entrance gate |
| 09:50 | Herdsman leads cattle out along roads to grazing |
| 12:00 | Midday rest |
| 13:00 | Afternoon grazing, wider spread |
| 16:30 | Return along the road |
| 17:00 | Water stop at the troughs |
| 17:45 | Settle in the kraal for the night |

Morning and evening are designed for 100% detection. Daytime coverage is progressive.

| Scenario | What happens |
|----------|--------------|
| `normal` | Uneventful day, everyone returns |
| `theft` | At about simulated 10:00 a cow is "loaded onto a bakkie" and driven about 5 km away |
| `breach` | One cow (LV-001) leaves the BLE detection range at about simulated 11:00 |

At the demo speed of 20x, a full day takes about 36 real minutes.

### Beam sensors (`beam_simulator.py`, Sibanyoni)

Registers five beams at chokepoints on a roughly 50 hectare perimeter (about 707 m per side): Main Gate, Loading Ramp, Kraal Entrance, North Fence Gap and Drainage Line. The `theft` scenario produces a burst of crossings at the main gate. Verified output: crossings produce `beam_crossing` alerts at critical, high and medium severity. See `docs/BEAM_SENSOR_PERIMETER_SPEC.md`.

### Robotic herdsman (`robot_simulator.py`)

| Scenario | What happens |
|----------|--------------|
| `contain` | Robots patrol while the herd stays inside |
| `breach` | One cow strays and the nearest robot intercepts it |
| `theft` | A theft attempt happens and a robot plus an alert respond |

Defaults: Loch Vaal with 4 robots, 10 cattle, 200 m boundary. Sibanyoni: 50 cattle, 400 m boundary. See `docs/ROBOTIC_HERDSMAN_SPEC.md`.

### Lost cow (`lostcow_sim.py`)

Cow LV-010 is normally the one the gateway does not see. The herdsman walks to her last known spot (about 385 m from the kraal, the west clearing) and searches.

| Outcome | Result |
|---------|--------|
| `found` | She comes into BLE range, sightings are recorded, and she shows as seen in the herd count |
| `strays` | The herdsman searches but never gets her in range |

### Missing-animal demo

`make demo-missing-alert` feeds Loch Vaal detections, leaves Sibanyoni silent, and fires critical `animal_missing` alerts.

## 5.4 Which combinations run together

| Combination | Safe together? | Why |
|-------------|----------------|-----|
| Boschhoek GPS + Loch Vaal BLE + Sibanyoni BLE | yes | Different farms |
| Beam sensors at Sibanyoni | yes | Different device type |
| Robots at Loch Vaal | yes | Writes robot tables and robot MQTT topics |
| Lost cow at Loch Vaal | yes, with care | Shares Loch Vaal cattle, adds extra sightings for LV-010 |
| Two different scenarios on Loch Vaal BLE | no | Same animals |

## 5.5 Make targets

| Target | Runs |
|--------|------|
| `make simulate` | Boschhoek GPS, 5 animals |
| `make simulate-theft`, `make simulate-breach` | Boschhoek scenarios |
| `make simulate-gateway`, `make simulate-gateway-sibanyoni` | BLE gateway loops |
| `make simulate-day`, `make simulate-day-sibanyoni` | Full herdsman day |
| `make simulate-day-theft`, `make simulate-day-breach` | Loch Vaal scenarios |
| `make simulate-day-sibanyoni-theft`, `make simulate-day-sibanyoni-breach` | Sibanyoni scenarios |
| `make simulate-loop` | Both farms, random days, never stops |
| `make simulate-beam`, `make simulate-beam-theft` | Beam sensors |
| `make simulate-robots`, `-breach`, `-theft`, `-sibanyoni` | Robot fleet |
| `make demo-robots`, `make demo-robots-sibanyoni` | Seed fleet then run breach |
| `make simulate-lostcow`, `-strays`, `-offline` | Lost-cow recovery |

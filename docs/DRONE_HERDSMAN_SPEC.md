# Drone Herdsman Architecture

Extension of [ROBOTIC_HERDSMAN_SPEC.md](ROBOTIC_HERDSMAN_SPEC.md). That spec defines the
cloud brain (Herding Orchestrator), the robot contract (`cmd` / `telemetry` / `ack` /
`event` over MQTT) and the fleet data model. This document adds **drones as a second robot
body type** and describes what changes. Anything not mentioned here is unchanged.

Status: Phase 1 (lean, simulator-first) is built. Hardware, docks, media and live
flights are not started. See section 16 for what was built and what was deferred.

---

## 1. Goals

All three apply, on every farm. Sibanyoni (50 BLE-tagged cattle, North West) is the pilot.

| Goal | What the drone does |
|------|---------------------|
| **Control** (keep cattle in) | Early detection of drift toward the boundary. Deterrent sound and presence to nudge animals back. Cannot block or hold a line, so it does not replace a ground unit for hard moves. |
| **Security** (theft, predators) | Fast response to a breach or theft alert. Live video and event clips as evidence. Night patrol if the airframe has a thermal camera. |
| **Sensing** (gateway role) | Carries a BLE scanner. From 30-50 m it sees tags over a wide area, so it can replace the herdsman phone for counting and position estimates. |

Every farm gets the capability. Fleet composition is per-farm configuration (for example
Sibanyoni: 2 drones + 1 dock + later 1 ground rover; Loch Vaal: 1 drone + 1 dock).

## 2. Decisions from the design discussion

1. **Not solar-powered in flight.** A multirotor cannot fly on solar power. Solar panels go
   on the **dock** (landing pad with battery bank and charger). Drones fly 20-40 minute
   sorties and return to dock. Fixed-wing solar aircraft are out of scope (size, cost, rules).
2. **No phone on the drone.** A phone is about 200 g and a poor modem. Use a light
   companion board (ESP32-S3 BLE scanner) plus the drone's own LTE link or a dock relay. This
   reuses the existing gateway batch API (`POST /api/v1/gateway/batch`).
3. **Same contract, new body.** `model` gains the value `drone`. The brain stays
   body-agnostic and uses `capabilities` to choose which robot gets which job.
4. **Deterrent is non-contact and varied.** Recorded herdsman calls, whistles and dog-like
   sounds, randomised and rotated, because cattle habituate to repeated stimuli. The person
   drawings on flags are cosmetic. Cattle react mainly to movement, pressure and sound.
5. **Hybrid fleet.** Drones detect, deter and film. A ground rover (wheeled or quadruped)
   is added only if pilot data shows drones cannot move animals reliably.

## 3. Drone versus ground robot

| | Drone | Wheeled / legged | Humanoid |
|---|---|---|---|
| Unit cost (rough, unquoted) | Low | Medium to high | Very high |
| Endurance | 20-40 min per sortie, then dock | All day | Poor |
| Physical herding | Weak (pressure and sound only) | Good | Good in theory |
| Footage and BLE coverage | Excellent | Fair | Fair |
| Regulatory risk | High (SACAA) | Low | Low |
| Wind and rain | Grounded | Works | Poor |

Cost figures are order-of-magnitude placeholders. Get quotes for: enterprise drone with
dock, rugged rover, spare batteries, LTE data, licensed operator, insurance.

## 4. Capability model

Add to `herding_robots.capabilities` (JSONB, already exists):

```json
{
  "body": "drone",
  "flight": { "max_alt_m": 60, "min_alt_over_cattle_m": 25, "endurance_min": 30 },
  "audio": true,
  "light": true,
  "camera": "down",
  "ble_scanner": true,
  "can_push": false
}
```

Assigner rules (change to `assigner.py`):

- Jobs carry `required_capabilities`. `intercept`/`shepherd` prefer `can_push`; `investigate`,
  `patrol`, `count`, `film` accept drones.
- A drone is eligible only if `battery_pct` covers outbound + job + return to dock, weather
  is within limits, and the flight window is open.
- If no ground robot exists, drones take `shepherd` jobs in `deter_only` mode (sound and
  presence, no pursuit) and the job is flagged `partial` so the dashboard shows it.

## 5. Data model changes (migration 014)

Additive, same pattern as 013.

- `herding_robots.model` check adds `'drone'`.
- New states for drones: `docked`, `launching`, `airborne`, `landing`, `grounded_weather`.
- `herding_robots` new columns: `dock_id UUID NULL`, `altitude_m REAL NULL`.
- New table **`robot_docks`**: `id`, `farm_id`, `name`, `latitude`, `longitude`,
  `solar_battery_pct`, `slots`, `status` (`ready` / `charging` / `fault` / `offline`),
  `last_seen`. Charging dock for drones, extension of `home_latitude/longitude` for ground robots.
- `robot_telemetry` new nullable columns: `altitude_m`, `wind_mps`, `flight_state`.
- New table **`robot_media`**: `id`, `robot_id`, `farm_id`, `job_id`, `alert_id`,
  `kind` (`clip` / `snapshot` / `stream`), `storage_url`, `started_at`, `duration_s`,
  `retention_until`. Binary video is never stored in Postgres.
- New job types: `count`, `film`, `deter`. `herding_jobs` gets `required_capabilities JSONB`.

## 6. Contract additions

Existing topics and the command envelope are unchanged. New `cmd` values (drone only; a
robot that does not support one acks `rejected: unsupported`):

| cmd | Meaning |
|-----|---------|
| `launch` | Take off from dock to a default patrol altitude |
| `orbit` | Circle a point at a given radius and altitude (film or deter) |
| `deter` | Play a named sound profile at a target while holding standoff altitude |
| `record` | Start or stop a clip, with `alert_id` for tagging |
| `scan` | Fly a BLE count pattern over an area |
| `land_dock` | Return and land on the assigned dock |

Command `target` gains optional `alt_m`. `deterrent` takes a profile name
(`call_low`, `whistle`, `mixed_random`).

Telemetry gains `alt_m`, `flight_state`, `wind_mps`. Events gain `low_battery_rtl`,
`weather_abort`, `lost_link_rtl`, `animal_stress_suspected`.

**BLE from the air.** The drone companion board posts the same batch shape as the herdsman
phone, with `gateway_serial` of the form `GW-DR-SI-01`. No change to the gateway API.
Positions written from a drone batch carry the drone's GPS, so accuracy depends on how
low and where it flies. Mark these in `ble_sightings` with the gateway type so analytics can
weight them.

**Camera view (all robot bodies).** `capabilities.camera` is `"360"` (ground robots),
`"forward"`, `"down"` (drones, one wide lens on a gimbal) or absent. Ground robots get a 360
camera so they can see animals on every side. Drones do not, because a 360 camera adds weight
and most of its view is sky. `record` is part of the contract for every body:

```json
{ "v": 1, "cmd": "record", "animal_id": "uuid", "reason": "shepherd",
  "duration_s": 30, "issued_at": "...", "ttl_sec": 60 }
```

The orchestrator sends `record` with every herding job (breach or approach) to a robot that
has a camera, never during patrol or ring formation. A robot already recording ignores the
repeat. The robot keeps the clip on board and announces it on `lg/robot/{serial}/event` as a
`clip` event (`view`, `animal_id`, `reason`, `duration_s`, `url`). Uploading and storing
clips is deferred (section 16), so the simulator uses placeholder URLs.

## 7. On-drone safety autonomy (must not depend on cloud)

- Return-to-dock on low battery, lost link, geofence limit, or wind over threshold.
- Minimum altitude over cattle (default 25 m), larger over calves or herds flagged
  stressed. Never fly directly over a single animal at low altitude.
- Hard geofence for the flight area. Hard ceiling of 120 m.
- Person and vehicle avoidance. Land immediately or climb if a person is detected below.
- Hardware kill switch and a remote **STOP ALL** that makes drones return to dock.
- No pursuit of an animal that is already moving away at speed. Deter once, back off,
  re-assess.

## 8. Dock, power and charging

A 50 ha farm is about a 400 m radius. At 12 m/s a drone crosses that in about 35 seconds, so
one or two docks cover the whole farm. A network of pole-mounted solar stations is not worth
the cost: each one needs its own panel, battery bank, charger and pad, multiplies the cost
and the theft risk, and a small panel gives only a few charges a day. Pole tops are also
hard to land on in wind, so use a ground pad.

A drone cannot plug itself in. Charging is by contacts on the landing legs, or by swapping
the battery.

Cheapest first, in order:

1. **No dock.** 2 or 3 spare batteries charged indoors, swapped by hand.
2. **One mains dock** near the farmhouse, kraal or pump shed. Weatherproof charger and a
   surge-protected supply. No panel or battery bank, full charging speed.
3. **A second pad** on the far side only if one cannot cover the flights. Use solar there
   only if there is no mains.
4. **Solar dock** (panel, battery bank, charge controller) only where there is no power.

Software today: a drone's dock is its `home_latitude` / `home_longitude`. When a second dock
exists, make the drone return to the nearest dock. That is a small change to the assigner and
the simulator, and it waits until the second dock is real. If solar docks are added later,
the dock reports `solar_battery_pct` and the orchestrator stops scheduling sorties it cannot
recharge for (this needs the deferred `robot_docks` table).

## 9. Video and footage pipeline

- Live view: stream from the drone or dock to a media gateway. The dashboard opens it on
  demand. This is optional and should not block Phase 1.
- Event clips: on any `breach` / `theft` alert the orchestrator issues `record` with the
  `alert_id`. The clip is uploaded to object storage (S3 `af-south-1`), a `robot_media` row
  is written, and the alert shows a clip link on dashboard and mobile.
- Retention default 30 days, longer for clips attached to a theft alert. POPIA applies if
  people are recorded, so keep the privacy note in the farm onboarding.

## 10. Regulatory (South Africa, SACAA RPAS)

This is the main schedule risk. Confirm all of the following before any field flight:

- Operator certificate and remote pilot licence requirements for commercial use.
- Visual line of sight limits. Autonomous operation beyond line of sight needs approval.
  Dock-based autonomous operation is usually in this category.
- Altitude ceiling (about 120 m) and distance from people, roads and buildings.
- Landowner consent, insurance, and neighbours' airspace.
- Radio and audio equipment approvals.

Pilot approach: appoint a licensed RPAS operator for Sibanyoni, start with piloted
line-of-sight flights using the same contract (a human triggers `launch` / `land_dock`),
and move to autonomy only once approval is in place.

## 11. Animal welfare

- Measure the response of cattle during the pilot (move away, bunching, vocalising, milk or
  weight data if available). Stop and re-plan if stress shows.
- Randomise deterrent profiles and cap sound level and duration per day to slow
  habituation and limit stress.
- No deterrents near calving or with calves, and no night deterrent without review.

## 12. Dashboard and mobile

- New marker: drone (purple hexagon with altitude and flight state), docks as small pins
  with solar battery.
- Herding panel shows fleet by body type. Job cards show `partial` when a drone could only
  deter. STOP ALL stays and now also recalls drones.
- Alert detail shows the clip. Map shows the drone's coverage footprint.
- Mobile gets the same fleet and alert-clip view. Mobile does not need to stream video in
  Phase 1.

## 13. Simulator extension

Extend `tools/simulator/robot_simulator.py` rather than adding a new file.

- New `--body drone` option and `--fleet "drone:2,wheeled:1"` for mixed fleets.
- Flight model: climb, cruise at 12-15 m/s, wind effect, battery drain per metre and per
  hover second, return-to-dock threshold, dock slot and charge time.
- Simulated BLE scan: emit gateway batches from the drone position so the existing BLE
  pipeline is exercised.
- Simulated media: a fake `record` that writes a `robot_media` row pointing at a placeholder URL.
- New scenarios, with deterministic `--seed`:
  - `drone-patrol` normal day, sorties on a schedule, counts at morning and evening.
  - `drone-breach` animal crosses the boundary, drone deters and films.
  - `drone-theft` theft alert, drone orbits the vehicle and records.
  - `drone-weather` wind exceeds the limit, sorties abort and the fleet falls back.
  - `drone-lowpower` dock solar battery low, orchestrator throttles sorties.
- Makefile targets: `simulate-drones`, `simulate-drones-breach`, `simulate-drones-theft`,
  `simulate-drones-sibanyoni`, `demo-drones`.

## 14. Phased plan

### Phase 0, design and contract (days)
- [ ] Review this spec. Agree Sibanyoni fleet (suggested 2 drones, 1 dock).
- [ ] Freeze the drone contract additions (section 6).

### Phase 1, brain and simulator (weeks)
- [ ] Migration 014 (section 5).
- [ ] Assigner changes: capability matching, battery and weather gating, `deter_only` jobs.
- [ ] Orchestrator job types `count`, `film`, `deter`.
- [ ] Robot simulator extension and Makefile targets (section 13).
- [ ] API: dock endpoints, media list, `required_capabilities` on commands.
- [ ] Dashboard and mobile: drone and dock markers, clip link on alerts.
- [ ] Tests: assigner capability and battery rules, dock scheduling, simulator scenarios.

### Phase 2, bench and regulation (weeks to months)
- [ ] Select airframe and dock from quotes. Confirm payload (speaker, ESP32 scanner, LTE).
- [ ] Engage a licensed RPAS operator and start the SACAA process.
- [ ] Bench drone speaking the contract over real LTE. Piloted flights at Sibanyoni.
- [ ] Media pipeline to S3 with event clips.

### Phase 3, pilot (months)
- [ ] Autonomous sorties under approval at Sibanyoni. Measure: response time to breach,
  count accuracy against the herdsman phone, cattle response to deterrent, cost per month.
- [ ] Decide on adding a ground rover from the pilot data.
- [ ] Roll out the capability to Loch Vaal and Boschhoek.

## 15. Open decisions

1. Airframe and dock vendor (needs quotes and SACAA compatibility).
2. Whether the drone carries its own LTE modem or relies on a dock relay.
3. Thermal camera for night security (cost versus value).
4. Live video versus event clips only for the pilot.
5. Who operates and insures the pilot flights.

## 16. Lean build (no funding)

There is no budget for hardware, so Phase 1 was built to cost nothing: software only, proven
with the simulator, and the design keeps every expensive piece optional.

**Built (branch `feature/drone-herdsman`)**
- Migration `014_drone_herdsman.sql`: `drone` model, `docked` / `airborne` / `grounded_weather` states.
  No new tables. A drone's dock is its `home_latitude` / `home_longitude`. Altitude and wind
  are stored in `robot_telemetry.metadata`.
- Assigner: robots that can push are preferred, drones are the fallback and are flagged
  `deter_only`. Drones need 35% battery to take a job (rovers 20%), a grounded drone is sent
  home, and drones are not placed on the ground ring.
- Commands: for drones `shepherd` and `intercept` become `deter`, `return_home` becomes
  `land_dock`, targets carry `alt_m`, and deter-only jobs carry `mode: deter_only`.
- MQTT Writer stores altitude and wind. Dashboard and mobile show a drone marker (🚁).
- Simulator: `--drones N` and a `weather` scenario. Drones sit docked and charging, fly
  sorties at 12 m/s on about 27 minutes of battery, and land on low battery or wind over 10 m/s.
- Seeds and targets: `scripts/seed_drones.sql`, `make seed-drones`, `make demo-drones`,
  `make simulate-drones-{sibanyoni,breach,theft,weather}`.
- Camera: `capabilities.camera` view, a `record` command sent with each herding job, and
  simulated `clip` events. Ground robots are `360`, drones are `down`.
- Tests: `tests/test_drones.py` (11), plus a drone registration API test.

**Deferred until there is money** (each is a separate, optional step)
| Item | Why it can wait |
|------|-----------------|
| `robot_docks` table, nearest-dock return, dock solar monitoring | A dock is a fixed point today. Add them when a second or solar dock exists. |
| `robot_media` table and clip upload | Needs storage and a camera. Cost grows with video. |
| Live video | Highest data and bandwidth cost. Event clips come first. |
| Thermal camera | Large price step. Only if night theft is the main loss. |
| Autonomous flights | Needs SACAA approval and an operator. |

**Cheapest real-world path once there is a little money**
1. One drone, no dock, battery swapped by hand. Piloted line-of-sight flights by a licensed
   operator, triggered by the same `launch` and `land_dock` commands.
2. Use the drone only for evidence and counts at first (camera and the BLE scanner). Skip
   sound payloads until the camera proves useful.
3. Use the spare phone you already own as the cloud link on the ground, not on the drone.
4. Add a second drone, then a dock, only after the first one shows value on Sibanyoni.

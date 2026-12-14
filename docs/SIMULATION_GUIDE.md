# LivestockGuard Simulation Guide

This guide covers running the BLE livestock simulation for all farms, with focus on the Sibanyoni Farm (North West) daily routine simulation.

---

## Quick Start (Sibanyoni Farm — 50 Cattle)

```bash
# 1. Start cloud stack (PostgreSQL, Redis, EMQX, API, MQTT writer)
make start

# 2. Run DB migration (adds per-cow estimated positions — only needed once)
cd cloud && docker compose exec -T postgres psql -U livestockguard -d livestockguard \
  < migrations/versions/011_ble_estimated_position.sql

# 3. Start the web dashboard
make dashboard
# Opens at http://localhost:5173 (or next available port)

# 4. Start Sibanyoni BLE daily simulation (50 cattle, 12h in ~6 min)
make simulate-day-sibanyoni
```

### Dashboard Login

| Email | Password | Farm Access |
|-------|----------|-------------|
| `africa.mydrive@gmail.com` | `demo123` | All farms |
| `sibanyoni@livestockguard.co.za` | `demo123` | Sibanyoni only |
| `lochvaal@livestockguard.co.za` | `demo123` | Loch Vaal only |

After logging in, select **Sibanyoni Farm** from the farm dropdown on the Live Map page.

---

## How the BLE Simulation Works

### Architecture

```
┌─────────────────────┐     HTTP POST       ┌──────────────┐     Redis Pub/Sub     ┌───────────┐
│  sibanyoni_daily_sim │ ──────────────────> │  API Gateway │ ──────────────────>  │ Dashboard │
│  (Python CLI)       │  /api/gateway/batch  │  (FastAPI)   │  position.update      │ (React)   │
└─────────────────────┘                      └──────────────┘                       └───────────┘
        │                                           │
        │ Simulates:                                │ Stores:
        │  • 50 cows with individual positions      │  • BLE sightings (per-cow lat/lon)
        │  • Herdsman walking a patrol route        │  • Gateway position updates
        │  • BLE scanning (RSSI from distance)      │  • Geofence breach detection
        │  • Sub-group herd dynamics                │
        └───────────────────────────────────────────┘
```

### Data Flow

1. The simulator computes each cow's real position using movement physics (grazing, walking, sub-group dynamics).
2. When a cow is within BLE range (100m) of the herdsman, it's "detected" with a realistic RSSI value.
3. The batch payload sent to `/api/gateway/batch` includes:
   - **Gateway position** (herdsman's GPS)
   - **Per-cow estimated position** (`latitude`/`longitude` on each sighting)
   - **RSSI** (signal strength, used to estimate distance)
4. The API stores both the gateway position and the per-cow estimated position in `ble_sightings`.
5. The dashboard queries `/api/animals` which returns `COALESCE(estimated_latitude, gateway_latitude)` — each cow gets its own unique map position.
6. Real-time updates flow via WebSocket (Redis Pub/Sub) for live map markers.

### Herd Dynamics

The Sibanyoni simulator models realistic cattle behaviour:

- **Sub-groups**: 50 cattle split into 4-6 clusters of varying size
- **Leaders & followers**: Each group has a lead cow others follow loosely
- **Asymmetric spread**: Groups are elongated along their drift direction, not circular
- **Stragglers**: Some cows move slower and lag behind
- **Personality**: Each cow has individual wander factor and speed
- **Property boundary**: Soft-bounce keeps cattle within the 50-hectare farm
- **Day type**: Each simulated day is a *walk* day or a *stay* day (see below)

### Day Types (walk vs stay)

The Sibanyoni simulator runs one of two kinds of day. This matters for the robot boundary
(a 400 m circle around the kraal, with a 20 m warning buffer).

| Day type | What happens | Cattle vs robot boundary |
|----------|--------------|--------------------------|
| `walk` | The herdsman walks the herd out of the main gate along the road to communal grazing (one of 4 areas, picked at random). | Cattle leave the boundary. Seen up to about 3.5 km from the kraal. |
| `stay` | The herdsman stays on the farm. The herd grazes the home pasture around the kraal, then returns to the troughs and kraal. | Cattle stay inside the 50 ha farm and the robot boundary. A hard limit of 330 m from the kraal applies, and grazing is pulled back past about 175 m. |

On a `stay` day the `to_gate`, `exit_road`, `return_road` and `enter_gate` phases keep the herd on the farm.
The 06:00 feeding, 12:00 rest and kraal phases are the same on both day types.

`--day-type auto` (the default) picks `walk` or `stay` at random for each day, with a
`--walk-chance` probability of `walk` (default 0.5). In `--loop` mode each new day is picked again.
The `theft` and `breach` scenarios override cow movement and work on either day type.

The herdsman's phone only detects tags within 100 m, so on `stay` days cattle grazing further out
are not seen by the gateway and the dashboard may show fewer animals.

### Daily Schedule

| Time | Phase | Description |
|------|-------|-------------|
| 04:00 | Night | Cattle in kraal (night enclosure) |
| 06:00 | Feeding | Kraal gate opens, cattle walk to water/feed troughs |
| 07:00 | To Gate | Herd moves to main gate |
| 07:30 | Exit Road | Following road to communal grazing area |
| 08:00 | Grazing | Morning grazing (random area selected daily) |
| 12:00 | Rest | Midday rest under trees |
| 13:00 | Grazing | Afternoon grazing |
| 16:00 | Return Road | Returning via road to main gate |
| 16:30 | Enter Gate | Entering property through main gate |
| 17:00 | Water Stop | Water stop at troughs |
| 17:30 | To Kraal | Settling in kraal for night |

---

## All Simulation Commands

### Sibanyoni Farm (North West) — BLE Gateway

| Command | Description |
|---------|-------------|
| `make simulate-day-sibanyoni` | Normal day, 50 cattle, 12h in ~6 min. Walk or stay day picked at random |
| `make simulate-day-sibanyoni-theft` | Theft scenario (2 cows stolen at 10am) |
| `make simulate-day-sibanyoni-breach` | Geofence breach (cow wanders out at 11am) |

### Direct CLI with Options

```bash
cd tools/simulator

# Normal day, default speed (12h in 6min)
python3 sibanyoni_daily_sim.py --speed 120 --animals 50

# Faster playback (12h in 2min)
python3 sibanyoni_daily_sim.py --speed 360 --animals 50

# Slower playback (12h in 12min, more BLE readings)
python3 sibanyoni_daily_sim.py --speed 60 --animals 50

# Offline mode (no API calls, print-only debug)
python3 sibanyoni_daily_sim.py --speed 120 --offline

# Custom schedule (early kraal open, late return)
python3 sibanyoni_daily_sim.py --kraal-open 5.5 --return-time 17.0

# Theft scenario
python3 sibanyoni_daily_sim.py --speed 360 --scenario theft

# Geofence breach scenario
python3 sibanyoni_daily_sim.py --speed 360 --scenario breach

# Force a stay-at-home day (cattle stay inside the farm and robot boundary)
python3 sibanyoni_daily_sim.py --day-type stay

# Force a walk day (herdsman takes the herd to communal grazing)
python3 sibanyoni_daily_sim.py --day-type walk

# Continuous random days, 30% of them walk days
python3 sibanyoni_daily_sim.py --loop --day-type auto --walk-chance 0.3
```

### `sibanyoni_daily_sim.py` Options

| Option | Default | Description |
|--------|---------|-------------|
| `--api-url` | `http://localhost:8000` | API Gateway base URL |
| `--gateway-serial` | `GW-SB-001` | Gateway (herdsman phone) serial |
| `--animals` | 50 | Number of BLE-tagged cattle (max 50) |
| `--speed` | 120 | Time multiplier (120 = 12h in about 6 min, 360 = 12h in about 2 min) |
| `--scenario` | `normal` | `normal`, `theft` (2 cows stolen at 10:00) or `breach` (1 cow leaves at 11:00) |
| `--day-type` | `auto` | `auto`, `walk` or `stay` (see Day Types) |
| `--walk-chance` | 0.5 | Chance of a walk day when `--day-type auto` |
| `--offline` | off | No API calls, print only |
| `--scan-interval` | 5 | Real seconds per tick |
| `--report-interval` | 20 | Real seconds between API batches |
| `--kraal-open` | 6.0 | Hour the kraal gate opens |
| `--exit-time` | 7.0 | Hour the herd leaves by the main gate (walk days) |
| `--return-time` | 16.0 | Hour the herd starts returning |
| `--settle-time` | 17.5 | Hour the herd is settled in the kraal |
| `--loop` | off | Repeat with random variation, never stops |

### Robot and Drone Fleet Simulator (`robot_simulator.py`)

Simulates herding robots and drones plus a local herd over MQTT, so the Herding Orchestrator
can run with no hardware. The stack must be up, and the fleet and boundary seeded
(`scripts/seed_robots.sql`, or the `demo-*` make targets).

| Option | Default | Description |
|--------|---------|-------------|
| `--broker` / `--port` | `localhost` / 1883 | MQTT broker |
| `--farm` | `lochvaal` | Farm preset (`lochvaal`, `sibanyoni`, `boschhoek`) |
| `--robots` | 4 | Ground robots |
| `--drones` | 0 | Drones (docked until tasked) |
| `--cattle` | 10 | Simulated cattle |
| `--radius` | 200 | Circular boundary radius in metres (use 400 for Sibanyoni) |
| `--scenario` | `contain` | `contain`, `breach`, `theft`, `night-kraal`, `weather` |
| `--duration` | 180 | Run time in seconds |
| `--tick` | 1.0 | Simulation tick in seconds |
| `--seed` | none | Fixed seed for repeatable runs |

Make targets: `make simulate-robots`, `simulate-robots-sibanyoni`, `simulate-drones-breach`,
`simulate-drones-weather`, `simulate-fleet-breach`, `demo-fleet`. Run `make help` for the full list.

In this simulator the herd stays inside the boundary unless the scenario sends a cow out.
To see robots with the daily BLE herd, run `sibanyoni_daily_sim.py` alongside the orchestrator.

### Loch Vaal Plot 30 (Gauteng) — BLE Gateway

| Command | Description |
|---------|-------------|
| `make simulate-day` | Normal day, 10 cattle, 12h in 6 min |
| `make simulate-day-theft` | Theft scenario |
| `make simulate-day-breach` | Geofence breach scenario |
| `make simulate-day-offline` | Offline (no API) |
| `make simulate-lostcow` | Find & BLE-track a normally-unseen cow (LV-010) |
| `make simulate-lostcow-strays` | Herdsman searches but never gets LV-010 in range |
| `make simulate-lostcow-offline` | Unseen-cow recovery, offline (no API) |

#### Unseen-cow recovery (`lostcow_sim.py`)

Loch Vaal has 10 BLE-tagged cattle, but a cow that strays beyond the herdsman's
normal sweep is never scanned and shows as "not seen today" in the herd count.
`lostcow_sim.py` is a standalone, separately-runnable simulator that models the
herdsman making a dedicated trip to find and track one such cow — flipping it
from missing to seen. Run it on the days you want to demonstrate recovery.

```bash
cd tools/simulator

python3 lostcow_sim.py                    # find & track LV-010
python3 lostcow_sim.py --cow LV-003       # a different animal
python3 lostcow_sim.py --outcome strays   # searches but never finds it
python3 lostcow_sim.py --offline          # no API, print only
python3 lostcow_sim.py --seed 42          # reproducible run
```

### Boschhoek Farm (Free State) — GPS Collar (MQTT)

| Command | Description |
|---------|-------------|
| `make simulate` | Normal grazing, 5 animals |
| `make simulate-theft` | Theft scenario |
| `make simulate-breach` | Geofence breach scenario |
| `make simulate-many` | 50 animals stress test |

---

## Troubleshooting

### Cows appear in a circle/ring on the map

This was fixed in migration 011. Ensure you've run:
```bash
cd cloud && docker compose exec -T postgres psql -U livestockguard -d livestockguard \
  < migrations/versions/011_ble_estimated_position.sql
```
Then restart the API: `cd cloud && docker compose restart api_gateway`

### Simulator shows "Connection refused"

The API must be running. Start the cloud stack first:
```bash
make start
```

### No animals visible on map

1. Check the simulator is sending data (look for `→ API: X accepted, X resolved`)
2. Ensure you're on the correct farm in the dashboard dropdown
3. The animal layer must be toggled ON (left sidebar icons)

### All animals show "no position"

The simulation hasn't sent any BLE scans yet. Wait for the herdsman to be within 100m of cattle (typically after 06:00 in the simulated schedule).

### WebSocket not connecting

The dashboard expects the API at `localhost:8000`. Check `docker compose ps` to confirm the API container is healthy.

### "Nothing is being detected/scanned" for a farm

The live view counts **today's** sightings and the current session. If a farm
shows zero detections, the usual cause is simply that **its simulator isn't
running** (e.g. a demo left overnight — yesterday's data doesn't count today).

Confirm with the preflight endpoint, which reports per farm whether data is
flowing today:

```bash
curl -s http://localhost:8000/api/v1/system/simulation-status | python3 -m json.tool
```

A farm with `"stale": true` (registered tags but `sightings_today: 0`) just
needs its simulator started:

```bash
make simulate-day-sibanyoni    # or simulate-day (Loch Vaal), or simulate-loop
```

In the dashboard, "simulation mode" surfaces this automatically: a banner at the
top of every page shows a per-farm status chip (green = reporting, amber =
idle/stale) and a **Restart everything** button that stops and re-launches both
farm simulators via the Vite dev server. The banner only appears when the dev
simulator control plane is reachable (it renders nothing in production builds).

> Note: mid-day detections legitimately drop toward 0 during the grazing phase,
> when cattle scatter 150–250 m out and most fall outside the 100 m BLE range.
> That's realistic behaviour, not a fault — coverage returns when the herd
> regroups for the return leg.

---

## Farm Coordinates

| Farm | Centre | Area | Province |
|------|--------|------|----------|
| Sibanyoni | -25.3581, 25.3613 | 50 ha | North West |
| Loch Vaal | -26.7191, 27.7098 | 25 ha | Gauteng |
| Boschhoek | -29.12, 26.21 | 450 ha | Free State |

---

## Full Demo (All Farms + Dashboard)

```bash
# Start everything
make start
make dashboard

# In separate terminals:
make simulate              # Boschhoek (GPS collars)
make simulate-day          # Loch Vaal (BLE)
make simulate-day-sibanyoni  # Sibanyoni (BLE, 50 cattle)
```

Or use the scripted demo:
```bash
make demo-full             # All farms, breach scenario
make demo-full-normal      # All farms, normal day
make demo-full-theft       # All farms, theft scenario
```

---

## Gateway Simulator v2 — Daily Lifecycle (`gateway_simulator.py`)

The `gateway_simulator.py` was rewritten with a 3-phase daily lifecycle that **guarantees 100% cattle detection** at morning and evening, with realistic partial detection during daytime grazing.

### Daily Phases

| Phase | Duration | Behaviour | Detection |
|-------|----------|-----------|-----------|
| **Morning Kraal** | 20% of sim | All cattle within 15m kraal radius, gateway stationary | **100%** every scan |
| **Daytime Patrol** | 60% of sim | Cattle scatter to 3-6 grazing clusters (150-300m away), gateway patrols between them | Progressive: starts at 100%, drops as cattle spread, gateway picks up clusters sequentially |
| **Evening Return** | 20% of sim | Gateway returns to kraal, cattle herded back at 6 km/h | Ramps from 0% back to **100%** as cattle converge |

### Usage

```bash
cd tools/simulator

# Basic run (Loch Vaal, 10 cattle, 10 min)
python3 gateway_simulator.py --farm lochvaal --animals 10 --duration 600

# Sibanyoni full herd (50 cattle, 5 min sim)
python3 gateway_simulator.py --farm sibanyoni --animals 50 --duration 300

# Reproducible run (same output every time)
python3 gateway_simulator.py --farm lochvaal --animals 10 --seed 42

# Offline mode (no API calls)
python3 gateway_simulator.py --farm sibanyoni --animals 50 --offline --seed 99
```

### Options

| Option | Default | Description |
|--------|---------|-------------|
| `--farm` | lochvaal | Farm preset: `lochvaal`, `sibanyoni`, `boschhoek` |
| `--animals` | 10 | Number of BLE-tagged animals |
| `--duration` | 600 | Simulation duration in seconds |
| `--scan-interval` | 5 | BLE scan interval (seconds) |
| `--report-interval` | 30 | API batch report interval (seconds) |
| `--seed` | random | Integer seed for reproducible runs |
| `--offline` | false | Skip API calls (print-only mode) |
| `--gateway-serial` | auto | Override gateway serial number |
| `--herdsman` | Teboho Mpeki | Herdsman name |

### Reproducibility (`--seed`)

All three simulators now support `--seed` for deterministic output:

```bash
# Gateway simulator (BLE lifecycle)
python3 gateway_simulator.py --farm lochvaal --seed 42

# Gateway daily simulator (full day routine)
python3 gateway_daily_sim.py --seed 42

# GPS collar simulator (MQTT binary)
python3 simulator.py --farm boschhoek --seed 42
```

Two runs with the same seed produce identical:
- Animal positions and scatter patterns
- MAC addresses (when using random MACs)
- Movement trajectories and BLE detections
- RSSI values and detection counts

Omit `--seed` for random variation between runs (default behaviour).

---

## Map Marker Stability (Dashboard + Mobile)

Animal markers on the map use **deterministic ID-based scatter** to spread overlapping BLE animals (which share the same gateway-reported position). This ensures:

- Markers never jump/move on refresh or hover
- Same animal always appears at the same scattered position
- Hovering, clicking, or trail activation does not reposition the cow
- The scatter is stable across 30-second auto-refresh cycles

The scatter algorithm hashes the animal UUID to derive angle and radius, placing each cow in a unique, repeatable position within ~20-55m of the gateway point.

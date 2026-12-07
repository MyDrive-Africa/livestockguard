# 1. System Overview

## 1.1 The problem

South African livestock farmers lose cattle to theft, to animals straying through damaged fences, and to animals that simply go unnoticed for days. Individual GPS collars solve this but cost too much to put on a whole herd, and many farms have patchy cellular coverage. LivestockGuard offers a layered answer that fits different budgets.

## 1.2 Three ways to track, one platform

| Approach | Hardware | Typical cost (design spec) | How it reports | Best for |
|----------|----------|---------------------------|----------------|----------|
| **GPS collar** | Nordic nRF9160, LTE-M / NB-IoT | about R800 per animal, plus a SIM each | Binary MQTT message direct to the cloud | High-value animals, exact position |
| **BLE ear tag + herdsman gateway** | Nordic nRF52840 beacon, herdsman's phone or ESP32 | about R50 per tag, one SIM per herd | Phone scans tags and POSTs batches over HTTPS | Whole-herd presence and counting |
| **Perimeter beam sensors** | Fixed break-beam units at gates and gaps | per-site | REST event when something crosses | Detecting theft at chokepoints |

A fourth capability, the **robotic herdsman**, acts rather than observes: it sends ground robots and drones to push or deter animals back inside a boundary. Drones cannot push, so they deter with sound and presence and film what happens.

All four feed the same alert pipeline, so a farmer sees one consistent stream of alerts regardless of how an event was detected.

## 1.3 Architecture

```mermaid
flowchart TB
  subgraph L1[Layer 1: Devices]
    COLLAR[GPS collar<br/>nRF9160]
    TAG[BLE ear tag<br/>nRF52840]
    PHONE[Herdsman phone<br/>BLE scan + GPS]
    BEAM[Beam sensors]
    ROBOT[Herding robots]
  end

  subgraph L2[Layer 2: Infrastructure]
    EMQX[(EMQX MQTT<br/>:1883)]
    PG[(PostgreSQL 16<br/>TimescaleDB + PostGIS<br/>:5432)]
    REDIS[(Redis 7<br/>:6379)]
  end

  subgraph L3[Layer 3: Cloud services]
    API[API Gateway<br/>FastAPI :8000]
    WRITER[MQTT Writer]
    ALERT[Alert Engine]
    ANALYTICS[Analytics Engine]
    HERD[Herding Orchestrator]
  end

  subgraph L4[Layer 4: Interfaces]
    DASH[Web dashboard<br/>React :5173]
    MOBILE[Mobile app<br/>Expo: iOS, Android, web]
  end

  COLLAR -->|binary MQTT| EMQX
  TAG -. BLE advert .-> PHONE
  PHONE -->|HTTPS batch| API
  BEAM -->|HTTPS event| API
  ROBOT <-->|telemetry / commands| EMQX
  EMQX --> WRITER
  WRITER --> PG
  WRITER --> REDIS
  API --> PG
  API --> REDIS
  REDIS --> ALERT
  ANALYTICS --> PG
  ANALYTICS --> REDIS
  HERD --> PG
  HERD -->|robot commands| EMQX
  REDIS -->|WebSocket fan-out| API
  API --> DASH
  API --> MOBILE
```

**Layer summary**

- **Layer 1, devices.** Things in the field. Simulators stand in for all of them during development.
- **Layer 2, infrastructure.** EMQX brokers device messages, PostgreSQL with TimescaleDB and PostGIS stores everything, Redis carries real-time events.
- **Layer 3, cloud services.** Five containers that each own one job (detailed in [02](02-backend-services.md)).
- **Layer 4, interfaces.** A web dashboard and one mobile codebase that runs on iOS, Android and the web.

## 1.4 End-to-end data flows

### GPS collar flow

```mermaid
sequenceDiagram
  participant C as GPS collar
  participant E as EMQX
  participant W as MQTT Writer
  participant D as TimescaleDB
  participant R as Redis
  participant A as API Gateway
  participant U as Dashboard
  C->>E: publish lg/dev/{id}/pos (binary, CRC-16)
  E->>W: deliver
  W->>W: decode 11-byte header, verify CRC, decode 16-byte record
  W->>D: insert into positions
  W->>R: publish real-time event
  R->>A: WebSocket fan-out
  A->>U: live marker update
```

The writer also checks each position: speed above the theft threshold raises a theft alert, and a position outside an active geofence raises a breach alert.

### BLE ear tag flow

1. Each tag broadcasts its MAC address every one to two seconds.
2. The herdsman's phone scans, keeps only known MACs, and records MAC, signal strength (RSSI) and its own GPS position.
3. About every 20 to 30 seconds the phone sends `POST /api/v1/gateway/batch`.
4. The API resolves each MAC to an animal, stores a row in `ble_sightings`, writes a position (the animal appears at the phone's location, about 100 m accuracy), and updates the gateway's last-seen time.
5. Distance is estimated from RSSI with a log-distance path-loss model: `distance = 10 ^ ((TxPower - RSSI) / (10 * n))`.

### Alert flow

```mermaid
flowchart LR
  DET[Detectors<br/>MQTT Writer, API beam route,<br/>Analytics missing-animal job] -->|insert alert row| PG[(alerts table)]
  DET -->|publish| CH{{Redis channel<br/>alerts:incoming}}
  CH --> AE[Alert Engine]
  AE -->|by severity| P[Push - FCM]
  AE --> S[SMS - Africa's Talking]
  AE --> M[Email - AWS SES]
  AE --> W[Webhook]
  AE --> DB[Dashboard badge]
```

Channel selection depends on severity. See [02 section 2.5](02-backend-services.md#25-alert-engine).

### Robotic herding flow

```mermaid
flowchart LR
  POS[Animal positions] --> ORCH[Herding Orchestrator<br/>every 3 s]
  BND[Boundary<br/>circle / rectangle / polygon] --> ORCH
  ORCH -->|containment check| PLAN[Planner<br/>priority + intercept point]
  PLAN --> ASSIGN[Assigner<br/>cheapest eligible robot]
  ASSIGN -->|lg/robot/serial/cmd| ROBOT[Robot or drone]
  ASSIGN -->|record| ROBOT
  ROBOT -->|lg/robot/serial/telemetry| WRITER[MQTT Writer] --> PG[(robot_telemetry)]
```

Robots that can push are preferred. A drone takes a job only when no robot is free, and it is flagged deter-only. Each job also sends a `record` command to a robot with a camera. See [DRONE_HERDSMAN_SPEC](../DRONE_HERDSMAN_SPEC.md).

## 1.5 Users and roles

| Role | Scope | Can do |
|------|-------|--------|
| `admin`, `owner` | Whole organisation | Everything: all farms, users, assignments |
| `farm_owner` | Assigned farms | Full control inside those farms |
| `herdsman` | One assigned farm | BLE gateway mode, patrol sessions, cattle count. Locked to one farm |
| `viewer` | Assigned farms | Read-only |

Farm access for non-admin roles comes from the `user_farm_assignments` table.

## 1.6 Demo farms

| Farm | Province | Animals | Tracking | Centre |
|------|----------|---------|----------|--------|
| Boschhoek | Free State | 5 | GPS collars | -29.120, 26.210 |
| Loch Vaal Plot 30 | Gauteng | 10 | BLE tags + gateway, robots | -26.719, 27.710 |
| Sibanyoni | North West | 50 | BLE tags + gateway, beams, robots | -25.358, 25.361 |

Total: 65 animals across three farms.

## 1.7 Design principles

- **Offline-first.** Collars buffer positions and flush when signal returns. The mobile app keeps a local buffer for sightings when the phone has no internet.
- **Power-aware.** Collars adapt their GPS interval to movement and battery.
- **Multi-tenant.** Data is scoped by organisation and by farm assignment.
- **One alert pipeline.** Every detector writes the same alert shape to the same Redis channel.
- **Testable without hardware.** Simulators reproduce every device type and scenario.
- **South Africa first.** Target region AWS af-south-1 (Cape Town), ZAR pricing, a local SMS provider.

# 2. Backend Services

All backend services run as containers from `cloud/docker-compose.yml`. Eight containers make up the running stack.

| Container | Role | Port | Depends on |
|-----------|------|------|------------|
| `postgres` | Primary store (TimescaleDB HA image, PostgreSQL 16, PostGIS) | 5432 | none |
| `redis` | Pub/sub and cache | 6379 | none |
| `emqx` | MQTT 5 broker | 1883, 8883, 18083 (console) | none |
| `api_gateway` | REST and WebSocket | 8000 | postgres, redis |
| `mqtt_writer` | MQTT to database bridge | none | postgres, redis, emqx |
| `alert_engine` | Notification dispatch | none | redis |
| `analytics_engine` | Scheduled analytics jobs | none | postgres, redis |
| `herding_orchestrator` | Robot dispatch brain | none | postgres, redis, emqx |

Source code is bind-mounted into the API, writer, alert and analytics containers with file-watch reloading, so edits take effect without rebuilding images. The Dockerfiles still bake the code in for production.

Two Rust services, `ingestion` and `geofence_engine`, exist in `cloud/services/` as high-throughput targets (5,000 messages per second for ingestion, R-tree spatial lookup for geofences). **They are not part of the Compose stack.** Today, decoding and geofence checks run in the Python `mqtt_writer`.

## 2.1 API Gateway

FastAPI service on port 8000. Handles authentication, all CRUD, the BLE gateway endpoints, beam events, robot control, insights and the real-time WebSocket at `/ws`.

- Routes are versioned under `/api/v1/...`. Unversioned `/api/...` routes still work but are hidden from the docs and deprecated.
- 15 routers: auth, farms, devices, animals, geofences, alerts, analytics, notifications, gateway, beam, robots, system, users, assignments, insights.
- 86 REST endpoints in total (listed in [03](03-data-model-and-api.md#34-rest-endpoints)).
- Swagger UI at `http://localhost:8000/docs`.
- Python 3.12, SQLAlchemy 2.0 async with the asyncpg driver, JWT access and refresh tokens, bcrypt password hashing, rate limiting via slowapi backed by Redis.

## 2.2 MQTT Writer

A long-running Python process that subscribes to device topics, decodes binary payloads and persists them.

**Topics**

| Topic | Direction | Purpose |
|-------|-----------|---------|
| `lg/dev/{device_id}/pos` | device to cloud | GPS position records (QoS 1) |
| `lg/dev/{device_id}/alert` | device to cloud | Device-generated alerts (QoS 2) |
| `lg/up/{device_id}/telemetry` | device to cloud | Simulator telemetry |
| `lg/up/{device_id}/alert` | device to cloud | Simulator alerts |
| `lg/robot/+/telemetry` | robot to cloud | Robot position, battery, state |
| `lg/robot/{serial}/cmd` | cloud to robot | Orchestrator commands |
| `lg/robot/{serial}/ack` | robot to cloud | Command acknowledgements |

**Binary protocol.** Each message has an 11-byte header (version, message type, priority, device ID, timestamp, sequence) followed by payload records. Each position record is 16 bytes (latitude, longitude, speed, heading, HDOP, flags). A CRC-16/CCITT checksum protects integrity, and the same encoding is implemented in the firmware encoder and the simulator.

**On each position the writer will:**
1. Resolve the numeric device ID to its database UUID, auto-registering unknown devices.
2. Raise a **theft alert** if speed exceeds 30 km/h.
3. Raise a **geofence breach alert** if the point is outside an active inclusion polygon or inside an exclusion zone.
4. Insert into the `positions` hypertable.
5. Publish a real-time event to Redis.

It also persists robot telemetry into `robot_telemetry`.

## 2.3 Analytics Engine

APScheduler jobs in Python. Thresholds are environment variables.

| Job | Schedule | What it does |
|-----|----------|--------------|
| **Baseline builder** | Nightly at 02:00 | Learns normal behaviour per animal over a 7-day window: daily distance, daily sightings, active hours, herd companions. Needs at least 20 sightings per animal. |
| **Anomaly detector** | Every 2 hours | Compares today against baselines. Flags reduced movement (z-score at or below -2.0), isolation (not seen for 4 hours while others are), patrol gaps (no patrol for 3 days), and night movement (22:00 to 04:00). De-duplicates and auto-resolves stale anomalies. |
| **Suggestion engine** | After each anomaly run | Turns active anomalies into prioritised, plain-language recommendations. Suggestions expire after 7 days. |
| **Missing-animal detector** | Every 15 minutes | Raises a `critical` `animal_missing` alert when an animal with an active tag has not been seen for 6 hours. Writes to the operational `alerts` table and publishes to Redis so the alert engine notifies people. Self-heals: resolves the alert when the animal is sighted again. |
| **Report generator** | Daily 18:00, weekly Sunday 19:00 (SAST) | Compiles herd status, patrol summary, active anomalies and 7-day trends. Weekly adds week-over-week comparisons. |

All jobs also run once at startup (`RUN_ON_STARTUP=true`). Anomalies, suggestions, baselines and reports go to their own tables and are read through the `/insights` API.

## 2.4 Herding Orchestrator

The brain of the robotic herdsman. It runs a control loop every 3 seconds (`HERDING_LOOP_INTERVAL_SEC`).

```mermaid
flowchart TD
  A[Load boundaries + latest animal positions] --> B{Position fresh?<br/>under 120 s old}
  B -->|no| X[Ignore animal]
  B -->|yes| C[Containment check<br/>against boundary + 15 m buffer]
  C --> D[Planner: build targets<br/>priority + intercept point]
  D --> E[Merge targets within 40 m<br/>into one shepherding job]
  E --> F[Assigner: cheapest eligible robot<br/>by ETA, low-battery penalty]
  F --> G[Publish command over MQTT<br/>60 s TTL]
  F --> H[Idle robots patrol<br/>or return to charge]
```

**Components**

- **`containment.py`** is pure geometry with no database. It supports three boundary shapes: `circle` (centre and radius), `rectangle` (four vertices) and `polygon` (winding-number test). It classifies each animal relative to the boundary.
- **`planner.py`** decides which animals need a robot and where it should stand. The intercept point is on the far side of the animal from the boundary centre, so the robot's presence nudges the animal back inward, the way a human herdsman positions themselves.
- **`assigner.py`** is a greedy cost-based assignment for a small fleet. It handles targets from highest priority down, picks the cheapest available robot (cost is travel distance divided by maximum speed, with a mild low-battery penalty), and never double-books a robot in one pass. Robots under 20% battery are not eligible and are told to charge.
- **`commands.py`** publishes versioned JSON commands to `lg/robot/{serial}/cmd` with a 60-second TTL so a robot that was briefly offline discards stale orders.

**Modes.** `HERDING_DEFAULT_MODE` is `auto` by default. The API exposes `/robots/herding/status`, `/robots/herding/jobs` and `/robots/herding/stop-all` (an emergency stop).

Robots receive intent ("go here, shepherd this animal"). The robot decides how to carry it out safely.

## 2.5 Alert Engine

A Redis subscriber on the `alerts:incoming` channel. It receives an `AlertEvent`, picks channels by severity, and dispatches through pluggable dispatcher classes in `app/dispatchers/`.

**Alert types:** `geofence_breach`, `theft_detected`, `beam_crossing`, `low_battery`, `device_offline`, `unusual_activity`, `temperature_alert`, `no_movement`, `animal_missing`.

**Severity to channel routing**

| Severity | Push (FCM) | SMS | Email (SES) | Dashboard |
|----------|:----------:|:---:|:-----------:|:---------:|
| critical | yes | yes | yes | yes |
| high | yes | no | yes | yes |
| medium | yes | no | no | yes |
| low | no | no | no | yes |
| info | no | no | no | yes |

**Dispatchers:** `push_fcm.py`, `sms_africastalking.py`, `email_ses.py`, `webhook.py`, `dashboard_redis.py`. In local development the AWS and Firebase credentials are empty, so external channels do not actually send. The dashboard channel always works.

A cooldown of 300 seconds per device and alert type prevents alert fatigue.

## 2.6 Redis

| Use | Detail |
|-----|--------|
| Alert bus | Channel `alerts:incoming`, consumed by the alert engine |
| Real-time fan-out | The writer and API publish events that the API's WebSocket pushes to browsers and phones |
| Robot events | `robots:` prefixed channels for fleet updates |
| Rate limiting | Counter storage for slowapi |
| Session cache | Short-lived session data |

## 2.7 Shared library

`cloud/shared/livestockguard_common/` is mounted into the API, writer and alert engine. It holds the database models (`db_models.py`), Pydantic models, event definitions, DB session setup, logging and AWS configuration, so those services agree on shapes.

## 2.8 Production target

AWS af-south-1 (Cape Town). ECS Fargate or EKS for containers, RDS PostgreSQL with TimescaleDB, EMQX Cloud or AWS IoT Core for MQTT, CloudFront for the dashboard, Africa's Talking for SMS. See `docs/DEPLOYMENT_SPEC.md` and `docs/AWS_CLOUD9_DEPLOYMENT_PLAN.md`.

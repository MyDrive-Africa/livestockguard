# 8. Technology Choices and Why

This document explains each technology used in LivestockGuard, what job it does here, why it fits that job, what the alternatives were, and what the choice costs.

**A note on how to read it.** The repository has no decision log (no ADRs). The reasons below are reconstructed from the constraints in the design specs, from how each technology is used in the code, and from standard engineering trade-offs. They are an informed explanation, not a quote of what the original team decided. Where a choice is a weak fit or is only partly adopted, the document says so. Versions come from the manifests (`requirements.txt`, `package.json`, `Cargo.toml`).

## 8.1 The constraints that drive every choice

Six facts about the product shape the stack. Each technology below is judged against them.

| # | Constraint | Consequence for the stack |
|---|------------|---------------------------|
| C1 | Telemetry is **time-series** data arriving continuously from many devices | Need a store that handles heavy inserts and time-window queries |
| C2 | Devices are **constrained and often offline** (battery for years, patchy cellular in rural areas) | Compact protocol, small messages, buffering, low-power radios |
| C3 | Location is the core data, so **spatial maths** is everywhere (geofences, distance, interception) | Need spatial types, or fast point-in-polygon code |
| C4 | Users need **live** updates and **alerts that reach them** on a phone | Real-time push path and multi-channel notification |
| C5 | Customers are **cost-sensitive South African farms** | Open-source components, cheap hardware, no per-animal licence fees, a local cloud region |
| C6 | Hardware does not exist yet in volume, so the team must **build and demo without it** | Everything must be simulatable, and the stack must run on a laptop |

## 8.2 Stack at a glance

| Layer | Technology | Version in repo |
|-------|-----------|-----------------|
| Firmware | C11, Zephyr RTOS, nRF Connect SDK, CMake | n/a (source only) |
| Device protocol | Custom binary format over MQTT, CRC-16/CCITT | n/a |
| Broker | EMQX | 5.5 (MQTT 5.0) |
| Database | PostgreSQL + TimescaleDB + PostGIS | PG 16 (`timescaledb-ha:pg16`) |
| Cache and bus | Redis | 7 (alpine) |
| API | Python, FastAPI, Uvicorn | Python 3.12, FastAPI 0.109, Uvicorn 0.27 |
| Data access | SQLAlchemy async, asyncpg, GeoAlchemy2, Shapely | SQLAlchemy 2.0.25, asyncpg 0.29 to 0.30 |
| Validation and auth | Pydantic, python-jose (JWT), passlib and bcrypt, slowapi | Pydantic 2.5, bcrypt 4.0.1 |
| Messaging clients | paho-mqtt, redis-py | 2.1.0 (most services), 1.6.1 (API) |
| Scheduling and maths | APScheduler, NumPy | 3.10.4, 1.26.4 |
| Notifications | firebase-admin (FCM), Africa's Talking, boto3 (SES), httpx | 6.4.0, 1.2.7, 1.34.25 |
| High-throughput path | Rust, Tokio, rumqttc, axum, geo, rstar | Tokio 1.35, geo 0.27, rstar 0.12 |
| Web dashboard | React, TypeScript, Vite, Tailwind | React 18.2, TS 5.3, Vite 5, Tailwind 3.4 |
| Dashboard libraries | MapLibre GL, TanStack Query, Zustand, Recharts, Framer Motion, Axios, React Router | MapLibre 4, Query 5, Zustand 4.5, Recharts 2.10, Framer Motion 11, Router 6 |
| Mobile | React Native, Expo, react-native-maps | RN 0.76.9, Expo 52 |
| Packaging | Docker, Docker Compose | n/a |
| Testing | pytest, cargo test, Playwright | n/a |
| CI | GitHub Actions | `ci.yml`, `e2e-nightly.yml` |
| Cloud target | AWS af-south-1 (SES, Secrets Manager, ECS or EKS, RDS, CloudFront) | n/a |

---

## 8.3 Device layer

### C11 on Zephyr RTOS with the nRF Connect SDK

**Job.** Firmware for the collar (nRF9160) and the ear tag (nRF52840).

**Why it fits.**
- Nordic's chips are built for exactly this: the nRF9160 has an integrated LTE-M / NB-IoT modem and GNSS in one package (answers C2), and the nRF52840 is a very low-power BLE 5 radio.
- Zephyr is the RTOS Nordic's SDK is built on. Using it means vendor drivers, power management and the modem stack come supported.
- C is the language the toolchain, drivers and every vendor example are written in. Memory use is explicit, which matters on devices with tens to hundreds of kilobytes of RAM.
- A hardware abstraction layer (`hal/include/`) keeps the application logic independent of the board, so the same state machine can target other radios (LoRa, satellite) later.

**Alternatives.** Rust embedded (safer but a thin ecosystem for the nRF9160 modem), Arduino or ESP-IDF (cheaper boards but no integrated cellular and GNSS modem on the same level), MicroPython (too heavy for multi-year battery life).

**Trade-off.** C offers no memory-safety help. The team accepts this for ecosystem support. Firmware is source-complete but not yet flashed or field-tested.

### Passive BLE ear tags with a herdsman phone as gateway

**Job.** Whole-herd presence at a fraction of collar cost (C5).

**Why it fits.** A tag is only a beacon: no GPS, no cellular, no SIM. That removes the two largest costs per animal (hardware and a monthly SIM). One phone with one SIM serves the whole herd. Beacon-only tags can run on a coin cell for years (C2).

**Trade-off.** Position accuracy is about 100 m, because an animal's location is taken to be near the gateway that heard it. Tags are only "seen" when the herdsman is within about 70 to 100 m. This is acceptable for counting, theft and breach awareness. It is not acceptable for exact location, which is why collars exist as the other option.

### LTE-M / NB-IoT for collars

**Why.** They are low-power cellular standards designed for IoT: small data, long battery life, better rural reach than ordinary LTE. They avoid building and maintaining a private radio network. LoRaWAN and satellite appear in the design as fallbacks for areas with no cellular.

### Custom binary protocol with CRC-16/CCITT

**Job.** The wire format for collar messages (11-byte header plus 16-byte position records).

**Why it fits.** Cellular IoT is billed and powered by bytes (C2). A 16-byte position record is far smaller than the equivalent JSON, which means less airtime, less battery and a lower data bill. CRC-16/CCITT is cheap to compute on a microcontroller and catches corrupted frames before they reach the database. The firmware encoder, the simulator and the cloud decoder all implement the same layout, so they can be tested against each other.

**Alternatives.** JSON (readable but several times larger), Protocol Buffers or CBOR (smaller than JSON, with schemas, but add a library and a build step on the device).

**Trade-off.** A hand-rolled format has no built-in schema evolution. Changing the layout means careful version handling (the header has a version byte for this). It is also harder for outside developers to inspect.

---

## 8.4 Messaging and infrastructure

### MQTT 5 on EMQX

**Job.** Carries device and robot messages to and from the cloud.

**Why MQTT.** It is the standard IoT publish/subscribe protocol: tiny overhead, designed for unreliable links, with per-message quality of service. The project uses QoS 1 for positions (at least once) and QoS 2 for alerts (exactly once). Topic structure (`lg/dev/{id}/pos`, `lg/robot/{serial}/cmd`) lets services subscribe to exactly what they need with wildcards. It also handles the reverse direction, so the same broker sends commands to robots.

**Why EMQX.** It is open source (C5), supports MQTT 5 and clustering, quotes about 10,000 concurrent connections per node in the spec, and ships with a web console (port 18083) that is useful for debugging. It also exists as a managed service (EMQX Cloud) for production, and AWS IoT Core is the named alternative.

**Alternatives.** HTTP polling (wasteful for battery and bandwidth), CoAP (lighter but a smaller ecosystem), Mosquitto (simple but weaker clustering), Kafka (powerful, but too heavy as a device-facing protocol).

### PostgreSQL 16

**Job.** The system of record for everything: tenants, farms, animals, users, alerts, reports.

**Why it fits.**
- Relational data with real integrity (foreign keys, transactions) suits tenancy, farm ownership and animal lineage.
- It is open source with no licence cost (C5).
- Extensions let it also cover time-series and spatial needs (below), so one database serves three purposes instead of three databases.
- JSONB stores geofence polygons as GeoJSON without a separate document store.

**Alternatives.** MongoDB (flexible, but weaker for relational integrity and joins), MySQL (fewer spatial and time-series options).

### TimescaleDB

**Job.** Makes `positions`, `ble_sightings` and `beam_crossings` into **hypertables**: tables automatically partitioned into time chunks (weekly for positions).

**Why it fits (C1).** Telemetry is append-heavy and almost always queried by time window ("the last 24 hours of this animal"). Partitioning by time keeps inserts fast and window queries cheap as data grows. It adds retention policies (the spec keeps BLE sightings for one year) and compression, and it stays plain SQL, so the same query tools, drivers and skills apply.

**Alternatives.** InfluxDB or similar purpose-built time-series stores (fast, but a second database, a second query language, and no joins to animals and farms), or plain PostgreSQL partitioning (works, but you build and maintain the partition management yourself).

**Trade-off.** It ties the deployment to a TimescaleDB-capable Postgres. The AWS plan uses RDS with the extension, and the spec flags this as something to confirm. The local image logged a notice that the installed TimescaleDB version (2.30.0) is behind the newest (2.32.1), which is harmless in development but worth updating.

### PostGIS

**Job.** Spatial types and functions in the database (C3).

**Why it fits.** Geofences, point-in-polygon tests and distance queries are core to the product. PostGIS is the standard, well-tested implementation, so the team does not hand-roll geometry in SQL. The API also carries GeoAlchemy2 and Shapely for spatial work in Python.

**A candid note.** In the current code, geofence polygons are stored as GeoJSON in a JSONB column and checked in application code (Python in the writer, Rust in the geofence engine), not through PostGIS queries. PostGIS is installed and available but is used lightly today. That is a reasonable starting point and leaves room to push spatial filtering into the database later.

### Redis 7

**Job.** Real-time event bus, alert channel, rate-limit counters, small caches.

**Why it fits (C4).** Pub/sub gives a very low-latency path from "a position was written" to "the browser's WebSocket got it". It is simple to run and operate. The alert engine consumes a single channel (`alerts:incoming`), which keeps detectors decoupled from notification logic: any service that can publish to Redis can raise an alert.

**Alternatives.** RabbitMQ or Kafka for the alert bus (more durable and more features, but heavier to run for this volume), PostgreSQL `LISTEN/NOTIFY` (fewer moving parts but limited fan-out).

**Trade-off.** Redis pub/sub is fire-and-forget. If the alert engine is down when an alert is published, that notification is not replayed (the alert row is still saved in PostgreSQL, so it appears in the dashboard). If guaranteed delivery becomes a requirement, a durable queue is the upgrade.

### Docker and Docker Compose

**Job.** Packages every service and runs the eight-container stack with one command.

**Why it fits (C6).** A new developer or a demo laptop runs the whole backend identically. Health checks let services wait for Postgres and Redis. Compose is simple enough for a small team. The Dockerfiles use `python:3.12-slim`, giving small images with a pinned runtime. For development, source folders are bind-mounted and watched so code edits reload without a rebuild.

**Trade-off.** Compose is not a production orchestrator. The deployment plan names ECS Fargate or EKS for that. On macOS, bind-mount file events do not reach the Linux VM, so the project forces polling (`WATCHFILES_FORCE_POLLING`).

---

## 8.5 Backend services

### Python 3.12

**Why it fits.** It has the strongest ecosystem for the mix here: web APIs, async I/O, MQTT, scheduled jobs, numerical analysis and every cloud and notification SDK (boto3, firebase-admin, Africa's Talking). Fast iteration matters for a product still finding its shape. The same language runs the API, the writer, the analytics and the simulators, so engineers move between them easily and share code through `livestockguard_common`.

**Trade-off.** Python is slower than compiled languages per message, which is exactly why the Rust ingestion path was written for later scale. Separately, the local simulator virtual environment runs Python 3.9 while the containers use 3.12. It works today, but it is a version gap worth closing.

### FastAPI and Uvicorn

**Job.** The REST and WebSocket API.

**Why it fits.**
- Async by design, which matches a workload dominated by waiting on the database, Redis and MQTT.
- Pydantic models give request validation and response shapes with almost no extra code, and they double as documentation.
- It generates the OpenAPI schema and the Swagger UI at `/docs` automatically. That gives the mobile and dashboard teams a live, accurate contract and is a strong demo asset.
- Native WebSocket support for the live feed.
- Dependency injection (`Depends`) keeps authentication, database sessions and rate limiting consistent across 86 endpoints.

**Alternatives.** Django REST Framework (batteries included, but sync-first and heavier), Flask (simpler, but needs extensions for async, validation and docs), Node with Express or NestJS (good, but would split the language from the analytics and simulator code).

### SQLAlchemy 2.0 (async) with asyncpg

**Why it fits.** SQLAlchemy 2.0's async style is the current standard for typed models and composable queries. asyncpg is among the fastest PostgreSQL drivers for Python and is required for non-blocking access. Together they keep the API from stalling on database calls. The mapped models live in the shared library, so the API, writer and alert engine agree on table shapes.

**Trade-off.** The MQTT writer uses asyncpg directly (raw SQL, no ORM). That is deliberate for speed on the hot insert path, at the cost of having table knowledge in two places.

### Pydantic 2

**Why.** Validation at the trust boundary (every request) is a security and correctness requirement. Pydantic 2 is fast and integrates natively with FastAPI. The `[email]` extra validates email addresses.

### JWT (python-jose), bcrypt (passlib), slowapi

| Piece | Job | Why |
|-------|-----|-----|
| JWT access and refresh tokens | Stateless authentication | The API can scale horizontally with no server-side session lookup. Short-lived access tokens limit damage if one leaks, and refresh tokens avoid constant logins. The token carries user, organisation and role for access checks. |
| bcrypt | Password hashing | Deliberately slow and salted, which resists brute force. It is the long-standing default for password storage. |
| slowapi on Redis | Rate limiting | Protects login and ingestion endpoints from abuse. Redis keeps counts shared across API instances. |

**Trade-off.** Stateless JWTs cannot be revoked instantly before expiry unless a deny-list is added. The code has a logout endpoint, and the short access lifetime reduces exposure.

### paho-mqtt

**Why.** The reference Python MQTT client, reliable and widely used. The writer, orchestrator and simulators use version 2.1.0.

**A consistency issue.** The API gateway still pins paho-mqtt 1.6.1 while the rest use 2.1.0. The 2.x line changed its callback API, so mixing versions is a maintenance risk. Aligning them is a small clean-up.

### APScheduler and NumPy (analytics engine)

**Job.** Run baseline, anomaly, suggestion, missing-animal and report jobs on schedules, and compute statistics.

**Why it fits.** APScheduler gives cron-style and interval schedules inside the service process, which is enough for five periodic jobs and needs no separate scheduler infrastructure. NumPy provides the numerical routines (means, standard deviations, z-scores) used to compare today's behaviour with a learned baseline.

**Alternatives.** Celery with a broker or Airflow (powerful, but heavy for five jobs), database cron (hard to test and version).

**Trade-off.** An in-process scheduler runs once per container. Running several replicas would run each job several times unless a lock is added.

### The statistical approach to anomalies

Baselines use per-animal averages and a z-score threshold (default -2.0) rather than machine-learning models. This is a deliberate fit to the data volume: a farm has tens of animals and days of history, which is too little for training a robust model, and a z-score is explainable to a farmer ("this cow moved far less than her usual"). It is also cheap to run and easy to tune through environment variables.

### Greedy assignment for the robot fleet

The assigner picks the cheapest eligible robot for each target in priority order. For a fleet of four robots this is simple, fast, easy to reason about and easy to test as pure functions. A global optimiser (for example the Hungarian algorithm) would give better assignments only for much larger fleets. The code documents this as a deliberate scale choice.

### Pure-function core for containment, planning, assignment

The geometry and planning modules have no database or network dependencies. That makes them unit-testable in milliseconds and safe to reason about, which matters for logic that will eventually move physical robots.

### Rust (ingestion and geofence engine)

**Job (planned).** `ingestion` decodes binary MQTT messages and routes them at a target of 5,000 messages per second. `geofence_engine` tests positions against many geofences using an R-tree index (`rstar`) with the `geo` crate for point-in-polygon.

**Why it fits.** Rust gives C-like speed with memory safety, no garbage-collector pauses, and Tokio's async runtime for many concurrent connections. An R-tree turns "which of N geofences contains this point" from a linear scan into a logarithmic lookup, which matters as fences multiply.

**Honest status.** These services exist and have tests, but they are **not in the Docker Compose stack**. The Python writer does decoding and geofence checks today. The Rust code is a scale path, adopted when message volume justifies it. Cargo is not even installed on the development machine used for this run. Treat Rust as a prepared option, not a running component.

### Notification providers

| Provider | Use | Why |
|----------|-----|-----|
| Amazon SES | Email | Cheap, scalable, and SES is available in the Cape Town region (af-south-1) used for data residency. |
| Firebase Cloud Messaging | Push to iOS and Android | The standard cross-platform push service, free at this scale. |
| Africa's Talking | SMS | An African provider with South African numbers and local pricing, which is cheaper and more reliable for local delivery than a global provider. |
| Webhooks | Integrations | Lets customers connect their own systems with plain HTTP. |

The **dispatcher plugin pattern** (one class per channel) means adding a channel does not touch the routing logic.

---

## 8.6 Web dashboard

### React 18 with TypeScript

**Why.** A component model suits a dashboard of many independent panels (map, tables, charts, alert feed). React has the largest ecosystem and hiring pool. TypeScript catches shape errors between the API and the UI at build time. The project runs it in strict mode and avoids `any`, which is the right setting when the UI consumes 86 endpoints.

### Vite 5

**Why.** Near-instant dev-server start and hot module replacement, plus an optimised production build. It is the current standard replacement for older bundlers such as Create React App and is far quicker in daily use.

### TailwindCSS 3.4

**Why.** Utility classes keep styling next to the markup and avoid a growing hand-written stylesheet. Class-based dark mode (`darkMode: 'class'`) suits a monitoring tool that people watch for long periods and sometimes at night.

### MapLibre GL JS 4

**Why it fits (C3, C5).** Maps are the product's main screen. MapLibre is the open-source fork of Mapbox GL after Mapbox's licence change, so it has **no per-map-load fee or access token requirement**, which matters for a cost-sensitive product. It renders vector tiles on the GPU, handles thousands of markers smoothly and supports custom layers such as geofence polygons and movement trails. The project switches between street, satellite, terrain and dark tiles.

**Alternatives.** Google Maps or Mapbox (polished but usage-priced), Leaflet (simple but raster-focused and weaker with many moving markers).

### TanStack Query 5

**Why.** Server data (animals, alerts, insights) has caching, refetching, loading and error states that are tedious and error-prone to hand-build. Query handles all of that and keeps server state separate from UI state.

### Zustand 4.5

**Why.** Small client-side state (auth tokens, map view, theme, live WebSocket data) needs a store but not a heavyweight one. Zustand is a few lines per store, has no boilerplate, and avoids the context re-render problems of using React Context for frequently changing data such as live positions.

### Recharts and Framer Motion

Recharts composes standard charts (area, line, bar, donut) as React components with little code. Framer Motion supplies page transitions and animated counters, which add polish to a product that is also a sales demo.

### Axios and React Router 6

Axios gives interceptors. The dashboard's API client (`src/api/client.ts`) registers a request interceptor and a response interceptor, which keeps token handling and error handling in one place. React Router 6 handles routing.

---

## 8.7 Mobile app

### React Native 0.76 with Expo 52

**Job.** One codebase for iOS, Android and web.

**Why it fits (C5).** A small team cannot afford separate Swift, Kotlin and web apps. React Native shares logic and most UI across all three, and shares the language and the API client style with the web dashboard. Expo supplies the build tooling, dependency compatibility and the web target (React Native Web), which is why the same app also runs at `localhost:8082` in a browser for quick demos.

**Why a development build and not Expo Go.** The app declares Bluetooth and background-location permissions in `app.json` (iOS background modes `bluetooth-central` and `location`, Android fine, coarse and background location). Herdsman mode needs these, and they go beyond what Expo Go bundles, so the app ships native `ios/` and `android/` projects built as a development client.

**Trade-offs, seen in practice.**
- Native builds depend on the platform toolchains. On the test machine, the iOS build failed until the Podfile forced a minimum deployment target, and `expo run:ios` could not run because `Simulator.app` was missing from the Xcode install. These are environment issues rather than framework flaws, but they show the cost of native tooling.
- BLE scanning in the background is more constrained on iOS than Android, which is a known platform limit rather than a library choice.

**Alternatives.** Flutter (strong, but a new language and no sharing with the web dashboard), native Swift and Kotlin (best platform access, double the work), a progressive web app (cannot do reliable BLE scanning or background location).

### react-native-maps and AsyncStorage

`react-native-maps` uses the platform map engines. AsyncStorage persists the selected farm and login state. The offline buffer (`offlineBuffer.ts`, `offlineSync.ts`) also keeps sightings in AsyncStorage as a serialised list, trimmed to a size limit, until the network returns. This answers the offline-first requirement (C2) for the phone gateway. Some design documents describe this buffer as SQLite, but the code uses AsyncStorage. AsyncStorage is simpler, but it is a key-value store, so a very large backlog would be better served by SQLite.

---

## 8.8 Quality, delivery and cloud

### pytest, cargo test, Playwright

Each layer is tested with its native tool: pytest with in-memory SQLite for fast API tests that need no Docker, `cargo test` inline for Rust, and Playwright for end-to-end browser tests of login, map, animals, alerts and geofences. A nightly end-to-end workflow also exists.

**Trade-off.** In-memory SQLite is fast but does not exercise PostgreSQL-specific features such as TimescaleDB and PostGIS, so database-specific behaviour is covered by the integration and end-to-end suites instead.

### GitHub Actions

Runs the API, alert, writer, Rust and dashboard jobs on pushes and pull requests to `main`, with a single `ci-pass` gate job that all must satisfy. It sits next to the code and has no server to maintain.

### AWS af-south-1 (Cape Town)

**Why.** Data residency and latency for South African users, and it supports POPIA (the South African data-protection law) compliance. SES, Secrets Manager and Parameter Store handle email and configuration. The repository includes scripts for IAM, secrets and a Cloud9 bootstrap (`cloud/aws/`). The named runtime targets are ECS Fargate or EKS, RDS for PostgreSQL, EMQX Cloud or AWS IoT Core, and CloudFront for the dashboard.

**Open item.** The deployment plans say "RDS PostgreSQL + TimescaleDB" (`AWS_CLOUD9_DEPLOYMENT_PLAN.md` task list, `DEPLOYMENT_SPEC.md`). To my knowledge, standard Amazon RDS for PostgreSQL does not offer the TimescaleDB extension. That claim comes from general knowledge, not from this repository, so confirm it against current AWS documentation before committing to the plan. If it is true, the options are self-managed PostgreSQL on EC2 or Timescale's managed cloud. Separately, `DEPLOYMENT_SPEC.md` names PostgreSQL 15 while the local stack runs 16.

### Simulators in Python

**Why (C6).** Python makes it quick to model farms, herdsman schedules, RSSI signal falloff and robot movement, and the simulators reuse the same binary encoder logic as the firmware. Seeds make runs repeatable. This is what lets the whole platform be demonstrated before any hardware exists.

---

## 8.9 How the choices reinforce each other

| Decision | Reinforced by |
|----------|---------------|
| One database for relational, time-series and spatial data | PostgreSQL plus TimescaleDB plus PostGIS means one backup, one query language, one thing to operate |
| One language for services and simulators | Python across API, writer, analytics, orchestrator and simulators shares models and encoders |
| One language across web and mobile | TypeScript with React and React Native shares patterns and API client design |
| One alert path | Every detector publishes to `alerts:incoming`, so adding a detector never touches notification code |
| Open-source defaults | EMQX, PostgreSQL, Redis, MapLibre and FastAPI have no licence fees, in line with the cost-sensitive customer base |
| Contract through OpenAPI | FastAPI's generated schema keeps the dashboard, mobile app and simulators aligned |

## 8.10 Known weaknesses and recommended follow-ups

Listed so the document does not oversell the stack.

| Item | Why it matters | Suggested action |
|------|----------------|------------------|
| `paho-mqtt` 1.6.1 in the API versus 2.1.0 elsewhere | Different callback APIs, risk when sharing code | Align on 2.1.0 |
| Simulator venv on Python 3.9, containers on 3.12 | Version drift, possible subtle differences | Rebuild the venv on 3.12 |
| Rust services not in the stack | Scale claim (5,000 messages per second) is untested in the running system | Add to Compose when load requires, with a benchmark |
| PostGIS installed but lightly used | Spatial logic lives in application code | Decide whether to move geofence checks into the database |
| Redis pub/sub is not durable | A missed alert is not replayed | Move to Redis Streams or a queue if guaranteed delivery is needed |
| In-process scheduler | Replicas would duplicate jobs | Add a distributed lock before scaling analytics out |
| TimescaleDB image behind latest | Missing fixes and features | Update the image tag |
| Default dev secrets (`JWT_SECRET`, demo passwords) | Unsafe outside development | Replace through Secrets Manager before any deployment |
| RDS plus TimescaleDB, and PostgreSQL 15 versus 16 | The plan may not be deployable as written, and versions differ between docs and local stack | Verify extension support and align the version |
| Offline buffer is AsyncStorage, docs say SQLite | Large backlogs may outgrow a key-value store | Align the docs, or move to SQLite if long outages are expected |

# 7. Presentation Outline

A slide-by-slide story for a 20 to 30 minute talk, plus a live-demo script. Each slide lists the point to make and the document to pull detail from.

## 7.1 Slide plan

| # | Slide | Key message | Source |
|---|-------|-------------|--------|
| 1 | Title | LivestockGuard: know where every animal is, and act when something is wrong | none |
| 2 | The problem | Theft, broken fences, animals that go unnoticed for days. Collars on every animal are too expensive | [01 section 1.1](01-system-overview.md) |
| 3 | The idea | Three detection methods and one action method on one platform | [01 section 1.2](01-system-overview.md) |
| 4 | Cost comparison | 50 cattle: about R100,000 with collars versus about R4,000 with BLE tags and a gateway (design-spec figures) | `docs/SYSTEM_OVERVIEW.md` |
| 5 | Architecture | Four layers: devices, infrastructure, cloud services, interfaces | [01 section 1.3](01-system-overview.md) |
| 6 | Data flow | Collar to alert in seconds; tag to map via the herdsman's phone | [01 section 1.4](01-system-overview.md) |
| 7 | Alerts that reach people | Severity decides the channel: critical gets push, SMS, email and dashboard | [02 section 2.5](02-backend-services.md) |
| 8 | Intelligence layer | Learns normal behaviour, flags the abnormal, writes daily reports | [02 section 2.3](02-backend-services.md) |
| 9 | Robotic herdsman | Detect a stray, plan an intercept point, send the cheapest robot | [02 section 2.4](02-backend-services.md) |
| 10 | Interfaces | One web dashboard, one mobile codebase on iOS, Android and web, role-aware | [04](04-frontends.md) |
| 11 | Built for the field | Offline buffers, adaptive collars, farm-level access control | [01 section 1.7](01-system-overview.md) |
| 12 | Live demo | See 7.2 | [06](06-run-and-operate.md) |
| 13 | Scale and cost path | Rust ingestion and geofence engine for volume, AWS Cape Town for deployment | [02 section 2.8](02-backend-services.md) |
| 14 | Status and next steps | What runs today versus what is planned | 7.3 |
| 15 | Questions | none | none |

## 7.2 Live demo script (about 8 minutes)

Before the room fills: complete Steps 1 to 7 of [06](06-run-and-operate.md) and confirm `curl localhost:8000/health` is healthy.

| Min | Do | Say | Expect |
|-----|----|-----|--------|
| 0 | Open the dashboard, sign in as `africa.mydrive@gmail.com` | Three farms, 65 animals, three tracking methods | Map with animal markers |
| 1 | Use the farm picker to switch to Boschhoek | GPS collars report their own position every 10 seconds | Five markers moving |
| 2 | Switch to Loch Vaal. Click **Find Herdsman** | Cattle have cheap tags. The herdsman's phone is the gateway | Map flies to the herdsman, labels distant cows |
| 3 | Open Alerts | Everything lands in one feed with a severity | Beam crossing alerts at critical, high and medium |
| 4 | Open the Gateway page | Gateway status, tag registry, patrols | Herd count and sessions |
| 5 | Open Analytics, then Insights | The system learns normal behaviour and writes reports | Charts, anomalies, suggestions |
| 6 | Show the mobile app (iOS and Android) | Same data on the phone, role-aware tabs | Login, farm picker, map |
| 7 | Open the dashboard Map for Loch Vaal while the breach plays | One animal leaves the boundary and a robot is dispatched | Breach alert, robot telemetry |
| 8 | Show Swagger at `:8000/docs` | Everything is an open, versioned API | 86 endpoints |

**Timing note.** The Loch Vaal breach happens at about simulated 11:00, around 12 real minutes after the simulator starts (at 20x). Start the simulator ahead of time and note when the breach is due. If it has already passed, the looping simulator will reach it again on its next day. For a guaranteed on-demand event, run `make simulate-day-breach` (360x speed) or `make demo-robots` immediately before that segment.

## 7.3 What is real and what is planned

| Area | Today | Planned or specified only |
|------|-------|--------------------------|
| Cloud backend | Eight containers, 86 endpoints, 14 migrations, working end to end with simulators | Production AWS deployment |
| Dashboard and mobile | All pages and screens above run against live data | Store releases |
| Detection | GPS, BLE gateway, beam sensors, missing-animal, anomalies, geofence and theft rules | Fixed BLE gateways at water points |
| Herding | Orchestrator, planner, assigner and robot simulator working | Real robots and drone integration (`docs/HARDWARE_AND_DRONE_SPEC.md`) |
| Notifications | Dashboard channel works locally | Push, SMS and email need real FCM, Africa's Talking and SES credentials |
| High-volume ingestion | Python writer handles current load | Rust `ingestion` and `geofence_engine` exist but are not in the stack |
| Firmware | Source and protocol written, matches the cloud decoder | Flashing and field trials |

Be explicit with an audience that the field hardware is simulated in the demo.

## 7.4 Likely questions and honest answers

| Question | Answer |
|----------|--------|
| How accurate is BLE tracking? | About 100 m. It places an animal near the herdsman, which is enough for counting, theft and breach awareness, not for exact location. |
| What if the herdsman's phone dies? | Gateway-offline alerts fire after an hour with no reports. Multiple gateways per farm and fixed gateways are planned mitigations. |
| What if there is no signal? | Collars buffer positions and phones buffer sightings, then flush on reconnect. |
| Can the robots hurt animals? | Robots receive intent only and decide locally how to move. Commands expire after 60 seconds and `stop-all` exists. Real-robot safety is not yet validated, since robots are simulated today. |
| How does it scale? | Time-series tables are partitioned. The Rust ingestion path is built for about 5,000 messages per second but is not deployed yet. |
| Who can see what? | Role-based access with per-farm assignments. Herdsmen are locked to one farm. |
| What does it cost to run? | Not yet measured. The per-animal hardware comparison in slide 4 comes from the design spec. |

## 7.5 Further reading

Per-area design specs in `docs/`: `SYSTEM_OVERVIEW`, `CLOUD_BACKEND_SPEC`, `DASHBOARD_SPEC`, `MOBILE_APP_SPEC`, `HERDSMAN_GATEWAY_SPEC`, `FIRMWARE_SPEC`, `CONNECTIVITY_SPEC`, `ANALYTICS_INTELLIGENCE_SPEC`, `BEAM_SENSOR_PERIMETER_SPEC`, `ROBOTIC_HERDSMAN_SPEC`, `SIMULATION_GUIDE`, `DEPLOYMENT_SPEC`, `IMPROVEMENT_ROADMAP`.

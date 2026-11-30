# LivestockGuard: System Guide

This guide explains the whole platform: what it does, how the parts fit together, how data moves, and how to run and demo it. It is written for two audiences: people who need to **understand** the system and people who need to **present** it.

The older files in `docs/` (`*_SPEC.md`) are the detailed per-area design specs. This guide sits above them and links to them where they go deeper.

## Reading order

| # | Document | Read it to learn | Audience |
|---|----------|------------------|----------|
| 1 | [System overview](01-system-overview.md) | The problem, the four layers, the three tracking approaches, end-to-end data flows | Everyone |
| 2 | [Backend services](02-backend-services.md) | What each cloud service does, MQTT topics, Redis channels, alert routing, the herding brain | Engineers |
| 3 | [Data model and API](03-data-model-and-api.md) | Database tables, time-series design, all REST endpoints, auth and roles | Engineers |
| 4 | [Frontends](04-frontends.md) | Web dashboard pages, mobile app screens, state and real-time updates | Engineers, product |
| 5 | [Devices and simulators](05-devices-and-simulators.md) | Collars, ear tags, beams, robots, firmware, and every simulator scenario | Everyone |
| 6 | [Run and operate](06-run-and-operate.md) | Every step to start the full system, ports, logins, troubleshooting | Operators, demo hosts |
| 7 | [Presentation outline](07-presentation-outline.md) | A slide-by-slide story and a live-demo script | Presenters |
| 8 | [Technology choices](08-technology-choices.md) | Every technology used, why it fits, the alternatives, the trade-offs and known weak spots | Engineers, reviewers, technical audiences |
| 9 | [Web dashboard walkthrough](09-web-dashboard-walkthrough.md) | Every dashboard page and feature, step by step, with the API calls behind each | Farmers, product, support |
| 10 | [Mobile app walkthrough](10-mobile-app-walkthrough.md) | Every mobile screen and feature, step by step, plus herdsman mode and platform differences | Farmers, product, support |

## The system in one paragraph

LivestockGuard tracks cattle on South African farms. Animals carry either a **GPS collar** (cellular, about R800) or a **BLE ear tag** (passive, about R50) that a herdsman's phone detects. Fixed **beam sensors** guard the farm perimeter, and a fleet of **herding robots** can be sent to push strays back inside a boundary. Everything flows into a cloud backend (FastAPI, MQTT, PostgreSQL with TimescaleDB, Redis). A rules and analytics layer turns the raw data into alerts (theft, breach, missing animal) and insights (anomalies, daily reports). Farmers see it all on a web dashboard and a mobile app.

## Conventions used in these documents

- **Verified** statements come from reading the code or from running the system.
- Where a number comes from a design spec rather than running code (for example hardware prices or battery life), the text says so.
- All coordinates are decimal degrees (latitude, longitude). Distances are metres.
- Times in reports are South African Standard Time (SAST).

# 3. Data Model and API

## 3.1 Database

PostgreSQL 16 with three extensions: **TimescaleDB** (time-series), **PostGIS** (spatial) and the standard relational engine. Database `livestockguard`, user `livestockguard`.

Migrations live in `cloud/migrations/versions/` and are applied in filename order. The Postgres container also mounts that folder as its init directory, and `scripts/run-all.sh` re-applies every file on start (they are written to be re-runnable, and failures on already-applied files are tolerated).

| # | File | Adds |
|---|------|------|
| 001 | `initial_schema` | Organisations, farms, users, animals, devices, positions (hypertable), geofences, alerts |
| 002 | `geofence_geometry_nullable` | Draft geofences without geometry |
| 003 | `animal_inventory_fields` | Gender, colour, weight, date of birth, acquired date |
| 004 | `farm_location_details` | Province, district, latitude, longitude, area in hectares |
| 005 | `notification_preferences` | Per-user channel preferences |
| 006 | `activity_classification` | Activity states: grazing, walking, resting, running |
| 007 | `herdsman_gateway` | `gateway_devices`, `ble_ear_tags`, `ble_sightings` (hypertable), `herdsman_sessions` |
| 008 | `geofence_breach_severity` | Severity levels on alerts |
| 009 | `farm_schedule_config` | Kraal open and close times, feed times |
| 010 | `analytics_intelligence` | Baselines, anomalies, suggestions, reports |
| 010b | `user_farm_assignments` | Role-based farm access |
| 011 | `ble_estimated_position` | Per-animal estimated position from BLE sightings, plus the `animal_last_seen` materialised view |
| 012 | `beam_sensors` | `beam_sensors`, `beam_crossings` (hypertable) |
| 013 | `herding_robots` | `herding_robots`, `herding_jobs`, `robot_telemetry` |

## 3.2 Tables by domain

```mermaid
erDiagram
  organisations ||--o{ farms : owns
  organisations ||--o{ users : employs
  users ||--o{ user_farm_assignments : assigned
  farms ||--o{ user_farm_assignments : grants
  farms ||--o{ animals : holds
  farms ||--o{ geofences : defines
  farms ||--o{ gateway_devices : operates
  farms ||--o{ beam_sensors : guards
  farms ||--o{ herding_robots : fields
  animals ||--o| devices : wears
  animals ||--o| ble_ear_tags : wears
  devices ||--o{ positions : reports
  ble_ear_tags ||--o{ ble_sightings : detected_as
  gateway_devices ||--o{ ble_sightings : records
  gateway_devices ||--o{ herdsman_sessions : runs
  beam_sensors ||--o{ beam_crossings : logs
  herding_robots ||--o{ robot_telemetry : streams
  herding_robots ||--o{ herding_jobs : performs
  animals ||--o{ behaviour_baselines : has
  animals ||--o{ anomalies : triggers
  anomalies ||--o{ suggestions : produces
  farms ||--o{ intelligence_reports : summarised_in
```

| Domain | Tables |
|--------|--------|
| Tenancy and access | `organisations`, `users`, `user_farm_assignments`, `notification_preferences` |
| Farm and stock | `farms`, `farm_schedule`, `animals`, `devices`, `geofences` |
| GPS tracking | `positions` (hypertable), `activity_records` |
| BLE tracking | `gateway_devices`, `ble_ear_tags`, `ble_sightings` (hypertable), `herdsman_sessions`, view `animal_last_seen` |
| Perimeter | `beam_sensors`, `beam_crossings` (hypertable) |
| Robots | `herding_robots`, `herding_jobs`, `robot_telemetry` |
| Alerts | `alerts` |
| Intelligence | `behaviour_baselines`, `anomalies`, `suggestions`, `intelligence_reports` |

## 3.3 Time-series design

`positions`, `ble_sightings` and `beam_crossings` are TimescaleDB **hypertables**, automatically partitioned by time (weekly chunks for positions). This keeps inserts fast and recent-window queries cheap even with millions of rows. `ble_sightings` carries a one-year retention policy. Geofence polygons are stored as GeoJSON in a JSONB column.

## 3.4 REST endpoints

Base path `/api/v1`. Interactive docs at `http://localhost:8000/docs`. There are 86 endpoints plus the WebSocket.

| Router | Prefix | Endpoints |
|--------|--------|-----------|
| **auth** | `/auth` | `POST /login`, `POST /register`, `POST /refresh`, `POST /logout` |
| **farms** | `/farms` | `GET /`, `GET /{id}`, `POST /`, `GET /{id}/schedule`, `PUT /{id}/schedule` |
| **animals** | `/animals` | `GET /`, `GET /{id}`, `POST /`, `PATCH /{id}`, `POST /{id}/deceased`, `POST /{id}/transfer`, `POST /{id}/newborn`, `GET /{id}/history`, `GET /{id}/offspring`, `POST /import/csv` |
| **devices** | `/devices` | `GET /`, `GET /{id}`, `GET /{id}/positions`, `POST /{id}/command` |
| **geofences** | `/geofences` | `GET /`, `POST /`, `GET /{id}`, `PUT /{id}`, `PATCH /{id}`, `DELETE /{id}`, `POST /test-point` |
| **alerts** | `/alerts` | `GET /`, `PUT /{id}/acknowledge`, `PUT /{id}/resolve` |
| **analytics** | `/analytics` | `GET /heatmap`, `/activity`, `/distance`, `/compliance`, `/activity/classify/{animal_id}` |
| **insights** | `/insights` | `GET /dashboard`, `/anomalies`, `/suggestions`, `/reports`, `/reports/latest`, `/reports/{id}`, `/baselines`; `PUT` acknowledge or dismiss anomalies, accept or dismiss suggestions |
| **notifications** | `/notifications` | `GET /`, `POST /`, `PUT /{id}`, `DELETE /{id}` |
| **gateway** | `/gateway` | `POST /batch`, `POST /register`, `POST /tags`, `GET /tags`, `GET /status/{serial}`, `GET /`, `PATCH /{id}`, `POST /sessions/start`, `POST /sessions/{id}/end`, `GET /herd-count/{farm_id}` |
| **beam** | `/beam` | `POST /register`, `GET /`, `GET /{serial}`, `POST /event` |
| **robots** | `/robots` | `POST /register`, `GET /`, `GET /{serial}`, `GET /{serial}/telemetry`, `POST /{serial}/command`, `GET /herding/jobs`, `GET /herding/status`, `POST /herding/stop-all` |
| **users** | `/users` | `GET /`, `POST /`, `PATCH /{id}`, `POST /{id}/password`, `DELETE /{id}` |
| **assignments** | `/assignments` | `GET /me/farms`, `GET /farms/{id}/assignments`, `POST /farms/{id}/assignments`, `DELETE /farms/{id}/assignments/{user_id}` |
| **system** | `/system` | `GET /status`, `GET /simulation-status` |
| **websocket** | `/ws` | Live feed of positions, alerts, device changes |
| **health** | `/health` | Liveness check |

## 3.5 Authentication and access

1. `POST /auth/login` with email and password. The server checks the bcrypt hash and returns a short-lived **access token** and a long-lived **refresh token** (JWT).
2. The client sends `Authorization: Bearer <access_token>`. The token carries user ID, organisation ID and role.
3. `POST /auth/refresh` trades the refresh token for a new access token.
4. On a `401` the mobile app returns to the login screen. (During testing, a `401 Failed to load farms` message before sign-in is expected.)
5. **Farm scoping.** `admin` and `owner` see every farm in their organisation. Every other role sees only farms listed in `user_farm_assignments`. `GET /assignments/me/farms` returns the caller's farms and feeds the farm picker in both apps.

Web clients store tokens in local storage. The mobile app uses secure storage.

## 3.6 Response shape

Responses follow an envelope of the form `{"data": ..., "meta": {...}}`, with `HTTPException` status codes for errors. Request and response bodies are Pydantic models.

## 3.7 Demo credentials

| Email | Password | Role | Farms |
|-------|----------|------|-------|
| `africa.mydrive@gmail.com` | `demo123` | owner | All three |
| `lochvaal@livestockguard.co.za` | `demo123` | owner | Loch Vaal |
| `sibanyoni@livestockguard.co.za` | `demo123` | owner | Sibanyoni |

These are seeded development accounts. Change them and the `JWT_SECRET` before any real deployment.

## 3.8 Seed data

`scripts/seed_data.sql` loads the three farms, 65 animals, geofences, gateway devices and BLE tags. `scripts/seed_robots.sql` adds the two robot fleets and their boundaries: Loch Vaal (four robots `ROBO-LV-01` to `-04`, 200 m circle) and Sibanyoni (four robots `ROBO-SI-01` to `-04`, 400 m circle).

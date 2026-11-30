# 6. Run and Operate

This document lists every step to bring up the whole system: backend, dashboard, mobile web, native iOS and Android apps, and all simulators. It also records the problems met on a real run and their fixes.

## 6.1 Ports and URLs

| Service | URL or address |
|---------|----------------|
| Web dashboard | http://localhost:5173 |
| Mobile app (web) | http://localhost:8082 |
| Metro bundler (native apps) | http://localhost:8081 |
| API Swagger | http://localhost:8000/docs |
| API health | http://localhost:8000/health |
| EMQX console | http://localhost:18083 (admin / public) |
| PostgreSQL | localhost:5432 (`livestockguard` / `livestockguard_dev`) |
| Redis | localhost:6379 |
| MQTT broker | localhost:1883 |

Demo login: `africa.mydrive@gmail.com` / `demo123`.

## 6.2 Prerequisites

| Tool | Needed for | Check |
|------|-----------|-------|
| Docker runtime (Colima or Docker Desktop) | Backend | `docker info` |
| Node 20 and npm | Dashboard, mobile | `node -v` |
| Python 3.12 (or the existing simulator venv) | Simulators | `tools/simulator/.venv/bin/python --version` |
| Xcode, CocoaPods | Native iOS | `xcodebuild -version`, `pod --version` |
| JDK 17, Android SDK, an AVD | Native Android | `adb`, `emulator -list-avds` |

First-time setup on a fresh machine: `make setup` (backend) and `make setup-frontend` (dashboard and mobile; `--web` skips native tooling). Create `cloud/.env` from `cloud/.env.example`. The Compose file has dev defaults, so the file is optional for local work.

## 6.3 Start everything: step by step

Run all commands from the repository root. Long-running commands should run in their own terminal tab or in the background with input detached (see 6.6).

### Step 1. Start the Docker runtime

```bash
colima start --cpu 4 --memory 6      # skip if using Docker Desktop
docker info                          # must succeed
```

### Step 2. Start the backend, dashboard, mobile web and three farm simulators

```bash
bash scripts/run-all.sh --breach < /dev/null
```

`run-all.sh` performs ten steps and logs each to `logs/`:

1. Check the Docker daemon (starts Colima or Docker Desktop if needed).
2. `docker compose up -d --build` for the eight containers.
3. Wait for PostgreSQL and Redis to be healthy.
4. Apply every migration in `cloud/migrations/versions/`.
5. Seed three farms, 65 animals, geofences, gateways, BLE tags and the robot fleets.
6. Check API health on `:8000`.
7. Start the Boschhoek GPS simulator.
8. Start the Sibanyoni BLE simulator.
9. Start the Loch Vaal BLE simulator (breach scenario).
10. Start the Vite dashboard on `:5173`, then Expo web on `:8082`.

Options: `--normal`, `--theft`, `--breach` (scenario for Loch Vaal), `--no-mobile`, `--no-sim`. Startup took about 50 to 230 seconds on test runs, depending on whether images were cached.

Note that `run-all.sh` simulators are one-shot. The Loch Vaal and Sibanyoni days end after one pass. To keep data flowing for a long demo, start looping versions (Step 4).

### Step 3. Start Metro for the native apps

```bash
cd mobile
npx expo start --dev-client --port 8081 < /dev/null
```

### Step 4. Start the extra simulators

```bash
cd tools/simulator
.venv/bin/python simulator.py --farm boschhoek --animals 5 --interval 10 --duration 86400 &
.venv/bin/python gateway_daily_sim.py --speed 20 --scan-interval 8 --report-interval 20 --scenario breach --loop &
.venv/bin/python sibanyoni_daily_sim.py --speed 20 --loop &
.venv/bin/python robot_simulator.py --farm lochvaal --robots 4 --cattle 10 --scenario breach --seed 42 &
.venv/bin/python beam_simulator.py --farm sibanyoni --beams 5 --scenario theft &
.venv/bin/python lostcow_sim.py --cow LV-010 --outcome found &
```

The robots must already be seeded (`run-all.sh` does this, or run `make seed-robots`).

### Step 5. Start the native iOS app

```bash
xcrun simctl boot 5A4FEB59-38C9-4206-BFA7-9B816D4D4810        # iPhone 17 Pro
# first time, or after native changes:
cd mobile/ios && pod install
xcodebuild -workspace LivestockGuard.xcworkspace -scheme LivestockGuard \
  -configuration Debug -sdk iphonesimulator \
  -destination 'platform=iOS Simulator,id=5A4FEB59-38C9-4206-BFA7-9B816D4D4810' \
  -derivedDataPath build CODE_SIGNING_ALLOWED=NO
# install and launch:
xcrun simctl install 5A4FEB59-38C9-4206-BFA7-9B816D4D4810 build/Build/Products/Debug-iphonesimulator/LivestockGuard.app
xcrun simctl launch  5A4FEB59-38C9-4206-BFA7-9B816D4D4810 co.za.livestockguard.app
```

Simulator device IDs differ per machine. List yours with `xcrun simctl list devices`. If `Simulator.app` is present, `make mobile-ios` (`npx expo run:ios`) does the same in one step.

### Step 6. Start the native Android app

```bash
$ANDROID_HOME/emulator/emulator -avd Pixel_7_API_34 -no-snapshot-load &
adb wait-for-device
export ANDROID_HOME=$HOME/Library/Android/sdk
export JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home
cd mobile && npx expo run:android          # first build; later: adb reverse + launch
```

On later runs the APK is already installed. Forward Metro and open the dev client:

```bash
adb reverse tcp:8081 tcp:8081
adb shell am start -a android.intent.action.VIEW \
  -d "co.za.livestockguard.app://expo-development-client/?url=http%3A%2F%2Flocalhost%3A8081"
```

### Step 7. Verify

```bash
curl -s http://localhost:8000/health                   # {"status":"healthy",...}
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5173   # 200
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8082   # 200
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8081/status   # 200
cd cloud && docker compose ps                           # eight containers running
make verify-api                                         # API feature checks
```

## 6.4 Stop everything

```bash
pkill -f "simulator.py|daily_sim|robot_simulator|beam_simulator|lostcow_sim"
pkill -f "run-all.sh"; pkill -f vite; pkill -f "expo start"
cd cloud && docker compose down            # keeps data volumes
```

`make stop-all` stops simulators, dashboard and mobile but leaves Docker up. **Do not** use `make clean` or `make db-reset` unless you want to destroy the database (`docker compose down -v`).

## 6.5 Logs

| What | Where |
|------|-------|
| Master run log | `logs/run-all.log` |
| Docker, migrations, seed, API | `logs/run-all-docker.log`, `-migrations.log`, `-seed.log`, `-api.log` |
| Dashboard, mobile | `logs/run-all-dashboard.log`, `logs/run-all-mobile.log` |
| Simulators | `logs/run-all-sim-*.log` |
| Container logs | `make logs`, `make logs-api` |

## 6.6 Troubleshooting

These all occurred on a real run.

| Symptom | Cause | Fix |
|---------|-------|-----|
| `run-all.sh` stops at "Waiting for PostgreSQL" although Postgres is healthy | The script was started in the background without detached input. `docker compose exec` tried to read the terminal and the shell suspended the job (process state `T`). | Start with `< /dev/null`, or run in a foreground terminal. |
| `expo run:ios` fails: "Can't determine id of Simulator app" | `Simulator.app` is missing from this Xcode install (`Developer/Applications/` does not exist), although `simctl` and the runtimes work. | Build with `xcodebuild` and install with `simctl` (Step 5). To see a window, repair or reinstall Xcode so `Simulator.app` exists. |
| iOS build error: deployment target is 9.0 or 11.0, supported range is 15.0 to 27.0 | Two pods (`RNCAsyncStorage` resources, `react-native-maps` privacy bundle) ship old targets. | The Podfile `post_install` now raises all pod targets to 15.1 or higher. Run `pod install`, then rebuild. |
| Queries like "rows in the last 5 minutes" return 0 while data is flowing | The Colima VM clock was about three days ahead of the host. `now()` in Postgres differs from host time. Simulators stamp rows with host time. | Compare against `max(time)` instead of `now()`. To correct the clock, restart Colima (`colima stop && colima start`). |
| Farm simulators stop after one pass | `run-all.sh` runs each day-simulation once. | Use `--loop` (Step 4) or `make simulate-loop`. |
| Android emulator shows `offline` | Still booting. | Wait for `adb shell getprop sys.boot_completed` to print `1`. |
| Mobile app logs `401 Failed to load farms` | Not signed in yet. | Sign in. |
| `herding_orchestrator` restarts repeatedly | Postgres or EMQX not up yet. | Start the full stack. It recovers once dependencies are healthy. |
| `mobile-web` not responding right after start | First `npm install` plus first bundle is slow (about two minutes). | Wait, then recheck `:8082`. |

## 6.7 Tests and CI

| Suite | Command |
|-------|---------|
| API gateway (47+ tests, in-memory SQLite) | `cd cloud/services/api_gateway && pytest -v` |
| Alert engine, MQTT writer | `pytest -v` in each service folder |
| Rust services | `cargo test` in `ingestion/` and `geofence_engine/` |
| Dashboard type check and build | `cd dashboard && npx tsc --noEmit && npm run build` |
| API verification (stack running) | `make verify-api` |
| End-to-end browser tests | `make verify-e2e` (Playwright, stack running) |

GitHub Actions runs the API, alert, writer, Rust and dashboard jobs on pushes and pull requests to `main`, behind a single `ci-pass` gate.

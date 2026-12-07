# LivestockGuard — Development Makefile
# Run `make help` for available commands

.PHONY: help setup setup-frontend setup-frontend-web start stop restart status logs simulate test clean dev dev-no-mobile dev-backend demo demo-normal demo-theft demo-no-mobile demo-no-sim demo-missing-alert sim-setup aws-iam aws-secrets aws-setup aws-verify cloud9-bootstrap

# Colours
GREEN  := \033[32m
YELLOW := \033[33m
CYAN   := \033[36m
RESET  := \033[0m

help: ## Show this help
	@echo ""
	@echo "$(CYAN)LivestockGuard Development Commands$(RESET)"
	@echo "────────────────────────────────────────"
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(RESET) %s\n", $$1, $$2}'
	@echo ""

# ─── SETUP ──────────────────────────────────────────

setup: ## First-time setup (installs everything)
	@echo "$(CYAN)Setting up LivestockGuard dev environment...$(RESET)"
	@bash scripts/setup.sh

setup-frontend: ## Setup dashboard + mobile (fresh machine)
	@bash scripts/setup-frontend.sh

setup-frontend-web: ## Setup dashboard + mobile web only (no native)
	@bash scripts/setup-frontend.sh --web

# ─── CLOUD STACK ────────────────────────────────────

start: ## Start cloud stack (PostgreSQL, Redis, EMQX, API)
	@echo "$(GREEN)Starting cloud services...$(RESET)"
	cd cloud && docker compose up -d --build
	@echo ""
	@echo "$(GREEN)Services started:$(RESET)"
	@echo "  API Gateway:  http://localhost:8000/docs"
	@echo "  MQTT Broker:  localhost:1883"
	@echo "  EMQX Dashboard: http://localhost:18083 (admin/public)"
	@echo "  PostgreSQL:   localhost:5432"
	@echo "  Redis:        localhost:6379"

stop: ## Stop cloud stack
	@echo "$(YELLOW)Stopping cloud services...$(RESET)"
	cd cloud && docker compose down

restart: ## Restart cloud stack
	$(MAKE) stop
	$(MAKE) start

status: ## Show running services
	cd cloud && docker compose ps

logs: ## Tail logs from all services
	cd cloud && docker compose logs -f --tail=50

logs-api: ## Tail API gateway logs only
	cd cloud && docker compose logs -f --tail=50 api_gateway

# ─── DATABASE ───────────────────────────────────────

db-migrate: ## Run database migrations
	@echo "$(CYAN)Running migrations...$(RESET)"
	cd cloud && docker compose exec -T postgres psql -U livestockguard -d livestockguard < migrations/versions/001_initial_schema.sql

db-shell: ## Open PostgreSQL shell
	cd cloud && docker compose exec postgres psql -U livestockguard -d livestockguard

db-seed: ## Load demo farm data (animals, devices, geofences)
	@echo "$(CYAN)Loading seed data...$(RESET)"
	cd cloud && docker compose exec -T postgres psql -U livestockguard -d livestockguard < ../scripts/seed_data.sql
	@echo "$(GREEN)Loaded: Boschhoek Farm (5 animals) + Loch Vaal Plot 30 (10 animals)$(RESET)"

seed-robots: ## Seed robotic herdsman demo (4 robots + circular boundary at Loch Vaal)
	@echo "$(CYAN)Seeding robotic herdsman (4 robots + circular boundary)...$(RESET)"
	cd cloud && docker compose exec -T postgres psql -U livestockguard -d livestockguard < ../scripts/seed_robots.sql
	@echo "$(GREEN)Loaded: ROBO-LV-01..04 (200m circle, Loch Vaal) + ROBO-SI-01..04 (400m circle, Sibanyoni)$(RESET)"

db-reset: ## Reset database (WARNING: destroys all data)
	@echo "$(YELLOW)Resetting database...$(RESET)"
	cd cloud && docker compose down -v
	$(MAKE) start
	sleep 5
	$(MAKE) db-migrate
	$(MAKE) db-seed

# ─── SIMULATOR ──────────────────────────────────────

demo-missing-alert: ## Demo: feed Loch Vaal detections, leave Sibanyoni dark, then fire critical "animal missing" alerts (stack must be up)
	@bash scripts/demo-missing-alert.sh

sim-setup: ## Create the simulator Python venv and install its dependencies
	@echo "$(CYAN)Setting up simulator venv (tools/simulator/.venv)...$(RESET)"
	@python3 -m venv tools/simulator/.venv
	@tools/simulator/.venv/bin/pip install --quiet -r tools/simulator/requirements.txt
	@echo "$(GREEN)Simulator venv ready.$(RESET)"

simulate: ## Run device simulator (Boschhoek, 5 animals)
	@echo "$(GREEN)Starting device simulator (Boschhoek Farm)...$(RESET)"
	cd tools/simulator && python3 simulator.py --farm boschhoek --animals 5 --interval 10

simulate-lochvaal: ## Run simulator for Loch Vaal (10 animals)
	@echo "$(GREEN)Starting device simulator (Loch Vaal Plot 30)...$(RESET)"
	cd tools/simulator && python3 simulator.py --farm lochvaal --animals 10 --interval 10

simulate-sibanyoni: ## Run simulator for Sibanyoni Farm (50 animals)
	@echo "$(GREEN)Starting device simulator (Sibanyoni Farm, North West)...$(RESET)"
	cd tools/simulator && python3 simulator.py --farm sibanyoni --animals 50 --interval 10

simulate-gateway: ## Run herdsman gateway simulator (BLE ear tags)
	@echo "$(GREEN)Starting herdsman gateway simulator (Loch Vaal)...$(RESET)"
	cd tools/simulator && python3 gateway_simulator.py --farm lochvaal --animals 10

simulate-gateway-sibanyoni: ## Run gateway simulator for Sibanyoni (50 BLE tags)
	@echo "$(GREEN)Starting herdsman gateway simulator (Sibanyoni Farm)...$(RESET)"
	cd tools/simulator && python3 gateway_simulator.py --farm sibanyoni --animals 50

simulate-gateway-offline: ## Run gateway simulator without API (print only)
	@echo "$(GREEN)Starting gateway simulator (offline mode)...$(RESET)"
	cd tools/simulator && python3 gateway_simulator.py --farm lochvaal --animals 10 --offline

simulate-beam: ## Run beam sensor simulator (Sibanyoni 50ha perimeter, 5 beams)
	@echo "$(GREEN)Starting beam sensor simulator (Sibanyoni perimeter)...$(RESET)"
	cd tools/simulator && python3 beam_simulator.py --farm sibanyoni --beams 5

simulate-beam-theft: ## Run beam simulator with a theft crossing burst at the main gate
	@echo "$(YELLOW)Starting beam sensor THEFT scenario (Sibanyoni gate)...$(RESET)"
	cd tools/simulator && python3 beam_simulator.py --farm sibanyoni --beams 5 --scenario theft

simulate-beam-offline: ## Lay out beam sensors without a live API (print only)
	@echo "$(GREEN)Starting beam simulator (offline mode)...$(RESET)"
	cd tools/simulator && python3 beam_simulator.py --farm sibanyoni --beams 5 --offline

simulate-robots: ## Run robotic herdsman fleet simulator (Loch Vaal, 4 robots, keep herd inside)
	@echo "$(GREEN)Starting robotic herdsman simulator (Loch Vaal, contain)...$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm lochvaal --robots 4 --cattle 10 --scenario contain

simulate-robots-breach: ## Robotic herdsman: one cow breaches, nearest robot intercepts
	@echo "$(YELLOW)Starting robotic herdsman BREACH scenario (Loch Vaal)...$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm lochvaal --robots 4 --cattle 10 --scenario breach

simulate-robots-theft: ## Robotic herdsman: theft attempt, robot + alert respond
	@echo "$(YELLOW)Starting robotic herdsman THEFT scenario (Loch Vaal)...$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm lochvaal --robots 4 --cattle 10 --scenario theft

simulate-robots-sibanyoni: ## Robotic herdsman fleet at Sibanyoni (50 cattle, 4 robots)
	@echo "$(GREEN)Starting robotic herdsman simulator (Sibanyoni, contain)...$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm sibanyoni --robots 4 --cattle 50 --radius 400 --scenario contain

demo-robots: ## Robotic herdsman demo: seed 4 robots + boundary, then run the breach scenario (stack must be up)
	@echo "$(CYAN)Robotic herdsman demo — seeding fleet + boundary...$(RESET)"
	$(MAKE) seed-robots
	@echo "$(GREEN)Launching robot simulator (breach scenario). Ensure mqtt-writer + orchestrator are running.$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm lochvaal --robots 4 --cattle 10 --scenario breach --seed 42

demo-robots-sibanyoni: ## Robotic herdsman demo at Sibanyoni: seed fleet + boundary, then run the breach scenario (stack must be up)
	@echo "$(CYAN)Robotic herdsman demo (Sibanyoni) — seeding fleet + boundary...$(RESET)"
	$(MAKE) seed-robots
	@echo "$(GREEN)Launching robot simulator (Sibanyoni breach scenario). Ensure mqtt-writer + orchestrator are running.$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm sibanyoni --robots 4 --cattle 50 --radius 400 --scenario breach --seed 42

seed-drones: ## Seed 2 herding drones at Sibanyoni (run after seed-robots; stack must be up)
	@echo "$(CYAN)Seeding herding drones (Sibanyoni)...$(RESET)"
	cd cloud && docker compose exec -T postgres psql -U livestockguard -d livestockguard < ../scripts/seed_drones.sql

simulate-drones-sibanyoni: ## Herding drones at Sibanyoni (2 drones, 50 cattle, no ground robots)
	@echo "$(GREEN)Starting drone herdsman simulator (Sibanyoni, contain)...$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm sibanyoni --robots 0 --drones 2 --cattle 50 --radius 400 --scenario contain

simulate-drones-breach: ## Drone herdsman: one cow breaches, a drone deters it (Sibanyoni)
	@echo "$(YELLOW)Starting drone herdsman BREACH scenario (Sibanyoni)...$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm sibanyoni --robots 0 --drones 2 --cattle 50 --radius 400 --scenario breach --seed 42

simulate-drones-theft: ## Drone herdsman: theft attempt, drone + alert respond (Sibanyoni)
	@echo "$(YELLOW)Starting drone herdsman THEFT scenario (Sibanyoni)...$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm sibanyoni --robots 0 --drones 2 --cattle 50 --radius 400 --scenario theft --seed 42

simulate-drones-weather: ## Drone herdsman: a gale grounds the drones mid-run (Sibanyoni)
	@echo "$(YELLOW)Starting drone herdsman WEATHER scenario (Sibanyoni)...$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm sibanyoni --robots 0 --drones 2 --cattle 50 --radius 400 --scenario weather --duration 240 --seed 42

simulate-fleet-sibanyoni: ## Robots AND drones together at Sibanyoni (4 ground robots + 2 drones, 50 cattle)
	@echo "$(GREEN)Starting mixed fleet simulator (Sibanyoni, 4 robots + 2 drones, contain)...$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm sibanyoni --robots 4 --drones 2 --cattle 50 --radius 400 --scenario contain

simulate-fleet-breach: ## Mixed fleet: one cow breaches, robots push and drones film/deter (Sibanyoni)
	@echo "$(YELLOW)Starting mixed fleet BREACH scenario (Sibanyoni)...$(RESET)"
	cd tools/simulator && python3 robot_simulator.py --farm sibanyoni --robots 4 --drones 2 --cattle 50 --radius 400 --scenario breach --seed 42

demo-fleet: ## Mixed fleet demo at Sibanyoni: seed robots + drones, run the breach scenario (stack must be up)
	@echo "$(CYAN)Mixed fleet demo — seeding robots and drones...$(RESET)"
	$(MAKE) seed-robots
	$(MAKE) seed-drones
	@echo "$(GREEN)Launching mixed fleet simulator. Ensure mqtt-writer + orchestrator are running.$(RESET)"
	$(MAKE) simulate-fleet-breach

demo-drones: ## Drone herdsman demo at Sibanyoni: seed drones (rovers muted), run the breach scenario (stack must be up)
	@echo "$(CYAN)Drone herdsman demo — seeding drones, muting ground robots...$(RESET)"
	$(MAKE) seed-robots
	$(MAKE) seed-drones
	cd cloud && docker compose exec -T postgres psql -U livestockguard -d livestockguard < ../scripts/mute_rovers_sibanyoni.sql
	@echo "$(GREEN)Launching drone simulator (breach scenario). Ensure mqtt-writer + orchestrator are running.$(RESET)"
	$(MAKE) simulate-drones-breach

simulate-day: ## Simulate full herdsman day at Loch Vaal (12h in 6min)
	@echo "$(GREEN)Starting herdsman daily routine simulation...$(RESET)"
	cd tools/simulator && python3 gateway_daily_sim.py --speed 120

simulate-day-sibanyoni: ## Simulate full herdsman day at Sibanyoni (50 cattle, 12h in 6min)
	@echo "$(GREEN)Starting Sibanyoni Farm daily routine simulation (50 cattle)...$(RESET)"
	cd tools/simulator && python3 sibanyoni_daily_sim.py --speed 120

simulate-lostcow: ## Find & BLE-track the normally-unseen Loch Vaal cow (LV-010) for one trip
	@echo "$(GREEN)Starting unseen-cow recovery sim (Loch Vaal, LV-010 found)...$(RESET)"
	cd tools/simulator && python3 lostcow_sim.py --cow LV-010 --outcome found

simulate-lostcow-strays: ## Unseen cow: herdsman searches but never gets LV-010 in range
	@echo "$(YELLOW)Starting unseen-cow sim (Loch Vaal, LV-010 strays)...$(RESET)"
	cd tools/simulator && python3 lostcow_sim.py --cow LV-010 --outcome strays

simulate-lostcow-offline: ## Unseen-cow recovery sim without API (print only)
	@echo "$(GREEN)Starting unseen-cow recovery sim (offline)...$(RESET)"
	cd tools/simulator && python3 lostcow_sim.py --cow LV-010 --outcome found --offline

simulate-loop: ## Run both simulators in continuous loop (random days, never stops)
	@echo "$(GREEN)Starting LOOP simulation (both farms, Ctrl+C to stop)...$(RESET)"
	@cd tools/simulator && python3 gateway_daily_sim.py --speed 120 --loop &
	@cd tools/simulator && python3 sibanyoni_daily_sim.py --speed 120 --loop

simulate-day-sibanyoni-theft: ## Simulate theft at Sibanyoni Farm
	@echo "$(YELLOW)Starting THEFT scenario (Sibanyoni Farm)...$(RESET)"
	cd tools/simulator && python3 sibanyoni_daily_sim.py --speed 360 --scenario theft

simulate-day-sibanyoni-breach: ## Simulate geofence breach at Sibanyoni Farm
	@echo "$(YELLOW)Starting BREACH scenario (Sibanyoni Farm)...$(RESET)"
	cd tools/simulator && python3 sibanyoni_daily_sim.py --speed 360 --scenario breach

simulate-day-offline: ## Simulate herdsman day without API
	@echo "$(GREEN)Starting herdsman daily simulation (offline)...$(RESET)"
	cd tools/simulator && python3 gateway_daily_sim.py --speed 120 --offline

simulate-day-theft: ## Simulate theft at Loch Vaal (cow taken at 8am)
	@echo "$(YELLOW)Starting THEFT scenario (Loch Vaal BLE)...$(RESET)"
	cd tools/simulator && python3 gateway_daily_sim.py --speed 360 --scenario theft

simulate-day-breach: ## Simulate geofence breach at Loch Vaal
	@echo "$(YELLOW)Starting BREACH scenario (Loch Vaal BLE)...$(RESET)"
	cd tools/simulator && python3 gateway_daily_sim.py --speed 360 --scenario breach

simulate-theft: ## Run theft scenario simulation
	@echo "$(YELLOW)Starting THEFT scenario...$(RESET)"
	cd tools/simulator && python3 simulator.py --farm boschhoek --animals 5 --scenario theft --interval 5

simulate-breach: ## Run geofence breach scenario
	@echo "$(YELLOW)Starting BREACH scenario...$(RESET)"
	cd tools/simulator && python3 simulator.py --farm boschhoek --animals 5 --scenario breach --interval 5

simulate-many: ## Simulate 50 animals at Loch Vaal (stress test)
	cd tools/simulator && python3 simulator.py --farm lochvaal --animals 50 --interval 15

# ─── MQTT WRITER ────────────────────────────────────

mqtt-writer: ## Start MQTT→DB writer (bridges simulator to database)
	@echo "$(GREEN)Starting MQTT writer (devices → database)...$(RESET)"
	cd cloud/services/mqtt_writer && python3 mqtt_writer.py

herding-orchestrator: ## Start the robotic-herdsman brain (containment → dispatch robots)
	@echo "$(GREEN)Starting herding orchestrator (containment → robot dispatch)...$(RESET)"
	cd cloud/services/herding_orchestrator && \
		MQTT_HOST=localhost \
		DATABASE_URL="postgresql+asyncpg://livestockguard:livestockguard_dev@localhost:5432/livestockguard" \
		REDIS_URL="redis://localhost:6379/0" \
		python3 -m app.main

# ─── DASHBOARD ──────────────────────────────────────

dashboard: ## Start web dashboard dev server
	@echo "$(GREEN)Starting dashboard at http://localhost:5173$(RESET)"
	cd dashboard && npm install --silent && npm run dev

dashboard-install: ## Install dashboard dependencies
	cd dashboard && npm install

dashboard-build: ## Build dashboard for production
	cd dashboard && npm run build

# ─── TESTING ────────────────────────────────────────

test: ## Run all tests
	@echo "$(CYAN)Running tests...$(RESET)"
	$(MAKE) test-firmware
	$(MAKE) test-cloud
	$(MAKE) test-dashboard

test-firmware: ## Run firmware unit tests (host build)
	@echo "Firmware tests: TODO (requires Unity framework)"

test-cloud: ## Run cloud backend tests
	cd cloud && python3 -m pytest tests/ -v 2>/dev/null || echo "No tests yet"

test-dashboard: ## Run dashboard tests
	cd dashboard && npm test 2>/dev/null || echo "No tests yet"

# ─── FULL STACK ─────────────────────────────────────
#
# Two main modes:
#   make dev   — Backend + frontends, NO simulators (for real hardware or coding)
#   make demo  — Backend + frontends + simulators + logging (for demos/testing)
#

dev: ## Backend + Dashboard + Mobile — no simulators (for coding or real hardware)
	@bash scripts/run-dev.sh

dev-no-mobile: ## Backend + Dashboard only — no simulators, no mobile
	@bash scripts/run-dev.sh --no-mobile

dev-backend: ## Backend infrastructure only — no frontends, no simulators
	@bash scripts/run-dev.sh --backend

demo: ## Full demo: backend + 3 farms simulated + dashboard + mobile, with detailed logging (breach)
	@bash scripts/run-all.sh --breach

demo-normal: ## Full demo — normal day: cattle graze peacefully, no alerts
	@bash scripts/run-all.sh --normal

demo-theft: ## Full demo — theft scenario: LV-001 stolen at ~sim 10:00, theft alerts fire
	@bash scripts/run-all.sh --theft

demo-no-mobile: ## Full demo without mobile app (dashboard only on :5173)
	@bash scripts/run-all.sh --breach --no-mobile

demo-no-sim: ## Full demo without simulators (backend + dashboard + mobile only)
	@bash scripts/run-all.sh --breach --no-sim

mobile-web: ## Start mobile app in browser only (port 8082)
	@echo "$(GREEN)Starting mobile app at http://localhost:8082$(RESET)"
	cd mobile && npm install && npx expo start --web --port 8082

mobile-ios: ## Build and launch mobile app on iOS simulator
	cd mobile && npm install && npx expo run:ios

mobile-android: ## Build and launch mobile app on Android emulator
	@echo "$(GREEN)Setting up Android environment...$(RESET)"
	@mkdir -p mobile/android
	@echo "sdk.dir=$(HOME)/Library/Android/sdk" > mobile/android/local.properties
	export ANDROID_HOME=$(HOME)/Library/Android/sdk && \
	export JAVA_HOME=/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home && \
	cd mobile && npx expo run:android

stop-all: ## Stop all running processes (Docker stays up)
	@echo "$(YELLOW)Stopping simulators, dashboard, mobile...$(RESET)"
	-pkill -f "gateway_daily_sim" 2>/dev/null || true
	-pkill -f "lostcow_sim" 2>/dev/null || true
	-pkill -f "simulator.py" 2>/dev/null || true
	-pkill -f "vite.*5173" 2>/dev/null || true
	-pkill -f "expo.*8082" 2>/dev/null || true
	@echo "$(GREEN)Stopped. Docker stack still running (use 'make stop' to stop Docker).$(RESET)"

# ─── VERIFICATION ───────────────────────────────────

verify-api: ## Run API feature verification (requires stack running)
	@echo "$(CYAN)Running API feature verification...$(RESET)"
	@bash scripts/verify-features.sh

verify-e2e: ## Run Playwright E2E tests (requires dashboard + stack running)
	@echo "$(CYAN)Running Playwright E2E tests...$(RESET)"
	cd e2e && npx playwright test tests/features.spec.ts --reporter=list

verify-all: ## Run all verification (API + E2E)
	@echo "$(CYAN)Running full verification suite...$(RESET)"
	$(MAKE) verify-api
	@echo ""
	$(MAKE) verify-e2e

# ─── CLEANUP ────────────────────────────────────────

clean: ## Stop everything and remove volumes
	@echo "$(YELLOW)Cleaning up...$(RESET)"
	cd cloud && docker compose down -v --remove-orphans
	rm -rf dashboard/node_modules
	rm -rf cloud/services/ingestion/target
	rm -rf cloud/services/geofence_engine/target
	@echo "$(GREEN)Clean!$(RESET)"

# ─── AWS DEPLOYMENT (Sprint 7) ──────────────────────

aws-iam: ## Phase 1: Create IAM policy, role, instance profile, verify SES
	@echo "$(CYAN)Running AWS IAM setup (Phase 1)...$(RESET)"
	@bash cloud/aws/setup-iam.sh

aws-secrets: ## Phase 2: Store secrets in Secrets Manager + Parameter Store
	@echo "$(CYAN)Running AWS Secrets setup (Phase 2)...$(RESET)"
	@bash cloud/aws/setup-secrets.sh

cloud9-bootstrap: ## Phase 3: Bootstrap Cloud9 dev environment (run ON Cloud9)
	@echo "$(CYAN)Running Cloud9 bootstrap (Phase 3)...$(RESET)"
	@bash cloud/aws/cloud9-bootstrap.sh

aws-verify: ## Verify all AWS setup (IAM, Secrets, Toolchain)
	@echo "$(CYAN)Verifying AWS setup...$(RESET)"
	@bash cloud/aws/verify-setup.sh

aws-setup: aws-iam aws-secrets ## Run Phase 1 + 2 together (from local machine)
	@echo ""
	@echo "$(GREEN)AWS Phases 1-2 complete. Next: create Cloud9 and run 'make cloud9-bootstrap'$(RESET)"

# 4. Frontends

This chapter is the overview. For click-by-click detail see [9. Web dashboard walkthrough](09-web-dashboard-walkthrough.md) and [10. Mobile app walkthrough](10-mobile-app-walkthrough.md).

Two clients share one backend: a **web dashboard** and a **mobile app**. The mobile app is a single Expo codebase that runs as a web page, an iOS app and an Android app.

## 4.1 Web dashboard

| Item | Detail |
|------|--------|
| Location | `dashboard/` |
| URL | `http://localhost:5173` |
| Stack | React 18, TypeScript, Vite 5, TailwindCSS (class-based dark mode), MapLibre GL JS, Zustand, TanStack Query, Recharts, Framer Motion, Axios, React Router v6 |
| Auth | JWT, stored in local storage |

### Pages

| Route | Page | What it is for |
|-------|------|----------------|
| `/login` | Login | Sign in |
| `/map` | Map | Live animal markers, 24-hour movement trails, geofence overlays, tile switching (street, satellite, terrain, dark), click-to-draw geofences, farm pin, herdsman marker, **Find Herdsman** (flies to the herdsman and labels distant animals with coordinates and distance) |
| `/boundary-planner` | Boundary planner | Define the circle, rectangle or polygon boundary the robots keep animals inside |
| `/animals` | Animals | Searchable, sortable list, filters, detail view with history trail |
| `/animals/import` | Import | Bulk CSV import |
| `/geofences` | Geofences | List, create, edit, enable or disable |
| `/alerts` | Alerts | Real-time feed, severity badges, acknowledge and resolve |
| `/analytics` | Analytics | Charts, summary cards with sparklines, date range |
| `/devices` | Devices | Status grid, battery, last seen, firmware, command queue |
| `/gateway` | Gateway | Gateway status, BLE tag registry, patrol sessions, herd count. Also holds a development-only Start/Stop control for simulators |
| `/users` | Users | User and farm-assignment management |

### State and data

| Store | Holds |
|-------|-------|
| `authStore` | Tokens, current user, login and logout |
| `mapStore` | Map position, zoom, selected animal, tile layer |
| `realtimeStore` | WebSocket connection, live positions, alert badges |
| `themeStore` | Light, dark or system theme (persisted) |
| `toastStore` | On-screen notifications |

Data fetching uses TanStack Query hooks in `src/hooks/` (`useAnalytics`, `useRobots`, `useSimulationHealth`, `useWebSocket`). Endpoints are centralised in `src/api/`. A **simulation banner** warns users when the data on screen is coming from simulators.

### Real-time path

```
MQTT Writer / API  ->  Redis pub/sub  ->  API WebSocket (/ws)  ->  Dashboard
```

The WebSocket delivers position updates, new alerts and device status changes.

## 4.2 Mobile app

| Item | Detail |
|------|--------|
| Location | `mobile/` |
| Stack | React Native 0.76, Expo 52, react-native-maps, AsyncStorage, Axios, React Native Web |
| Bundle ID | `co.za.livestockguard.app` |
| Targets | Web (`:8082`), iOS simulator or device, Android emulator or device |

### Screens

The app has a bottom tab bar. Which tabs a user sees depends on role.

| Tab | Screen file | Admin / owner | Farm owner | Herdsman | Viewer |
|-----|-------------|:---:|:---:|:---:|:---:|
| Home | `AdminDashboard.tsx` | yes | yes | no | yes |
| Map | `MapScreen.tsx` | yes | yes | no | yes |
| Cattle | `AnimalsScreen.tsx` | yes | yes | no | yes |
| Alerts | `AlertsScreen.tsx` | yes | yes | no | yes |
| Devices | `DevicesScreen.tsx` | yes | yes | no | yes |
| Geofences | `GeofencesScreen.tsx` | yes | yes | no | yes |
| Insights | `InsightsScreen.tsx` | yes | yes | no | yes |
| Herdsman | `HerdsmanScreen.tsx` | no | no | yes | no |

`LoginScreen.tsx` fronts everything.

### Farm picker

After login the app calls `GET /assignments/me/farms` and shows a picker in the header (`FarmPicker.tsx`, state in `context/FarmContext.tsx`). Admins and owners see all farms, farm owners and viewers see their assigned farms, and herdsmen see their one farm as fixed text. Changing farm reloads animals, map, geofences and alerts for that farm. The last choice is saved in AsyncStorage.

### Herdsman mode

Turns the phone into a BLE gateway.

- Scans for known ear tags every 5 to 10 seconds (`services/bleScanner.ts`).
- Reads GPS about every 30 seconds.
- Posts a batch to `/gateway/batch` every 25 to 30 seconds.
- **Offline buffer** (`offlineBuffer.ts`, `offlineSync.ts`): stores sightings locally when there is no internet and uploads them on reconnect.
- Shows counts such as "10/10 cattle in range" and warns when an animal is out of range.

### Native build notes

- The app has native `ios/` and `android/` projects, so it runs as a **development build**, not in Expo Go.
- Metro (the JavaScript bundler) serves the native apps on port 8081. The web version uses port 8082.
- The Podfile contains a `post_install` step that raises every pod's `IPHONEOS_DEPLOYMENT_TARGET` to at least 15.1. Without it, some resource-bundle pods keep targets of 9.0 or 11.0 and the iOS build fails on current Xcode.
- The Podfile also patches `fmt/base.h` to avoid a consteval compile error on newer Clang.

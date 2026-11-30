# 10. Mobile app walkthrough
This chapter walks through the mobile app screen by screen. It is written for farmers and product readers. Every step is taken from the code in `mobile/App.tsx` and `mobile/src/`. Where the app does less than the product documents promise, this chapter says so in the section called "What is simulated or not built yet".

The app is one Expo / React Native codebase. It runs on iOS, Android and in a web browser (`http://localhost:8082`). For the stack and build notes see [4. Frontends](04-frontends.md).

## Contents
1. [How the app is laid out](#101-how-the-app-is-laid-out)
2. [Sign in and session](#102-sign-in-and-session)
3. [Farm picker](#103-farm-picker)
4. [Tabs and roles](#104-tabs-and-roles)
5. [Home](#105-home)
6. [Map](#106-map)
7. [Alerts](#107-alerts)
8. [Cattle](#108-cattle)
9. [Devices](#109-devices)
10. [Fences](#1010-fences)
11. [Insights](#1011-insights)
12. [Scanner (herdsman gateway flow)](#1012-scanner-herdsman-gateway-flow)
13. [What is simulated or not built yet](#1013-what-is-simulated-or-not-built-yet)
14. [Differences by platform](#1014-differences-by-platform)

## 10.1 How the app is laid out
| Area | What it is |
|------|------------|
| Top bar | Farm picker (`components/FarmPicker.tsx`) |
| Status strip | A dot and a word under the top bar: **Live**, **Connecting...** or **Offline** |
| Screen area | The screen for the active tab |
| Bottom tab bar | One button per screen. The active tab has a green marker |

There is no navigation library. `App.tsx` keeps the active tab in one variable and shows one screen at a time. Switching tabs unmounts the old screen, so each screen reloads its data when you come back to it.

### Status strip
1. About 1.5 seconds after sign-in, the app calls `GET /health`.
2. It repeats the call every 15 seconds.
3. A success shows **Live**.
4. A failure before the first success also shows **Live**. The code treats this as "demo mode".
5. A failure after a success shows **Offline**.

### Data refresh
| Screen | When it reloads |
|--------|-----------------|
| Map | On open, on farm change, on the Active/All toggle, and every 30 seconds |
| Home, Alerts, Cattle, Devices, Fences, Insights | On open, on farm change and on pull-to-refresh. Alerts also reloads when you change its filter |
| Scanner | Every 5 seconds for the on-screen numbers |

## 10.2 Sign in and session
**Screen:** `LoginScreen.tsx`. **Who sees it:** everyone who is not signed in.

### Fields
| Field | Notes |
|-------|-------|
| Email | Email keyboard. No auto-capitalisation |
| Password | Hidden text |

### Steps
1. Open the app. It shows "Loading..." while it checks for a saved token.
2. If a token is saved, the app skips the login screen and opens the tabs. It reads the saved role too. If no role is saved, it uses `viewer`.
3. If no token is saved, type your email and password.
4. Tap **Sign In**. The button shows "Signing in..." and is disabled until the call ends.
5. If either field is empty, an alert says "Please enter email and password". No request is sent.
6. The app calls `POST /api/auth/login` with `{email, password}`.
7. On success the app saves `access_token` and the user role in AsyncStorage. It starts the offline sync manager and opens the Home tab.

### Login errors
| Cause | Alert title | Message |
|-------|-------------|---------|
| HTTP 401 | Login Failed | Incorrect email or password. |
| No reply (connection failure) | Can't Reach Server | Shows the API address and asks you to check the backend |
| Timeout (15 s) | Server Timed Out | Shows the API address |
| Other HTTP error | Login Failed | The server's `detail` text, or "Something went wrong (status N)" |

### Session rules
| Item | Behaviour |
|------|-----------|
| Token storage | AsyncStorage keys `auth_token` and `user_role` |
| Sent on every call | `Authorization: Bearer <token>` |
| Expiry | Any `401` reply clears both keys and returns you to the login screen |
| Refresh token | Not used. The app stores only the access token |
| Sign out button | None. The code has a `logout()` function, but no screen calls it |

### API address
| Build | Address |
|-------|---------|
| Production build | `https://api.livestockguard.co.za` |
| Development build | `http://<Metro host>:8000`. The Metro host comes from Expo |
| Development fallback | `http://10.0.2.2:8000` on Android, `http://localhost:8000` otherwise |

## 10.3 Farm picker
**Component:** `FarmPicker.tsx`. **State:** `context/FarmContext.tsx`. **Who sees it:** every signed-in role.

### Loading
1. After sign-in, the app calls `GET /api/v1/assignments/me/farms`.
2. It reads each item as `farm_id`, `farm_name`, `role_at_farm`, `latitude`, `longitude`.
3. It looks for the farm saved last time (`selected_farm_id`).
4. If that farm is still in the list, it selects it.
5. If not, it selects the first farm in the list and saves it.
6. While loading, the bar says "Loading farms...". If the list is empty, it says "No farms available".

### Switch farm
1. Tap the bar. It shows "Farm", the farm name and a ▼ arrow.
2. A bottom sheet called **Select Farm** slides up.
3. Tap a farm. The sheet closes and every screen reloads for that farm.
4. The new farm id is saved for the next launch.
5. Tap ✕ or use the Android back button to close the sheet without changing.

The sheet shows the farm name, the user's role at that farm (as small text) and a ✓ on the current farm.

### Locked picker
A herdsman with one farm sees the bar as plain text. There is no arrow and the tap does nothing. A herdsman with more than one farm can still open the picker.

## 10.4 Tabs and roles
The tab bar is built in `App.tsx`. Only the herdsman role is treated differently. The app does not check for `farm_owner`, `owner` or `viewer` when it draws tabs.

| Tab (label) | Screen | Admin / owner | Farm owner | Viewer | Herdsman |
|-------------|--------|:---:|:---:|:---:|:---:|
| Home | `AdminDashboard.tsx` | yes | yes | yes | yes |
| Map | `MapScreen.tsx` | yes | yes | yes | yes |
| Alerts | `AlertsScreen.tsx` | yes | yes | yes | yes |
| Cattle | `AnimalsScreen.tsx` | yes | yes | yes | yes |
| Devices | `DevicesScreen.tsx` | yes | yes | yes | no |
| Fences | `GeofencesScreen.tsx` | yes | yes | yes | no |
| Insights | `InsightsScreen.tsx` | yes | yes | yes | no |
| Scanner | `HerdsmanScreen.tsx` | yes | yes | yes | yes |

Tab order is Home, Map, Alerts, Cattle, Devices, Fences, Insights, Scanner.

What the server decides:
- Which farms and records come back. The API filters by role and farm assignment.
- Whether a button such as Acknowledge succeeds. The app shows these buttons to everyone who can open the screen.

What the app decides:
- Insights action buttons (see 10.11) show only for `admin` and `farm_owner`. The demo `owner` role does not see them.

## 10.5 Home
**Screen:** `AdminDashboard.tsx`. **Who sees it:** all roles.

### Steps
1. Open **Home**. The title is "LivestockGuard" and the subtitle is "Farm Dashboard".
2. The app calls `GET /api/v1/system/status?farm_id=...` and `GET /api/v1/alerts?status=active&farm_id=...`.
3. Read the six count cards.
4. Read the **Active Alerts** list below them.
5. Pull down to refresh.

### Count cards
| Card | Source field | Colour |
|------|--------------|--------|
| Animals | `counts.animals` | Green |
| Devices | `counts.devices` | Blue |
| Geofences | `counts.geofences` | Purple |
| Gateways | `counts.gateways` | Amber |
| BLE Tags | `counts.ble_tags` | Cyan |
| Active Alerts | `counts.active_alerts` | Red when above 0, green at 0 |

### Active alerts list
- Shows at most the 10 newest returned.
- Each card shows the alert type (underscores become spaces), the severity, the message and the animal name if there is one.
- The icon is 🚨 for critical and ⚠ for anything else.
- With no alerts, it shows "✓ No active alerts".
- The cards are read-only. Use the Alerts tab to act on them.

If a call fails, the screen keeps its old data and writes a warning to the console. It shows no error message.

## 10.6 Map
**Screen:** `MapScreen.tsx`. **Who sees it:** all roles.

The Map tab is built differently on native and on web. See 10.14. This section describes iOS and Android.

### Data loaded
| Data | Endpoint |
|------|----------|
| Animals | `GET /api/v1/animals?farm_id=...` |
| Geofences | `GET /api/v1/geofences?farm_id=...` plus `&active=true` when "Active" is chosen |
| Herdsmen (gateways) | `GET /api/v1/gateway?farm_id=...` |
| Robots | `GET /api/v1/robots?farm_id=...` |
| Fleet summary | `GET /api/v1/robots/herding/status?farm_id=...` |
| Animal trail | `GET /api/v1/animals/{id}/history?hours=24` |

Robot data loads in its own call. If it fails, the rest of the map still shows. Farms with no robots just show no fleet button.

### Opening the map
1. Open **Map**. The default view is satellite.
2. The map flies to the farm's latitude and longitude if the farm has them.
3. If the farm has no coordinates, the map fits itself around the animals that have a position.

### What is drawn
| Item | Look | Notes |
|------|------|-------|
| Farm pin | 📍 with farm name and coordinates | Only if the farm has coordinates |
| Geofence polygon | Green for inclusion, red for exclusion | Label shows name and area (m², ha or km²) |
| Cattle | 🐄 marker | Animals with a last position only |
| Herdsman | 🚶 marker with name | One per gateway that has a position |
| Boundary circle | Purple circle, with an amber inner ring when a buffer is set | Only for geofences whose shape is `circle`, and only while robots are shown |
| Robot | 🤖 marker with name and battery | Colour shows status |
| Trail | Purple line | Last 24 hours of one animal |

Cattle that share the same position (to five decimals) are spread out a small, fixed distance. The spread is based on the animal id, so each cow keeps the same offset. The callout still shows the real coordinates.

Robot colours: pink when `enroute` or `shepherding`, light purple when `charging`, grey when `fault` or `offline`, purple otherwise.

### Map type buttons (top right)
1. Tap 🗺 for standard, 🛰 for satellite or 🌍 for hybrid.
2. The active button is highlighted.

### Cattle callouts and trail
1. Tap a 🐄 marker.
2. A callout shows the name, breed, gender symbol, coordinates and speed (km/h) if known.
3. The same tap loads that animal's 24-hour trail.
4. A bar says "Trail: N pts · Tap to clear". Tap it to remove the trail.

### Geofence layers (📐 button)
1. Tap 📐. A **Geofences** panel opens.
2. Tap **Active** / **All** to switch between active fences only and every fence. This reloads the fences.
3. Tap **Hide All** / **Show All** to hide or show every fence at once.
4. Tap a fence row to hide or show that one fence. The eye icon shows its state.

### Selecting a fence
1. Tap a fence outline or its label.
2. The fence thickens and fills a little more. An info card shows the name, "Inclusion Zone" or "Exclusion Zone", and the area.
3. Tap **Hide from Map** (or **Show on Map**) to toggle it, or ✕ to close the card.
4. Tap the same fence again to deselect it.

### Find herdsman
The **Find** button (🚶) appears only if at least one gateway has a position.
1. Tap **Find**.
2. The map zooms to the first gateway that has a position.
3. A card shows the herdsman's name, coordinates, gateway serial, battery and last-seen time.
4. Tap ✕ to close the card.

### Herding fleet (robots)
The **Fleet** button (🤖) appears only if the farm has at least one robot.
1. Tap **Fleet**. A **Herding Fleet** panel opens.
2. Read the four counts: Robots, Active, Charging, Jobs.
3. Tap the eye line to hide or show robots and boundary circles.
4. Tap **⛔ STOP ALL** to halt every robot on the farm.
5. A confirmation asks "Stop all robots?". Tap **Cancel** or **STOP ALL**.
6. On confirm, the app calls `POST /api/v1/robots/herding/stop-all?farm_id=...`.
7. A message says "Stop sent to X/Y robots." If the call fails it says "Could not reach the fleet."

### Send a robot to a spot (tap to place)
1. Tap a 🤖 marker. The map centres on it and a robot card opens.
2. The card shows name, serial, model, status and battery.
3. Tap **📍 Send here**. A banner says "Tap the map to send <name> there".
4. Tap the map where the robot should go.
5. The app calls `POST /api/v1/robots/{serial}/command` with `move_to` and the tapped latitude and longitude.
6. A message says "<name> dispatched to lat, lon". On failure it says "Could not dispatch <name>."
7. To cancel, tap **Cancel** on the banner or tap **📍 Send here** again.

While the banner is on, polygons ignore taps. This lets a tap on a fence still count as a map tap on Android.

### Other robot commands
| Button | Command sent | Message on success |
|--------|--------------|--------------------|
| 🏠 Return | `return_home` | "<name> is returning to its dock." |
| 🔄 Patrol | `patrol` | "<name> is resuming patrol." |
| ⛔ Stop | `stop` | "<name> has been stopped." |

All use `POST /api/v1/robots/{serial}/command`. The buttons are disabled while a command is in flight. Tap ✕ on the card to deselect the robot. Tap the same robot again to deselect it too.

### Footer
A strip at the bottom shows "N tracked", the robot count if any, and "Updates every 30s".

### Not in the mobile map
- Drawing a geofence. The Fences screen says to create fences on the web dashboard.
- Live WebSocket updates. The map polls every 30 seconds.
- Showing your own phone position. `showsUserLocation` is off.

## 10.7 Alerts
**Screen:** `AlertsScreen.tsx`. **Who sees it:** all roles.

### Steps
1. Open **Alerts**. The title shows the count, for example "Alerts (3)".
2. The default filter is **Active**. The app calls `GET /api/v1/alerts?farm_id=...&status=active`.
3. Tap **All** to call the same endpoint without the status filter.
4. Pull down to refresh.
5. Read each card: severity icon, type, age (`5m ago`, `3h ago`, `2d ago`), severity badge, message, animal name.
6. For an active alert, tap **Acknowledge**. The app calls `PUT /api/v1/alerts/{id}/acknowledge` and reloads the list.
7. For an active alert, tap **Resolve**. The app calls `PUT /api/v1/alerts/{id}/resolve` and reloads the list.
8. Alerts that are not active show "Status: acknowledged" or "Status: resolved" and no buttons.
9. With nothing to show, the screen says "No active alerts" or "No all alerts" (the text uses the filter name).

### Severity colours
| Severity | Icon | Colour |
|----------|------|--------|
| critical | 🚨 | Dark red |
| high | ⚠ | Red |
| medium | 🔶 | Amber |
| low | ℹ | Blue |
| info | 💬 | Grey |

If an action fails, the app writes a console warning. It shows no message.

## 10.8 Cattle
**Screen:** `AnimalsScreen.tsx`. **Who sees it:** all roles.

1. Open **Cattle**. The title shows the count, for example "Animals (10)".
2. The app calls `GET /api/v1/animals?farm_id=...`.
3. Each card shows 🐄, the name, ♂ or ♀ if known, then tag id, breed and colour. Missing breed or colour shows "—".
4. Pull down to refresh.

This screen is a read-only list. It has no search, filter, detail view or add button.

## 10.9 Devices
**Screen:** `DevicesScreen.tsx`. **Who sees it:** every role except herdsman.

1. Open **Devices**. The app calls `GET /api/v1/devices?farm_id=...`.
2. Read the three summary cards: **Active** (status `active`), **Offline** (every other status), **Low Battery** (battery below 25%).
3. Read each device card.
4. Pull down to refresh.
5. With no devices, the screen says "No devices registered".

### Device card
| Item | Detail |
|------|--------|
| Icon | 📡 collar, 🏷 ear tag, 📶 gateway, 📟 other |
| Title | Serial number, and the device type below it |
| Status dot and badge | Green active, grey inactive, red offline, amber maintenance |
| Battery | Percent, or "—". Green above 75, light green above 50, amber above 25, red at 25 or less |
| Last seen | "Never", "Just now", "5m ago", "3h ago" or "2d ago" |
| Firmware | `v<version>`, shown only if known |

The screen has no command buttons. Sending commands to devices is a web dashboard feature.

## 10.10 Fences
**Screen:** `GeofencesScreen.tsx`. **Who sees it:** every role except herdsman.

1. Open **Fences**. The app calls `GET /api/v1/geofences?farm_id=...`.
2. Read the summary cards: **Active**, **Inactive** and **Breaches**. Breaches is the sum of `animals_outside` across fences. It turns red above 0.
3. Read each fence card.
4. Pull down to refresh.
5. With no fences, the screen says "No geofences configured" and "Create geofences from the web dashboard".

### Fence card
| Item | Detail |
|------|--------|
| Icon | 🟢 inclusion, 🔴 exclusion |
| Subtitle | "Keep inside" for inclusion, "Keep outside" for exclusion |
| Badge | Active or Inactive. Inactive cards are dimmed |
| Inside | `animals_inside`, or "—" |
| Outside | `animals_outside`, or "—". Highlighted above 0 |
| Alerts | "On" or "Off" from `alert_on_breach` |

The screen is read-only. You cannot create, edit or switch fences here.

## 10.11 Insights
**Screen:** `InsightsScreen.tsx`. **Who sees it:** every role except herdsman.

### Loading
1. Open **Insights**. A spinner says "Loading insights...".
2. The app calls four endpoints together:
   - `GET /api/v1/insights/dashboard?farm_id=...`
   - `GET /api/v1/analytics/activity?farm_id=...&interval=1d`
   - `GET /api/v1/analytics/distance?farm_id=...&interval=1d`
   - `GET /api/v1/analytics/compliance?farm_id=...&category=...`
3. The three analytics calls may fail without breaking the screen. Those cards then show "no data" text.
4. If the dashboard call fails and nothing is loaded yet, the screen says "Unable to load insights. Pull to retry." Pull down to retry.

### Header and summary cards
The header says "Farm Intelligence" with the farm name. Three cards are always visible.

| Card | Source |
|------|--------|
| Anomalies | `anomalies_active`, with "N high" under it when above 0 |
| km Today | `total_distance_km` from the distance call |
| Suggestions | `suggestions_pending`, with "N high" under it when above 0 |

### Two views
Tap **📊 Charts** or **⚠ Insights** under the header. The Insights button shows the active anomaly count in brackets.

### Charts view
1. **Activity Breakdown.** A stacked bar and legend show grazing (green), resting (blue), walking (yellow) and running (red) as percentages. With no data it says "No activity data available".
2. **Movement Distance.** A bar chart shows the last 7 buckets, labelled by weekday, in km. With no data it says "No movement data available".
3. **Latest Report.** Shown only if a report exists. It has the date and a summary.
4. **Geofence Compliance.** The title shows the overall percentage.
   1. Tap a chip to choose a category: **Boundaries** (default), **Grazing**, **Exclusions**, **Infra** or **All**.
   2. Changing the chip reloads the compliance call with that category.
   3. The list shows up to 6 fences, each with a name, a percentage and a bar.
   4. For inclusion fences, green is 80% or more, yellow is 50% or more, red is below 50%.
   5. For exclusion fences, green is 5% or less and red is above 5%.
   6. With no rows it says "No geofence data for this category".

### Insights view
1. **Latest Report** card, if one exists.
2. **Active Anomalies (N).** Each card shows a severity dot, the type in title case, the severity, the animal name, the description and the detection time. With none it says "No active anomalies".
3. **Suggestions (N).** Each card shows a category icon, category, priority, title, description and a **Recommended:** line. With none it says "No pending suggestions".

### Action buttons
Buttons show only when the role is `admin` or `farm_owner`. Other roles see the cards without buttons.

| Button | Where | Endpoint |
|--------|-------|----------|
| Acknowledge | Anomaly | `PUT /api/v1/insights/anomalies/{id}/acknowledge` |
| Dismiss | Anomaly | `PUT /api/v1/insights/anomalies/{id}/dismiss` |
| Accept | Suggestion | `PUT /api/v1/insights/suggestions/{id}/accept` |
| Dismiss | Suggestion | `PUT /api/v1/insights/suggestions/{id}/dismiss` |

After each action the screen reloads. A failure shows an alert such as "Failed to acknowledge anomaly."

## 10.12 Scanner (herdsman gateway flow)
**Screen:** `HerdsmanScreen.tsx`. **Engine:** `services/bleScanner.ts`. **Who sees it:** every role. The tab is labelled **Scanner** (📶).

This screen counts how many registered cattle the herdsman has detected. Read 10.13 before relying on it. In the current code the detection is simulated from server data.

### Opening the screen
1. Tap **Scanner**.
2. The screen starts the scanner for the selected farm.
3. The scanner loads the farm's registered tags from `GET /api/v1/gateway/tags?farm_id=...`.
4. If that call fails, it falls back to `GET /api/v1/animals?farm_id=...` and uses each animal's `tag_id` as the identifier.
5. It restores a saved shift from AsyncStorage if the shift is for the same farm and was started today. Otherwise it starts clean.
6. It checks every 8 seconds for new data. The screen redraws every 5 seconds.
7. When you leave the tab or change farm, the scanner stops.

### Reading the screen
| Item | Meaning |
|------|---------|
| Farm badge | The selected farm |
| Status bar | Green "Scanner Active" or red "Scanner Off". During a shift it adds "On Patrol" or "Kraal Check" |
| Big number | Cattle in range now, shown as `N / total in range now` |
| Seen Today card | Shown during a shift. Percent of registered tags seen at least once, a progress bar (green at 90% or more, yellow at 70% or more, red below), `N / total unique tags detected`, "Last new tag: HH:MM" |
| All cattle seen today | Green badge when every registered tag has been seen |
| Not Seen Today | Shown during a shift when some tags are unseen. Lists up to 8 names, then "+N more" |
| Kraal Verification | Shown in kraal mode. Shows `N / total in kraal now`, then "All cattle accounted for" or "N missing from kraal", and the departure count |
| Footer | "BLE scan every 8s" and "Large herd" (more than 20 tags) or "Small herd" |

### Shift button (bottom corner)
The button changes with the shift state.

| State | Icon and label | Action when tapped |
|-------|----------------|--------------------|
| No shift | ▶ Shift | Starts a shift in patrol mode |
| Patrol | 🏠 Kraal | Ends the patrol and switches to kraal mode |
| Kraal | ↺ Reset | Starts a new shift |

Starting a shift clears the "seen today" set. It sets the departure count to the number of cattle in range at that moment. It then adds those cattle to "seen today". The state is saved in AsyncStorage (`ble_shift_state`, `ble_seen_today`).

The scanner also starts a shift by itself on its first poll if none is active.

### What each poll does
1. `GET /api/v1/gateway?farm_id=...` and picks the gateway seen most recently that has a position.
2. `GET /api/v1/gateway/status/{serial}` and reads `recent_animals`.
3. For each animal, it works out the distance from the gateway. It counts the animal as in range if the distance is within the gateway's range (default 100 m). It makes up a signal strength value from the distance.
4. It adds every in-range animal to "seen today".
5. It reads `GET /api/v1/gateway/herd-count/{farm_id}` to refresh the total.
6. If there is no gateway position, no recent animals, or nobody in range, it uses the herd-count call instead. It takes the server's `seen_today` and `missing` list when present. When the server has no data yet, it adds a few random animals per poll (2 on small farms, 3 on large) to imitate a walk.
7. If the herd-count call also fails, it generates a random detection of 70 to 95% (small farm) or 40 to 80% (large farm).

## 10.13 What is simulated or not built yet
The product documents describe a background gateway service. The mobile code does not yet include these parts.

| Documented behaviour | What the code does |
|----------------------|--------------------|
| Real BLE scanning every 5 to 10 seconds | Not implemented. `bleScanner.ts` always runs its simulator branch, even in release builds ("Fallback until real BLE is wired"). No BLE library is in `package.json` |
| Phone GPS every 30 seconds | Not implemented. No location library is used. The map does not show the phone position |
| Batch POST to `/gateway/batch` every 25 to 30 seconds | The scanner does not send batches. `offlineSync.sendOrBuffer()` can post to `/api/v1/gateway/batch`, but no screen calls it |
| Offline buffer in SQLite | The buffer (`offlineBuffer.ts`) uses AsyncStorage key `offline_sightings`, holds batches for 24 hours and flushes them one by one. Because nothing calls `sendOrBuffer()`, it stays empty |
| Auto-sync when back online | `offlineSyncManager.start()` runs after sign-in. It checks `/health` every 30 seconds and when the app returns to the foreground, and flushes buffered batches. A failed batch stays in the buffer |
| Start and stop patrol session on the server | The Shift button only changes local state. It does not call `/gateway/sessions/start` or `/end` |
| Lock-screen notification and "out of range" alerts | Not implemented. No notification library is used. The "Not Seen Today" list appears on screen only |
| Auto-start on boot, foreground service | Not implemented in code. The Android manifest lists the permissions (below) but the scanner runs only while the Scanner tab is open |
| Push notifications (FCM) | Not implemented in the app. The `remote-notification` background mode is declared for iOS only |

### Permissions declared in `app.json`
These are declared. The code never asks for them at run time, because it uses no location or Bluetooth library.

| Platform | Declared |
|----------|----------|
| iOS | Bluetooth always-usage text, location when-in-use text, location always text. Background modes: `bluetooth-central`, `location`, `fetch`, `remote-notification` |
| Android | `ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `BLUETOOTH_SCAN`, `BLUETOOTH_CONNECT`, `FOREGROUND_SERVICE`, `RECEIVE_BOOT_COMPLETED`, `WAKE_LOCK` |

### Offline behaviour for the rest of the app
- Lists and the map keep what they last loaded when a call fails. They show no error.
- Pull-to-refresh retries.
- The Alerts, Insights and robot buttons need a live connection. A failure shows an alert (robots, Insights) or only a console warning (Alerts).
- Nothing else is cached to disk apart from the token, role, selected farm and Scanner shift state.

## 10.14 Differences by platform
| Feature | iOS | Android | Web |
|---------|:---:|:---:|:---:|
| Sign in, farm picker, tabs | yes | yes | yes |
| Home, Alerts, Cattle, Devices, Fences, Insights | yes | yes | yes |
| Native map with markers, fences, trail | yes | yes | no |
| Map type buttons, layer panel, Find, Fleet panel, robot commands | yes | yes | no (uses embedded dashboard map) |
| Scanner screen | yes | yes | yes |
| API address in dev | `localhost` or Metro host | `10.0.2.2` or Metro host | same host rules as native |

Details from the code:
- **Map on web.** `MapScreen` checks `Platform.OS === 'web'` and shows an `<iframe>` of `http://localhost:5173/map?embed=1&farm=<id>`. That is the dashboard map, so it needs the dashboard dev server running. The iframe reloads when you change farm. The page asks the app for its token with a `postMessage` (`lg-auth-request`). The app answers only if the message comes from that origin and from its own frame. The user does not sign in twice. In production builds this address is still `localhost:5173`.
- **Map shim on web.** `src/shims/react-native-maps.web.tsx` replaces `react-native-maps` on web. It shows the text "Map (native only — use web dashboard for map view)". Metro swaps it in for the web platform only.
- **Android polygon taps.** On Android, a tappable polygon swallows map taps. The Map screen turns polygon taps off while "Send here" is waiting for a tap.
- **Android emulator address.** In a dev build with no Metro host, Android uses `10.0.2.2` to reach the computer's localhost.
- **Google Maps key.** `app.json` holds a Google Maps API key under `android.config.googleMaps`.
- **Scanner in dev and on web.** The scanner always uses its simulator branch. The `useSimulatorMode` flag is `true` on web or in a dev build, but both branches call the same simulator code.
- **iPad.** `supportsTablet` is false.
- **Orientation.** Portrait only.

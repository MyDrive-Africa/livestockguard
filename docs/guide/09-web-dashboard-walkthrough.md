# 9. Web dashboard walkthrough
This chapter walks through every page of the web dashboard in `dashboard/src/`. It is written for a farmer or product reader. Each page has its purpose, who can see it, and numbered click-by-click steps. Chapter 4 gives the one-page overview. This chapter goes into the detail.

Everything here comes from reading the code. Where a button exists but does nothing yet, or a page shows fixed sample data, the text says so. Items that only work while running `npm run dev` are marked **Dev-only**.

## Contents
- [9.1 Before you start](#91-before-you-start)
- [9.2 Sign in and session](#92-sign-in-and-session)
- [9.3 Layout, sidebar and farm picker](#93-layout-sidebar-and-farm-picker)
- [9.4 Theme](#94-theme)
- [9.5 Toasts and the live connection](#95-toasts-and-the-live-connection)
- [9.6 Simulation banner (dev-only)](#96-simulation-banner-dev-only)
- [9.7 Map](#97-map)
- [9.8 Robot herding panel](#98-robot-herding-panel)
- [9.9 Boundary planner](#99-boundary-planner)
- [9.10 Animals](#910-animals)
- [9.11 Import animals from CSV](#911-import-animals-from-csv)
- [9.12 Geofences](#912-geofences)
- [9.13 Alerts](#913-alerts)
- [9.14 Analytics](#914-analytics)
- [9.15 Devices](#915-devices)
- [9.16 Herdsman gateways](#916-herdsman-gateways)
- [9.17 Users](#917-users)
- [9.18 Gaps to know about](#918-gaps-to-know-about)

## 9.1 Before you start
| Item | Detail |
|------|--------|
| URL | `http://localhost:5173` in development |
| API | The dev server proxies `/api` to `http://localhost:8000` |
| Demo login | `africa.mydrive@gmail.com` / `demo123` (all three farms) |
| Routes | `/login`, `/map`, `/boundary-planner`, `/animals`, `/animals/import`, `/geofences`, `/alerts`, `/analytics`, `/devices`, `/gateway`, `/users` |
| Not in the sidebar | `/animals/import` and `/users`. Type the address in the browser to open them |

### Who can see what
The dashboard does not hide pages by role. Every signed-in user sees the same sidebar and can open every route. The API decides what each role may read or change.

Only one control checks the role in the browser. The **Edit** and **Set Location** buttons on the animal detail window show only when the role is `admin` or `farmowner`. The sign-in call stores the role as `user`, so these buttons do not appear after a normal sign-in (see [9.18](#918-gaps-to-know-about)).

## 9.2 Sign in and session
**Purpose:** get a token so the dashboard can call the API.
**Who:** anyone. Every other route redirects to `/login` when there is no token.

### Sign in
1. Open the dashboard address. With no token you land on `/login`.
2. Type your email in **Email**. Both fields are required. The email field must look like an email.
3. Type your password in **Password**.
4. Click **Sign In**. The button reads "Signing in..." while it waits.
5. The page calls `POST /api/auth/login`. On success it stores the access and refresh tokens and opens `/map`.

### Sign-in errors
| What you see | Cause |
|--------------|-------|
| Invalid email or password. | The API answered 401 |
| Cannot reach the server. Check that the backend is running... | No answer from the API |
| The server took too long to respond... | Request timed out |
| The server's own message, or "Sign-in failed (status N)" | Any other API error |

### Session
| Behaviour | Detail |
|-----------|--------|
| Storage | Browser local storage, key `livestockguard-auth`. Holds tokens, user and the selected farm |
| Reload | The session survives a reload |
| Token header | Every request sends `Authorization: Bearer <token>` |
| Expired token | On a 401 the dashboard calls `POST /api/auth/refresh` once, then retries the failed requests with the new token |
| Many calls at once | They share one refresh call. The API rotates refresh tokens, so a second refresh would fail |
| Refresh fails | The stored session is deleted and you return to `/login` |
| Sign out | Click **Sign Out** at the bottom of the sidebar. It clears tokens, user and farm. The route guard then sends you to `/login` |

### Embedded map (mobile app)
The mobile web build can show the map in a frame at `/map?embed=1&farm=<farm_id>`. In that mode:
1. The sidebar, simulation banner and farm picker are hidden.
2. The map opens on the farm the app passed in.
3. The dashboard asks the parent window for its token with `postMessage`. It accepts a reply only from `http://localhost:8082`. The user does not sign in twice.
4. The app passes only an access token. When it expires, the dashboard shows its own sign-in page.

This is meant for local development. The allowed parent address is fixed in code.

## 9.3 Layout, sidebar and farm picker
**Purpose:** the frame around every page after sign-in.
**Who:** any signed-in user.

### Sidebar
| Item | Opens | Note |
|------|-------|------|
| 🗺 Map | `/map` | Home page. `/` redirects here |
| 🐄 Animals | `/animals` | |
| 📍 Geofences | `/geofences` | |
| 📐 Boundary Planner | `/boundary-planner` | |
| 🔔 Alerts | `/alerts` | Red pulsing count badge when alerts are active |
| 📊 Analytics | `/analytics` | |
| 📡 Devices | `/devices` | |
| 📶 Herdsman | `/gateway` | The page title is "Herdsman Gateways" |

1. Click the double-arrow button at the top of the sidebar to collapse it to icons. Click again to expand.
2. When collapsed, hover an icon to see its name. The alert badge becomes a small red dot.
3. At the bottom you find the theme switch, the connection light and **Sign Out**. When collapsed, the theme switch is hidden and Sign Out becomes an icon.

### Connection light
| Light | Text | Meaning |
|-------|------|---------|
| Green | Live | WebSocket connected |
| Yellow, pulsing | Connecting... | Trying to connect or reconnect |
| Red | Disconnected | You signed out or the connection was closed on purpose |

If the WebSocket fails three reconnect attempts, the light goes back to green "Live". The pages then rely on their own refresh timers.

### Alert badge
The badge counts alerts that arrived over the WebSocket in this browser session and are still `active`. It does not count older alerts loaded from the API. After a reload it starts at zero.

### Farm picker
There is no picker in the sidebar. The active farm is stored as `currentFarm`. Two pages let you change it:
| Page | Control | Notes |
|------|---------|-------|
| Map | Dropdown after the "Live Map" title, text `Farm name (Province)` | Hidden when embedded. Loaded from `GET /api/farms` |
| Analytics | Dropdown after the title | Shown when you have more than one farm. One farm shows as plain text |

Other pages (Animals, Geofences, Alerts, Gateway, Import, robot panel) read the stored farm and have no picker of their own. Pick the farm on the Map first, then move to those pages.

## 9.4 Theme
**Purpose:** light, dark or follow the computer.
**Where:** sidebar bottom, and top right of the sign-in page.

1. Click ☀ for light, 🌙 for dark, or 💻 for Auto.
2. The choice is saved in local storage (`lg-theme`). The default is light.
3. In Auto, the page follows the operating system and changes when the system changes.
4. On the Map, the base map follows the theme only between two styles. Dark theme switches Street to Dark. Light theme switches Dark to Street. Satellite and Terrain stay as chosen.

## 9.5 Toasts and the live connection
**Purpose:** short messages that appear at the top right of the screen.

### How a toast behaves
1. A toast has a title, a message and a severity: critical, high, medium, low, info or success. Each has its own colour and icon.
2. At most 10 show at once. The oldest drops off.
3. Click ✕ on a toast to close it.
4. Toasts close by themselves after a set time, unless the time is zero.

### Live alert toasts
When the WebSocket delivers an `alert.created` message, the dashboard adds it to the alert list and shows a toast. The title is the alert type in words, for example "Geofence Breach".
| Severity | Closes after |
|----------|--------------|
| Critical | Never. Close it by hand |
| High | 10 seconds |
| Medium | 7 seconds |
| Low | 5 seconds |
| Info | 4 seconds |

### What the WebSocket carries
| Message | Effect |
|---------|--------|
| `position.update` | Moves the animal's marker on the Map and updates Animals rows |
| `robot.update` | Moves the robot marker |
| `alert.created` | New alert, toast and badge |
| `pong` | Heartbeat reply. Nothing visible |

The dashboard connects to `/ws?token=...&farm=...`. In development it connects straight to port 8000. It sends a ping every 30 seconds and reconnects up to three times, waiting 3, 6, then 9 seconds. It reconnects when you switch farm.

## 9.6 Simulation banner (dev-only)
**Purpose:** tell you when the data on screen comes from simulators and when a simulator has stopped.
**Who:** appears for anyone, but only when the Vite dev server is running. In a production build nothing shows.

**Dev-only.** The banner depends on `/dev/simulator/*` routes that exist only in `vite-simulator-plugin.ts`.

### What you see
1. Every 15 seconds the page asks `GET /dev/simulator/status`. If that fails, the banner stays hidden.
2. If it works, the banner shows under the top of the page. It reads `GET /api/v1/system/simulation-status` every 10 seconds.
3. The headline is one of:
   - "Simulation running - all farms reporting"
   - "Simulation partially idle - some farms have no data today"
   - "Simulation idle - no farm is reporting data today"
4. Each farm with a gateway has a chip. Green with a pulse means data arrived today and shows `animals seen / registered tags`. Amber shows "idle". Hover a chip for the sighting count.
5. The banner turns amber when any farm is stale.

### Restart everything
1. Click **Restart everything**. The button shows "Restarting..." and cannot be clicked again.
2. An info toast says the simulators are being restarted.
3. The page calls `POST /dev/simulator/restart`.
4. On success, a green toast says the Loch Vaal and Sibanyoni simulators are running. After 5 seconds the banner refreshes.
5. If the simulators fail to start, a red toast shows the reason, such as missing Python packages. Run `make setup`.
6. If the dev route cannot be reached, a toast tells you to run `make simulate-loop` in a terminal.

## 9.7 Map
**Purpose:** the main operating view. Shows animals, fences, trails, herdsmen, beam sensors, alerts and robots on one map.
**Who:** any signed-in user.
**Route:** `/map`

### Screen parts
| Part | Where | Content |
|------|-------|---------|
| Toolbar | Top | "Live Map" title, farm picker, refresh button, trail date picker (when a trail is open), **+ Fence**, **📍 Mark** |
| Map controls | Top left over the map | Four tile buttons, then the layer buttons |
| 🤖 Herding button | Over the map | Opens the robot panel ([9.8](#98-robot-herding-panel)) |
| Status bar | Bottom | Animal count, geofence count, trail point count, "Drawing active", tile name, connection text |

### Open the map
1. Click **Map** in the sidebar. A spinner reads "Loading map...".
2. The map opens on satellite tiles.
3. The dashboard loads your farms from `GET /api/farms`. If that fails, it falls back to two built-in demo farms.
4. It flies to the selected farm and sets a zoom by size: over 200 ha zoom 14, over 50 ha zoom 15, smaller or unknown zoom 15 or 16.
5. It loads that farm's animals, geofences, gateways, beam sensors and active alerts.

### Switch farm
1. Pick another farm in the dropdown.
2. The map flies there, clears the old markers and fences, and loads the new farm's data.
3. The choice is saved as the active farm. The robot panel and other pages follow it.

### Refresh
1. Click the circular arrow button. It reloads fences, animals, herdsmen and beams for the selected farm.
2. A short "Refreshed" toast appears.

### Farm pin
1. Each selected farm gets a 📍 pin at its centre. The label shows the farm name and its coordinates to five decimals.
2. The pin shows or hides with the **Structures** layer button.

### Animal markers
| Item | Behaviour |
|------|-----------|
| Source | `GET /api/animals?farm_id=...`. Animals without a last position are skipped |
| Look | A red pin with a 🐄. The pin is orange when battery is below 20% |
| Hover | The animal name shows as a tooltip |
| Overlap | Animals that share a position (for example BLE animals reported at the gateway position) are spread in a small ring, about 20 to 55 m. The offset comes from the animal ID, so the same animal always lands in the same spot |
| Live movement | A `position.update` message moves the marker. There is no page reload |
| Fallback refresh | Every 30 seconds the animals and herdsmen are fetched again |

### Movement trail
1. Click an animal marker.
2. The dashboard calls `GET /api/animals/{id}/history` with `limit=500`. By default it asks for the last 24 hours.
3. A purple line with dots is drawn. The newest point is moved to the marker's drawn position, so the trail ends at the pin.
4. Two purple labels appear: "Start HH:MM" at the oldest point and "Now HH:MM" at the newest.
5. The status bar shows "Trail: N pts".
6. To see another day, use the date box that appears in the toolbar. Pick a date and the trail reloads for that day.
7. Click the **✕** next to the date box to remove the trail.
8. If the API has no history, a toast says "No movement history available for this animal".

The **Trails** layer button only clears an open trail when you switch it off. Clicking a marker draws a trail whatever the button state.

### Tile switching
1. Use the four buttons at the top left. Hover to see names.
2. Options: **Street** (OpenStreetMap), **Satellite** (Google), **Terrain** (OpenTopoMap), **Dark** (CARTO).
3. The base layer swaps and all overlays stay on top.

### Layer buttons
Each button toggles one layer. Hover for its name.
| Button name | Effect |
|-------------|--------|
| Animals | Show or hide animal markers |
| Geofences | Show or hide fence fills, outlines and name labels |
| Active Only / All Fences (letter **A** or **✱**) | **A** loads only active fences. **✱** loads all, including inactive. Reloads the fences |
| Trails | See above |
| Structures | Show or hide marked structures and the farm pin |
| Beam Sensors | Show or hide beam lines and sensor markers |
| Herding Robots | Show or hide robot markers |
| Containment Boundary | Show or hide the robot boundary circle |
| Find Herdsman | Flies to the herdsman. See below |

### Geofences on the map
1. Fences load from `GET /api/geofences?farm_id=...`, with `active=true` when the **A** filter is on.
2. Each fence has a fill, an outline and a label with its name and area. Areas show as km², ha or m².
3. Inclusion fences are green with a solid outline. Exclusion fences are red with a dashed outline. Names with certain words or icons (for example Kraal, Firebreak, Lucerne, Homestead) get their own colour.
4. Click a fence label to hide or show that one fence. A hidden label is struck through.
5. If the API returns no fences for Boschhoek, three built-in demo fences are drawn.

### Draw a geofence
1. Click **+ Fence**. The cursor becomes a crosshair.
2. Click on the map to add each corner. The toolbar shows the point count.
3. From the third point, the toolbar and a panel at the bottom show the live area. The area uses a flat-earth formula.
4. The area guide has a target of 50 to 70 ha. Below 50 ha it is red with "need N more ha". In range it is green with "✓ Target". Above 70 ha it is amber with "over target". This is a guide only. You can save any area.
5. Click **↩** to remove the last point.
6. Click **✓** to save. It needs at least three points.
7. A browser box asks "Geofence name:". If you leave it empty, nothing is saved.
8. A second box asks "Is this an inclusion zone?". **OK** means inclusion. **Cancel** means exclusion.
9. The page calls `POST /api/geofences` with the name, farm, polygon, fence type, `active: true` and `alert_on_breach: true`.
10. A "Geofence Saved" toast appears and fences reload.
11. Click **✕** to cancel without saving.
12. On an API error, a "Save Failed" toast appears.

### Redraw an existing geofence
1. On the Geofences page, click **Redraw** on a fence. This opens `/map?editFence=<id>`.
2. The map starts in drawing mode with a ✏ mark in the toolbar.
3. Click the new corners and click **✓**.
4. A box asks for a new name, pre-filled. Keep it or change it.
5. The page calls `PUT /api/geofences/{id}` with the new polygon and name.

### Mark structures
Used to note houses, fields and similar places, for example for a council list.
1. Click **📍 Mark**. The toolbar shows "Click structures on map" and a "N marked" button. The list panel opens.
2. Click a spot on the map. A box asks for a label (default "Structure"). A second box asks for a type: house, field, road, compound or other (default house).
3. A red marker `X<number>: <label>` is added with a matching icon.
4. In the list panel, click **×** to remove one entry.
5. Click **📥 Export CSV (for council)** to download `sibanyoni_exclusion_structures.csv` with ID, Label, Type, Latitude, Longitude. The filename is fixed whatever the farm.
6. Click **📋 Copy coordinates** to copy the list to the clipboard.
7. Click **Done** to leave the mode.

Marked structures live only in the browser. They are not sent to the API. A reload loses them.

### Herdsman marker
1. Gateways load from `GET /api/gateway?farm_id=...`. Each gateway with a last position shows a blue 🚶 marker with the herdsman's name. Hover for name and serial.
2. Markers refresh every 30 seconds and when you switch farm.

### Find Herdsman
1. Click the map-pin button named **Find Herdsman**.
2. If no herdsman marker exists, a toast says "No active herdsman on this farm".
3. Otherwise the map flies to the first herdsman at zoom 17.
4. A blue label shows the herdsman's coordinates.
5. Each animal more than 100 m from the herdsman gets a red label with its coordinates and distance in metres.
6. A "Herdsman Located" toast shows the position.

### Beam sensors
1. Sensors load from `GET /api/v1/beam?farm_id=...`.
2. Each has a 📡 marker with its name. If both ends of the guarded span are known, a dashed line joins them.
3. The colour follows status: red active, amber maintenance or fault, grey inactive.
4. Click a marker for a popup with serial, type, status, severity on crossing and battery.

### Alert markers
1. Every 15 seconds the page calls `GET /api/alerts?status=active`.
2. Each alert with a location gets a red pulsing dot. If the alert has no coordinates, the page tries the marker of the animal with the same name.
3. Click the dot for a popup with type, message, severity and animal.
4. This call does not pass the farm, so alerts from all your farms can appear.

### Status bar text
| Text | Meaning |
|------|---------|
| Live via WebSocket | Connected |
| Connecting... | Reconnecting |
| Disconnected (polling) | Not connected. Timers keep data fresh |

## 9.8 Robot herding panel
**Purpose:** watch and command the robotic herdsman fleet on the selected farm.
**Who:** any signed-in user can open it. The API decides who may send commands.
**Where:** over the Map.

### Open the panel
1. Click **🤖 Herding** at the top right of the map. The button turns purple.
2. The panel "Herding Fleet" slides in. On narrow embedded screens it docks along the bottom.
3. Click **×** to close it. This also cancels a pending "Send here".

### Summary
Three tiles: **Robots** (total), **Herding** (active), **Jobs** (active jobs). Source: `GET /api/v1/robots/herding/status?farm_id=...`, refreshed every 15 seconds.

### Fleet list
Source: `GET /api/v1/robots?farm_id=...`, refreshed every 30 seconds, plus live `robot.update` messages.
Each row shows the name, serial, a status tag and the battery.
| Status | Colour |
|--------|--------|
| idle | Grey |
| patrolling | Purple |
| enroute, shepherding | Pink |
| charging | Amber |
| fault | Red |
| offline | Dark grey |

Battery text is red below 20%, amber below 50%, green otherwise. An empty fleet shows "No robots registered for this farm."

### Commands
Each command calls `POST /api/v1/robots/{serial}/command`. A toast reports success or failure.
| Button | Command | Effect |
|--------|---------|--------|
| **Send here** | `move_to` | See steps below |
| **Return** | `return_home` | Robot returns to its charging dock |
| **Patrol** | `patrol` | Robot resumes patrolling the boundary |
| **Stop** | `stop` | Stops this robot |

**Send a robot to a spot**
1. Click **Send here** on a robot row. The row is outlined and the map shows a purple bar "Click the map to send <name> there".
2. Click the target point on the map. The robot gets a `move_to` command with that latitude and longitude.
3. A toast says "<name> dispatched to lat, lon". On failure it says "Dispatch failed".
4. Click **Cancel** on the bar to abort.
5. Starting Send here turns off drawing and marking. Only one map-click mode runs at a time.

### Stop all
1. Click the red **■ STOP ALL**.
2. The page calls `POST /api/v1/robots/herding/stop-all?farm_id=...`.
3. A toast says how many robots received the stop. If the call fails, a critical toast stays until you close it.
4. There is no confirmation box.

### Active jobs
When active jobs exist, up to five show at the bottom of the panel with their reason, or type and priority. Source: `GET /api/v1/robots/herding/jobs?status=active`, refreshed every 15 seconds.

### Robot markers and boundary on the map
1. Each robot with a position has a purple 🤖 badge, a heading arrow and its serial. Hover for name, status and battery.
2. Charging robots are light purple. Fault or offline robots are grey. Enroute or shepherding robots are pink.
3. Live telemetry overrides the REST position.
4. The **Containment Boundary** layer draws a purple circle for the farm's circular geofence (`GET /api/v1/geofences`). Inside it, a dashed amber ring marks the buffer band. The default buffer is 15 m.
5. Only circles are drawn. A polygon boundary is not drawn by this layer.

The type list includes a `shepherd` command, but the panel has no button for it.

## 9.9 Boundary planner
**Purpose:** compare candidate farm boundaries for Sibanyoni against 14 mapped structures, without changing anything.
**Who:** any signed-in user.
**Route:** `/boundary-planner`

**Read-only.** The page never writes to the API. It creates no fences and no alerts. All shapes come from fixed data in `planningData.ts`. Live fences are optional and are fetched with `GET /api/geofences` for the Sibanyoni farm only.

### Steps
1. Click **Boundary Planner**. The map opens on satellite tiles centred on Sibanyoni at zoom 14.5.
2. A panel on the left, marked "Planning · read-only", holds the controls.
3. **Boundary options.** Tick or untick each option to show or hide it. Click the option name to open its summary at the bottom left. Click **×** to close the summary.
| Option | Area | Notes |
|--------|------|-------|
| P1 · AS-v2 corridor (baseline) | about 60 ha | Rectangle in the gap between the western and eastern structures. Farm moves about 700 m west of its real centre. Matches the seed data. Shown by default |
| P2 · Concave, real centre (DRAFT) | about 36 ha | Keeps the real centre and cuts a notch around the Cluster A houses with a 30 m margin. Draft, not surveyed. Shown by default |
| P3 · Boundary + exclusion pockets (DRAFT) | about 41 ha | Larger rectangle on the real centre with each cluster as an exclusion pocket. Draft. Hidden by default |

4. Draft options are drawn with dashed lines and carry a warning in the summary.
5. **Structures (X1–X14).** Tick to show the 14 markers with icons for house, compound or field.
6. **Buffer zones.** Tick to show buffers, then choose a mode:
   - **Per cluster (5)**: one padded box per cluster A to E. This is the default.
   - **Per structure (14)**: one circle around each structure.
   Buffer sizes are 20 m or 30 m, set per cluster.
7. **Show live geofences (reference).** Tick to draw the real fences as thin grey dotted lines.
8. Use the two small buttons to switch the base map between satellite and street.
9. If drawing fails, the base map stays usable and the error goes to the browser console.

## 9.10 Animals
**Purpose:** the herd register. Search, filter, add animals and open details.
**Who:** any signed-in user. The API limits the data to your farms.
**Route:** `/animals`

### List
1. Click **Animals**. The page calls `GET /api/animals` with `farm_id`, and with `status` and `gender` from the filters.
2. The header shows `N registered - X ♂ / Y ♀ - Z with GPS`.
3. The table columns are Animal (photo or 🐄 and name), Tag ID, Breed, Gender, Colour, Weight, Status, Battery, Position.
4. Battery is green above 70%, yellow above 30%, red otherwise. Position shows latitude and longitude to five decimals, or "—".
5. The table is not sortable and has no pages.
6. Live position and battery changes from the WebSocket update the rows without a reload.

### Filters
| Control | Options | Where it works |
|---------|---------|----------------|
| Search box | Matches name, tag ID, breed, colour or description | In the browser, on loaded rows |
| Status | Active (default), All Status, Sold, Deceased, Transferred | Sent to the API |
| Gender | All Gender, Male ♂, Female ♀ | Sent to the API |

If the list is empty the table says "No animals match your search" or "No animals registered yet". On a load error a **Retry** link appears.

### Add an animal
1. Click **+ Add Animal**. A window opens: "Add New Animal".
2. Fill in the fields.
| Field | Required | Notes |
|-------|----------|-------|
| Name | Yes | Free text |
| Tag ID | Yes | For example `LV-2025-051` |
| Breed | No | Nguni, Brahman, Bonsmara, Hereford, Angus, Jersey, Holstein, Afrikaner, Drakensberger, Mixed |
| Gender | No | Female (Cow) or Male (Bull) |
| Colour | No | Free text |
| Weight (kg) | No | Number |
| Date of Birth | No | Date picker |
| Photo URL | No | Web address |
| Description | No | Markings, temperament |
| Device Type | No | BLE Ear Tag (default) or GPS Collar |
| BLE MAC Address / Collar Serial | No | The label changes with Device Type. MAC example `AA:BB:CC:DD:EE:FF` |

3. **Add Animal** stays disabled until Name and Tag ID are filled.
4. On save, the page calls `POST /api/animals` with species `cattle` and the active farm. If no farm is stored, it uses the Loch Vaal demo farm ID.
5. If the device field has a value, the page then calls `POST /api/gateway/tags` with that value in upper case and the tag name `Tag-<name>`. This runs for both device types. If the tag call fails, the animal is still saved and the error goes to the console.
6. The window closes and the list reloads. On failure, a browser alert says "Failed to add animal".

### Animal details
1. Click a row. A window opens with a green header showing the photo, name, gender and tag.
2. The body shows the description and a grid: Species, Breed, Gender, Colour, Weight, Date of Birth, Status, Device (serial or "Not assigned").
3. If the animal has a position, "Last Known Position" shows latitude, longitude and speed.
4. Click outside the window or the close button to close it.

### Edit a location (limited)
1. Users with role `admin` or `farmowner` see **✏ Edit** next to the position, or **+ Set Location** when there is none.
2. Enter Latitude and Longitude. Each is a number with six decimals.
3. Click **Save**. The page checks latitude between -90 and 90 and longitude between -180 and 180. Otherwise a browser alert says "Invalid coordinates".
4. On success it calls `PATCH /api/animals/{id}` with `last_latitude` and `last_longitude`.

The detail window does not show a history trail. Trails are on the Map. The page has no button to open the CSV import page.

## 9.11 Import animals from CSV
**Purpose:** add many animals at once.
**Who:** any signed-in user. The API checks permission.
**Route:** `/animals/import` (type the address, there is no link)

The import adds the animals to the active farm. If no farm is stored, the confirm button does nothing. Open the Map first so a farm is selected.

### Steps
1. Open the page. It has three steps: upload, preview, result.
2. **Upload.** Click the dashed box and choose a `.csv` file. Or paste text into the box and click **Parse CSV** (disabled while the box is empty).
3. **Preview.** The page lists parse warnings in a yellow box, then a table of the first 50 rows with name, tag, breed, gender, colour and weight. A note appears if there are more than 50 rows. All rows are imported, not only the 50 shown.
4. Click **Back** to start again.
5. Click **Import N Animals**. The button reads "Importing...".
6. The page calls `POST /api/v1/animals/import/csv` with the farm ID and the rows.
7. **Result.** A card shows Imported, Skipped and Errors counts and lists the error messages. Green means at least one animal was imported. Red means none.
8. Click **Import More** to start again.

### CSV format
```
name,tag_id,species,breed,gender,colour,description,date_of_birth,weight_kg
Bella,LV-2025-001,cattle,Nguni,female,Brown and white,,2022-03-15,420
Max,LV-2025-002,cattle,Brahman,male,White,Lead bull,2020-06-01,580
```
| Column | Required | Default | Notes |
|--------|----------|---------|-------|
| `name` | Yes | | |
| `tag_id` | Yes | | |
| `species` | No | `cattle` | |
| `breed` | No | | |
| `gender` | No | | Use `male` or `female` |
| `colour` | No | | `color` is accepted too |
| `description` | No | | |
| `date_of_birth` | No | | Use `YYYY-MM-DD` |
| `weight_kg` | No | | Number. Sent as a number |

### Validation in the browser
| Rule | Result |
|------|--------|
| Fewer than two lines | "CSV must have a header row and at least one data row" |
| No `name` or no `tag_id` column | "CSV must contain "name" and "tag_id" columns". Nothing is parsed |
| Header names | Lower-cased. Spaces and quotes are removed. Column order does not matter |
| A row with a blank name or tag | Skipped, with the warning "Row N: missing name or tag_id" |
| A row with fewer than two values | Skipped without a warning |
| Commas inside a value | Not supported. The parser splits on every comma. Only quotes at the ends of a value are removed |
| Gender, dates, duplicate tags | Not checked in the browser. The API checks them and reports errors in the result card |

If the API call itself fails, the result shows 0 imported, all rows skipped and the API's `detail` message.

## 9.12 Geofences
**Purpose:** list, switch on or off, rename, redraw and delete fences.
**Who:** any signed-in user. The API checks permission for changes.
**Route:** `/geofences`

### List
1. Click **Geofences**. The page calls `GET /api/geofences` with the active farm.
2. The header shows `N zones - M active`.
3. Each card shows 🟢 inclusion or 🔴 exclusion, the name, the type, "alerts on" or "alerts off", and the area (km², ha or m²).
4. An empty list shows "No geofences yet. Draw one on the map."

### Actions
1. **+ Draw on Map** opens `/map`. Drawing is described in [9.7](#97-map).
2. **Active / Inactive** button: click to flip. The page calls `PATCH /api/geofences/{id}` with `active`.
3. **Edit**: opens "Edit Geofence". Fields below. **Save Changes** calls `PATCH /api/geofences/{id}`. On failure a browser alert appears.
| Field | Type | Options |
|-------|------|---------|
| Name | Text | |
| Type | Dropdown | Inclusion (cattle should stay inside), Exclusion (cattle should stay out) |
| Active (monitoring enabled) | Checkbox | |
| Alert on breach | Checkbox | |

4. **Redraw**: opens the Map in redraw mode for that fence.
5. **Delete**: a browser box asks `Delete geofence "<name>"? This cannot be undone.` On OK the page calls `DELETE /api/geofences/{id}`.

The page has no search or filter. The shape of an existing fence cannot be edited here, only on the Map through Redraw.

## 9.13 Alerts
**Purpose:** see problems and move each one through acknowledge and resolve.
**Who:** any signed-in user. The API limits alerts to your farms.
**Route:** `/alerts`

### Alert types shown by name
Geofence Breach, Theft Detected, Low Battery, Device Offline, Unusual Activity, No Movement, Temperature Alert. Other types show their raw code.

### View
1. Click **Alerts**. The page calls `GET /api/alerts` with the active farm and the filters.
2. The header shows `N active`, with `(M critical)` when critical active alerts exist.
3. Each card has a coloured left edge by severity, a severity tag, a type tag, "Just now / N min ago / Nh ago / Nd ago", the message and the animal name.
4. A status tag at the right reads active (red), acknowledged (yellow) or resolved (green).
5. When there are none, the page says "No alerts. All systems are operating normally."

### Filters
| Control | Options |
|---------|---------|
| Severity | All Severities, Critical, High, Medium, Low |
| Status | All Status, Active, Acknowledged, Resolved |
| **Refresh** | Loads the list again |

The filters are sent to the API. There is no type filter, date filter or link to the map.

### Workflow
1. An alert starts as **active**.
2. Click **Acknowledge**. The page calls `PUT /api/alerts/{id}/acknowledge`. The tag changes to acknowledged.
3. Click **Resolve**. The page calls `PUT /api/alerts/{id}/resolve`. The tag changes to resolved. Resolve is available from active and acknowledged.
4. A resolved alert has no buttons.
5. While a call runs, that card's buttons are disabled.
6. If a call fails, the card does not change and the error goes to the console.

### Real time
New alerts that arrive over the WebSocket are added to the top of the list, even if they do not match the filters. The sidebar badge and a toast update at the same time ([9.5](#95-toasts-and-the-live-connection)).

## 9.14 Analytics
**Purpose:** movement, activity and fence-compliance charts, plus the analytics engine's anomalies and suggestions.
**Who:** any signed-in user.
**Route:** `/analytics`

### Controls
| Control | Behaviour |
|---------|-----------|
| Farm dropdown | Shown with more than one farm. Changes the active farm for all pages |
| **Charts / Insights** | Switches the view. A red count on Insights shows active anomalies |
| **CSV** (Charts view only) | Downloads the movement table as `livestockguard_movement_<date>.csv` with Period, Distance (km), Active Animals |
| **PDF** (Charts view only) | Opens the browser print dialog. Choose "Save as PDF" |
| **24h / 7d / 30d** | Date range. Default 7d |

Chart data is cached for 60 seconds. There is no automatic refresh.

### Summary cards (both views)
| Card | Value | Sparkline |
|------|-------|-----------|
| Total Distance (range) | Sum in km | Distance per period |
| Active Animals | Animals active in the latest period, `/ N` known animals | Active animals per period |
| Grazing % | Share of time grazing | Grazing per period |
| Geofence Compliance | Overall % inside | Rate per fence. Green at 95% or above, red below |

### Charts view
1. **Movement Distance.** Area chart of kilometres per hour (24h) or per day (7d, 30d). Source: `GET /api/v1/analytics/distance`.
2. **Activity Breakdown.** Donut with Grazing (green), Resting (blue), Walking (yellow), Running (red). Source: `GET /api/v1/analytics/activity`. Bucket size is 1 hour for 24h, 6 hours for 7d, 1 day for 30d.
3. **Geofence Compliance.** Bars of Inside % (green) and Outside % (red) per fence. Source: `GET /api/v1/analytics/compliance`. Use the dropdown to choose Boundaries (default), Grazing Camps, Exclusion Zones, Infrastructure or All Geofences. Long names are cut at 15 characters.
4. **Top Animals by Distance.** Horizontal bars for up to 8 animals.
5. **Geofence Compliance Detail.** Table with Geofence, Type (Inclusion or Exclusion), a compliance bar and percent, Points Inside and Total Points. Percent is green at 98% or above, yellow at 95% or above, red below. It has its own category dropdown that shares the same setting as the chart. An empty table reads "No geofence compliance data available".
6. Hover any chart for a tooltip. Chart colours follow the theme.

### Insights view
Source: `GET /api/v1/insights/dashboard`.
1. **Farm Intelligence** header. Shows a "high severity" tag and the date of the latest report, with the report summary in a blue box.
2. Four counters: Active Anomalies, High Severity, Suggestions, High Priority.
3. **Active Anomalies** list. Each item shows the type, a severity tag, the animal, a description and the detection time. Empty text: "No active anomalies detected".
4. **Suggestions** list. Each shows a category, a priority tag, a title, a description, a green "Recommended" action and the time. Empty text: "No pending suggestions".
5. These lists are read-only. There is no button to dismiss or accept an item.

## 9.15 Devices
**Purpose:** a fleet overview of collars and ear tags.
**Who:** any signed-in user.
**Route:** `/devices`

**This page shows fixed sample data.** It does not call the API.

1. The summary cards read Total 28, Online 24, Offline 3, Maintenance 1. These numbers are written into the page.
2. The table lists seven sample devices (LG-001 to LG-007) with animal, type, battery, signal and status.
3. Battery is green above 70%, yellow above 30%, red otherwise. Signal shows Strong, Good or Weak with the dBm value, or N/A when 0.
4. The **+ Register Device** button has no action.
5. There is no command queue on this page. Real device data appears on the Animals and Herdsman pages.

## 9.16 Herdsman gateways
**Purpose:** check the herdsman phones or gateway devices that read BLE ear tags, and reconcile the herd count.
**Who:** any signed-in user.
**Route:** `/gateway`

### Summary cards
Total Gateways, Online Now (seen in the last 5 minutes), Active, and Animals in Range. Source: `GET /api/gateway?farm_id=...`.

### Simulator card (dev-only)
**Dev-only.** The card appears for everyone, but the buttons work only on the Vite dev server.
1. The page checks `GET /dev/simulator/status` every 5 seconds. The text reads "Data flowing - simulator active" or "No recent data - simulator stopped".
2. Click **▶ Start Loop** to call `POST /dev/simulator/start`. The loop simulators start.
3. Click **⏹ Stop** to call `POST /dev/simulator/stop`.
4. If the dev route is missing, the page copies `make simulate-loop` to your clipboard and shows an alert to run it in a terminal.
5. While the simulator runs, the gateway list and cattle count refresh every 15 seconds.

### Cattle Count
Source: `GET /api/gateway/herd-count/{farm_id}`. The card appears when the call succeeds.
1. A coverage tag shows the percent: green at 100% or more, yellow at 80% or more, red below.
2. Four numbers: Total Tagged, Seen Today, This Session, Missing.
3. When animals are missing (not seen in 24 hours or more), a red list shows each animal with tag, breed, gender, colour, hours missing (or "Never detected") and who saw it last.
4. When none are missing, the card reads "✓ All N cattle accounted for today".

### Gateway cards
1. Each card shows a status dot (active green, inactive grey, maintenance yellow, lost red), the name, device type (📱 or 🔌), the herdsman, last seen, battery and last position.
2. Last seen reads Just now, Nm ago, Nh ago or Nd ago. Battery is green above 50%, yellow above 20%, red otherwise.
3. Click **✏ Edit herdsman** to open "Edit Herdsman / Gateway". Edit Gateway Name, Herdsman Name and Herdsman Phone (`+27 82 XXX XXXX`). Save calls `PATCH /api/gateway/{id}`.

### Gateway detail
1. Click a card. The page calls `GET /api/gateway/status/{serial}`.
2. The window shows the name, herdsman, and animals seen today.
3. If a patrol is active, a green box shows the start time, animals seen and total pings.
4. Three numbers: Sightings today, Unique animals, In range now.
5. "Recent Animal Sightings (last hour)" lists each animal with tag, three-bar signal strength (hover for dBm), estimated distance in metres and time since seen. Empty text: "No animals detected recently".
6. Click **Close** or outside the window.

### Not built yet
**+ Register Gateway** has no action. The page has no BLE tag list and no past-patrol list. Tag registration happens when you add an animal ([9.10](#910-animals)).

## 9.17 Users
**Purpose:** list team members, add users, change roles and enable or disable accounts.
**Who:** the route is open to any signed-in user and is not in the sidebar. The page calls `GET /api/v1/users`. If the API refuses, the page shows "Failed to load users" with **Retry**.
**Route:** `/users`

### List
1. Open `/users`. The header shows `N total - M active`.
2. Columns: User, Email, Role, Status (Active or Disabled), Last Login (date in en-ZA format), Actions.

### Invite a user
1. Click **+ Invite User**. The window "Invite New User" opens.
| Field | Required | Notes |
|-------|----------|-------|
| Full Name | Yes | |
| Email | Yes | Must look like an email |
| Password | Yes | The placeholder says "Minimum 8 characters". The page does not check the length |
| Role | No | Viewer (read-only, default), Herdsman (BLE scanning), Farm Owner (full control), Admin (organisation-wide) |

2. **Create User** stays disabled until the three required fields are filled.
3. The page calls `POST /api/v1/users`. On failure a browser alert shows the API's message.
4. The window closes and the list reloads.

### Change a role
1. Pick a new role in the Role dropdown on the user's row.
2. The page calls `PATCH /api/v1/users/{id}` with the role at once. There is no confirmation.

### Enable or disable
1. Click **Disable** on an active user, or **Enable** on a disabled one.
2. The page calls `PATCH /api/v1/users/{id}` with `active`.

### Farm assignments
The dashboard has no screen to assign farms to users. Assignments are stored in the `user_farm_assignments` table and read through `GET /api/v1/assignments/me/farms`. The dashboard uses that call only as a fallback to find your own farms.

## 9.18 Gaps to know about
| Area | What the code does |
|------|--------------------|
| Role in the browser | Sign-in stores the role as `user`. The `admin` or `farmowner` check for location editing therefore never passes after a normal sign-in |
| Page access | No page is hidden by role. The API enforces access |
| Devices page | Fixed sample data. No API calls. Register button has no action |
| Gateway page | **+ Register Gateway** has no action. No tag registry or patrol history list |
| Animals page | No sorting, no pages, no history trail in the detail window, no link to the import page |
| Sidebar | `/users` and `/animals/import` have no sidebar link |
| Farm picker | Only on Map and Analytics |
| Alert badge | Counts only alerts received live in this session |
| Marked structures | Browser memory only. Export filename always `sibanyoni_exclusion_structures.csv` |
| Map alert markers | Request does not pass the farm |
| Robot boundary | Draws circle fences only |
| Map store | `mapStore` exists but the Map page keeps its own state and does not use it |
| Dev-only | Simulation banner, Simulator card on the Gateway page, `/dev/simulator/*` routes |

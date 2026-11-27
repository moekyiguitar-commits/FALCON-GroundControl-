# UAV GCS Pro — UI & Software Architecture

## 1. Product principles
- **Map first.** The map fills the screen; every instrument floats over it as a translucent HUD panel, as in QGroundControl, with Mission Planner's data density reworked into touch-sized panels.
- **Honest data.** Every value has a visible source. When there is no real data the readout shows `—`. Simulated values are always violet with a `SIM` tag. No map imagery is ever drawn without real tiles.
- **Offline by default.** Nothing assumes a network. Data stays in app-private storage.
- **Planning only.** No aircraft link, no command transmission. The `NO LINK` status is permanent by design.

## 2. Visual system (`ui/theme.py`)
| Token | Value | Use |
|---|---|---|
| BG_BLACK / BG_NAVY / SURFACE | #05070D / #0A1324 / #0F1B33 | window / bars / cards |
| CYAN / ELECTRIC | #00E5FF / #2F7BFF | active state, highlights, brand |
| OK_GREEN / WARN_AMBER / ALERT_RED | #22E584 / #FFB020 / #FF4D5E | status |
| SIM_VIOLET | #B57BFF | simulated data, reserved for this only |
| Fonts | Roboto (UI), RobotoMono (coordinates) | both ship with Kivy |
| Touch target | 48 dp minimum | all buttons |

Icons: the Material Design Icons font from KivyMD, with Unicode fallbacks.

## 3. Screen map
```
RootLayout
├── AppBar        logo · name · project/mode · [GPS pill] [LINK pill]
├── ScreenManager (slide transitions, direction follows nav order)
│   ├── dashboard   MapHost + HUD, compass, zoom/layer/locate column,
│   │               scale bar, attribution, project shortcut chips
│   ├── projects    Stage 4
│   ├── tools       convert, distance, area, offset, compass
│   └── settings    coordinates, units, default layer, display, storage, about
└── BottomNav     Map · Projects · Tools · Settings
```
Android Back returns to the dashboard first, then exits.
Overlays use `pos_hint` anchors, so portrait, landscape and tablets reflow without separate layouts.

## 4. Module structure
```
main.py                 App: storage, settings, state, navigation, lifecycle
core/
  app_state.py          Observable state (Kivy properties) – single source of truth
  settings.py           Validated JSON settings, atomic save       (pure Python)
  layers.py             Legal tile sources + required attribution  (pure Python)
  geo_tools.py          scale bar, Vincenty distance and bearing, destination, geodesic area
  coordinate_converter  DD/DMS/UTM/MGRS parse, validate and format (Karney–Krüger 6th order)
  location.py           GPS (plyer.gps + runtime permission) and compass (plyer.spatialorientation)
  map_manager.py        Mercator maths, disk tile cache, HTTP fetcher, threaded loader (pure Python)
  connectivity.py       Android ConnectivityManager check (via pyjnius)
  database.py           Stage 4 – SQLite schema and migrations
  project_manager.py    Stage 4 – projects, history, JSON backup
ui/
  theme.py icons.py components.py shell.py dashboard.py settings_screen.py
  map_engine.py         Kivy tile renderer + gestures + overlay hook (attached to MapHost)
  map_overlays.py       GPS position, measurement line and polygon
  tools_screen.py       Convert / Distance / Area / Offset / Compass
  map_screen.py         Stage 4 – full-screen annotation editor (markers, lines, polygons)
  project_screen.py     Stage 4
tests/                  pytest, covering pure-Python modules
```

### Data flow
```
engines (map / GPS / projects) ──write──▶ AppState ◀──bind── widgets
widgets ──user intent──▶ App methods (navigate, select_layer, update_setting …) ──▶ engines
```
Screens never talk to each other directly.

## 4b. Map engine (Stage 2)
```
MapEngine (UI thread)                       TileLoader (3 worker threads)
  visible tiles, nearest-first  ──request──▶  1. disk cache   (always)
  textures LRU (160)                          2. network      (if allowed, ≤2 parallel)
  ancestor tile scaled up while loading       3. validate → cache → decode RGBA
  ◀──Clock.schedule_once── result ─────────── or "unavailable" (with back-off)
```
- **The view** is normalised Web-Mercator (u, v) plus a fractional zoom, so panning and zoom-around-a-point are exact. Tiles are drawn at up to 2× so labels stay readable on dense screens.
- **Requests** are replaced on every redraw, so panning never leaves the workers busy with stale tiles. Missing tiles back off for 20 s (or 6 h for a 404), so an offline device doesn't spin.
- **Network state:** Android uses ConnectivityManager (validated internet), polled every 20 s only while the app is in the foreground. Offline mode is a hard switch.
- **Disk cache:** `maps/cache/<source>/<z>/<x>/<y>.tile`, written atomically, with an LRU limit you choose (100 MB to 1 GB). Hybrid shares the imagery cache with Satellite.
- **Images:** only real PNG, JPEG or WEBP is accepted, so an HTML error page never gets cached as a tile.
- **After Android resume:** textures are flushed and reloaded from disk, which guards against GL context loss.

## 4c. Geodesy (Stage 3)
These are pure-Python implementations, so there are no native dependencies to build for Android. Each one is checked against a published reference in `tests/`.

| Function | Method | Verified against |
|---|---|---|
| UTM ↔ lat/lon | Krüger series, 6th order (Karney 2011) | `utm` package docs (to the mm); 3,000 random round trips < 1e-10° |
| MGRS | NGA lettering (AA scheme), truncation, band-resolved northing | NGA `31NAA6602100000`; `mgrs` package docs `15TWG0000049776` |
| Distance and bearing | Vincenty inverse/direct; flagged spherical fallback near antipodes | Flinders Peak–Buninyong (54,972.271 m, 306°52′05.37″) |
| Area | Geodesic edges densified, then ellipsoidal Lambert Azimuthal Equal-Area and shoelace | Earth octant = surface/8 (rel. 1e-6); 1 km square ± 0.5 m² |

- **Polar regions (UPS, above 84°N and below 80°S):** reported as unsupported rather than approximated.
- **Bearings:** true. The compass heading is magnetic, labelled as such, with no declination model.

**Battery:** GPS starts only on request and stops whenever the app is paused. The compass sensor runs only while its tab is visible.
**Honesty:** `gps_state = 'fix'` is set only from the device's location provider. There is no simulated source, and violet is reserved for one if it is ever added.

### Stage 2 contract (MapHost)
`MapHost.attach_engine(widget)`. The engine must:
- keep `AppState.center_lat/lon`, `zoom`, `meters_per_pixel` (per **screen** pixel), `map_bearing`, `min_zoom`/`max_zoom` updated
- implement `zoom_by(delta)` and `center_on(lat, lon)`
- react to `AppState.layer`

Zoom buttons stay disabled until an engine is attached.

## 5. Storage
`App.user_data_dir` (app-private on Android, so no storage permission is needed):
```
settings.json   projects/   maps/   maps/cache/   exports/
```

## 6. Map data legality
- Street: OpenStreetMap (© OpenStreetMap contributors). Their tile policy forbids bulk downloads, so OSM offline packages come from user-imported MBTiles.
- Terrain: OpenTopoMap (CC-BY-SA).
- Satellite and Hybrid: Esri World Imagery and reference labels, under Esri's terms.

Each layer's attribution is shown on the map and in Settings › About.

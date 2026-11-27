# UAV GCS Pro

A geographic planning and visualisation app for Android, built with Python and Kivy.
It does not connect to or command any aircraft.

**Current build: Stage 3, coordinates, geo tools, GPS and compass (v0.3.0).** See `ARCHITECTURE.md` for the design.

| Stage | Scope | Status |
|---|---|---|
| 1 | UI framework, dashboard, settings, navigation | ✅ |
| 2 | Map engine and layer management | ✅ |
| 3 | Coordinate systems (DD/DMS/UTM/MGRS) and geo tools | ✅ |
| 4 | Projects, SQLite and the map editor | next |
| 5 | Offline map packages | |
| 6 | Import/export (GeoJSON, KML, CSV, JSON) and tests | |
| 7 | Final APK configuration | |

## Run on a desktop (fastest way to see the UI)
Use Python 3.10–3.12.
```bash
cd UAV_GCS_Pro
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py           # opens a phone-sized 412×880 window
python -m pytest tests   # unit tests
```
Esc acts as the Android Back button.

## Build a debug APK (Linux or GitHub Codespaces)
Push this folder to a GitHub repository, then open a Codespace on it (or use Ubuntu 22.04/24.04).
```bash
sudo apt update
sudo apt install -y git zip unzip openjdk-17-jdk python3-pip python3-venv \
    autoconf automake libtool pkg-config zlib1g-dev libncurses-dev \
    cmake libffi-dev libssl-dev build-essential
python3 -m venv ~/bz && source ~/bz/bin/activate
pip install --upgrade buildozer "cython<3.1" setuptools

cd UAV_GCS_Pro
buildozer -v android debug
```
- The first build downloads the Android SDK and NDK and compiles Python. It takes 20–40 minutes and needs about 10 GB of disk. Later builds take a few minutes.
- The APK is written to `bin/uavgcspro-0.3.0-arm64-v8a_armeabi-v7a-debug.apk`.
- In a Codespace, right-click the APK in the file explorer and choose **Download**.
- If the build fails, run `buildozer android clean` and try again. The real error is usually about 30 lines above the last line of the log.

## Install and test on Android
**USB (recommended):** On the phone, open Settings › About › tap *Build number* 7 times, then turn on *Developer options › USB debugging*. Then run:
```bash
adb install -r bin/*.apk
adb logcat -s python      # live Python logs and tracebacks
```
**Without a PC:** Copy the APK to the phone and open it. Allow "Install unknown apps" for your file manager when Android asks.

### Test checklist (Stage 3)
**Coordinates**
- [ ] Settings › Coordinates: switch between DD, DMS, UTM and MGRS. The HUD's first rows follow your choice, and MGRS is always shown.
- [ ] Tap the HUD. The centre coordinate is copied in your chosen format, with a toast.
- [ ] Tools › Convert: enter `42, -93`. It shows `15T WG 00000 49776`. Enter `31NAA6602100000`. It shows 0°, 0°. Each copy icon works. **Show on map** centres the map there.
- [ ] Invalid input such as `16 61 0 N 96 E` outlines the field in red and explains the problem.

**Measurement**
- [ ] Tap the Measure chip, then tap the map. Distance and the last leg's length and bearing update live. ⌖ adds the reticle point. Undo and Clear work.
- [ ] Switch to Area. The polygon fills, and the perimeter and area show in your units. ✓ closes the panel.
- [ ] Tools › Distance, Area and Offset: calculate, then **Show on map** draws the result and zooms to fit.

**GPS and compass (Android device)**
- [ ] Tap Locate. Android asks for location permission once. The pill shows `GPS …` then `GPS ±Nm`. The map centres on you, with a blue dot and an accuracy circle.
- [ ] Deny the permission. The HUD shows `PERMISSION DENIED`, and no position is shown.
- [ ] Press Home. The GPS icon in the Android status bar disappears, which confirms GPS is released. Return to the app and it resumes.
- [ ] Tools › Compass: the heading updates as you turn. Leave the tab and the sensor stops.

### Test checklist (Stage 2)
**Map**
- [ ] The map opens on the world view (later, on the last place you viewed). Tiles appear, starting from the centre.
- [ ] One finger pans. Pinch zooms around your fingers. Double-tap zooms in. The +/- buttons animate one level at a time.
- [ ] The HUD shows the live latitude and longitude of the centre reticle, plus the zoom level and layer. The scale bar changes as you zoom.
- [ ] The layers button switches between Street, Satellite, Terrain and Hybrid. Hybrid shows place labels over the imagery. The credit line at the bottom right changes with the layer.
- [ ] Panning far east or west wraps around the world. Panning past the poles stops.

**Offline**
- [ ] Browse an area, then turn on aeroplane mode. The NET pill shows `OFFLINE`, and areas you've already viewed still display.
- [ ] Pan to an area you haven't viewed. It stays blank (no fake imagery), and the chip shows `OFFLINE · CACHED TILES ONLY`.
- [ ] Turn the network back on. Within about 20 seconds the pill shows `ONLINE` and the blank tiles load.
- [ ] Settings › Offline mode: the pill shows `OFFLINE MODE` and nothing is downloaded.
- [ ] Settings › Tile cache shows the size used. **Clear** asks for confirmation first.
- [ ] Close and reopen the app. It returns to the same place and zoom.

**Lifecycle**
- [ ] Press Home, wait, then return. The map redraws correctly.

### Stage 1 test checklist (still valid)
- [ ] The bottom nav slides between screens. Back returns to Map, then exits.
- [ ] Settings persist after the app is killed.
- [ ] Rotating to landscape reflows the overlays with no clipping.

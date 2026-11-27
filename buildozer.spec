[app]

# ---------------------------------------------------------------- identity
title = UAV GCS Pro
package.name = uavgcspro
package.domain = org.uavgcspro
version = 0.3.0

# ---------------------------------------------------------------- sources
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf,json
source.exclude_dirs = tests, bin, .buildozer, .git, venv, .venv, __pycache__
source.exclude_patterns = *.spec,README.md,ARCHITECTURE.md

# ---------------------------------------------------------------- dependencies
# certifi: CA bundle for HTTPS tile downloads on Android.
# Runtime set as of Stage 2. Later stages append (e.g. mapview) here and in
# requirements.txt; Stage 7 freezes the final list.
requirements = python3,kivy==2.3.0,kivymd==1.2.0,pillow,plyer,certifi

# ---------------------------------------------------------------- presentation
icon.filename = %(source.dir)s/assets/images/icon.png
presplash.filename = %(source.dir)s/assets/images/presplash.png
android.presplash_color = #05070D
orientation = portrait, landscape, portrait-reverse, landscape-reverse
fullscreen = 0

# ---------------------------------------------------------------- permissions
# INTERNET / ACCESS_NETWORK_STATE : download map tiles when online (Stage 2/5)
# ACCESS_FINE/COARSE_LOCATION     : show own position; requested at runtime
#                                   only when the user taps "locate" (Stage 3)
# No storage permission: all data lives in app-private storage.
android.permissions = INTERNET, ACCESS_NETWORK_STATE, ACCESS_FINE_LOCATION, ACCESS_COARSE_LOCATION

# ---------------------------------------------------------------- android build
android.api = 34
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = True
android.enable_androidx = True

[buildozer]
log_level = 2
warn_on_root = 1

"""
UAV GCS Pro - entry point.

Geographic planning and visualisation for Android (Kivy).
This application does not connect to or command any aircraft.
"""
import os
import sys
import threading

from kivy.utils import platform

# Desktop development: phone-like window. Must run before Window is created.
if platform not in ("android", "ios"):
    from kivy.config import Config
    Config.set("graphics", "width", "412")
    Config.set("graphics", "height", "880")
    Config.set("input", "mouse", "mouse,multitouch_on_demand")

from kivy.app import App  # noqa: E402
from kivy.clock import Clock  # noqa: E402
from kivy.core.window import Window  # noqa: E402
from kivy.logger import Logger  # noqa: E402
from kivy.properties import ObjectProperty, StringProperty  # noqa: E402
from kivy.uix.screenmanager import SlideTransition  # noqa: E402

# Make "core" and "ui" importable however the app is launched.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core import connectivity  # noqa: E402
from core.app_state import AppState  # noqa: E402
from core.location import LocationService  # noqa: E402
from core.map_manager import MapManager  # noqa: E402
from core.layers import get_layer  # noqa: E402
from core.settings import Settings  # noqa: E402
from ui import icons, theme  # noqa: E402

__version__ = "0.3.0"
USER_AGENT = "UAVGCSPro/%s (Android; org.uavgcspro.uavgcspro)" % __version__
NETWORK_POLL_S = 20

SCREEN_ORDER = ("dashboard", "projects", "tools", "settings")


class UAVGCSApp(App):
    title = "UAV GCS Pro"
    state = ObjectProperty(None)
    prefs = ObjectProperty(None)
    map_manager = ObjectProperty(None, allownone=True)
    map_engine = ObjectProperty(None, allownone=True)
    data_dir = StringProperty("")
    version_string = StringProperty(__version__)

    # ---------------------------------------------------------------- build
    def build(self):
        icons.register_icon_font()
        Window.clearcolor = theme.BG_BLACK

        self.data_dir = self._prepare_storage()
        self.prefs = Settings(self.data_dir).load()
        if self.prefs.load_error:
            Logger.warning("UAVGCS: settings reset to defaults (%s)",
                           self.prefs.load_error)

        self.state = AppState(
            layer=self.prefs.get("default_layer"),
            coord_format=self.prefs.get("coord_format"),
            units=self.prefs.get("units"),
            show_reticle=self.prefs.get("show_reticle"),
        )

        self.map_manager = MapManager(
            os.path.join(self.data_dir, "maps", "cache"), USER_AGENT,
            on_result=self._on_tile_result,
            cache_limit_mb=self.prefs.get("cache_limit_mb"),
            on_network=self._on_network_result)
        self._net_ev = None
        self._apply_network_mode()
        self.location = LocationService(self.state, on_message=self._toast)
        Window.softinput_mode = "below_target"

        # UI modules are imported after the icon font and state exist.
        from ui.dashboard import DashboardScreen
        from ui.settings_screen import SettingsScreen
        from ui.shell import PendingScreen, RootLayout
        from ui.tools_screen import ToolsScreen

        root = RootLayout()
        self.sm = root.ids.sm
        self.nav = root.ids.nav

        self.dashboard = DashboardScreen(name="dashboard")
        self.sm.add_widget(self.dashboard)
        self.sm.add_widget(PendingScreen(
            name="projects", icon="folder-multiple", title="Projects",
            body="Create, open, rename, back up and delete map projects. "
                 "Projects are stored in a local SQLite database.",
            stage="AVAILABLE IN STAGE 4"))
        self.sm.add_widget(ToolsScreen(name="tools"))
        self.sm.add_widget(SettingsScreen(name="settings"))

        self.nav.current = "dashboard"
        self.nav.add_item("dashboard", "map", "Map")
        self.nav.add_item("projects", "folder-multiple", "Projects")
        self.nav.add_item("tools", "tools", "Tools")
        self.nav.add_item("settings", "cog", "Settings")
        self.nav.bind(on_select=lambda inst, target: self.navigate(target))

        Window.bind(on_keyboard=self._on_keyboard)
        Clock.schedule_once(self._attach_map_engine, 0)
        self._start_network_poll()
        return root

    # ---------------------------------------------------------------- map
    def _attach_map_engine(self, *_):
        from ui.map_engine import MapEngine
        try:
            engine = MapEngine(self.map_manager, self.state,
                               lat=self.prefs.get("last_lat"),
                               lon=self.prefs.get("last_lon"),
                               zoom=self.prefs.get("last_zoom"))
        except Exception as exc:
            Logger.exception("UAVGCS: map engine failed to start: %s", exc)
            return
        self.map_engine = engine
        self.dashboard.map_host.attach_engine(engine)
        from ui.map_overlays import GpsOverlay
        engine.add_overlay(GpsOverlay(self.state, engine))
        self.dashboard.bind_engine(engine)

    def _on_tile_result(self, key, tile, status):
        engine = self.map_engine          # read once: called from worker threads
        if engine is not None:
            engine.on_tile_result(key, tile, status)

    def _remember_view(self):
        if self.map_engine is None:
            return
        lat, lon, zoom = self.map_engine.view()
        try:
            self.prefs.set("last_lat", round(max(-85.0, min(85.0, lat)), 6))
            self.prefs.set("last_lon", round(max(-180.0, min(180.0, lon)), 6))
            self.prefs.set("last_zoom", round(max(0.0, min(22.0, zoom)), 2))
        except ValueError as exc:
            Logger.warning("UAVGCS: could not remember map view (%s)", exc)

    def clear_tile_cache(self):
        from ui.components import show_toast

        def work():
            removed = self.map_manager.cache.clear()
            Clock.schedule_once(lambda dt: show_toast(
                "Tile cache cleared (%d tiles)." % removed), 0)
        threading.Thread(target=work, name="cache-clear", daemon=True).start()

    # ---------------------------------------------------------------- network
    def _apply_network_mode(self):
        if self.prefs.get("offline_mode"):
            self.state.network_state = "disabled"
        else:
            if self.state.network_state == "disabled":
                self.state.network_state = "unknown"
            self._check_network()
        self.map_manager.set_network_allowed(
            self.state.network_state not in ("disabled", "offline"))

    def _check_network(self, *_):
        if self.prefs.get("offline_mode"):
            return
        online = connectivity.is_online()
        if online is True:
            self.state.network_state = "online"
        elif online is False:
            self.state.network_state = "offline"
        elif self.state.network_state == "offline":
            # Desktop: no OS signal, so periodically allow a retry.
            self.state.network_state = "unknown"
        self.map_manager.set_network_allowed(
            self.state.network_state not in ("disabled", "offline"))

    def _on_network_result(self, ok):
        """Loader feedback (worker thread): a fetch succeeded or failed."""
        def apply(_dt):
            if self.state.network_state == "disabled":
                return
            if ok:
                self.state.network_state = "online"
            elif platform != "android":
                self.state.network_state = "offline"
            else:
                self._check_network()
        Clock.schedule_once(apply, 0)

    def _start_network_poll(self):
        self._stop_network_poll()
        self._check_network()
        self._net_ev = Clock.schedule_interval(self._check_network, NETWORK_POLL_S)

    def _stop_network_poll(self):
        if self._net_ev is not None:
            self._net_ev.cancel()
            self._net_ev = None

    def _prepare_storage(self):
        """App-private storage; no Android storage permission is needed."""
        base = self.user_data_dir
        for sub in ("projects", "maps", "maps/cache", "exports"):
            try:
                os.makedirs(os.path.join(base, sub), exist_ok=True)
            except OSError as exc:
                Logger.error("UAVGCS: cannot create %s (%s)", sub, exc)
        return base

    # ---------------------------------------------------------------- navigation
    def navigate(self, name):
        if name not in self.sm.screen_names or name == self.sm.current:
            return
        old = SCREEN_ORDER.index(self.sm.current) if self.sm.current in SCREEN_ORDER else 0
        new = SCREEN_ORDER.index(name) if name in SCREEN_ORDER else 0
        self.sm.transition = SlideTransition(
            direction="left" if new > old else "right", duration=0.22)
        self.sm.current = name
        self.nav.current = name

    def _on_keyboard(self, window, key, *args):
        # 27 = Escape on desktop / Back button on Android
        if key == 27:
            if self.sm.current != "dashboard":
                self.navigate("dashboard")
                return True
            return False  # let Android close the app
        return False

    # ---------------------------------------------------------------- actions
    def select_layer(self, layer_id):
        layer = get_layer(layer_id)
        self.state.layer = layer.id
        from ui.components import show_toast
        show_toast("Layer: %s" % layer.label)

    def update_setting(self, key, value):
        self.prefs.set(key, value)      # validates, raises ValueError
        self.prefs.save()
        if hasattr(self.state, key):
            setattr(self.state, key, value)
        if key == "offline_mode":
            self._apply_network_mode()
        elif key == "cache_limit_mb":
            self.map_manager.set_cache_limit_mb(value)

    def _toast(self, text, level="info"):
        from ui.components import show_toast
        show_toast(text, level=level)

    def copy_text(self, text):
        from kivy.core.clipboard import Clipboard
        try:
            Clipboard.copy(text)
            self._toast("Copied: %s" % text)
        except Exception as exc:
            Logger.warning("UAVGCS: clipboard failed (%s)", exc)
            self._toast("Could not access the clipboard.", level="alert")

    def show_points_on_map(self, points, mode="line"):
        """Show tool results on the dashboard map using the measure overlay."""
        self.navigate("dashboard")
        if len(points) >= 2:
            self.dashboard.start_measure(points, mode)
        if self.map_engine is not None:
            Clock.schedule_once(lambda dt: self.map_engine.fit_points(points), 0)

    def save_active_project(self):
        from ui.components import show_toast
        show_toast("Project storage is enabled in Stage 4.", level="warn")

    # ---------------------------------------------------------------- lifecycle
    def _persist(self):
        try:
            if self.prefs is not None:
                self._remember_view()
                self.prefs.save()
        except OSError as exc:
            Logger.error("UAVGCS: failed to save settings (%s)", exc)

    def on_pause(self):
        # Persist and allow Android to pause us instead of killing the app.
        self._stop_network_poll()      # no background work while paused
        self.location.pause()          # release GPS while in background
        self._persist()
        return True

    def on_resume(self):
        self._start_network_poll()
        self.location.resume()
        if self.map_engine is not None:
            self.map_engine.flush_textures()

    def on_stop(self):
        self._stop_network_poll()
        self.location.stop()
        self._persist()
        if self.map_manager is not None:
            self.map_manager.shutdown()


if __name__ == "__main__":
    UAVGCSApp().run()

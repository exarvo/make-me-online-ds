"""The system tray icon and its menu."""

import logging
import os
from dataclasses import replace
from threading import Thread
from typing import ClassVar

import pystray

from make_me_online import __version__
from make_me_online.engine import Engine
from make_me_online.icon import AppIcon, IconFile
from make_me_online.settings import Settings, SettingsError, SettingsStore
from make_me_online.usage import UsageMonitor

log = logging.getLogger(__name__)


class TrayApp:
    """Connects the tray menu to the engine and the settings file.

    pystray calls menu actions with (icon, item) and menu properties with (item).
    """

    _INTERVALS: ClassVar[dict[str, tuple[int, int]]] = {
        "15-45 seconds": (15, 45),
        "30-90 seconds": (30, 90),
        "60-180 seconds": (60, 180),
    }

    def __init__(
        self,
        name: str,
        engine: Engine,
        store: SettingsStore,
        artwork: AppIcon,
        usage: UsageMonitor,
    ) -> None:
        self._name = name
        self._engine = engine
        self._store = store
        self._artwork = artwork
        self._usage = usage
        self._icon = pystray.Icon(
            name, self._current_icon(), self._tooltip(), self._build_menu()
        )

    def run(self) -> None:
        """Show the icon and block until the user chooses Exit."""
        worker = Thread(target=self._engine.run, name="engine", daemon=True)
        worker.start()
        try:
            self._icon.run()
        finally:
            self._engine.stop()
            worker.join(timeout=5)

    def _build_menu(self) -> pystray.Menu:
        intervals = [
            pystray.MenuItem(
                label,
                self._on_interval,
                checked=self._is_current_interval,
                radio=True,
            )
            for label in self._INTERVALS
        ]
        return pystray.Menu(
            pystray.MenuItem(self._status_label, None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(self._toggle_label, self._on_toggle, default=True),
            pystray.MenuItem("Interval", pystray.Menu(*intervals)),
            pystray.MenuItem(
                self._hours_label, self._on_hours, checked=self._hours_enabled
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Open settings file", self._on_open_settings),
            pystray.MenuItem("Reload settings", self._on_reload_settings),
            pystray.MenuItem("Resource usage", self._on_usage),
            pystray.MenuItem("About", self._on_about),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit", self._on_exit),
        )

    # Menu properties

    def _status_label(self, _item: object) -> str:
        state = "Active" if self._engine.enabled else "Paused"
        return f"{self._name} v{__version__} - {state}"

    def _toggle_label(self, _item: object) -> str:
        return "Pause" if self._engine.enabled else "Start"

    def _hours_label(self, _item: object) -> str:
        settings = self._engine.settings
        return (
            f"Only {settings.active_hours_start}-{settings.active_hours_end} "
            "on active days"
        )

    def _hours_enabled(self, _item: object) -> bool:
        return self._engine.settings.active_hours_enabled

    def _is_current_interval(self, item: pystray.MenuItem) -> bool:
        settings = self._engine.settings
        current = (settings.min_interval_seconds, settings.max_interval_seconds)
        return self._INTERVALS[item.text] == current

    # Menu actions

    def _on_toggle(self, _icon: object, _item: object) -> None:
        self._engine.enabled = not self._engine.enabled
        log.info("Turned %s", "on" if self._engine.enabled else "off")
        self._refresh()

    def _on_interval(self, _icon: object, item: pystray.MenuItem) -> None:
        low, high = self._INTERVALS[item.text]
        self._change_settings(min_interval_seconds=low, max_interval_seconds=high)

    def _on_hours(self, _icon: object, _item: object) -> None:
        enabled = self._engine.settings.active_hours_enabled
        self._change_settings(active_hours_enabled=not enabled)

    def _on_open_settings(self, _icon: object, _item: object) -> None:
        os.startfile(self._store.path)

    def _on_reload_settings(self, _icon: object, _item: object) -> None:
        try:
            settings = self._store.load()
        except SettingsError as error:
            self._report(error)
            return
        self._apply(settings)
        self._icon.notify("Settings reloaded", self._name)

    def _on_usage(self, _icon: object, _item: object) -> None:
        try:
            summary = self._usage.report().summary()
        except OSError as error:
            log.error("Could not measure resource usage: %s", error)
            self._icon.notify(str(error), "Resource usage not available")
            return
        log.info("Resource usage since start: %s", summary.replace("\n", "; "))
        self._icon.notify(summary, "Resource usage since start")

    def _on_about(self, _icon: object, _item: object) -> None:
        settings = self._engine.settings
        self._icon.notify(
            f"Version {__version__} | Interval {settings.min_interval_seconds}-"
            f"{settings.max_interval_seconds}s",
            self._name,
        )

    def _on_exit(self, _icon: object, _item: object) -> None:
        self._icon.stop()

    # Helpers

    def _change_settings(self, **changes: int) -> None:
        try:
            # Start from the file so that manual edits are not overwritten.
            settings = replace(self._store.load(), **changes)
            self._store.save(settings)
        except SettingsError as error:
            self._report(error)
            return
        self._apply(settings)

    def _apply(self, settings: Settings) -> None:
        self._engine.apply(settings)
        self._refresh()

    def _report(self, error: SettingsError) -> None:
        log.error("Settings not changed: %s", error)
        self._icon.notify(str(error), "Settings not changed")

    def _refresh(self) -> None:
        self._icon.icon = self._current_icon()
        self._icon.title = self._tooltip()
        self._icon.update_menu()

    def _tooltip(self) -> str:
        state = "Active" if self._engine.enabled else "Paused"
        settings = self._engine.settings
        return (
            f"{self._name} v{__version__} ({state}, "
            f"{settings.min_interval_seconds}-{settings.max_interval_seconds}s)"
        )

    def _current_icon(self) -> IconFile:
        return self._artwork.for_state(enabled=self._engine.enabled)

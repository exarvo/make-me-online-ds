from datetime import datetime
from pathlib import Path
from random import Random

import pytest
from fakes import FakeClock, FakeDesktop, FakeTimer, FakeUsageSource
from pystray import Menu, MenuItem

from make_me_online.engine import Engine
from make_me_online.icon import AppIcon
from make_me_online.settings import Settings, SettingsStore
from make_me_online.tray import TrayApp
from make_me_online.usage import UsageMonitor


class TrayDriver:
    """Selects menu items by label, as a user would."""

    def __init__(self, store: SettingsStore) -> None:
        self.store = store
        clock = FakeClock(datetime(2027, 1, 4, 12))
        self.engine = Engine(FakeDesktop(), store.load(), clock, Random(1))
        self.usage = FakeUsageSource()
        monitor = UsageMonitor(self.usage, FakeTimer())
        self.icon = TrayApp("Test", self.engine, store, AppIcon(), monitor)._icon
        self.messages: list[str] = []
        # The dummy backend does not implement these two.
        self.icon.notify = self._record_message
        self.icon.update_menu = self._ignore_menu_update

    def item(self, label: str) -> MenuItem:
        return next(item for item in self._items(self.icon.menu) if item.text == label)

    def select(self, label: str) -> None:
        self.item(label)(self.icon)

    def _items(self, menu: Menu) -> list[MenuItem]:
        items = []
        for item in menu.items:
            items.append(item)
            if item.submenu:
                items.extend(self._items(item.submenu))
        return items

    def _record_message(self, message: str, _title: str | None = None) -> None:
        self.messages.append(message)

    def _ignore_menu_update(self) -> None:
        pass


@pytest.fixture
def tray(tmp_path: Path) -> TrayDriver:
    return TrayDriver(SettingsStore(tmp_path / "settings.json"))


def test_pause_and_start(tray: TrayDriver) -> None:
    tray.select("Pause")
    assert not tray.engine.enabled
    assert "Paused" in tray.icon.title
    tray.select("Start")
    assert tray.engine.enabled
    assert "Active" in tray.icon.title


def test_about_shows_version(tray: TrayDriver) -> None:
    tray.select("About")
    assert len(tray.messages) == 1
    assert "Version" in tray.messages[0]


def test_icon_changes_when_paused(tray: TrayDriver) -> None:
    active = tray.icon.icon
    tray.select("Pause")
    assert tray.icon.icon is not active


def test_resource_usage_is_shown(tray: TrayDriver) -> None:
    tray.select("Resource usage")
    assert "Memory: 10.0 MB private" in tray.messages[0]


def test_resource_usage_error_is_shown(tray: TrayDriver) -> None:
    tray.usage.error = OSError("denied")
    tray.select("Resource usage")
    assert tray.messages == ["denied"]


def test_interval_is_applied_and_saved(tray: TrayDriver) -> None:
    assert tray.item("30-90 seconds").checked
    tray.select("60-180 seconds")
    assert tray.item("60-180 seconds").checked
    assert not tray.item("30-90 seconds").checked
    assert tray.engine.settings.max_interval_seconds == 180
    assert tray.store.load() == tray.engine.settings


def test_active_hours_toggle(tray: TrayDriver) -> None:
    label = "Only 09:00-17:30 on active days"
    tray.select(label)
    assert tray.item(label).checked
    assert tray.store.load().active_hours_enabled


def test_menu_change_keeps_manual_edits(tray: TrayDriver) -> None:
    tray.store.save(Settings(max_nudge_pixels=50))
    tray.select("15-45 seconds")
    assert tray.engine.settings.max_nudge_pixels == 50


def test_reload_settings(tray: TrayDriver) -> None:
    tray.store.save(Settings(max_nudge_pixels=50))
    tray.select("Reload settings")
    assert tray.engine.settings.max_nudge_pixels == 50


def test_invalid_file_is_reported_and_ignored(tray: TrayDriver) -> None:
    tray.store.path.write_text("broken", encoding="utf-8")
    tray.select("Reload settings")
    tray.select("15-45 seconds")
    assert len(tray.messages) == 2
    assert tray.engine.settings == Settings()
    assert tray.store.path.read_text(encoding="utf-8") == "broken"

from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from make_me_online.settings import Settings, SettingsError, SettingsStore

# 4 January 2027 is a Monday.
MONDAY = 4


@pytest.fixture
def store(tmp_path: Path) -> SettingsStore:
    return SettingsStore(tmp_path / "new" / "settings.json")


def test_load_creates_defaults(store: SettingsStore) -> None:
    assert store.load() == Settings()
    assert store.path.exists()


def test_save_and_load_round_trip(store: SettingsStore) -> None:
    expected = Settings(min_interval_seconds=10, active_days=(6,))
    store.save(expected)
    assert store.load() == expected


def test_load_accepts_bom(store: SettingsStore) -> None:
    store.save(Settings())
    store.path.write_text('{"max_nudge_pixels": 20}', encoding="utf-8-sig")
    assert store.load().max_nudge_pixels == 20


@pytest.mark.parametrize(
    "text", ["not json", "[]", '{"unknown": 1}', '{"active_days": 1}']
)
def test_load_rejects_bad_files(store: SettingsStore, text: str) -> None:
    store.save(Settings())
    store.path.write_text(text, encoding="utf-8")
    with pytest.raises(SettingsError):
        store.load()


@pytest.mark.parametrize(
    "values",
    [
        {"min_interval_seconds": 100, "max_interval_seconds": 50},
        {"max_interval_seconds": 300},
        {"min_interval_seconds": 0},
        {"min_interval_seconds": "30"},
        {"min_interval_seconds": True},
        {"max_nudge_pixels": 1},
        {"keep_awake": "yes"},
        {"active_hours_start": "9am"},
        {"active_days": (7,)},
    ],
)
def test_invalid_values(values: dict[str, Any]) -> None:
    with pytest.raises(SettingsError):
        Settings(**values)


def test_always_active_when_hours_disabled() -> None:
    assert Settings().is_active_at(datetime(2027, 1, MONDAY + 6, 3))


@pytest.mark.parametrize(
    ("day", "hour", "minute", "expected"),
    [
        (MONDAY, 8, 59, False),
        (MONDAY, 9, 0, True),
        (MONDAY, 17, 29, True),
        (MONDAY, 17, 30, False),
        (MONDAY + 5, 12, 0, False),
    ],
)
def test_daytime_hours(day: int, hour: int, minute: int, expected: bool) -> None:
    settings = Settings(active_hours_enabled=True)
    assert settings.is_active_at(datetime(2027, 1, day, hour, minute)) is expected


@pytest.mark.parametrize(
    ("day", "hour", "expected"),
    [
        (MONDAY, 23, True),
        (MONDAY + 1, 5, True),
        (MONDAY + 1, 7, False),
        (MONDAY + 1, 23, False),
        (MONDAY, 5, False),
    ],
)
def test_overnight_hours(day: int, hour: int, expected: bool) -> None:
    settings = Settings(
        active_hours_enabled=True,
        active_hours_start="22:00",
        active_hours_end="06:00",
        active_days=(0,),
    )
    assert settings.is_active_at(datetime(2027, 1, day, hour)) is expected

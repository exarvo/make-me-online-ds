"""User settings and the JSON file that stores them."""

import json
from dataclasses import asdict, dataclass
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import ClassVar


class SettingsError(ValueError):
    """The settings are invalid or cannot be read."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Settings:
    MIN_INTERVAL: ClassVar[int] = 5
    # Teams goes Away after about 300 seconds idle, so stay well below that.
    MAX_INTERVAL: ClassVar[int] = 240
    MIN_NUDGE: ClassVar[int] = 2
    MAX_NUDGE: ClassVar[int] = 400

    min_interval_seconds: int = 30
    max_interval_seconds: int = 90
    max_nudge_pixels: int = 80
    keep_awake: bool = True
    start_active: bool = True
    active_hours_enabled: bool = False
    active_hours_start: str = "09:00"
    active_hours_end: str = "17:30"
    # Monday is 0 and Sunday is 6.
    active_days: tuple[int, ...] = (0, 1, 2, 3, 4)

    def __post_init__(self) -> None:
        self._check_types()
        if not (
            self.MIN_INTERVAL
            <= self.min_interval_seconds
            <= self.max_interval_seconds
            <= self.MAX_INTERVAL
        ):
            raise SettingsError(
                f"intervals must satisfy {self.MIN_INTERVAL} <= min <= max "
                f"<= {self.MAX_INTERVAL} seconds"
            )
        if not self.MIN_NUDGE <= self.max_nudge_pixels <= self.MAX_NUDGE:
            raise SettingsError(
                f"max_nudge_pixels must be from {self.MIN_NUDGE} to {self.MAX_NUDGE}"
            )
        if any(day not in range(7) for day in self.active_days):
            raise SettingsError("active_days must be numbers from 0 to 6")
        self._active_hours()

    def _check_types(self) -> None:
        for name in (
            "min_interval_seconds",
            "max_interval_seconds",
            "max_nudge_pixels",
        ):
            # type() rather than isinstance(), because bool is a subclass of int.
            if type(getattr(self, name)) is not int:
                raise SettingsError(f"{name} must be a whole number")
        for name in ("keep_awake", "start_active", "active_hours_enabled"):
            if type(getattr(self, name)) is not bool:
                raise SettingsError(f"{name} must be true or false")
        if type(self.active_days) is not tuple or any(
            type(day) is not int for day in self.active_days
        ):
            raise SettingsError("active_days must be a list of whole numbers")

    def _active_hours(self) -> tuple[time, time]:
        try:
            return (
                time.fromisoformat(self.active_hours_start),
                time.fromisoformat(self.active_hours_end),
            )
        except (TypeError, ValueError) as error:
            raise SettingsError("active hours must look like 09:00") from error

    def is_active_at(self, moment: datetime) -> bool:
        if not self.active_hours_enabled:
            return True
        start, end = self._active_hours()
        current = moment.time()
        if start <= end:
            return moment.weekday() in self.active_days and start <= current < end
        # An overnight period belongs to the day on which it starts.
        if current >= start:
            return moment.weekday() in self.active_days
        yesterday = moment - timedelta(days=1)
        return current < end and yesterday.weekday() in self.active_days


class SettingsStore:
    """Loads and saves settings at a fixed path."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> Settings:
        """Read the file, creating it with defaults if it does not exist."""
        try:
            if not self.path.exists():
                self.save(Settings())
            # utf-8-sig also accepts files saved by editors that add a BOM.
            data = json.loads(self.path.read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict):
                raise SettingsError("settings must be a JSON object")
            if isinstance(data.get("active_days"), list):
                data["active_days"] = tuple(data["active_days"])
            return Settings(**data)
        except SettingsError:
            raise
        except (OSError, TypeError, ValueError) as error:
            raise SettingsError(str(error)) from error

    def save(self, settings: Settings) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(asdict(settings), indent=2) + "\n", encoding="utf-8"
            )
            temporary.replace(self.path)
        except OSError as error:
            raise SettingsError(str(error)) from error

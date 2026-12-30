from collections.abc import Callable
from datetime import datetime

from make_me_online.usage import Usage


class FakeDesktop:
    def __init__(self, idle: float = 0.0) -> None:
        self.idle = idle
        self.failures = 0
        self.nudges: list[tuple[int, int]] = []
        self.keep_awake: list[bool] = []
        self.after_nudge: Callable[[], None] | None = None

    def idle_seconds(self) -> float:
        return self.idle

    def nudge(self, dx: int, dy: int) -> None:
        if self.failures:
            self.failures -= 1
            raise OSError("locked")
        self.nudges.append((dx, dy))
        self.idle = 0.0
        if self.after_nudge:
            self.after_nudge()

    def set_keep_awake(self, enabled: bool) -> None:
        self.keep_awake.append(enabled)


class StuckDesktop(FakeDesktop):
    """Accepts nudges, but they do not reset the idle time."""

    def nudge(self, dx: int, dy: int) -> None:
        self.nudges.append((dx, dy))


class FakeClock:
    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


class FakeTimer:
    def __init__(self) -> None:
        self.now = 100.0

    def seconds(self) -> float:
        return self.now


class FakeUsageSource:
    def __init__(self) -> None:
        self.cpu_seconds = 1.0
        self.cpu_cycles = 0
        self.error: OSError | None = None

    def read(self) -> Usage:
        if self.error:
            raise self.error
        return Usage(
            processes=2,
            cpu_seconds=self.cpu_seconds,
            cpu_cycles=self.cpu_cycles,
            private_bytes=10 * 1024**2,
            working_set_bytes=20 * 1024**2,
        )

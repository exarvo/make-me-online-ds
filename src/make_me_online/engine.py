"""Decides when to nudge the cursor. Contains no Windows-specific code."""

import logging
from datetime import datetime
from random import Random
from threading import Event
from typing import Protocol

from make_me_online.settings import Settings

log = logging.getLogger(__name__)


class Desktop(Protocol):
    def idle_seconds(self) -> float: ...

    def nudge(self, dx: int, dy: int) -> None: ...

    def set_keep_awake(self, enabled: bool) -> None: ...


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now()


class Engine:
    """Nudges the cursor once the system has been idle for a random interval.

    A nudge resets the system idle time, as real input does. Comparing idle time
    with a random target therefore spaces out the nudges and also keeps the app
    out of the way while someone is using the PC.

    Between checks the engine sleeps until the next nudge could be due. Changing
    the settings, pausing or stopping wakes it immediately.
    """

    # How often to check whether active hours have started.
    _INACTIVE_SECONDS = 60.0

    def __init__(
        self,
        desktop: Desktop,
        settings: Settings,
        clock: Clock,
        random: Random,
        min_wait_seconds: float = 1.0,
        retry_seconds: float = 5.0,
    ) -> None:
        self._desktop = desktop
        self._clock = clock
        self._random = random
        self._min_wait_seconds = min_wait_seconds
        self._retry_seconds = retry_seconds
        self._stopping = False
        self._wake = Event()
        self._keeping_awake = False
        self._failing = False
        self._enabled = settings.start_active
        self.apply(settings)

    @property
    def settings(self) -> Settings:
        return self._settings

    @property
    def enabled(self) -> bool:
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._enabled = value
        self._wake.set()

    def apply(self, settings: Settings) -> None:
        self._settings = settings
        self._target = self._next_target()
        self._wake.set()

    def tick(self) -> bool:
        """Run one check. Returns True if the cursor was nudged."""
        settings = self._settings
        active = self._is_active()
        self._keep_awake(active and settings.keep_awake)
        if not active or self._desktop.idle_seconds() < self._target:
            return False
        self._desktop.nudge(self._random_offset(), self._random_offset())
        self._target = self._next_target()
        return True

    def run(self) -> None:
        """Loop until stop() is called. Keep-awake is tied to this thread."""
        while not self._stopping:
            self._wake.wait(self._check())
            # Clear before the next check, so that no change is missed.
            self._wake.clear()
        try:
            self._keep_awake(False)
        except OSError as error:
            log.warning("Could not release keep-awake: %s", error)

    def stop(self) -> None:
        self._stopping = True
        self._wake.set()

    def seconds_until_next_check(self) -> float | None:
        """Return how long to sleep, or None to sleep until something changes."""
        if not self._enabled:
            return None
        if not self._is_active():
            return self._INACTIVE_SECONDS
        remaining = self._target - self._desktop.idle_seconds()
        return max(self._min_wait_seconds, remaining)

    def _is_active(self) -> bool:
        return self._enabled and self._settings.is_active_at(self._clock.now())

    def _check(self) -> float | None:
        """Run tick() and return how long to sleep afterwards."""
        try:
            nudged = self.tick()
            wait = self.seconds_until_next_check()
        except OSError as error:
            # Expected while the PC is locked. Log once, then keep trying.
            if not self._failing:
                log.warning("Could not move the cursor, will retry: %s", error)
                self._failing = True
            return self._retry_seconds
        if nudged:
            log.debug("Nudged the cursor")
            if self._failing:
                log.info("Cursor movement is working again")
                self._failing = False
        return wait

    def _next_target(self) -> float:
        return self._random.uniform(
            self._settings.min_interval_seconds, self._settings.max_interval_seconds
        )

    def _random_offset(self) -> int:
        low = max(Settings.MIN_NUDGE, self._settings.max_nudge_pixels // 3)
        distance = self._random.randint(low, self._settings.max_nudge_pixels)
        return self._random.choice((-1, 1)) * distance

    def _keep_awake(self, wanted: bool) -> None:
        if wanted != self._keeping_awake:
            self._desktop.set_keep_awake(wanted)
            self._keeping_awake = wanted

"""Checks that a nudge resets the system idle time."""

import logging
import time
from enum import IntEnum

from make_me_online.engine import Desktop

log = logging.getLogger(__name__)


class SelfTestResult(IntEnum):
    """Also used as the process exit code."""

    PASSED = 0
    FAILED = 1
    PC_IN_USE = 2


class SelfTest:
    """Waits for the PC to be idle, nudges once and compares idle times."""

    def __init__(
        self,
        desktop: Desktop,
        idle_before: float = 3.0,
        idle_after: float = 2.0,
        timeout: float = 30.0,
    ) -> None:
        self._desktop = desktop
        self._idle_before = idle_before
        self._idle_after = idle_after
        self._timeout = timeout

    def run(self) -> SelfTestResult:
        try:
            result = self._measure()
        except OSError as error:
            log.error("Self-test error: %s", error)
            result = SelfTestResult.FAILED
        log.info("Self-test result: %s", result.name)
        return result

    def _measure(self) -> SelfTestResult:
        deadline = time.monotonic() + self._timeout
        while (before := self._desktop.idle_seconds()) < self._idle_before:
            if time.monotonic() >= deadline:
                return SelfTestResult.PC_IN_USE
            time.sleep(0.2)
        self._desktop.nudge(5, 5)
        after = self._desktop.idle_seconds()
        log.info("Idle time went from %.1fs to %.1fs", before, after)
        if after < self._idle_after:
            return SelfTestResult.PASSED
        return SelfTestResult.FAILED

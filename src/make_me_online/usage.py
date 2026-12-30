"""Measures the CPU and memory the app uses. Contains no Windows-specific code."""

import time
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True, kw_only=True)
class Usage:
    """Totals for a group of processes at one moment."""

    processes: int
    cpu_seconds: float
    cpu_cycles: int
    private_bytes: int
    working_set_bytes: int


class UsageSource(Protocol):
    def read(self) -> Usage: ...


class Timer(Protocol):
    def seconds(self) -> float: ...


class MonotonicTimer:
    def seconds(self) -> float:
        return time.monotonic()


@dataclass(frozen=True, slots=True, kw_only=True)
class UsageReport:
    """What was used between two readings."""

    start: Usage
    end: Usage
    elapsed_seconds: float

    @property
    def cpu_seconds(self) -> float:
        return self.end.cpu_seconds - self.start.cpu_seconds

    @property
    def cpu_percent(self) -> float:
        """Average share of one CPU core."""
        if self.elapsed_seconds <= 0:
            return 0.0
        return 100 * self.cpu_seconds / self.elapsed_seconds

    @property
    def megacycles_per_minute(self) -> float:
        """Finer than CPU time, which Windows counts in steps of about 16 ms."""
        if self.elapsed_seconds <= 0:
            return 0.0
        cycles = self.end.cpu_cycles - self.start.cpu_cycles
        return cycles / 1_000_000 * 60 / self.elapsed_seconds

    @property
    def private_megabytes(self) -> float:
        return self.end.private_bytes / 1024**2

    @property
    def working_set_megabytes(self) -> float:
        return self.end.working_set_bytes / 1024**2

    def summary(self) -> str:
        return (
            f"CPU: {self.cpu_percent:.3f}% of one core "
            f"({self.cpu_seconds:.2f}s in {self.elapsed_seconds / 60:.1f} min)\n"
            f"Memory: {self.private_megabytes:.1f} MB private, "
            f"{self.working_set_megabytes:.1f} MB working set"
        )


class UsageMonitor:
    """Reports usage since the monitor was created."""

    def __init__(self, source: UsageSource, timer: Timer) -> None:
        self._source = source
        self._timer = timer
        self._start = source.read()
        self._started_at = timer.seconds()

    def report(self) -> UsageReport:
        return UsageReport(
            start=self._start,
            end=self._source.read(),
            elapsed_seconds=self._timer.seconds() - self._started_at,
        )

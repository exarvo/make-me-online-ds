"""Measures the CPU and memory used by the packaged app. Windows only.

uv run python tools/measure.py                               # the running app
uv run python tools/measure.py --exe dist/MakeMeOnline.exe   # start, measure, stop
"""

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from make_me_online.usage import MonotonicTimer, Usage, UsageMonitor
from make_me_online.win32 import ProcessGroup, ProcessList


class MeasureCommand:
    _PROCESS_NAME = "MakeMeOnline.exe"
    _SETTLE_SECONDS = 10

    def __init__(self, processes: ProcessList) -> None:
        self._processes = processes

    def run(self, arguments: list[str]) -> int:
        options = self._parse(arguments)
        if options.exe is None:
            return self._measure(self._PROCESS_NAME, options.seconds)
        return self._measure_new(options.exe.resolve(), options.seconds)

    def _measure_new(self, exe: Path, seconds: int) -> int:
        # The app allows one copy at a time, whatever the file is called.
        if self._processes.named(self._PROCESS_NAME) or self._processes.named(exe.name):
            print("The app is already running. Exit it first.", file=sys.stderr)
            return 1
        print(f"File size:      {exe.stat().st_size / 1024**2:.1f} MB")
        launcher = subprocess.Popen([exe])
        try:
            time.sleep(self._SETTLE_SECONDS)
            return self._measure(exe.name, seconds)
        finally:
            self._stop(launcher)

    def _measure(self, name: str, seconds: int) -> int:
        process_ids = self._processes.named(name)
        if not process_ids:
            print(f"{name} is not running.", file=sys.stderr)
            return 1
        group = ProcessGroup(process_ids)
        self._print_start(group.read())
        monitor = UsageMonitor(group, MonotonicTimer())
        time.sleep(seconds)
        report = monitor.report()
        print(f"CPU:            {report.cpu_percent:.3f}% of one core")
        print(f"CPU cycles:     {report.megacycles_per_minute:.1f} million per minute")
        print(f"Private memory: {report.private_megabytes:.1f} MB")
        print(f"Working set:    {report.working_set_megabytes:.1f} MB")
        return 0

    def _print_start(self, usage: Usage) -> None:
        print(f"Processes:      {usage.processes}")
        print(f"CPU so far:     {usage.cpu_seconds:.2f} s")

    def _stop(self, launcher: subprocess.Popen[bytes]) -> None:
        # Stop the app itself first. The one-file launcher then deletes its
        # temporary folder and exits, which it cannot do if it is killed.
        for process_id in self._processes.children(launcher.pid):
            os.kill(process_id, signal.SIGTERM)
        try:
            launcher.wait(timeout=10)
        except subprocess.TimeoutExpired:
            launcher.kill()

    def _parse(self, arguments: list[str]) -> argparse.Namespace:
        parser = argparse.ArgumentParser(description="Measure CPU and memory use.")
        parser.add_argument("--exe", type=Path, help="start this file and measure it")
        parser.add_argument("--seconds", type=int, default=60, help="default: 60")
        return parser.parse_args(arguments)


if __name__ == "__main__":
    sys.exit(MeasureCommand(ProcessList()).run(sys.argv[1:]))

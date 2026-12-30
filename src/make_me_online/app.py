"""Start-up: command line, logging and wiring the objects together."""

import argparse
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from random import Random

from make_me_online.engine import Engine, SystemClock
from make_me_online.icon import AppIcon
from make_me_online.self_test import SelfTest
from make_me_online.settings import Settings, SettingsError, SettingsStore
from make_me_online.tray import TrayApp
from make_me_online.usage import MonotonicTimer, UsageMonitor
from make_me_online.win32 import (
    InstanceLock,
    MessageBox,
    ProcessGroup,
    ProcessList,
    WindowsDesktop,
)

log = logging.getLogger(__name__)


class Application:
    NAME = "Make Me Online"

    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._store = SettingsStore(folder / "settings.json")
        self._desktop = WindowsDesktop()
        self._lock = InstanceLock("Local\\MakeMeOnline")
        self._messages = MessageBox(self.NAME)

    def run(self, arguments: list[str]) -> int:
        options = self._parse(arguments)
        self._set_up_logging(verbose=options.verbose)
        if options.self_test:
            return SelfTest(self._desktop).run()
        if not self._lock.acquire():
            self._messages.show("Already running. Look for it in the system tray.")
            return 0
        self._run_tray()
        return 0

    def _run_tray(self) -> None:
        engine = Engine(self._desktop, self._load_settings(), SystemClock(), Random())
        log.info("Started")
        try:
            processes = ProcessGroup(ProcessList().with_launcher(os.getpid()))
            usage = UsageMonitor(processes, MonotonicTimer())
            TrayApp(self.NAME, engine, self._store, AppIcon(), usage).run()
        except Exception:
            log.exception("Stopped by an unexpected error")
            raise
        log.info("Exited")

    def _load_settings(self) -> Settings:
        try:
            return self._store.load()
        except SettingsError as error:
            log.error("Using default settings: %s", error)
            self._messages.show(
                f"Could not use {self._store.path}\n\n{error}\n\nUsing defaults."
            )
            return Settings()

    def _parse(self, arguments: list[str]) -> argparse.Namespace:
        parser = argparse.ArgumentParser(prog="MakeMeOnline")
        parser.add_argument("--verbose", action="store_true", help="log every nudge")
        parser.add_argument(
            "--self-test",
            action="store_true",
            help="nudge once, log the result and exit (0 means it passed)",
        )
        return parser.parse_args(arguments)

    def _set_up_logging(self, *, verbose: bool) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            self._folder / "make-me-online.log",
            maxBytes=256_000,
            backupCount=1,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger = logging.getLogger("make_me_online")
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG if verbose else logging.INFO)


def main() -> int:
    folder = Path(os.environ["LOCALAPPDATA"]) / "MakeMeOnline"
    return Application(folder).run(sys.argv[1:])

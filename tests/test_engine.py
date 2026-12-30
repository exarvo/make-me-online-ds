from datetime import datetime
from random import Random
from threading import Thread

import pytest
from fakes import FakeClock, FakeDesktop

from make_me_online.engine import Engine
from make_me_online.settings import Settings


@pytest.fixture
def desktop() -> FakeDesktop:
    return FakeDesktop()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(datetime(2027, 1, 4, 12))


@pytest.fixture
def engine(desktop: FakeDesktop, clock: FakeClock) -> Engine:
    return Engine(
        desktop, Settings(), clock, Random(1), min_wait_seconds=0, retry_seconds=0
    )


def test_does_nothing_while_user_is_active(
    engine: Engine, desktop: FakeDesktop
) -> None:
    desktop.idle = 29
    assert not engine.tick()
    assert desktop.nudges == []


def test_nudges_once_after_maximum_interval(
    engine: Engine, desktop: FakeDesktop
) -> None:
    desktop.idle = 90
    assert engine.tick()
    assert not engine.tick()
    assert len(desktop.nudges) == 1


def test_gaps_and_offsets_are_random_and_within_limits(
    engine: Engine, desktop: FakeDesktop
) -> None:
    gaps = []
    for _ in range(3600):
        desktop.idle += 1
        idle = desktop.idle
        if engine.tick():
            gaps.append(idle)
    assert len(set(gaps)) > 5
    assert all(30 <= gap <= 91 for gap in gaps)
    assert len(set(desktop.nudges)) > 5
    assert all(26 <= abs(value) <= 80 for move in desktop.nudges for value in move)


def test_pause_stops_nudges_and_releases_keep_awake(
    engine: Engine, desktop: FakeDesktop
) -> None:
    engine.tick()
    engine.enabled = False
    desktop.idle = 1000
    assert not engine.tick()
    assert desktop.keep_awake == [True, False]


def test_does_nothing_outside_active_hours(
    engine: Engine, desktop: FakeDesktop, clock: FakeClock
) -> None:
    engine.apply(Settings(active_hours_enabled=True))
    clock.moment = datetime(2027, 1, 4, 20)
    desktop.idle = 1000
    assert not engine.tick()
    assert desktop.keep_awake == []


def test_keep_awake_can_be_disabled(engine: Engine, desktop: FakeDesktop) -> None:
    engine.apply(Settings(keep_awake=False))
    engine.tick()
    assert desktop.keep_awake == []


def test_run_retries_after_errors_and_releases_keep_awake(
    engine: Engine, desktop: FakeDesktop
) -> None:
    desktop.idle = 1000
    desktop.failures = 2
    desktop.after_nudge = engine.stop
    engine.run()
    assert desktop.failures == 0
    assert len(desktop.nudges) == 1
    assert desktop.keep_awake == [True, False]


def test_sleeps_until_the_next_nudge_could_be_due(
    engine: Engine, desktop: FakeDesktop
) -> None:
    desktop.idle = 10
    wait = engine.seconds_until_next_check()
    assert wait is not None
    assert 20 <= wait <= 80
    desktop.idle += wait
    assert engine.tick()


def test_sleeps_until_changed_while_paused(engine: Engine) -> None:
    engine.enabled = False
    assert engine.seconds_until_next_check() is None


def test_checks_once_a_minute_outside_active_hours(
    engine: Engine, clock: FakeClock
) -> None:
    engine.apply(Settings(active_hours_enabled=True))
    clock.moment = datetime(2027, 1, 4, 20)
    assert engine.seconds_until_next_check() == 60


def test_start_and_stop_wake_a_paused_engine(
    engine: Engine, desktop: FakeDesktop
) -> None:
    engine.enabled = False
    desktop.idle = 1000
    desktop.after_nudge = engine.stop
    worker = Thread(target=engine.run, daemon=True)
    worker.start()
    worker.join(timeout=0.1)
    assert worker.is_alive()
    engine.enabled = True
    worker.join(timeout=5)
    assert not worker.is_alive()
    assert len(desktop.nudges) == 1

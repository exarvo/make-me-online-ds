import pytest
from fakes import FakeTimer, FakeUsageSource

from make_me_online.usage import UsageMonitor


def test_report_covers_time_since_monitor_was_created() -> None:
    source, timer = FakeUsageSource(), FakeTimer()
    monitor = UsageMonitor(source, timer)
    source.cpu_seconds += 0.6
    source.cpu_cycles += 4_000_000
    timer.now += 120
    report = monitor.report()
    assert report.cpu_seconds == pytest.approx(0.6)
    assert report.cpu_percent == pytest.approx(0.5)
    assert report.megacycles_per_minute == pytest.approx(2)
    assert report.private_megabytes == 10
    assert "0.500% of one core (0.60s in 2.0 min)" in report.summary()


def test_report_with_no_elapsed_time() -> None:
    report = UsageMonitor(FakeUsageSource(), FakeTimer()).report()
    assert report.cpu_percent == 0
    assert report.megacycles_per_minute == 0

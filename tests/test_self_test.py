from fakes import FakeDesktop, StuckDesktop

from make_me_online.self_test import SelfTest, SelfTestResult


def test_passes_when_nudge_resets_idle_time() -> None:
    assert SelfTest(FakeDesktop(idle=10)).run() is SelfTestResult.PASSED


def test_fails_when_idle_time_is_not_reset() -> None:
    assert SelfTest(StuckDesktop(idle=10)).run() is SelfTestResult.FAILED


def test_fails_when_nudge_is_blocked() -> None:
    desktop = FakeDesktop(idle=10)
    desktop.failures = 1
    assert SelfTest(desktop).run() is SelfTestResult.FAILED


def test_reports_when_pc_is_in_use() -> None:
    desktop = FakeDesktop(idle=0)
    assert SelfTest(desktop, timeout=0).run() is SelfTestResult.PC_IN_USE
    assert desktop.nudges == []

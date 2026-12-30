from io import BytesIO

import pytest

from make_me_online.icon import AppIcon


def test_icons_are_valid_and_different() -> None:
    icons = AppIcon()
    active, paused = BytesIO(), BytesIO()
    icons.for_state(enabled=True).save(active, format="ICO")
    icons.for_state(enabled=False).save(paused, format="ICO")
    # Every .ico file starts with these four bytes.
    assert active.getvalue().startswith(b"\x00\x00\x01\x00")
    assert paused.getvalue().startswith(b"\x00\x00\x01\x00")
    assert active.getvalue() != paused.getvalue()


def test_other_formats_are_rejected() -> None:
    with pytest.raises(ValueError, match="PNG"):
        AppIcon().for_state(enabled=True).save(BytesIO(), format="PNG")

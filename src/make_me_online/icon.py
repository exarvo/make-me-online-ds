"""The tray icons, loaded from ready-made files so the app does not need Pillow."""

from pathlib import Path
from typing import BinaryIO


class IconFile:
    """An .ico file that pystray can use in place of a Pillow image."""

    def __init__(self, path: Path) -> None:
        self._content = path.read_bytes()

    def save(self, file: BinaryIO, format: str) -> None:
        """Write the icon. pystray calls this to hand the icon to Windows."""
        if format != "ICO":
            raise ValueError(f"unsupported icon format: {format}")
        file.write(self._content)


class AppIcon:
    """Provides the green (active) and grey (paused) tray icons."""

    FOLDER = Path(__file__).parent / "assets"

    def __init__(self) -> None:
        self._active = IconFile(self.FOLDER / "active.ico")
        self._paused = IconFile(self.FOLDER / "paused.ico")

    def for_state(self, *, enabled: bool) -> IconFile:
        return self._active if enabled else self._paused

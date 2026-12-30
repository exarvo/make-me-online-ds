"""Redraws the logo files. Run after changing the design:

uv run python tools/render_icons.py
"""

from pathlib import Path
from typing import ClassVar

from PIL import Image, ImageDraw


class LogoRenderer:
    """Draws the logo and writes the files used by the app, .exe and README."""

    _TRAY_SIZES: ClassVar[tuple[int, ...]] = (16, 20, 24, 32, 40, 48, 64)
    _EXE_SIZES: ClassVar[tuple[int, ...]] = (16, 24, 32, 48, 64, 128, 256)
    _POINTER: ClassVar[tuple[tuple[int, int], ...]] = (
        (92, 64),
        (92, 184),
        (122, 154),
        (142, 194),
        (160, 185),
        (140, 145),
        (178, 145),
    )

    def __init__(self, repo: Path) -> None:
        self._brand = repo / "assets"
        self._tray = repo / "src" / "make_me_online" / "assets"

    def run(self) -> None:
        active = self._draw(background="#1f8f4e", ring="#6ee7a8")
        paused = self._draw(background="#6b7280", ring="#d1d5db")
        active.save(self._brand / "logo.png")
        self._save_ico(active, self._brand / "icon.ico", self._EXE_SIZES)
        self._save_ico(active, self._tray / "active.ico", self._TRAY_SIZES)
        self._save_ico(paused, self._tray / "paused.ico", self._TRAY_SIZES)

    def _draw(self, *, background: str, ring: str) -> Image.Image:
        # Draw at 4x size and shrink, so that the edges are smooth.
        image = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.ellipse((61, 61, 963, 963), fill=background, outline=ring, width=51)
        draw.polygon([(x * 4, y * 4) for x, y in self._POINTER], fill="white")
        return image.resize((256, 256), Image.Resampling.LANCZOS)

    def _save_ico(self, image: Image.Image, path: Path, sizes: tuple[int, ...]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path, format="ICO", sizes=[(size, size) for size in sizes])


if __name__ == "__main__":
    LogoRenderer(Path(__file__).parent.parent).run()

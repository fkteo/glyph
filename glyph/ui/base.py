"""Screen base class and small animation helpers."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Tuple

from ..keys import Key
from ..render import Canvas
from ..theme import Palette

if TYPE_CHECKING:  # pragma: no cover
    from ..app import App

Cursor = Optional[Tuple[int, int]]


def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


class Screen:
    """One page of the app.  Screens draw the whole canvas every frame."""

    #: number of the global digit shortcut that opens this screen (if any)
    shortcut: Optional[str] = None
    #: whether digit shortcuts 1-4 should be routed globally on this screen
    allow_global_keys = True

    def __init__(self, app: "App") -> None:
        self.app = app
        self.opened_at = app.now()

    # lifecycle ------------------------------------------------------------
    def on_enter(self) -> None:
        """Called when the screen becomes the top of the stack for the first time."""

    def on_resume(self) -> None:
        """Called when a screen pushed above this one is closed."""

    def on_cover(self) -> None:
        """Called when another screen is pushed above this one."""

    # per-frame ------------------------------------------------------------
    def handle(self, key: Key) -> bool:
        """Handle a key; return True if it was consumed."""
        return False

    def update(self, now: float) -> None:
        pass

    def animating(self, now: float) -> bool:
        """True while the screen needs a high frame rate."""
        return False

    def draw(self, c: Canvas, p: Palette) -> Cursor:
        raise NotImplementedError

    # helpers --------------------------------------------------------------
    def age(self) -> float:
        return self.app.now() - self.opened_at


class ScrollView:
    """Draw tall content into an off-screen canvas, then show a window of it."""

    def __init__(self) -> None:
        self.offset = 0
        self.content_height = 0

    def blit(self, src: Canvas, dst: Canvas, y: int, height: int, content_height: int) -> None:
        self.content_height = content_height
        max_off = max(0, content_height - height)
        self.offset = max(0, min(self.offset, max_off))
        for row in range(height):
            sy = self.offset + row
            if sy >= src.height or y + row >= dst.height:
                break
            dst.chars[y + row][:] = src.chars[sy][: dst.width]
            dst.styles[y + row][:] = src.styles[sy][: dst.width]

    def scroll(self, delta: int, height: int) -> None:
        max_off = max(0, self.content_height - height)
        self.offset = max(0, min(max_off, self.offset + delta))

    def ensure_visible(self, row: int, height: int, margin: int = 2) -> None:
        if row < self.offset + margin:
            self.offset = max(0, row - margin)
        elif row >= self.offset + height - margin:
            self.offset = row - height + margin + 1

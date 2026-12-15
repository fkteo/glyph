"""A tiny VT emulator covering exactly the escape sequences glyph emits.

Used to replay a real program's output stream (captured from a pty) into a
:class:`~glyph.render.Canvas`, so tests can check what a terminal would
actually display after all the incremental, diffed frames were applied.
"""

from __future__ import annotations

import re
from typing import Optional

from glyph.render import Canvas, Style, _ANSI16

_CSI = re.compile(r"\x1b\[([0-9;?]*)([ -/]*)([@-~])")


def _xterm256(n: int) -> str:
    if n < 16:
        r, g, b = _ANSI16[n]
    elif n < 232:
        n -= 16
        levels = [0, 95, 135, 175, 215, 255]
        r, g, b = levels[n // 36], levels[(n // 6) % 6], levels[n % 6]
    else:
        v = 8 + (n - 232) * 10
        r = g = b = v
    return f"#{r:02x}{g:02x}{b:02x}"


class VT:
    def __init__(self, width: int, height: int) -> None:
        self.screen = Canvas(width, height)
        self.x = 0
        self.y = 0
        self.style = Style()
        self.alt_screen = False

    def _sgr(self, params: str) -> None:
        nums = [int(p) if p else 0 for p in params.split(";")] if params else [0]
        i = 0
        st = self.style
        while i < len(nums):
            n = nums[i]
            if n == 0:
                st = Style()
            elif n == 1:
                st = st.but(bold=True)
            elif n == 2:
                st = st.but(dim=True)
            elif n == 3:
                st = st.but(italic=True)
            elif n == 4:
                st = st.but(underline=True)
            elif n == 7:
                st = st.but(reverse=True)
            elif n in (38, 48):
                key = "fg" if n == 38 else "bg"
                if nums[i + 1] == 2:
                    r, g, b = nums[i + 2 : i + 5]
                    st = st.but(**{key: f"#{r:02x}{g:02x}{b:02x}"})
                    i += 4
                else:
                    st = st.but(**{key: _xterm256(nums[i + 2])})
                    i += 2
            elif n == 39:
                st = st.but(fg=None)
            elif n == 49:
                st = st.but(bg=None)
            elif 30 <= n <= 37 or 90 <= n <= 97:
                st = st.but(fg=_xterm256(n - 30 if n < 90 else n - 90 + 8))
            elif 40 <= n <= 47 or 100 <= n <= 107:
                st = st.but(bg=_xterm256(n - 40 if n < 100 else n - 100 + 8))
            i += 1
        self.style = st

    def feed(self, data: str) -> None:
        i = 0
        n = len(data)
        while i < n:
            ch = data[i]
            if ch == "\x1b":
                m = _CSI.match(data, i)
                if not m:
                    i += 1
                    continue
                params, _inter, final = m.groups()
                if final == "H":
                    parts = (params or "1;1").split(";")
                    self.y = int(parts[0] or 1) - 1
                    self.x = int(parts[1] or 1) - 1 if len(parts) > 1 else 0
                elif final == "m":
                    self._sgr(params)
                elif final == "J" and params == "2":
                    self.screen.fill(0, 0, self.screen.width, self.screen.height, " ", Style())
                elif final in ("h", "l") and params == "?1049":
                    self.alt_screen = final == "h"
                i = m.end()
                continue
            if ch in "\r\n\a":
                i += 1
                continue
            if 0 <= self.x < self.screen.width and 0 <= self.y < self.screen.height:
                self.screen.put(self.x, self.y, ch, self.style)
            self.x += 1
            i += 1

    def text(self) -> str:
        return self.screen.text()


def replay(data: bytes, width: int, height: int, upto: Optional[int] = None) -> VT:
    vt = VT(width, height)
    vt.feed(data[:upto].decode("utf-8", errors="replace"))
    return vt

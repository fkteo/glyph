"""Double-buffered cell renderer.

Screens draw into a :class:`Canvas` (a grid of characters + styles) every
frame.  :class:`Renderer` diffs the new canvas against the previous frame and
writes only the changed cells, so redrawing at 30+ fps stays cheap and
flicker-free.  Colors are given as ``#rrggbb`` strings and downgraded to the
xterm 256 or 16 color palettes when the terminal lacks 24-bit color.
"""

from __future__ import annotations

from typing import Dict, List, NamedTuple, Optional, Tuple


class Style(NamedTuple):
    fg: Optional[str] = None
    bg: Optional[str] = None
    bold: bool = False
    dim: bool = False
    italic: bool = False
    underline: bool = False
    reverse: bool = False

    def but(self, **changes) -> "Style":
        return self._replace(**changes)


PLAIN = Style()

# ----------------------------------------------------------------------------
# colour helpers


def hex_to_rgb(color: str) -> Tuple[int, int, int]:
    c = color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def rgb_to_hex(r: float, g: float, b: float) -> str:
    def clamp(v: float) -> int:
        return max(0, min(255, int(round(v))))

    return f"#{clamp(r):02x}{clamp(g):02x}{clamp(b):02x}"


def mix(a: Optional[str], b: Optional[str], t: float) -> Optional[str]:
    """Linear blend from colour ``a`` (t=0) to ``b`` (t=1)."""
    if a is None or b is None:
        return b if t >= 0.5 else a
    t = max(0.0, min(1.0, t))
    ar, ag, ab = hex_to_rgb(a)
    br, bg, bb = hex_to_rgb(b)
    return rgb_to_hex(ar + (br - ar) * t, ag + (bg - ag) * t, ab + (bb - ab) * t)


_CUBE = [0, 95, 135, 175, 215, 255]


def _nearest_cube(v: int) -> int:
    best = 0
    for i, level in enumerate(_CUBE):
        if abs(level - v) < abs(_CUBE[best] - v):
            best = i
    return best


def rgb_to_256(r: int, g: int, b: int) -> int:
    ri, gi, bi = _nearest_cube(r), _nearest_cube(g), _nearest_cube(b)
    cube_idx = 16 + 36 * ri + 6 * gi + bi
    cr, cg, cb = _CUBE[ri], _CUBE[gi], _CUBE[bi]
    cube_err = (cr - r) ** 2 + (cg - g) ** 2 + (cb - b) ** 2
    gray = (r + g + b) / 3
    gi2 = max(0, min(23, int(round((gray - 8) / 10))))
    gv = 8 + gi2 * 10
    gray_err = (gv - r) ** 2 + (gv - g) ** 2 + (gv - b) ** 2
    return 232 + gi2 if gray_err < cube_err else cube_idx


_ANSI16 = [
    (0, 0, 0), (205, 49, 49), (13, 188, 121), (229, 229, 16),
    (36, 114, 200), (188, 63, 188), (17, 168, 205), (229, 229, 229),
    (102, 102, 102), (241, 76, 76), (35, 209, 139), (245, 245, 67),
    (59, 142, 234), (214, 112, 214), (41, 184, 219), (255, 255, 255),
]


def rgb_to_16(r: int, g: int, b: int) -> int:
    best, best_err = 0, 1 << 30
    for i, (cr, cg, cb) in enumerate(_ANSI16):
        err = (cr - r) ** 2 + (cg - g) ** 2 + (cb - b) ** 2
        if err < best_err:
            best, best_err = i, err
    return best


def _color_sgr(color: Optional[str], mode: str, background: bool) -> str:
    if color is None:
        return "49" if background else "39"
    r, g, b = hex_to_rgb(color)
    if mode == "truecolor":
        return f"{48 if background else 38};2;{r};{g};{b}"
    if mode == "256":
        return f"{48 if background else 38};5;{rgb_to_256(r, g, b)}"
    idx = rgb_to_16(r, g, b)
    if idx < 8:
        return str((40 if background else 30) + idx)
    return str((100 if background else 90) + idx - 8)


# ----------------------------------------------------------------------------
# canvas


class Canvas:
    """A width × height grid of (char, style) cells."""

    def __init__(self, width: int, height: int, base: Style = PLAIN) -> None:
        self.width = width
        self.height = height
        self.base = base
        self.chars: List[List[str]] = [[" "] * width for _ in range(height)]
        self.styles: List[List[Style]] = [[base] * width for _ in range(height)]

    def put(self, x: int, y: int, text: str, style: Optional[Style] = None) -> int:
        """Write ``text`` at (x, y), clipped to the canvas.  Returns the x after the text."""
        if style is None:
            style = self.base
        if y < 0 or y >= self.height:
            return x + len(text)
        row_c = self.chars[y]
        row_s = self.styles[y]
        w = self.width
        for ch in text:
            if 0 <= x < w:
                row_c[x] = ch if ch >= " " else " "
                row_s[x] = style
            x += 1
        return x

    def fill(self, x: int, y: int, w: int, h: int, ch: str = " ", style: Optional[Style] = None) -> None:
        if style is None:
            style = self.base
        for yy in range(max(0, y), min(self.height, y + h)):
            row_c = self.chars[yy]
            row_s = self.styles[yy]
            for xx in range(max(0, x), min(self.width, x + w)):
                row_c[xx] = ch
                row_s[xx] = style

    def restyle(self, x: int, y: int, w: int, **changes) -> None:
        """Modify the style of existing cells (e.g. to tint a background)."""
        if y < 0 or y >= self.height:
            return
        row = self.styles[y]
        for xx in range(max(0, x), min(self.width, x + w)):
            row[xx] = row[xx]._replace(**changes)

    def get(self, x: int, y: int) -> Tuple[str, Style]:
        return self.chars[y][x], self.styles[y][x]

    def text_lines(self) -> List[str]:
        """Plain-text dump (used by tests and the snapshot tool)."""
        return ["".join(row).rstrip() for row in self.chars]

    def text(self) -> str:
        return "\n".join(self.text_lines())


# ----------------------------------------------------------------------------
# renderer


class Renderer:
    """Writes canvases to a terminal, emitting only cells that changed."""

    def __init__(self, write, color_mode: str = "truecolor") -> None:
        self._write = write
        self.color_mode = color_mode
        self._prev: Optional[Canvas] = None
        self._sgr_cache: Dict[Style, str] = {}
        self.cursor: Optional[Tuple[int, int]] = None  # visible hardware cursor
        self._cursor_visible = False

    def invalidate(self) -> None:
        self._prev = None

    def sgr(self, style: Style) -> str:
        code = self._sgr_cache.get(style)
        if code is None:
            parts = ["0"]
            if style.bold:
                parts.append("1")
            if style.dim:
                parts.append("2")
            if style.italic:
                parts.append("3")
            if style.underline:
                parts.append("4")
            if style.reverse:
                parts.append("7")
            parts.append(_color_sgr(style.fg, self.color_mode, False))
            parts.append(_color_sgr(style.bg, self.color_mode, True))
            code = "\x1b[" + ";".join(parts) + "m"
            self._sgr_cache[style] = code
        return code

    def present(self, canvas: Canvas, cursor: Optional[Tuple[int, int]] = None, cursor_shape: str = "") -> int:
        """Draw ``canvas``.  Returns the number of cells written."""
        prev = self._prev
        full = prev is None or prev.width != canvas.width or prev.height != canvas.height
        out: List[str] = []
        if full:
            out.append("\x1b[0m\x1b[2J")
        cur_style: Optional[Style] = None
        written = 0
        w = canvas.width
        for y in range(canvas.height):
            row_c = canvas.chars[y]
            row_s = canvas.styles[y]
            if not full:
                prev_c = prev.chars[y]  # type: ignore[union-attr]
                prev_s = prev.styles[y]  # type: ignore[union-attr]
                if prev_c == row_c and prev_s == row_s:
                    continue
            x = 0
            while x < w:
                if not full and row_c[x] == prev_c[x] and row_s[x] == prev_s[x]:
                    x += 1
                    continue
                out.append(f"\x1b[{y + 1};{x + 1}H")
                while x < w and (full or row_c[x] != prev_c[x] or row_s[x] != prev_s[x]):
                    st = row_s[x]
                    if st != cur_style:
                        out.append(self.sgr(st))
                        cur_style = st
                    out.append(row_c[x])
                    written += 1
                    x += 1
        if cursor is not None:
            cx, cy = cursor
            out.append(f"\x1b[{cy + 1};{cx + 1}H")
            if not self._cursor_visible:
                out.append((cursor_shape or "") + "\x1b[?25h")
                self._cursor_visible = True
        elif self._cursor_visible:
            out.append("\x1b[?25l")
            self._cursor_visible = False
        if out:
            self._write("".join(out))
        self._prev = canvas
        return written

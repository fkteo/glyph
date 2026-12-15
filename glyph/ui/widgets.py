"""Reusable drawing helpers: logo, big digits, boxes, header/footer, charts."""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from ..render import Canvas, Style, mix
from ..theme import Palette

# ---------------------------------------------------------------------------
# pixel fonts, packed two pixel-rows per terminal row with half blocks

_HALF = {(1, 1): "█", (1, 0): "▀", (0, 1): "▄", (0, 0): " "}


def _pack(rows: Sequence[str]) -> List[str]:
    rows = list(rows)
    if len(rows) % 2:
        rows.append("0" * len(rows[0]))
    out = []
    for i in range(0, len(rows), 2):
        top, bot = rows[i], rows[i + 1]
        out.append("".join(_HALF[(int(a), int(b))] for a, b in zip(top, bot)))
    return out


_DIGITS_PX = {
    "0": ["111", "101", "101", "101", "111"],
    "1": ["110", "010", "010", "010", "111"],
    "2": ["111", "001", "111", "100", "111"],
    "3": ["111", "001", "111", "001", "111"],
    "4": ["101", "101", "111", "001", "001"],
    "5": ["111", "100", "111", "001", "111"],
    "6": ["111", "100", "111", "101", "111"],
    "7": ["111", "001", "001", "001", "001"],
    "8": ["111", "101", "111", "101", "111"],
    "9": ["111", "101", "111", "001", "111"],
    ".": ["0", "0", "0", "0", "1"],
    "%": ["101", "001", "010", "100", "101"],
    " ": ["0", "0", "0", "0", "0"],
    "-": ["000", "000", "111", "000", "000"],
}
BIG_DIGITS = {k: _pack(v) for k, v in _DIGITS_PX.items()}
BIG_HEIGHT = 3

_LOGO_PX = {
    "g": ["0000", "0000", "1111", "1001", "1001", "1111", "0001", "1111"],
    "l": ["1", "1", "1", "1", "1", "1", "0", "0"],
    "y": ["0000", "0000", "1001", "1001", "1001", "1111", "0001", "1111"],
    "p": ["0000", "0000", "1111", "1001", "1001", "1111", "1000", "1000"],
    "h": ["1000", "1000", "1111", "1001", "1001", "1001", "0000", "0000"],
}


def _logo_lines() -> List[str]:
    letters = [_pack(_LOGO_PX[ch]) for ch in "glyph"]
    lines = []
    for row in range(4):
        lines.append(" ".join(letter[row] for letter in letters))
    return lines


LOGO = _logo_lines()
LOGO_WIDTH = len(LOGO[0])
LOGO_HEIGHT = len(LOGO)


def big_text_width(text: str) -> int:
    return sum(len(BIG_DIGITS.get(ch, BIG_DIGITS[" "])[0]) + 1 for ch in text) - 1 if text else 0


def draw_big_text(c: Canvas, x: int, y: int, text: str, p: Palette, color: Optional[str] = None, gradient: bool = False) -> int:
    total = max(1, big_text_width(text))
    cx = x
    for ch in text:
        glyph = BIG_DIGITS.get(ch, BIG_DIGITS[" "])
        for row, line in enumerate(glyph):
            for i, cell in enumerate(line):
                if cell != " ":
                    col = p.gradient((cx + i - x) / total) if gradient else (color or p.accent)
                    c.put(cx + i, y + row, cell, p.st(col))
        cx += len(glyph[0]) + 1
    return cx


def draw_logo(c: Canvas, x: int, y: int, p: Palette, reveal: float = 1.0) -> None:
    """Gradient logo.  ``reveal`` (0..1) sweeps it in from the left."""
    cutoff = reveal * (LOGO_WIDTH + 6)
    for row, line in enumerate(LOGO):
        for i, cell in enumerate(line):
            if cell == " ":
                continue
            d = cutoff - i
            if d <= 0:
                continue
            col = p.gradient(i / max(1, LOGO_WIDTH - 1))
            if d < 6:  # soft leading edge
                col = mix(p.bg or "#000000", col, d / 6.0) or col
            c.put(x + i, y + row, cell, p.st(col))


# ---------------------------------------------------------------------------
# frame pieces


def fill_background(c: Canvas, p: Palette) -> None:
    c.fill(0, 0, c.width, c.height, " ", p.st(p.text))


def draw_header(c: Canvas, p: Palette, right: str = "", subtitle: str = "") -> None:
    y = 0 if c.height < 20 else 1
    x = 2
    x = c.put(x, y, "◆ ", p.st(p.accent))
    x = c.put(x, y, "glyph", p.st(p.text, bold=True))
    if subtitle:
        x = c.put(x + 1, y, "· " + subtitle, p.st(p.sub))
    if right:
        rx = max(x + 2, c.width - 2 - len(right))
        c.put(rx, y, right[: max(0, c.width - rx - 1)], p.st(p.sub))


def header_bottom(c: Canvas) -> int:
    return 1 if c.height < 20 else 2


def draw_footer(c: Canvas, p: Palette, items: Sequence[Tuple[str, str]], highlight: Optional[str] = None) -> None:
    """Centered shortcut hints along the bottom row: ``key`` chip + description."""
    y = c.height - (1 if c.height < 20 else 2)
    sep = "   "
    parts = list(items)
    # drop hints from the end until they fit
    while parts:
        width = sum(len(k) + 2 + 1 + len(d) for k, d in parts) + len(sep) * (len(parts) - 1)
        if width <= c.width - 2:
            break
        parts.pop()
    if not parts:
        return
    width = sum(len(k) + 2 + 1 + len(d) for k, d in parts) + len(sep) * (len(parts) - 1)
    x = max(1, (c.width - width) // 2)
    for i, (k, d) in enumerate(parts):
        hot = highlight is not None and k == highlight
        chip_bg = p.accent if hot else (p.panel or p.border)
        chip_fg = (p.bg or "#000000") if hot else p.sub_alt
        x = c.put(x, y, f" {k} ", Style(fg=chip_fg, bg=chip_bg, bold=hot))
        x = c.put(x + 1, y, d, p.st(p.accent if hot else p.sub))
        if i < len(parts) - 1:
            x = c.put(x, y, sep, p.st(p.sub))


def draw_box(c: Canvas, x: int, y: int, w: int, h: int, p: Palette, title: str = "", color: Optional[str] = None) -> None:
    if w < 2 or h < 2:
        return
    col = p.st(color or p.border)
    c.put(x, y, "╭" + "─" * (w - 2) + "╮", col)
    for yy in range(y + 1, y + h - 1):
        c.put(x, yy, "│", col)
        c.put(x + w - 1, yy, "│", col)
    c.put(x, y + h - 1, "╰" + "─" * (w - 2) + "╯", col)
    if title and w > len(title) + 6:
        c.put(x + 2, y, f" {title} ", p.st(p.sub_alt))


def draw_bar(c: Canvas, x: int, y: int, w: int, frac: float, p: Palette, color: Optional[str] = None, track: bool = True) -> None:
    """A thin horizontal progress bar with eighth-cell precision."""
    frac = max(0.0, min(1.0, frac))
    full = frac * w
    n = int(full)
    rem = full - n
    col = color or p.accent
    if track:
        c.put(x, y, "─" * w, p.st(p.border))
    if n:
        c.put(x, y, "━" * n, p.st(col))
    if rem > 0.25 and n < w:
        c.put(x + n, y, "╸", p.st(col))


def center(c: Canvas, y: int, text: str, style: Style) -> int:
    x = max(0, (c.width - len(text)) // 2)
    c.put(x, y, text, style)
    return x


def fmt_time(seconds: float) -> str:
    seconds = max(0, int(math.ceil(seconds - 1e-9)))
    if seconds < 60:
        return f"{seconds}"
    m, s = divmod(seconds, 60)
    if m < 60:
        return f"{m}:{s:02d}"
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}"


def fmt_duration(seconds: float) -> str:
    seconds = max(0.0, seconds)
    if seconds < 60:
        return f"{seconds:.1f}s" if seconds < 10 else f"{seconds:.0f}s"
    m, s = divmod(int(round(seconds)), 60)
    if m < 60:
        return f"{m}m {s:02d}s"
    h, m = divmod(m, 60)
    return f"{h}h {m:02d}m"


def short_path(path) -> str:
    """Show a path with the home directory abbreviated to ``~``."""
    import os

    text = str(path)
    home = os.path.expanduser("~")
    if home and text.startswith(home):
        text = "~" + text[len(home):]
    return text


def fmt_int(n: float) -> str:
    return f"{int(n):,}".replace(",", " ")


# ---------------------------------------------------------------------------
# braille line chart

_BRAILLE_BITS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))


class BrailleCanvas:
    """A dot canvas: each terminal cell holds 2×4 braille dots."""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.bits = [[0] * width for _ in range(height)]
        self.color: List[List[Optional[str]]] = [[None] * width for _ in range(height)]

    def dot(self, px: int, py: int, color: str) -> None:
        cx, cy = px // 2, py // 4
        if 0 <= cx < self.width and 0 <= cy < self.height and px >= 0 and py >= 0:
            self.bits[cy][cx] |= _BRAILLE_BITS[py % 4][px % 2]
            self.color[cy][cx] = color

    def line(self, x0: float, y0: float, x1: float, y1: float, color: str) -> None:
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(steps + 1):
            t = i / steps
            self.dot(int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t)), color)

    def blit(self, c: Canvas, x: int, y: int, p: Palette) -> None:
        for row in range(self.height):
            for col in range(self.width):
                b = self.bits[row][col]
                if b:
                    c.put(x + col, y + row, chr(0x2800 + b), p.st(self.color[row][col]))


def draw_line_chart(
    c: Canvas,
    x: int,
    y: int,
    w: int,
    h: int,
    p: Palette,
    series: Sequence[Tuple[Sequence[float], str]],
    markers: Optional[Sequence[int]] = None,
    y_label: str = "",
    x_labels: Tuple[str, str] = ("", ""),
    reveal: float = 1.0,
) -> None:
    """Line chart with a y-axis scale; later series draw on top.

    ``markers`` (same length as the series) puts a red ``×`` above points with
    a non-zero value — used for errors per second.
    """
    axis_w = 4
    plot_x = x + axis_w + 1
    plot_w = max(4, w - axis_w - 1)
    plot_h = max(2, h - 1)
    values = [v for s, _ in series for v in s]
    if not values:
        c.put(plot_x, y + plot_h // 2, "no data yet", p.st(p.sub))
        return
    top = max(values)
    top = max(10.0, math.ceil(top / 10.0) * 10.0)
    # axis labels
    for frac, label in ((1.0, f"{top:.0f}"), (0.5, f"{top / 2:.0f}"), (0.0, "0")):
        ly = y + int(round((1 - frac) * (plot_h - 1)))
        c.put(x, ly, label.rjust(axis_w), p.st(p.sub))
        c.put(plot_x, ly, "┄" * plot_w, p.st(mix(p.bg or "#000000", p.border, 0.8) or p.border))
    if y_label:
        c.put(x, y + plot_h, y_label.rjust(axis_w), p.st(p.sub))
    left, right = x_labels
    c.put(plot_x, y + plot_h, left, p.st(p.sub))
    c.put(plot_x + plot_w - len(right), y + plot_h, right, p.st(p.sub))

    bc = BrailleCanvas(plot_w, plot_h)
    px_w = plot_w * 2 - 1
    px_h = plot_h * 4 - 1
    for vals, color in series:
        n = len(vals)
        if n == 0:
            continue
        shown = max(1, int(math.ceil(n * max(0.0, min(1.0, reveal)))))
        pts = []
        for i, v in enumerate(vals[:shown]):
            px = 0 if n == 1 else i * px_w / (n - 1)
            py = px_h - (v / top) * px_h
            pts.append((px, py))
        if len(pts) == 1:
            bc.dot(int(pts[0][0]), int(pts[0][1]), color)
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            bc.line(ax, ay, bx, by, color)
    bc.blit(c, plot_x, y, p)
    if markers:
        n = len(markers)
        for i, m in enumerate(markers):
            if m and (i + 1) / n <= reveal + 1e-9:
                cx = plot_x + int(round((0 if n == 1 else i * (plot_w - 1) / (n - 1))))
                c.put(cx, y, "×", p.st(p.error))


def sparkline(values: Sequence[float], width: int) -> str:
    """Compact block sparkline (used in narrow layouts)."""
    blocks = "▁▂▃▄▅▆▇█"
    if not values or width <= 0:
        return ""
    vals = list(values)[-width:]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    return "".join(blocks[min(7, int((v - lo) / span * 7.999))] for v in vals)

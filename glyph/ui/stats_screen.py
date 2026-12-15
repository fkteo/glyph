"""Personal statistics dashboard and the help screen."""

from __future__ import annotations

import time
from typing import List, Tuple

from .. import keys as K
from ..keys import Key
from ..render import Canvas
from ..theme import Palette
from ..words import POOLS
from .base import Cursor, Screen, ScrollView
from .widgets import (
    draw_box,
    draw_footer,
    draw_header,
    draw_line_chart,
    fill_background,
    fmt_duration,
    fmt_int,
    short_path,
)


def _ago(ts: float) -> str:
    d = max(0, time.time() - ts)
    if d < 60:
        return "just now"
    if d < 3600:
        return f"{int(d // 60)}m ago"
    if d < 86400:
        return f"{int(d // 3600)}h ago"
    if d < 86400 * 30:
        return f"{int(d // 86400)}d ago"
    return time.strftime("%Y-%m-%d", time.localtime(ts))


class StatsScreen(Screen):
    shortcut = "3"

    def __init__(self, app) -> None:
        super().__init__(app)
        self.scroll = ScrollView()
        self.confirm_clear = False
        self._view_h = 10

    def handle(self, key: Key) -> bool:
        name, ch = key.name, key.char
        confirming = self.confirm_clear
        self.confirm_clear = False
        if name == K.ESC:
            self.app.pop()
        elif name == K.UP or ch == "k":
            self.scroll.scroll(-1, self._view_h)
        elif name == K.DOWN or ch == "j":
            self.scroll.scroll(1, self._view_h)
        elif name == K.PGUP:
            self.scroll.scroll(-self._view_h, self._view_h)
        elif name == K.PGDN or name == K.SPACE:
            self.scroll.scroll(self._view_h, self._view_h)
        elif ch == "x":
            if confirming:
                self.app.store.clear()
            else:
                self.confirm_clear = True
        elif name == K.ENTER:
            self.app.new_test()
        else:
            return False
        return True

    def draw(self, c: Canvas, p: Palette) -> Cursor:
        store = self.app.store
        fill_background(c, p)
        draw_header(c, p, subtitle="statistics", right=short_path(store.path) if c.width > 100 else "")
        top = 3 if c.height >= 20 else 2
        view_h = max(3, c.height - top - 3)
        self._view_h = view_h
        panel_w = min(110, c.width - 4)
        x0 = (c.width - panel_w) // 2

        content = Canvas(c.width, 400, base=c.base)
        content.fill(0, 0, content.width, content.height, " ", p.st(p.text))
        y = 0
        t = store.totals
        if not t["tests"] and not store.pbs:
            msg = [
                "no tests yet",
                "",
                "finish a test and your results, personal bests and",
                "progress graph will show up here.",
                "",
                "press enter to start a test",
            ]
            for i, line in enumerate(msg):
                col = p.text if i == 0 else (p.accent if i == len(msg) - 1 else p.sub)
                content.put((c.width - len(line)) // 2, y + 2 + i, line, p.st(col, bold=i == 0))
            y += len(msg) + 4
        else:
            y = self._draw_tiles(content, p, x0, y, panel_w)
            y += 1
            y = self._draw_chart(content, p, x0, y, panel_w)
            y += 1
            wide = panel_w >= 96
            if wide:
                half = (panel_w - 2) // 2
                y1 = self._draw_pbs(content, p, x0, y, half)
                y2 = self._draw_recent(content, p, x0 + half + 2, y, panel_w - half - 2)
                y = max(y1, y2)
            else:
                y = self._draw_pbs(content, p, x0, y, panel_w)
                y += 1
                y = self._draw_recent(content, p, x0, y, panel_w)

        self.scroll.blit(content, c, top, view_h, y)
        if self.scroll.offset > 0:
            c.put(x0 + panel_w - 1, top, "▲", p.st(p.sub))
        if self.scroll.offset + view_h < y:
            c.put(x0 + panel_w - 1, top + view_h - 1, "▼", p.st(p.sub))

        if self.confirm_clear:
            msg = "press x again to permanently erase all history and personal bests"
            c.put(max(0, (c.width - len(msg)) // 2), c.height - 3, msg, p.st(p.error, bold=True))
        elif store.last_error:
            c.put(max(0, (c.width - len(store.last_error)) // 2), c.height - 3, store.last_error, p.st(p.error))
        draw_footer(c, p, [("↑↓", "scroll"), ("enter", "new test"), ("x", "clear history"), ("esc", "back"), ("1", "help"), ("2", "settings")])
        return None

    # ----------------------------------------------------------- sections
    def _draw_tiles(self, c: Canvas, p: Palette, x0: int, y: int, w: int) -> int:
        store = self.app.store
        t = store.totals
        tiles: List[Tuple[str, str]] = [
            ("tests", fmt_int(t["tests"])),
            ("average wpm", f"{store.average_wpm:.1f}"),
            ("best wpm", f"{t['best_wpm']:.1f}"),
            ("average acc", f"{store.average_acc:.1f}%"),
            ("best acc", f"{t['best_acc']:.1f}%"),
            ("time typing", fmt_duration(t["seconds"])),
            ("words typed", fmt_int(t["words"])),
            ("chars typed", fmt_int(t["chars"])),
        ]
        per_row = 4 if w >= 60 else 2
        tile_w = w // per_row
        for i, (label, value) in enumerate(tiles):
            tx = x0 + (i % per_row) * tile_w
            ty = y + (i // per_row) * 4
            draw_box(c, tx, ty, tile_w - 1, 4, p)
            c.put(tx + 2, ty + 1, label, p.st(p.sub))
            hot = label in ("best wpm", "average wpm")
            c.put(tx + 2, ty + 2, value, p.st(p.accent if hot else p.text, bold=True))
        rows = (len(tiles) + per_row - 1) // per_row
        return y + rows * 4

    def _draw_chart(self, c: Canvas, p: Palette, x0: int, y: int, w: int) -> int:
        hist = self.app.store.history
        n = min(len(hist), max(10, (w - 8) * 2))
        recent = hist[-n:]
        h = 11
        draw_box(c, x0, y, w, h, p, title=f"wpm over the last {len(recent)} tests")
        if len(recent) < 2:
            c.put(x0 + 3, y + 5, "finish a couple more tests to see your progress graph", p.st(p.sub))
            return y + h
        wpms = [r.wpm for r in recent]
        # moving average to show the trend
        k = max(2, min(10, len(wpms) // 5 or 2))
        avg = [sum(wpms[max(0, i - k + 1): i + 1]) / len(wpms[max(0, i - k + 1): i + 1]) for i in range(len(wpms))]
        lx = c.put(x0 + w - 32, y + 1, "━ wpm", p.st(p.sub_alt))
        c.put(lx + 3, y + 1, f"━ {k}-test average", p.st(p.accent))
        draw_line_chart(c, x0 + 2, y + 2, w - 4, h - 3, p, [(wpms, p.sub_alt), (avg, p.accent)], x_labels=("oldest", "latest"))
        return y + h

    def _draw_pbs(self, c: Canvas, p: Palette, x0: int, y: int, w: int) -> int:
        store = self.app.store
        rows = store.bests_by_mode()
        h = max(4, len(rows) + 4)
        draw_box(c, x0, y, w, h, p, title="personal bests")
        show_raw = w >= 58  # drop the raw column in narrow panels so the pool name fits
        info_x = 39 if show_raw else 31
        hdr = f"{'test':<12}{'wpm':>7}{'acc':>8}" + (f"{'raw':>7}" if show_raw else "")
        c.put(x0 + 2, y + 1, hdr, p.st(p.sub))
        c.put(x0 + info_x, y + 1, "words", p.st(p.sub))
        if not rows:
            c.put(x0 + 2, y + 2, "personal bests are not being tracked yet", p.st(p.sub))
        for i, (label, e) in enumerate(rows):
            ry = y + 2 + i
            c.put(x0 + 2, ry, f"{label:<12}", p.st(p.text))
            c.put(x0 + 14, ry, f"{e['wpm']:>7.1f}", p.st(p.accent, bold=True))
            c.put(x0 + 21, ry, f"{e.get('acc', 0):>7.1f}%", p.st(p.text))
            if show_raw:
                c.put(x0 + 29, ry, f"{e.get('raw', 0):>7.1f}", p.st(p.sub_alt))
            pool = POOLS.get(e.get("pool", ""), e.get("pool", ""))
            room = max(0, w - info_x - 2)
            info = f"{pool} · {e.get('difficulty', '')}"
            if len(info) > room:
                info = pool  # keep the pool name whole rather than cutting the difficulty
            c.put(x0 + info_x, ry, info[:room], p.st(p.sub))
        return y + h

    def _draw_recent(self, c: Canvas, p: Palette, x0: int, y: int, w: int) -> int:
        hist = self.app.store.history
        recent = list(reversed(hist[-12:]))
        h = max(4, len(recent) + 4)
        draw_box(c, x0, y, w, h, p, title="recent tests")
        c.put(x0 + 2, y + 1, f"{'when':<10}{'test':<12}{'wpm':>7}{'acc':>8}{'err':>6}", p.st(p.sub))
        if not recent:
            c.put(x0 + 2, y + 2, "no saved tests", p.st(p.sub))
        for i, r in enumerate(recent):
            ry = y + 2 + i
            c.put(x0 + 2, ry, f"{_ago(r.ts):<10}", p.st(p.sub))
            c.put(x0 + 12, ry, f"{r.mode_label:<12}", p.st(p.text))
            c.put(x0 + 24, ry, f"{r.wpm:>7.1f}", p.st(p.accent, bold=True))
            c.put(x0 + 31, ry, f"{r.acc:>7.1f}%", p.st(p.text))
            c.put(x0 + 39, ry, f"{r.errors:>6}", p.st(p.error if r.errors else p.sub))
        return y + h


# ---------------------------------------------------------------------------


HELP: List[Tuple[str, List[Tuple[str, str]]]] = [
    ("while typing", [
        ("a–z / space", "type; space moves to the next word"),
        ("backspace", "delete a letter (can re-enter a mistyped previous word)"),
        ("ctrl+w / alt+backspace", "delete the whole word"),
        ("tab then enter", "restart with fresh words"),
        ("ctrl+r  or  4", "quick restart"),
        ("ctrl+p", "pause / resume (any key resumes)"),
        ("enter", "finish a free-practice run"),
        ("esc", "abandon the test and return to the menu"),
    ]),
    ("results", [
        ("r", "retry the exact same words"),
        ("n / enter / tab+enter", "new randomized test"),
        ("s", "settings"),
        ("esc / m", "main menu"),
    ]),
    ("everywhere", [
        ("1", "help (this page)"),
        ("2", "settings"),
        ("3", "statistics"),
        ("4", "start a new test"),
        ("esc", "back"),
        ("ctrl+c", "quit glyph"),
    ]),
    ("menus", [
        ("↑ ↓  /  j k", "move"),
        ("← →  /  h l", "change a value"),
        ("enter / space", "select"),
    ]),
    ("how stats are calculated", [
        ("wpm", "correct characters ÷ 5 ÷ minutes"),
        ("raw", "all typed characters ÷ 5 ÷ minutes"),
        ("lpm / lps", "correct characters per minute / per second"),
        ("accuracy", "correct keystrokes ÷ all keystrokes × 100"),
        ("errors", "every wrong keystroke, even ones you fixed"),
        ("correct / incorrect", "letters right / wrong in the text you left behind"),
        ("extra / missed", "letters typed past a word's end / skipped with space"),
        ("consistency", "how steady your per-second raw speed was"),
    ]),
]


class HelpScreen(Screen):
    shortcut = "1"

    def __init__(self, app) -> None:
        super().__init__(app)
        self.scroll = ScrollView()
        self._view_h = 10

    def handle(self, key: Key) -> bool:
        name, ch = key.name, key.char
        if name in (K.ESC, K.ENTER):
            self.app.pop()
        elif name == K.UP or ch == "k":
            self.scroll.scroll(-1, self._view_h)
        elif name == K.DOWN or ch == "j":
            self.scroll.scroll(1, self._view_h)
        elif name == K.PGUP:
            self.scroll.scroll(-self._view_h, self._view_h)
        elif name in (K.PGDN, K.SPACE):
            self.scroll.scroll(self._view_h, self._view_h)
        else:
            return False
        return True

    def draw(self, c: Canvas, p: Palette) -> Cursor:
        fill_background(c, p)
        draw_header(c, p, subtitle="help")
        top = 3 if c.height >= 20 else 2
        view_h = max(3, c.height - top - 3)
        self._view_h = view_h
        panel_w = min(80, c.width - 4)
        x0 = (c.width - panel_w) // 2
        key_w = 26 if panel_w >= 70 else 18
        content = Canvas(c.width, 200, base=c.base)
        content.fill(0, 0, content.width, content.height, " ", p.st(p.text))
        y = 0
        for title, rows in HELP:
            content.put(x0, y, title, p.st(p.accent, bold=True))
            content.put(x0 + len(title) + 1, y, "─" * max(0, panel_w - len(title) - 1), p.st(p.border))
            y += 1
            for k, desc in rows:
                content.put(x0 + 2, y, k[: key_w - 1], p.st(p.text))
                content.put(x0 + 2 + key_w, y, desc[: max(0, panel_w - key_w - 2)], p.st(p.sub_alt))
                y += 1
            y += 1
        cfg = f"settings file: {short_path(self.app.settings.path)}"
        content.put(x0, y, cfg[:panel_w], p.st(p.sub))
        y += 1
        self.scroll.blit(content, c, top, view_h, y)
        if self.scroll.offset > 0:
            c.put(x0 + panel_w - 1, top, "▲", p.st(p.sub))
        if self.scroll.offset + view_h < y:
            c.put(x0 + panel_w - 1, top + view_h - 1, "▼", p.st(p.sub))
        draw_footer(c, p, [("↑↓", "scroll"), ("esc", "back"), ("2", "settings"), ("3", "stats"), ("4", "new test")])
        return None


__all__ = ["StatsScreen", "HelpScreen"]

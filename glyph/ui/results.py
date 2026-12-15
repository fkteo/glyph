"""The results screen shown after a completed test."""

from __future__ import annotations

from typing import List, Tuple

from .. import keys as K
from ..keys import Key
from ..render import Canvas
from ..session import TestSession
from ..storage import PBComparison
from ..theme import Palette
from ..words import POOLS
from .base import Cursor, Screen, ease_out
from .widgets import (
    BIG_HEIGHT,
    big_text_width,
    draw_big_text,
    draw_footer,
    draw_header,
    draw_line_chart,
    fill_background,
    fmt_duration,
    sparkline,
)

INPUT_LOCK = 0.6  # seconds during which keys are ignored (protects against typing-through)
COUNT_UP = 0.9  # seconds for the number count-up animation


class ResultsScreen(Screen):
    allow_global_keys = True

    def __init__(self, app, session: TestSession, pb: PBComparison, saved: bool, note: str = "") -> None:
        super().__init__(app)
        self.session = session
        self.result = session.result
        assert self.result is not None
        self.pb = pb
        self.saved = saved
        self.note = note
        self.restart_armed = False

    @property
    def locked(self) -> bool:
        return self.age() < INPUT_LOCK

    def handle(self, key: Key) -> bool:
        if key.name == K.CTRL_C:
            return False
        if self.locked:
            return True  # swallow everything, including digit shortcuts
        app = self.app
        name, ch = key.name, key.char
        if self.restart_armed:
            self.restart_armed = False
            if name == K.ENTER:
                app.new_test(replace_screen=self)
                return True
        if name == K.TAB:
            self.restart_armed = True
            return True
        if name == K.ENTER or ch == "n":
            app.new_test(replace_screen=self)
        elif ch == "r":
            app.retry_test(self.session, replace_screen=self)
        elif ch == "s":
            app.open_settings()
        elif ch == "m" or name == K.ESC:
            app.go_menu()
        else:
            return False
        return True

    def animating(self, now: float) -> bool:
        return self.app.settings.animations and self.age() < COUNT_UP + 0.2 or self.locked

    # ------------------------------------------------------------------ draw
    def draw(self, c: Canvas, p: Palette) -> Cursor:
        app = self.app
        r = self.result
        fill_background(c, p)
        cfg = self.session.config
        mode = {"time": f"time {cfg.amount}", "words": f"words {cfg.amount}", "free": "free practice"}[cfg.mode]
        draw_header(c, p, right=f"{mode} · {POOLS.get(cfg.pool, cfg.pool)} · {cfg.difficulty}", subtitle="results")

        t = ease_out(self.age() / COUNT_UP) if app.settings.animations else 1.0
        wide = c.width >= 96 and c.height >= 24
        top = 4 if c.height >= 28 else (3 if c.height >= 20 else 2)
        content_w = min(c.width - 4, 112 if wide else 76)
        x0 = max(2, (c.width - content_w) // 2)

        # --- big numbers + personal best (left) ---------------------------
        y = top
        c.put(x0, y, "wpm", p.st(p.sub))
        wpm_txt = f"{r.wpm * t:.0f}"
        draw_big_text(c, x0, y + 1, wpm_txt, p, gradient=True)
        acc_x = x0 + max(big_text_width(wpm_txt), big_text_width("000")) + 5
        c.put(acc_x, y, "acc", p.st(p.sub))
        draw_big_text(c, acc_x, y + 1, f"{r.acc * t:.0f}%", p, color=p.text)
        pb_y = y + BIG_HEIGHT + 2
        self._draw_pb(c, p, x0, pb_y, t)

        # --- detailed stats grid (right of the numbers, or below) ---------
        grid: List[Tuple[str, str, str]] = [
            ("raw", f"{r.raw * t:.0f}", p.text),
            ("lpm", f"{r.lpm * t:.0f}", p.text),
            ("lps", f"{r.lps * t:.1f}", p.text),
            ("consistency", f"{r.consistency * t:.0f}%", p.text),
            ("errors", f"{round(r.errors * t)}", p.error if r.errors else p.text),
            ("time", fmt_duration(r.duration), p.text),
            ("words", f"{round(r.words * t)}", p.text),
            ("keystrokes", f"{round(r.keystrokes * t)}", p.text),
            ("correct", f"{round(r.correct * t)}", p.text),
            ("incorrect", f"{round(r.incorrect * t)}", p.error if r.incorrect else p.text),
            ("extra", f"{round(r.extra * t)}", p.error_extra if r.extra else p.text),
            ("missed", f"{round(r.missed * t)}", p.sub_alt),
        ]
        if wide:
            gx0 = x0 + 46
            grid_w = x0 + content_w - gx0
            gy0 = top
            cols = 4
        else:
            gx0 = x0
            grid_w = content_w
            gy0 = pb_y + 2
            cols = 4 if content_w >= 56 else 2
        col_w = max(12, grid_w // cols)
        rows = (len(grid) + cols - 1) // cols
        dense = not wide and c.height < gy0 + rows * 2 + 9
        row_h = 1 if dense else 2
        for i, (label, value, col) in enumerate(grid):
            gx = gx0 + (i % cols) * col_w
            gy = gy0 + (i // cols) * row_h
            if dense:
                vx = c.put(gx, gy, label + " ", p.st(p.sub))
                c.put(vx, gy, value, p.st(col, bold=True))
            else:
                c.put(gx, gy, label, p.st(p.sub))
                c.put(gx, gy + 1, value, p.st(col, bold=True))
        grid_bottom = gy0 + rows * row_h

        # --- performance chart (full width, below) ------------------------
        samples = self.session.samples
        ch_y = max(pb_y, grid_bottom) + 2 if wide else grid_bottom + 1
        bottom = c.height - (4 if c.height >= 20 else 2)
        chart_h = min(14, bottom - ch_y)
        if chart_h >= 5 and content_w >= 24:
            lx = c.put(x0 + 5, ch_y, "━ wpm", p.st(p.accent))
            lx = c.put(lx + 3, ch_y, "━ raw", p.st(p.sub_alt))
            c.put(lx + 3, ch_y, "× errors", p.st(p.error))
            draw_line_chart(
                c,
                x0,
                ch_y + 1,
                content_w,
                chart_h - 1,
                p,
                [(samples.raw, p.sub_alt), (samples.wpm, p.accent)],
                markers=samples.errors,
                x_labels=("1s", f"{len(samples.times)}s" if samples.times else ""),
                reveal=t,
            )
        elif samples.wpm and ch_y < bottom:
            c.put(x0, ch_y, "wpm  ", p.st(p.sub))
            c.put(x0 + 5, ch_y, sparkline(samples.wpm, max(1, min(60, content_w - 6))), p.st(p.accent))
        chars_y = ch_y

        # --- status / notes -------------------------------------------------
        note_y = c.height - 4 if c.height >= 20 else c.height - 2
        notes = []
        if self.note:
            notes.append(self.note)
        elif not self.saved:
            notes.append("not saved — history is turned off in settings" if not app.settings.save_history else "test too short to save")
        if notes and note_y > chars_y:
            msg = notes[0]
            c.put(max(0, (c.width - len(msg)) // 2), note_y, msg, p.st(p.sub))

        if self.restart_armed:
            msg = "press enter for a new test"
            c.put(max(0, (c.width - len(msg)) // 2), note_y - 1, msg, p.st(p.accent, bold=True))
        footer = [("r", "retry same"), ("n", "new test"), ("s", "settings"), ("esc", "menu"), ("3", "stats")]
        if self.locked:
            footer = [("…", "results")]
        draw_footer(c, p, footer, highlight="n" if self.restart_armed else None)
        return None

    def _draw_pb(self, c: Canvas, p: Palette, x: int, y: int, t: float) -> None:
        r = self.result
        pb = self.pb
        if not pb.tracked:
            c.put(x, y, "personal bests are off", p.st(p.sub))
            return
        if pb.is_new:
            msg = "★ new personal best" + ("" if pb.previous is None else f"  +{r.wpm - pb.previous:.1f} wpm")
            # a gentle shimmer across the text while the numbers count up
            for i, ch in enumerate(msg):
                col = p.gradient(((i / max(1, len(msg))) + (1 - t)) % 1.0)
                c.put(x + i, y, ch, p.st(col, bold=True))
            if pb.previous is None:
                c.put(x + len(msg) + 2, y, "first run", p.st(p.sub))
            return
        prev = pb.previous or 0.0
        diff = r.wpm - prev
        x = c.put(x, y, "best ", p.st(p.sub))
        x = c.put(x, y, f"{prev:.1f}", p.st(p.text, bold=True))
        x = c.put(x, y, " wpm  ", p.st(p.sub))
        frac = r.wpm / prev if prev else 0
        c.put(x, y, f"{diff:+.1f} · {frac * 100:.0f}% of pb", p.st(p.good if diff >= 0 else p.sub_alt))

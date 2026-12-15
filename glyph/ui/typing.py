"""The typing test screen."""

from __future__ import annotations

from typing import List, Optional, Tuple

from .. import keys as K
from ..engine import BLOCKED, ERROR, FINISHED
from ..keys import Key
from ..render import Canvas, Style, mix
from ..session import TestConfig, TestSession
from ..theme import Palette
from .base import Cursor, Screen, ease_out
from .widgets import draw_bar, draw_footer, draw_header, fill_background, fmt_time

VISIBLE_LINES = 3
WIDTHS = {"narrow": 60, "normal": 78, "wide": 100}
STATS_REFRESH = 0.25  # seconds between live-stat refreshes
BLINK_PERIOD = 1.0
IDLE_BLINK_AFTER = 1.2


class TypingScreen(Screen):
    def __init__(self, app, config: Optional[TestConfig] = None, seed: Optional[int] = None) -> None:
        super().__init__(app)
        self.config = config or TestConfig.from_settings(app.settings)
        self.signature = app.settings.test_signature()
        self.session = TestSession(self.config, seed=seed, clock=app.now)
        self.anchor = 0  # index of the first word on the first visible line
        self._layout_width = -1
        self.restart_armed = False
        self.notice = ""
        self.notice_until = 0.0
        self.last_key_at = app.now()
        self._shown_stats = None
        self._stats_at = -1.0
        self._eased = {}
        self._progress_shown = 0.0

    # ----------------------------------------------------------- lifecycle
    def on_cover(self) -> None:
        self.session.pause()

    def on_resume(self) -> None:
        s = self.app.settings
        if s.test_signature() != self.signature:
            # test settings changed while away: start a fresh test
            self.app.restart_test(replace_screen=self)
            return
        self.session.apply_behaviour(s.stop_on_word, s.stop_on_char, s.allow_backspace)
        self.config = TestConfig.from_settings(s)

    # ---------------------------------------------------------------- input
    def flash(self, text: str, seconds: float = 1.6) -> None:
        self.notice = text
        self.notice_until = self.app.now() + seconds

    def handle(self, key: Key) -> bool:
        app = self.app
        sess = self.session
        now = app.now()
        self.last_key_at = now
        name = key.name

        if self.restart_armed:
            self.restart_armed = False
            if name == K.ENTER:
                app.restart_test(replace_screen=self)
                return True
            if name == K.TAB:
                return True
        if name == K.TAB:
            self.restart_armed = True
            return True
        if name == K.ESC:
            app.go_menu()
            return True
        if name == K.CTRL_R:
            app.restart_test(replace_screen=self)
            return True
        if name == K.CTRL_P:
            if sess.paused:
                sess.resume()
            elif sess.started:
                sess.pause()
            else:
                self.flash("start typing first — nothing to pause yet")
            return True
        if sess.paused:
            # any key resumes; the key itself is swallowed so nothing is mistyped
            if name in (K.CHAR, K.SPACE, K.ENTER, K.BACKSPACE, K.DELETE_WORD):
                sess.resume()
                return True
            return False

        if name == K.CHAR:
            if key.char.isdigit():
                return False  # digits are global shortcuts, never part of a test
            res = sess.type_char(key.char)
        elif name == K.SPACE:
            res = sess.space()
        elif name == K.BACKSPACE:
            res = sess.backspace()
        elif name == K.DELETE_WORD:
            res = sess.delete_word()
        elif name == K.ENTER:
            if sess.config.mode == "free":
                if not sess.finish_free():
                    self.flash("type something first — enter finishes a practice run")
                    return True
                res = FINISHED
            else:
                return True
        else:
            return False

        if res in (ERROR, BLOCKED) and app.settings.sound:
            app.bell()
        if res == FINISHED or sess.finished:
            app.finish_test(self)
        return True

    # --------------------------------------------------------------- update
    def update(self, now: float) -> None:
        if self.session.tick():
            self.app.finish_test(self)

    def animating(self, now: float) -> bool:
        return True  # caret blink, timer, smooth progress

    # --------------------------------------------------------------- layout
    def _word_width(self, i: int) -> int:
        e = self.session.engine
        w = len(e.words[i])
        if i < len(e.inputs):
            w = max(w, len(e.inputs[i]))
        return w

    def _layout(self, start: int, width: int, max_lines: int, stop_after: Optional[int] = None) -> List[List[int]]:
        e = self.session.engine
        lines: List[List[int]] = []
        line: List[int] = []
        x = 0
        i = start
        limit = len(e.words)
        while len(lines) < max_lines:
            if stop_after is not None and i > stop_after:
                break
            if i >= limit:
                e.ensure_words(i + 40)
                limit = len(e.words)
                if i >= limit:
                    break
            ww = self._word_width(i)
            need = ww if not line else x + 1 + ww
            if line and need > width:
                lines.append(line)
                line, x = [], 0
                continue
            line.append(i)
            x = need
            i += 1
        if line and len(lines) < max_lines:
            lines.append(line)
        return lines

    def _visible_lines(self, width: int) -> List[List[int]]:
        e = self.session.engine
        cur = min(e.current, len(e.words) - 1)
        if width != self._layout_width or cur < self.anchor:
            # re-anchor from the start so line breaks stay stable
            self._layout_width = width
            self.anchor = 0
            lines = self._layout(0, width, 1 << 30, stop_after=cur)
            for ln in lines:
                if cur in ln:
                    idx = lines.index(ln)
                    self.anchor = lines[max(0, idx - 1)][0]
                    break
        lines = self._layout(self.anchor, width, VISIBLE_LINES + 1)
        for idx, ln in enumerate(lines):
            if cur in ln and idx >= 2:
                self.anchor = lines[idx - 1][0]
                lines = self._layout(self.anchor, width, VISIBLE_LINES + 1)
                break
        return lines[:VISIBLE_LINES]

    # ---------------------------------------------------------------- draw
    def _live(self, now: float):
        if self._shown_stats is None or now - self._stats_at >= STATS_REFRESH or self.session.finished:
            self._shown_stats = self.session.live_stats()
            self._stats_at = now
        return self._shown_stats

    def _eased_value(self, key: str, target: float) -> float:
        if not self.app.settings.animations:
            return target
        cur = self._eased.get(key, target)
        cur += (target - cur) * 0.25
        if abs(target - cur) < 0.05:
            cur = target
        self._eased[key] = cur
        return cur

    def draw(self, c: Canvas, p: Palette) -> Cursor:
        app = self.app
        s = app.settings
        sess = self.session
        cfg = sess.config
        now = app.now()
        fill_background(c, p)

        mode_txt = {"time": f"time {cfg.amount}", "words": f"words {cfg.amount}", "free": "free practice"}[cfg.mode]
        from ..words import POOLS

        draw_header(c, p, right=f"{mode_txt} · {POOLS.get(cfg.pool, cfg.pool)} · {cfg.difficulty}")

        compact = s.layout == "compact"
        width = min(WIDTHS.get(s.width, 78), c.width - (4 if compact else 8))
        width = max(20, width)
        line_gap = 1 if compact else 2
        lines = self._visible_lines(width)
        text_h = (VISIBLE_LINES - 1) * line_gap + 1
        # vertical layout: counter, text, progress, stats
        block_h = 2 + text_h + 2 + (3 if s.live_stats else 0)
        top = max(3 if c.height >= 20 else 2, (c.height - block_h) // 2)
        x0 = (c.width - width) // 2

        self._draw_counter(c, p, x0, top, width, now)
        cursor = self._draw_words(c, p, x0, top + 2, lines, line_gap, now)

        bar_y = top + 2 + text_h + 1
        target_prog = sess.progress()
        if s.animations:
            self._progress_shown += (target_prog - self._progress_shown) * 0.35
            if target_prog < self._progress_shown:
                self._progress_shown = target_prog
        else:
            self._progress_shown = target_prog
        if cfg.mode != "free":
            draw_bar(c, x0, bar_y, width, self._progress_shown, p)
        else:
            c.put(x0, bar_y, "─" * width, p.st(p.border))

        if s.live_stats:
            self._draw_stats(c, p, bar_y + 2, now)

        # status line (pause, restart prompt, notices)
        msg_y = min(c.height - 4, bar_y + (5 if s.live_stats else 2))
        msg, style = "", p.st(p.sub)
        if self.restart_armed:
            msg, style = "press enter to restart  ·  any other key cancels", p.st(p.accent, bold=True)
        elif sess.paused:
            msg, style = "paused  ·  press any key to resume", p.st(p.accent, bold=True)
        elif self.notice and now < self.notice_until:
            msg = self.notice
        elif not sess.started:
            msg = "start typing — the clock begins with your first key" if cfg.mode == "time" else (
                "start typing — press enter any time to finish" if cfg.mode == "free" else "start typing")
        if msg and msg_y > bar_y:
            c.put(max(0, (c.width - len(msg)) // 2), msg_y, msg, style)

        hints = [("tab+enter", "restart"), ("esc", "menu"), ("ctrl+p", "pause")]
        if cfg.mode == "free":
            hints.insert(0, ("enter", "finish"))
        hints += [("1", "help"), ("2", "settings"), ("3", "stats")]
        draw_footer(c, p, hints, highlight="tab+enter" if self.restart_armed else None)
        return cursor

    def _draw_counter(self, c: Canvas, p: Palette, x0: int, y: int, width: int, now: float) -> None:
        sess = self.session
        cfg = sess.config
        started = sess.started
        col = p.accent if started else p.sub
        if cfg.mode == "time":
            rem = sess.remaining() or 0.0
            txt = fmt_time(rem)
        elif cfg.mode == "words":
            txt = f"{min(sess.engine.current, cfg.amount)}/{cfg.amount}"
        else:
            txt = fmt_time(sess.elapsed()) if sess.elapsed() >= 1 else "0"
            txt = (txt + "s") if txt.isdigit() else txt
        c.put(x0, y, txt, p.st(col, bold=True))

    def _draw_words(self, c: Canvas, p: Palette, x0: int, y0: int, lines: List[List[int]], gap: int, now: float) -> Cursor:
        s = self.app.settings
        e = self.session.engine
        sess = self.session
        colored = s.colored_feedback
        hl = s.highlight_errors
        paused = sess.paused
        err_bg = mix(p.bg or "#000000", p.error, 0.16) if hl else p.bg
        cur_bg = p.panel
        cursor: Cursor = None
        caret_cell: Optional[Tuple[int, int, str]] = None
        idle = now - self.last_key_at
        blink_on = True
        if s.animations and (not sess.started or paused or idle > IDLE_BLINK_AFTER):
            blink_on = ((now - self.opened_at) % BLINK_PERIOD) < BLINK_PERIOD * 0.6

        dim = (lambda col: mix(p.bg or "#000000", col, 0.45) or col) if paused else (lambda col: col)
        typed_neutral = p.sub_alt

        for li, line in enumerate(lines):
            y = y0 + li * gap
            x = x0
            for wi in line:
                target = e.words[wi]
                typed = e.inputs[wi] if wi < len(e.inputs) else ""
                is_cur = wi == e.current and not e.finished
                committed = wi < e.current
                word_wrong = committed and typed != target
                n = max(len(target), len(typed))
                if is_cur and cur_bg and not paused:
                    c.fill(x - 1, y, n + 2, 1, " ", Style(fg=p.text, bg=cur_bg))
                for j in range(n):
                    tch = target[j] if j < len(target) else None
                    ych = typed[j] if j < len(typed) else None
                    bg = cur_bg if (is_cur and cur_bg and not paused) else p.bg
                    under = False
                    if ych is None:
                        ch = tch or " "
                        fg = p.sub
                        if committed:  # missed letters
                            under = hl
                    elif tch is None:  # extra letter
                        ch = ych
                        fg = p.error_extra if colored else typed_neutral
                        under = False
                    elif ych == tch:
                        ch = tch
                        fg = p.text if colored else typed_neutral
                    else:
                        ch = tch
                        if colored:
                            fg = p.error
                            if hl:
                                bg = err_bg
                        else:
                            fg = typed_neutral
                    if word_wrong and hl and colored:
                        under = True
                    c.put(x + j, y, ch, Style(fg=dim(fg), bg=bg, underline=under))
                if is_cur:
                    cx = x + len(typed)
                    under_ch = target[len(typed)] if len(typed) < len(target) else " "
                    caret_cell = (cx, y, under_ch)
                x += n + 1

        if caret_cell and not paused:
            cx, cy, ch = caret_cell
            style = s.caret
            if style == "bar":
                cursor = (cx, cy)
            elif blink_on:
                if style == "block":
                    c.put(cx, cy, ch, Style(fg=p.caret_text or "#000000", bg=p.accent, bold=True))
                else:
                    c.put(cx, cy, ch if ch != " " else "_", Style(fg=p.accent, bg=c.get(cx, cy)[1].bg, underline=True, bold=True))
        return cursor

    def _draw_stats(self, c: Canvas, p: Palette, y: int, now: float) -> None:
        s = self.app.settings
        st = self._live(now)
        sess = self.session
        items: List[Tuple[str, str]] = []
        ev = self._eased_value
        if s.show_wpm:
            items.append(("wpm", f"{ev('wpm', st.wpm):.0f}"))
            items.append(("raw", f"{ev('raw', st.raw):.0f}"))
        if s.show_lpm:
            items.append(("lpm", f"{ev('lpm', st.lpm):.0f}"))
            items.append(("lps", f"{ev('lps', st.lps):.1f}"))
        if s.show_accuracy:
            items.append(("acc", f"{st.accuracy:.0f}%"))
            items.append(("err", f"{st.errors}"))
            items.append(("chars", f"{st.correct_chars}/{st.incorrect_chars + st.extra_chars}"))
        items.append(("time", fmt_time(sess.elapsed()) if sess.elapsed() >= 60 else f"{sess.elapsed():.1f}s"))
        if sess.config.mode == "time":
            items.append(("left", f"{(sess.remaining() or 0):.1f}s"))

        # wrap items across at most two rows
        sep = "   "
        rows: List[List[Tuple[str, str]]] = [[]]
        avail = c.width - 4
        for it in items:
            row = rows[-1]
            trial = row + [it]
            wlen = sum(len(a) + 1 + len(b) for a, b in trial) + len(sep) * (len(trial) - 1)
            if wlen > avail and row:
                if len(rows) == 2:
                    break
                rows.append([it])
            else:
                row.append(it)
        for ri, row in enumerate(rows):
            wlen = sum(len(a) + 1 + len(b) for a, b in row) + len(sep) * (len(row) - 1)
            x = max(1, (c.width - wlen) // 2)
            for i, (label, value) in enumerate(row):
                x = c.put(x, y + ri, label + " ", p.st(p.sub))
                hot = label in ("wpm",) and sess.started
                x = c.put(x, y + ri, value, p.st(p.accent if hot else p.text, bold=hot))
                if i < len(row) - 1:
                    x = c.put(x, y + ri, sep, p.st(p.sub))


__all__ = ["TypingScreen", "ease_out"]

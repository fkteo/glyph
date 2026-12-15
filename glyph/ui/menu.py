"""Main menu, first-launch welcome and the startup splash."""

from __future__ import annotations

from typing import List, Tuple

from .. import keys as K
from ..keys import Key
from ..render import Canvas, mix
from ..settings import MODE_CHOICES, TIME_CHOICES, WORD_CHOICES
from ..theme import Palette
from ..words import DIFFICULTIES, POOL_CHOICES, POOLS
from .base import Cursor, Screen, ease_out
from .widgets import LOGO_HEIGHT, LOGO_WIDTH, draw_footer, draw_header, draw_logo, fill_background

TAGLINE = "a typing test for people who live in the terminal"

# menu rows: (id, label)
_ROWS: List[Tuple[str, str]] = [
    ("start", "start test"),
    ("mode", "mode"),
    ("amount", "length"),
    ("pool", "words"),
    ("difficulty", "difficulty"),
    ("stats", "statistics"),
    ("settings", "settings"),
    ("help", "help"),
    ("quit", "quit"),
]
_SHORTCUT = {"start": "enter", "stats": "3", "settings": "2", "help": "1", "quit": "ctrl+c"}
_CONFIG_ROWS = ("mode", "amount", "pool", "difficulty")


class MenuScreen(Screen):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.index = 0

    def _rows(self) -> List[Tuple[str, str]]:
        rows = list(_ROWS)
        if self.app.settings.mode == "free":
            rows = [r for r in rows if r[0] != "amount"]
        return rows

    def _choices(self, row: str):
        s = self.app.settings
        if row == "mode":
            return "mode", MODE_CHOICES, s.mode
        if row == "amount":
            if s.mode == "time":
                return "time", TIME_CHOICES, s.time
            return "words", WORD_CHOICES, s.words
        if row == "pool":
            return "pool", POOL_CHOICES, s.pool
        if row == "difficulty":
            return "difficulty", DIFFICULTIES, s.difficulty
        raise KeyError(row)

    def _change(self, row: str, step: int) -> None:
        key, _choices, _cur = self._choices(row)
        self.app.settings.cycle(key, step)
        self.app.save_settings()

    def handle(self, key: Key) -> bool:
        rows = self._rows()
        self.index = min(self.index, len(rows) - 1)
        row = rows[self.index][0]
        name, ch = key.name, key.char
        if name in (K.UP,) or ch == "k" or name == K.SHIFT_TAB:
            self.index = (self.index - 1) % len(rows)
        elif name in (K.DOWN,) or ch == "j" or name == K.TAB:
            self.index = (self.index + 1) % len(rows)
        elif name in (K.LEFT, K.RIGHT) or ch in ("h", "l"):
            step = -1 if (name == K.LEFT or ch == "h") else 1
            if row in _CONFIG_ROWS:
                self._change(row, step)
        elif name in (K.ENTER, K.SPACE):
            if row in _CONFIG_ROWS:
                self._change(row, 1)
            else:
                self.activate(row)
        elif name == K.ESC:
            return True  # already at the root
        else:
            return False
        return True

    def activate(self, row: str) -> None:
        app = self.app
        if row == "start":
            app.new_test()
        elif row == "stats":
            app.open_stats()
        elif row == "settings":
            app.open_settings()
        elif row == "help":
            app.open_help()
        elif row == "quit":
            app.quit()

    def draw(self, c: Canvas, p: Palette) -> Cursor:
        app = self.app
        s = app.settings
        fill_background(c, p)
        store = app.store
        right = ""
        if store.totals["tests"]:
            right = f"{int(store.totals['tests'])} tests · best {store.totals['best_wpm']:.0f} wpm"
        draw_header(c, p, right=right)

        rows = self._rows()
        self.index = min(self.index, len(rows) - 1)
        show_logo = c.height >= 26
        block_h = (LOGO_HEIGHT + 3 if show_logo else 2) + len(rows) + 3
        y = max(2, (c.height - block_h) // 2)
        if show_logo:
            draw_logo(c, (c.width - LOGO_WIDTH) // 2, y, p)
            y += LOGO_HEIGHT + 1
            tag = TAGLINE if len(TAGLINE) < c.width - 4 else "terminal typing test"
            c.put((c.width - len(tag)) // 2, y, tag, p.st(p.sub))
            y += 2
        else:
            title = "glyph — terminal typing test"
            c.put((c.width - len(title)) // 2, y, title, p.st(p.text, bold=True))
            y += 2

        panel_w = min(56, c.width - 4)
        x0 = (c.width - panel_w) // 2
        for i, (rid, label) in enumerate(rows):
            sel = i == self.index
            ry = y + i + (1 if i >= 5 - (1 if s.mode == "free" else 0) else 0)
            if sel and p.panel:
                c.fill(x0 - 1, ry, panel_w + 2, 1, " ", p.st(p.text, bg=p.panel))
            bg = p.panel if sel else p.bg
            marker = "›" if sel else " "
            c.put(x0, ry, marker, p.st(p.accent, bg=bg, bold=True))
            lab_style = p.st(p.text if sel else p.sub_alt, bg=bg, bold=sel and rid == "start")
            if rid == "start":
                lab_style = p.st(p.accent if sel else p.text, bg=bg, bold=True)
            c.put(x0 + 2, ry, label, lab_style)
            if rid in _CONFIG_ROWS:
                key, choices, cur = self._choices(rid)
                vx = x0 + 15
                if rid == "pool":
                    txt = POOLS.get(cur, cur)
                    if sel:
                        vx = c.put(vx, ry, "‹ ", p.st(p.sub, bg=bg))
                    vx = c.put(vx, ry, txt, p.st(p.accent, bg=bg, bold=True))
                    if sel:
                        c.put(vx, ry, " ›", p.st(p.sub, bg=bg))
                else:
                    for choice in choices:
                        txt = f"{choice}s" if key == "time" else str(choice)
                        is_cur = choice == cur
                        if vx + len(txt) > x0 + panel_w - 1:
                            break
                        vx = c.put(vx, ry, txt, p.st(p.accent if is_cur else p.sub, bg=bg, bold=is_cur))
                        vx += 2
            elif rid in _SHORTCUT:
                hint = _SHORTCUT[rid]
                c.put(x0 + panel_w - len(hint) - 1, ry, hint, p.st(p.sub, bg=bg))

        # summary of what "start" will do
        sy = y + len(rows) + 2
        if sy < c.height - 3:
            mode = s.mode
            desc = {
                "time": f"{s.time} second test",
                "words": f"{s.words} word test",
                "free": "untimed practice — press enter to finish",
            }[mode]
            summary = f"{desc} · {POOLS.get(s.pool)} · {s.difficulty} words"
            c.put(max(0, (c.width - len(summary)) // 2), sy, summary, p.st(p.sub))

        notice = app.startup_notice()
        if notice and sy + 1 < c.height - 3:
            c.put(max(0, (c.width - len(notice)) // 2), sy + 1, notice, p.st(p.error))

        draw_footer(c, p, [("↑↓", "select"), ("←→", "change"), ("enter", "start"), ("1", "help"), ("2", "settings"), ("3", "stats"), ("ctrl+c", "quit")])
        return None


class WelcomeScreen(Screen):
    """Shown once, on the very first launch."""

    allow_global_keys = False

    def handle(self, key: Key) -> bool:
        if key.name in (K.ENTER, K.SPACE, K.ESC):
            self.app.finish_welcome()
            return True
        if key.char == "2":
            self.app.finish_welcome(then_settings=True)
            return True
        return True

    def animating(self, now: float) -> bool:
        return self.app.settings.animations and self.age() < 1.2

    def draw(self, c: Canvas, p: Palette) -> Cursor:
        fill_background(c, p)
        t = ease_out(self.age() / 0.9) if self.app.settings.animations else 1.0
        lines: List[Tuple[str, str]] = [
            ("welcome to glyph", "title"),
            ("", ""),
            ("a fast, minimalist typing test that lives in your terminal.", "body"),
            ("", ""),
            ("just start typing — the timer begins with your first key", "tip"),
            ("space moves to the next word, backspace fixes mistakes", "tip"),
            ("tab then enter restarts instantly with fresh words", "tip"),
            ("esc goes back · 1 help · 2 settings · 3 stats · ctrl+c quits", "tip"),
            ("", ""),
            ("results, personal bests and settings are saved locally.", "body"),
        ]
        show_logo = c.height >= 24
        total_h = len(lines) + (LOGO_HEIGHT + 2 if show_logo else 0) + 3
        y = max(1, (c.height - total_h) // 2)
        if show_logo:
            draw_logo(c, (c.width - LOGO_WIDTH) // 2, y, p, reveal=t)
            y += LOGO_HEIGHT + 2
        fade = lambda col: mix(p.bg or "#000000", col, t) or col  # noqa: E731
        for text, kind in lines:
            if kind == "title":
                c.put((c.width - len(text)) // 2, y, text, p.st(fade(p.text), bold=True))
            elif kind == "tip":
                full = "· " + text
                x = max(1, (c.width - 62) // 2)
                c.put(x, y, "·", p.st(fade(p.accent)))
                c.put(x + 2, y, full[2:], p.st(fade(p.sub_alt)))
            elif text:
                c.put(max(0, (c.width - len(text)) // 2), y, text, p.st(fade(p.sub)))
            y += 1
        y += 1
        cta = "press enter to begin"
        c.put((c.width - len(cta)) // 2, y, cta, p.st(fade(p.accent), bold=True))
        draw_footer(c, p, [("enter", "begin"), ("2", "settings first"), ("ctrl+c", "quit")])
        return None


class SplashScreen(Screen):
    """A short logo reveal on startup (skipped when animations are off)."""

    allow_global_keys = False
    DURATION = 1.05

    def handle(self, key: Key) -> bool:
        self.app.finish_splash()
        return True

    def update(self, now: float) -> None:
        if self.age() >= self.DURATION:
            self.app.finish_splash()

    def animating(self, now: float) -> bool:
        return True

    def draw(self, c: Canvas, p: Palette) -> Cursor:
        fill_background(c, p)
        age = self.age()
        reveal = ease_out(age / 0.65)
        x = (c.width - LOGO_WIDTH) // 2
        y = (c.height - LOGO_HEIGHT) // 2 - 1
        if c.width >= LOGO_WIDTH + 2 and c.height >= LOGO_HEIGHT + 4:
            draw_logo(c, x, y, p, reveal=reveal)
            tag_t = ease_out((age - 0.35) / 0.5)
            if tag_t > 0:
                tag = TAGLINE if len(TAGLINE) < c.width - 2 else "terminal typing test"
                col = mix(p.bg or "#000000", p.sub, tag_t) or p.sub
                c.put((c.width - len(tag)) // 2, y + LOGO_HEIGHT + 1, tag, p.st(col))
            # a thin loading line under the logo
            bar_w = LOGO_WIDTH
            done = int(bar_w * ease_out(age / self.DURATION))
            c.put(x, y + LOGO_HEIGHT + 3, "─" * bar_w, p.st(p.border))
            c.put(x, y + LOGO_HEIGHT + 3, "━" * done, p.st(p.accent))
        else:
            c.put(max(0, (c.width - 5) // 2), c.height // 2, "glyph", p.st(p.accent, bold=True))
        return None


__all__ = ["MenuScreen", "WelcomeScreen", "SplashScreen"]

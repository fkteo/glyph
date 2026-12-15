"""Settings screen, generated from :data:`glyph.settings.SCHEMA`."""

from __future__ import annotations

import textwrap
from typing import List, Tuple

from .. import keys as K
from ..keys import Key
from ..render import Canvas
from ..settings import SCHEMA, Option
from ..theme import Palette
from .base import Cursor, Screen, ScrollView
from .widgets import draw_footer, draw_header, fill_background, short_path

RESET_ID = "__reset__"


class SettingsScreen(Screen):
    shortcut = "2"

    def __init__(self, app) -> None:
        super().__init__(app)
        # flat list of rows: ("section", title) | ("option", Option) | ("action", id)
        self.rows: List[Tuple[str, object]] = []
        for sec in SCHEMA:
            self.rows.append(("section", sec.title))
            for opt in sec.options:
                self.rows.append(("option", opt))
        self.rows.append(("section", "data"))
        self.rows.append(("action", RESET_ID))
        self.selectable = [i for i, (kind, _) in enumerate(self.rows) if kind != "section"]
        self.cursor = 0  # index into self.selectable
        self.scroll = ScrollView()
        self.confirm_reset = False
        self.flash = ""
        self.flash_until = 0.0

    @property
    def current(self) -> Tuple[str, object]:
        return self.rows[self.selectable[self.cursor]]

    def handle(self, key: Key) -> bool:
        name, ch = key.name, key.char
        kind, item = self.current
        was_confirming = self.confirm_reset
        self.confirm_reset = False
        if name == K.ESC:
            self.app.pop()
        elif name in (K.UP, K.SHIFT_TAB) or ch == "k":
            self.cursor = (self.cursor - 1) % len(self.selectable)
        elif name in (K.DOWN, K.TAB) or ch == "j":
            self.cursor = (self.cursor + 1) % len(self.selectable)
        elif name == K.PGUP:
            self.cursor = max(0, self.cursor - 8)
        elif name == K.PGDN:
            self.cursor = min(len(self.selectable) - 1, self.cursor + 8)
        elif name == K.HOME:
            self.cursor = 0
        elif name == K.END:
            self.cursor = len(self.selectable) - 1
        elif name in (K.LEFT, K.RIGHT, K.ENTER, K.SPACE) or ch in ("h", "l"):
            step = -1 if (name == K.LEFT or ch == "h") else 1
            if kind == "option":
                assert isinstance(item, Option)
                self.app.settings.cycle(item.key, step)
                self.app.settings_changed(item.key)
            elif kind == "action" and item == RESET_ID and name in (K.ENTER, K.SPACE):
                if was_confirming:
                    self.app.settings.reset()
                    self.app.settings_changed(None)
                    self.flash = "settings restored to defaults"
                    self.flash_until = self.app.now() + 2.5
                else:
                    self.confirm_reset = True
        else:
            return False
        return True

    def draw(self, c: Canvas, p: Palette) -> Cursor:
        s = self.app.settings
        fill_background(c, p)
        draw_header(c, p, subtitle="settings", right=short_path(s.path) if c.width > 90 else "")
        panel_w = min(84, c.width - 4)
        x0 = (c.width - panel_w) // 2
        label_w = 24
        top = 3 if c.height >= 20 else 2
        help_h = 3
        view_h = max(3, c.height - top - help_h - 3)

        # draw all rows into an off-screen canvas, then scroll it into view
        content = Canvas(c.width, len(self.rows) * 2 + 4, base=c.base)
        content.fill(0, 0, content.width, content.height, " ", p.st(p.text))
        y = 0
        sel_row = self.selectable[self.cursor]
        sel_y = 0
        for i, (kind, item) in enumerate(self.rows):
            if kind == "section":
                if y:
                    y += 1
                content.put(x0, y, str(item), p.st(p.accent, bold=True))
                content.put(x0 + len(str(item)) + 1, y, "─" * max(0, panel_w - len(str(item)) - 1), p.st(p.border))
                y += 1
                continue
            sel = i == sel_row
            if sel:
                sel_y = y
            bg = p.panel if sel else p.bg
            if sel and p.panel:
                content.fill(x0 - 1, y, panel_w + 2, 1, " ", p.st(p.text, bg=p.panel))
            content.put(x0, y, "›" if sel else " ", p.st(p.accent, bg=bg, bold=True))
            if kind == "option":
                assert isinstance(item, Option)
                content.put(x0 + 2, y, item.label, p.st(p.text if sel else p.sub_alt, bg=bg))
                val = s.get(item.key)
                shown = item.show(val)
                vx = x0 + 2 + label_w
                if isinstance(val, bool):
                    # a little switch
                    sw = "●━━" if not val else "━━●"
                    content.put(vx, y, sw, p.st(p.accent if val else p.sub, bg=bg))
                    content.put(vx + 4, y, shown, p.st(p.text if val else p.sub, bg=bg, bold=val))
                else:
                    if sel:
                        vx = content.put(vx, y, "‹ ", p.st(p.sub, bg=bg))
                    vx = content.put(vx, y, shown, p.st(p.accent if sel else p.text, bg=bg, bold=sel))
                    if sel:
                        content.put(vx, y, " ›", p.st(p.sub, bg=bg))
                    if item.key in ("theme", "accent"):
                        # colour swatch preview
                        sx = x0 + panel_w - 9
                        for j, col in enumerate((p.bg or p.panel or "#000000", p.sub, p.text, p.accent, p.accent2, p.error)):
                            content.put(sx + j, y, "█" if j else "▐", p.st(col, bg=bg))
            else:
                label = "reset all settings to defaults"
                if self.confirm_reset:
                    label = "press enter again to confirm reset"
                content.put(x0 + 2, y, label, p.st(p.error if self.confirm_reset else (p.text if sel else p.sub_alt), bg=bg))
            y += 1

        self.scroll.ensure_visible(sel_y, view_h)
        self.scroll.blit(content, c, top, view_h, y)
        # scroll indicators
        if self.scroll.offset > 0:
            c.put(x0 + panel_w - 1, top, "▲", p.st(p.sub))
        if self.scroll.offset + view_h < y:
            c.put(x0 + panel_w - 1, top + view_h - 1, "▼", p.st(p.sub))

        # description of the selected setting
        kind, item = self.current
        if kind == "option":
            assert isinstance(item, Option)
            desc = item.help
        else:
            desc = "restores every setting to its default (statistics are kept)"
        if self.flash and self.app.now() < self.flash_until:
            desc = self.flash + " · " + desc
        hy = top + view_h + 1
        c.put(x0, hy - 1, "─" * panel_w, p.st(p.border))
        for li, line in enumerate(textwrap.wrap(desc, panel_w)[:help_h - 1]):
            c.put(x0, hy + li, line, p.st(p.sub_alt))
        err = s.last_error
        if err:
            c.put(x0, hy + help_h - 1, err[:panel_w], p.st(p.error))

        draw_footer(c, p, [("↑↓", "select"), ("←→", "change"), ("esc", "back"), ("1", "help"), ("3", "stats")])
        return None


__all__ = ["SettingsScreen"]

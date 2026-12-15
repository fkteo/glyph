"""Headless test harness: drive the real App without a terminal.

A fake clock makes timing deterministic, keys are fed through the real key
parser, and frames are rendered into canvases that tests can inspect as
plain text (or the snapshot tool can turn into HTML).
"""

from __future__ import annotations

import html
import tempfile
from pathlib import Path
from typing import Iterable, List, Optional, Union

from glyph.app import App
from glyph.keys import Key, KeyParser
from glyph.render import Canvas
from glyph.settings import Settings
from glyph.storage import StatsStore


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.t = start

    def __call__(self) -> float:
        return self.t

    def advance(self, dt: float) -> None:
        self.t += dt


class Harness:
    def __init__(self, width: int = 100, height: int = 30, home: Optional[Path] = None, **settings) -> None:
        self.home = Path(home or tempfile.mkdtemp(prefix="glyph-test-"))
        self.clock = FakeClock()
        self.settings = Settings(self.home / "config.json").load()
        self.settings.welcomed = True
        self.settings.animations = False
        for k, v in settings.items():
            setattr(self.settings, k, v)
        self.store = StatsStore(self.home / "stats.json").load()
        self.app = App(self.settings, self.store, clock=self.clock)
        self.app.size = (width, height)
        self.parser = KeyParser()

    def boot(self, start_test: bool = False) -> "Harness":
        self.app.boot(start_test=start_test)
        return self

    # ------------------------------------------------------------- input
    def keys(self, data: Union[str, Iterable[Key]], dt: float = 0.1) -> "Harness":
        """Feed raw terminal input (e.g. "abc \\t\\r\\x1b") or Key objects."""
        if isinstance(data, str):
            ks, _ = self.parser.parse(data, final=True)
        else:
            ks = list(data)
        for k in ks:
            self.clock.advance(dt)
            self.app.update()
            self.app.dispatch(k)
            self.app.update()
        return self

    def wait(self, seconds: float, step: float = 0.1) -> "Harness":
        n = int(round(seconds / step))
        for _ in range(n):
            self.clock.advance(step)
            self.app.update()
        return self

    def type_words(self, n: int, dt: float = 0.1) -> "Harness":
        """Type the next ``n`` target words perfectly."""
        from glyph.ui.typing import TypingScreen

        for _ in range(n):
            top = self.app.top
            if not isinstance(top, TypingScreen):
                break
            e = top.session.engine
            word = e.words[e.current]
            self.keys(word + " ", dt)
        return self

    # ------------------------------------------------------------ output
    def frame(self) -> Canvas:
        canvas, _ = self.app.frame()
        return canvas

    def text(self) -> str:
        return self.frame().text()

    @property
    def top(self):
        return self.app.top


def canvas_to_html(canvas: Canvas, title: str = "") -> str:
    out: List[str] = [
        f'<div class="shot"><div class="cap">{html.escape(title)} — {canvas.width}×{canvas.height}</div><pre>'
    ]
    for y in range(canvas.height):
        run_style = None
        buf: List[str] = []
        for x in range(canvas.width):
            ch, st = canvas.get(x, y)
            if st != run_style:
                if buf:
                    out.append(_span(run_style, "".join(buf)))
                buf = []
                run_style = st
            buf.append(ch)
        if buf:
            out.append(_span(run_style, "".join(buf)))
        out.append("\n")
    out.append("</pre></div>")
    return "".join(out)


def _span(st, text: str) -> str:
    css = []
    fg, bg = st.fg, st.bg
    if st.reverse:
        fg, bg = bg, fg
    if fg:
        css.append(f"color:{fg}")
    if bg:
        css.append(f"background:{bg}")
    if st.bold:
        css.append("font-weight:bold")
    if st.underline:
        css.append("text-decoration:underline")
    if st.dim:
        css.append("opacity:.6")
    return f'<span style="{";".join(css)}">{html.escape(text)}</span>'


def html_page(shots: List[str]) -> str:
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>glyph snapshots</title><style>"
        "body{background:#222;color:#ccc;font-family:sans-serif;margin:20px}"
        ".shot{margin:0 0 28px}.cap{margin:4px 0;font-size:13px;color:#aaa}"
        "pre{font-family:'SF Mono',Menlo,Consolas,monospace;font-size:7.6px;line-height:1.18;margin:0;"
        "display:inline-block;background:#15171c;color:#e8eaf0}"
        "</style></head><body>" + "".join(shots) + "</body></html>"
    )

"""Render README screenshots of the real app as SVG files in docs/.

    python3 tools/screenshots.py

Each SVG is a terminal window drawn cell by cell from the app's own canvas:
block characters become rectangles (pixel-perfect logo and digits) and every
glyph is placed at an exact cell position, so it looks the same in any browser.
"""

from __future__ import annotations

import html
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import random  # noqa: E402

from glyph.render import Canvas  # noqa: E402
from tests.harness import Harness  # noqa: E402

CW, CH = 9.0, 19.0  # cell size in px
PAD, BAR = 18, 34  # window padding and title bar height
FONT = "ui-monospace,'SF Mono',Menlo,Consolas,'DejaVu Sans Mono',monospace"
BLOCKS = {"█": (0, 1), "▀": (0, 0.5), "▄": (0.5, 1)}


def to_svg(c: Canvas, title: str) -> str:
    w = c.width * CW + PAD * 2
    h = c.height * CH + PAD * 2 + BAR
    bg = c.styles[0][0].bg or "#15171c"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" viewBox="0 0 {w:.0f} {h:.0f}">',
        f'<rect width="{w:.0f}" height="{h:.0f}" rx="12" fill="{bg}"/>',
        f'<rect width="{w:.0f}" height="{BAR}" rx="12" fill="#0d0e11" opacity=".55"/>',
    ]
    for i, col in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        out.append(f'<circle cx="{20 + i * 20}" cy="{BAR / 2}" r="6" fill="{col}"/>')
    out.append(f'<text x="{w / 2:.0f}" y="{BAR / 2 + 4.5}" fill="#7d8494" font-family="{FONT}" '
               f'font-size="12.5" text-anchor="middle">{html.escape(title)}</text>')
    ox, oy = PAD, PAD + BAR
    out.append(f'<g font-family="{FONT}" font-size="14.5">')
    for y in range(c.height):
        top = oy + y * CH
        for x in range(c.width):  # backgrounds that differ from the window
            st = c.styles[y][x]
            if st.bg and st.bg != bg:
                out.append(f'<rect x="{ox + x * CW:.1f}" y="{top:.1f}" width="{CW + 0.4:.1f}" height="{CH + 0.4:.1f}" fill="{st.bg}"/>')
        for x in range(c.width):
            ch, st = c.chars[y][x], c.styles[y][x]
            if ch == " ":
                continue
            fg = st.fg or "#e8eaf0"
            cp = ord(ch)
            if 0x2800 < cp <= 0x28FF:  # braille: draw the dots themselves
                bits = cp - 0x2800
                for bit, (dx, dy) in enumerate(((0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2), (0, 3), (1, 3))):
                    if bits & (1 << bit):
                        cx = ox + x * CW + (dx + 0.5) * CW / 2
                        cy = top + (dy + 0.5) * CH / 4
                        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="1.35" fill="{fg}"/>')
                continue
            if ch in BLOCKS:
                a, b = BLOCKS[ch]
                out.append(f'<rect x="{ox + x * CW:.1f}" y="{top + a * CH:.1f}" width="{CW + 0.4:.1f}" '
                           f'height="{(b - a) * CH + 0.4:.1f}" fill="{fg}"/>')
                continue
            attrs = ' font-weight="bold"' if st.bold else ""
            attrs += ' text-decoration="underline"' if st.underline else ""
            out.append(f'<text x="{ox + x * CW + CW / 2:.1f}" y="{top + CH * 0.74:.1f}" fill="{fg}" '
                       f'text-anchor="middle"{attrs}>{html.escape(ch)}</text>')
    out.append("</g></svg>")
    return "\n".join(out)


def main() -> None:
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    h = Harness(100, 30, home=Path(tempfile.mkdtemp()))
    h.boot()

    rng = random.Random(4)

    def human(n: int, base: float) -> None:
        """Type n words at a natural, drifting pace."""
        for _ in range(n):
            if type(h.top).__name__ != "TypingScreen":
                return
            e = h.top.session.engine
            for ch in e.words[e.current] + " ":
                h.keys(ch, dt=max(0.04, rng.gauss(base, base * 0.35)))

    def save(name: str, title: str) -> None:
        (docs / name).write_text(to_svg(h.frame(), title), encoding="utf-8")
        print("wrote", docs / name)

    save("menu.svg", "glyph — menu")

    # a few finished tests so the stats page has history
    for i in range(8):
        h.keys("4")
        while type(h.top).__name__ == "TypingScreen":
            human(1, 0.115 - i * 0.004 + rng.uniform(-0.01, 0.01))
        h.wait(1.0)

    # the showcase test: mid-flow with a typo and an extra letter
    h.keys("4")
    human(5, 0.1)
    e = h.top.session.engine
    w = e.words[e.current]
    h.keys(w[:2] + ("z" if w[2:3] != "z" else "q") + w[3:] + " ", dt=0.1)
    human(4, 0.095)
    w = e.words[e.current]
    h.keys(w[:3], dt=0.1)
    save("typing.svg", "glyph — time 30")
    while type(h.top).__name__ == "TypingScreen":
        human(1, 0.1)
    h.wait(1.0)
    save("results.svg", "glyph — results")

    h.keys("3")
    h.app.size = (100, 34)
    save("stats.svg", "glyph — statistics")
    h.keys("2")
    h.app.size = (90, 30)  # below the width where the config path is shown
    save("settings.svg", "glyph — settings")


if __name__ == "__main__":
    main()

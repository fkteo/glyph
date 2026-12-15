"""Render every screen headlessly into an HTML page for visual review.

    python3 tools/snapshot.py [output.html]
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import Harness, canvas_to_html, html_page  # noqa: E402


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / ".snapshots" / "index.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    home = Path(tempfile.mkdtemp(prefix="glyph-snap-"))
    shots = []

    def shot(h: Harness, title: str) -> None:
        shots.append(canvas_to_html(h.frame(), title))

    # welcome + menu
    h = Harness(100, 30, home=home)
    h.settings.welcomed = False
    h.boot()
    shot(h, "welcome (first launch)")
    h.keys("\r")
    shot(h, "main menu")

    # typing — before start, mid test with errors, paused
    h.keys("\r")
    shot(h, "typing — ready")
    h.type_words(4, dt=0.09)
    top = h.top
    e = top.session.engine
    w = e.words[e.current]
    h.keys(w[:2] + "zq", dt=0.1)  # two wrong letters
    shot(h, "typing — mid test, errors in current word")
    h.keys(" ")  # commit wrong word
    h.type_words(3, dt=0.11)
    h.keys(e.words[e.current][:3])
    shot(h, "typing — after a mistyped word")
    h.keys("\x10")
    shot(h, "typing — paused")
    h.keys("a")
    h.keys("\t")
    shot(h, "typing — tab pressed (restart armed)")
    h.keys("x")

    # finish the timed test
    while h.top.__class__.__name__ == "TypingScreen":
        h.type_words(1, dt=0.1)
    h.wait(1.0)
    shot(h, "results — 30s test (wide)")

    # narrow results
    h.app.size = (72, 30)
    shot(h, "results — 72 columns")
    h.app.size = (100, 30)

    # do a few more tests for stats history
    for i in range(6):
        h.keys("n")
        dt = 0.12 - i * 0.008
        while h.top.__class__.__name__ == "TypingScreen":
            h.type_words(1, dt=dt)
        h.wait(1.0)
    h.keys("3")
    h.app.size = (110, 40)
    shot(h, "statistics (110×40)")
    h.app.size = (80, 30)
    shot(h, "statistics (80×30)")
    h.keys("\x1b")

    h.app.size = (100, 30)
    h.keys("2")
    shot(h, "settings")
    for _ in range(5):
        h.keys("\x1b[B")
    shot(h, "settings — theme row")
    h.keys("\x1b[C\x1b[C\x1b[C\x1b[C\x1b[C\x1b[C")
    shot(h, "settings — theme changed to an extra-dark theme")
    h.keys("\x1b[D\x1b[D\x1b[D\x1b[D\x1b[D\x1b[D")
    h.keys("\x1b")
    h.keys("1")
    shot(h, "help")
    h.keys("\x1b")
    h.keys("\x1b")

    # words mode, compact, underline caret
    h.settings.mode = "words"
    h.settings.words = 25
    h.settings.layout = "compact"
    h.settings.caret = "underline"
    h.keys("4")
    h.type_words(3)
    shot(h, "words 25, compact layout, underline caret")
    h.settings.layout = "spacious"
    h.settings.caret = "block"

    # free mode
    h.settings.mode = "free"
    h.keys("4")
    h.type_words(5)
    shot(h, "free practice")
    h.keys("\r")
    h.wait(1.0)
    shot(h, "free practice results")

    # tiny terminal
    h.app.size = (36, 10)
    shot(h, "too small")
    h.app.size = (50, 16)
    h.keys("4")
    h.type_words(2)
    shot(h, "typing — 50×16")

    out.write_text(html_page(shots), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()

"""Command-line entry point: ``python -m glyph`` or the ``glyph`` script."""

from __future__ import annotations

import argparse
import os
import sys
import time
import traceback
from typing import List, Optional

from . import __version__
from .settings import DIFFICULTIES, POOL_CHOICES, TIME_CHOICES, WORD_CHOICES, Settings
from .storage import StatsStore, crash_log_path, data_dir
from .theme import THEMES, build_palette


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="glyph",
        description="glyph — a minimalist typing test for the terminal.",
        epilog="Mode flags start a test straight away and become your new defaults.",
    )
    g = p.add_mutually_exclusive_group()
    g.add_argument("-t", "--time", type=int, choices=TIME_CHOICES, metavar="SECONDS",
                   help="start a timed test (15, 30, 60 or 120)")
    g.add_argument("-w", "--words", type=int, choices=WORD_CHOICES, metavar="COUNT",
                   help="start a word-count test (10, 25, 50 or 100)")
    g.add_argument("-f", "--free", action="store_true", help="start an untimed practice run")
    p.add_argument("-d", "--difficulty", choices=DIFFICULTIES, help="word difficulty")
    p.add_argument("-p", "--pool", choices=POOL_CHOICES, help="word pool")
    p.add_argument("--theme", choices=list(THEMES), help="colour theme")
    p.add_argument("--no-animations", action="store_true", help="disable animations for this run")
    p.add_argument("--paths", action="store_true", help="print where settings and stats are stored, then exit")
    p.add_argument("--reset-settings", action="store_true", help="restore default settings, then exit")
    p.add_argument("-V", "--version", action="version", version=f"glyph {__version__}")
    return p


def _farewell(settings: Settings, results: List[float], color_mode: str) -> str:
    if not sys.stdout.isatty():
        return ""
    from .render import Renderer, Style

    pal = build_palette(settings.theme, settings.accent, transparent=True)
    r = Renderer(lambda s: None, color_mode)

    def paint(text: str, fg: str, bold: bool = False) -> str:
        return r.sgr(Style(fg=fg, bold=bold)) + text

    parts = [paint("◆ ", pal.accent), paint("glyph", pal.text, True)]
    if results:
        n = len(results)
        parts.append(paint(f"  {n} test{'s' if n != 1 else ''} · best ", pal.sub_alt))
        parts.append(paint(f"{max(results):.0f} wpm", pal.accent, True))
        parts.append(paint(f" · avg {sum(results) / n:.0f} wpm", pal.sub_alt))
    parts.append(paint("  — see you next time.", pal.sub))
    return "".join(parts) + "\x1b[0m\n"


def main(argv: Optional[List[str]] = None) -> int:
    args = _parser().parse_args(argv)

    settings = Settings().load()
    if args.paths:
        print(f"data folder : {data_dir()}")
        print(f"settings    : {settings.path}")
        print(f"statistics  : {StatsStore().path}")
        return 0
    if args.reset_settings:
        welcomed = settings.welcomed
        settings.reset()
        settings.welcomed = welcomed
        ok = settings.save()
        print("settings restored to defaults" if ok else settings.last_error)
        return 0 if ok else 1

    start_test = False
    if args.time:
        settings.mode, settings.time, start_test = "time", args.time, True
    elif args.words:
        settings.mode, settings.words, start_test = "words", args.words, True
    elif args.free:
        settings.mode, start_test = "free", True
    if args.difficulty:
        settings.difficulty = args.difficulty
    if args.pool:
        settings.pool = args.pool
    if args.theme:
        settings.theme = args.theme
    if any((args.time, args.words, args.free, args.difficulty, args.pool, args.theme)):
        settings.save()
    if args.no_animations:
        settings.override("animations", False)  # this run only

    store = StatsStore().load()

    from .app import App
    from .terminal import Terminal, detect_color_mode

    color_mode = detect_color_mode()
    app = App(settings, store, color_mode=color_mode)
    app.boot(start_test=start_test)
    term = Terminal()
    crashed = None
    try:
        term.start()
        app.run(term)
    except KeyboardInterrupt:
        pass
    except RuntimeError as exc:
        if not term._active:
            print(f"glyph: {exc}", file=sys.stderr)
            return 2
        crashed = exc
    except Exception as exc:  # pragma: no cover - last-resort safety net
        crashed = exc
    finally:
        term.stop()

    if crashed is not None:
        log = crash_log_path()
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} glyph {__version__}\n")
                fh.write("".join(traceback.format_exception(type(crashed), crashed, crashed.__traceback__)))
            where = f"details were written to {log}"
        except OSError:
            where = "".join(traceback.format_exception(type(crashed), crashed, crashed.__traceback__))
        print(f"glyph hit an unexpected error and closed safely: {crashed!r}\n{where}", file=sys.stderr)
        return 1

    sys.stdout.write(_farewell(settings, app.session_results, color_mode))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    sys.exit(main())

"""User settings: defaults, validation, persistence and the menu schema.

Each setting is described once in :data:`SCHEMA`; the settings screen is
generated from it, and loading validates every value against it, so a
hand-edited config file can never put the app into an invalid state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from .storage import atomic_write_json, config_path, read_json
from .theme import ACCENT_CHOICES, THEMES
from .words import DIFFICULTIES, POOL_CHOICES, POOLS

TIME_CHOICES = [15, 30, 60, 120]
WORD_CHOICES = [10, 25, 50, 100]
MODE_CHOICES = ["time", "words", "free"]


@dataclass(frozen=True)
class Option:
    key: str
    label: str
    choices: Sequence[Any]
    default: Any
    help: str
    fmt: Optional[Callable[[Any], str]] = None

    def show(self, value: Any) -> str:
        if self.fmt:
            return self.fmt(value)
        if isinstance(value, bool):
            return "on" if value else "off"
        return str(value)


@dataclass(frozen=True)
class Section:
    title: str
    options: List[Option] = field(default_factory=list)


BOOL = [True, False]


def _theme_fmt(name: str) -> str:
    t = THEMES.get(name)
    return f"{name}  · {t.kind}" if t else name


SCHEMA: List[Section] = [
    Section(
        "test",
        [
            Option("mode", "test mode", MODE_CHOICES, "time",
                   "time: type against the clock · words: type a fixed number of words · free: untimed practice, press enter to finish"),
            Option("time", "default duration", TIME_CHOICES, 30, "length of a timed test", lambda v: f"{v}s"),
            Option("words", "default word count", WORD_CHOICES, 25, "number of words in a word-count test"),
            Option("difficulty", "word difficulty", DIFFICULTIES, "normal",
                   "easy: short common words · normal: the whole pool · hard: long words, sampled evenly"),
            Option("pool", "word pool", POOL_CHOICES, "english", "which dictionary words are drawn from",
                   lambda v: POOLS.get(v, v)),
        ],
    ),
    Section(
        "appearance",
        [
            Option("theme", "theme", list(THEMES), "midnight", "colour theme (dark and extra-dark variants)", _theme_fmt),
            Option("accent", "accent colour", ACCENT_CHOICES, "theme", "override the theme's accent colour"),
            Option("background", "background", ["theme", "terminal"], "theme",
                   "paint the theme background, or keep your terminal's own (for transparent terminals)"),
            Option("colored_feedback", "coloured feedback", BOOL, True,
                   "show typed letters as bright (correct) or red (wrong); off = neutral 'blind' feedback"),
            Option("caret", "caret style", ["block", "underline", "bar"], "block",
                   "block and underline are drawn by glyph; bar uses your terminal's native cursor"),
            Option("animations", "animations", BOOL, True, "startup animation, caret blink, count-up results, eased stats"),
            Option("layout", "layout density", ["spacious", "compact"], "spacious", "spacing between lines and panels"),
            Option("width", "text width", ["narrow", "normal", "wide"], "normal", "maximum width of the typing area"),
        ],
    ),
    Section(
        "behaviour",
        [
            Option("stop_on_word", "stop on word error", BOOL, False, "space will not advance until the word is correct"),
            Option("stop_on_char", "stop on letter error", BOOL, False, "wrong letters are rejected (still counted as errors)"),
            Option("allow_backspace", "allow backspace", BOOL, True,
                   "backspace and ctrl+w / alt+backspace corrections; off = no going back"),
            Option("highlight_errors", "highlight errors", BOOL, True, "tint wrong letters and underline mistyped words"),
            Option("sound", "sound effects", BOOL, False, "terminal bell on a wrong keystroke"),
            Option("live_stats", "live statistics", BOOL, True, "show the statistics bar while typing"),
        ],
    ),
    Section(
        "statistics",
        [
            Option("show_wpm", "show wpm", BOOL, True, "live wpm and raw wpm"),
            Option("show_lpm", "show lpm & lps", BOOL, True, "live letters per minute and per second"),
            Option("show_accuracy", "show accuracy", BOOL, True, "live accuracy and error count"),
            Option("save_history", "save history", BOOL, True, "store finished tests and lifetime totals"),
            Option("save_pbs", "save personal bests", BOOL, True, "track and celebrate personal bests"),
        ],
    ),
]

OPTIONS: Dict[str, Option] = {opt.key: opt for sec in SCHEMA for opt in sec.options}

# Settings that change which words a test uses.
TEST_KEYS = ("mode", "time", "words", "difficulty", "pool")


class Settings:
    """Attribute-style access to validated settings, backed by config.json."""

    def __init__(self, path: Optional[Path] = None) -> None:
        object.__setattr__(self, "_path", path or config_path())
        object.__setattr__(self, "_values", {k: o.default for k, o in OPTIONS.items()})
        object.__setattr__(self, "_meta", {"welcomed": False})
        object.__setattr__(self, "_overrides", {})
        object.__setattr__(self, "warning", None)
        object.__setattr__(self, "last_error", None)

    # ------------------------------------------------------------ access
    def __getattr__(self, name: str) -> Any:
        values = object.__getattribute__(self, "_values")
        if name in values:
            return values[name]
        meta = object.__getattribute__(self, "_meta")
        if name in meta:
            return meta[name]
        raise AttributeError(name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in OPTIONS:
            self.set(name, value)
        elif name in self._meta:
            self._meta[name] = value
        else:
            object.__setattr__(self, name, value)

    def get(self, key: str) -> Any:
        return self._values[key]

    def set(self, key: str, value: Any) -> None:
        opt = OPTIONS[key]
        if value not in opt.choices:
            raise ValueError(f"invalid value for {key}: {value!r}")
        self._overrides.pop(key, None)
        self._values[key] = value

    def override(self, key: str, value: Any) -> None:
        """Change a setting for this run only; the saved value is kept on disk."""
        saved = self._overrides.get(key, self._values[key])
        self.set(key, value)
        self._overrides[key] = saved

    def cycle(self, key: str, step: int = 1) -> Any:
        opt = OPTIONS[key]
        choices = list(opt.choices)
        cur = self._values[key]
        idx = choices.index(cur) if cur in choices else 0
        new = choices[(idx + step) % len(choices)]
        self._overrides.pop(key, None)
        self._values[key] = new
        return new

    def as_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = dict(self._values)
        d.update(self._meta)
        return d

    def reset(self) -> None:
        self._overrides.clear()
        for k, o in OPTIONS.items():
            self._values[k] = o.default

    def test_signature(self) -> tuple:
        return tuple(self._values[k] for k in TEST_KEYS)

    @property
    def amount(self) -> int:
        """Seconds (time mode) or words (word mode); 0 for free mode."""
        if self.mode == "time":
            return self.time
        if self.mode == "words":
            return self.words
        return 0

    # ------------------------------------------------------- persistence
    def load(self) -> "Settings":
        data, warning = read_json(self._path)
        object.__setattr__(self, "warning", warning)
        if isinstance(data, dict):
            for key, opt in OPTIONS.items():
                if key in data and data[key] in opt.choices and type(data[key]) is type(opt.default):
                    self._values[key] = data[key]
            if isinstance(data.get("welcomed"), bool):
                self._meta["welcomed"] = data["welcomed"]
        return self

    def save(self) -> bool:
        try:
            data = self.as_dict()
            data.update(self._overrides)
            atomic_write_json(self._path, data)
            object.__setattr__(self, "last_error", None)
            return True
        except OSError as exc:
            object.__setattr__(self, "last_error", f"could not save settings: {exc.strerror or exc}")
            return False

    @property
    def path(self) -> Path:
        return self._path

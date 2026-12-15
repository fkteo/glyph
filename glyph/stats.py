"""Typing statistics — pure functions, no I/O.

Formulas (``minutes = elapsed_seconds / 60``)::

    WPM       = correct characters / 5 / minutes
    Raw WPM   = typed keystrokes   / 5 / minutes
    LPM       = correct characters / minutes
    LPS       = correct characters / seconds
    Accuracy  = correct keystrokes / typed keystrokes * 100

Every function returns 0 (or 100 % accuracy) when nothing has happened yet,
so a zero elapsed time can never divide by zero.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Sequence

from .engine import CharCounts

# Below this many seconds the rate figures are statistical noise; live
# displays still show them, but they are computed over at least this window.
MIN_ELAPSED = 0.5


def wpm(correct_chars: int, seconds: float) -> float:
    if seconds <= 0:
        return 0.0
    return correct_chars / 5.0 / (seconds / 60.0)


def raw_wpm(keystrokes: int, seconds: float) -> float:
    if seconds <= 0:
        return 0.0
    return keystrokes / 5.0 / (seconds / 60.0)


def lpm(correct_chars: int, seconds: float) -> float:
    if seconds <= 0:
        return 0.0
    return correct_chars / (seconds / 60.0)


def lps(correct_chars: int, seconds: float) -> float:
    if seconds <= 0:
        return 0.0
    return correct_chars / seconds


def accuracy(correct_keystrokes: int, keystrokes: int) -> float:
    if keystrokes <= 0:
        return 100.0
    return max(0.0, min(100.0, correct_keystrokes / keystrokes * 100.0))


def consistency(values: Sequence[float]) -> float:
    """How steady the per-second raw speed was: 100 % = perfectly even.

    Uses the coefficient of variation (stdev / mean), mapped to 0..100.
    """
    vals = [v for v in values if v is not None]
    if len(vals) < 2:
        return 100.0 if vals else 0.0
    mean = sum(vals) / len(vals)
    if mean <= 0:
        return 0.0
    var = sum((v - mean) ** 2 for v in vals) / len(vals)
    cv = math.sqrt(var) / mean
    return max(0.0, min(100.0, 100.0 * (1.0 - cv)))


@dataclass
class Stats:
    elapsed: float = 0.0
    wpm: float = 0.0
    raw: float = 0.0
    lpm: float = 0.0
    lps: float = 0.0
    accuracy: float = 100.0
    errors: int = 0
    keystrokes: int = 0
    correct_keystrokes: int = 0
    correct_chars: int = 0
    incorrect_chars: int = 0
    extra_chars: int = 0
    missed_chars: int = 0
    words_typed: int = 0
    correct_words: int = 0


def compute(counts: CharCounts, keystrokes: int, correct_keystrokes: int, elapsed: float, live: bool = False) -> Stats:
    """Build a :class:`Stats` snapshot.

    With ``live=True`` the rate figures use at least :data:`MIN_ELAPSED`
    seconds so the first keystroke does not display an absurd 600 WPM.
    """
    t = max(elapsed, MIN_ELAPSED) if (live and keystrokes) else elapsed
    return Stats(
        elapsed=elapsed,
        wpm=wpm(counts.correct, t),
        raw=raw_wpm(keystrokes, t),
        lpm=lpm(counts.correct, t),
        lps=lps(counts.correct, t),
        accuracy=accuracy(correct_keystrokes, keystrokes),
        errors=keystrokes - correct_keystrokes,
        keystrokes=keystrokes,
        correct_keystrokes=correct_keystrokes,
        correct_chars=counts.correct,
        incorrect_chars=counts.incorrect,
        extra_chars=counts.extra,
        missed_chars=counts.missed,
        words_typed=counts.words_typed,
        correct_words=counts.correct_words,
    )


@dataclass
class Samples:
    """Per-second history of a test, used for the results chart."""

    wpm: List[float] = field(default_factory=list)
    raw: List[float] = field(default_factory=list)
    errors: List[int] = field(default_factory=list)
    times: List[float] = field(default_factory=list)

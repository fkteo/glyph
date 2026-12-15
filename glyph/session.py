"""A single test run: engine + timer + word source + per-second samples.

The session decides when the test ends (time limit, word limit, or the user
finishing a free-practice run) and produces the final :class:`TestResult`.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Optional

from . import stats as st
from .engine import BLOCKED, ERROR, FINISHED, IGNORED, TypingEngine
from .storage import TestResult
from .timer import Timer
from .words import WordGenerator

INITIAL_WORDS = 60


@dataclass(frozen=True)
class TestConfig:
    mode: str  # time | words | free
    amount: int  # seconds / words, 0 for free
    pool: str
    difficulty: str
    stop_on_word: bool = False
    stop_on_char: bool = False
    allow_backspace: bool = True

    @classmethod
    def from_settings(cls, s) -> "TestConfig":
        return cls(
            mode=s.mode,
            amount=s.amount,
            pool=s.pool,
            difficulty=s.difficulty,
            stop_on_word=s.stop_on_word,
            stop_on_char=s.stop_on_char,
            allow_backspace=s.allow_backspace,
        )


class TestSession:
    def __init__(self, config: TestConfig, seed: Optional[int] = None, clock: Callable[[], float] = time.monotonic) -> None:
        self.config = config
        self.generator = WordGenerator(config.pool, config.difficulty, seed=seed)
        self.seed = self.generator.seed
        self.timer = Timer(clock)
        limit = config.amount if config.mode == "words" else None
        first = self.generator.take(limit if limit else INITIAL_WORDS)
        self.engine = TypingEngine(
            first,
            word_limit=limit,
            more_words=None if limit else self.generator.take,
            stop_on_word=config.stop_on_word,
            stop_on_char=config.stop_on_char,
            allow_backspace=config.allow_backspace,
        )
        self.samples = st.Samples()
        self._sampled_keystrokes = 0
        self._sampled_errors = 0
        self.finished = False
        self.result: Optional[TestResult] = None

    # ------------------------------------------------------------------ state
    @property
    def started(self) -> bool:
        return self.timer.started

    @property
    def paused(self) -> bool:
        return self.timer.paused

    def elapsed(self) -> float:
        e = self.timer.elapsed()
        if self.config.mode == "time":
            return min(e, float(self.config.amount))
        return e

    def remaining(self) -> Optional[float]:
        if self.config.mode != "time":
            return None
        return max(0.0, self.config.amount - self.elapsed())

    def progress(self) -> float:
        """0..1 progress through the test (0 for free mode)."""
        if self.config.mode == "time":
            return min(1.0, self.elapsed() / max(1, self.config.amount))
        if self.config.mode == "words":
            done = self.engine.current + (0.0 if self.finished else min(1.0, len(self.engine.typed) / max(1, len(self.engine.target))) * 0.999)
            return min(1.0, done / max(1, self.config.amount))
        return 0.0

    def live_stats(self) -> st.Stats:
        e = self.engine
        return st.compute(e.counts(), e.keystrokes, e.correct_keystrokes, self.elapsed(), live=True)

    def apply_behaviour(self, stop_on_word: bool, stop_on_char: bool, allow_backspace: bool) -> None:
        """Apply behaviour toggles changed mid-test (from the settings screen)."""
        self.engine.stop_on_word = stop_on_word
        self.engine.stop_on_char = stop_on_char
        self.engine.allow_backspace = allow_backspace

    # ---------------------------------------------------------------- actions
    def _before_input(self) -> bool:
        if self.finished:
            return False
        if self.timer.paused:
            self.timer.resume()
        self.tick()
        return not self.finished

    def type_char(self, ch: str) -> str:
        if not self._before_input():
            return IGNORED
        self.timer.start()  # the clock starts on the first keystroke
        res = self.engine.type_char(ch)
        return self._after(res)

    def space(self) -> str:
        if not self._before_input():
            return IGNORED
        if not self.timer.started:
            return IGNORED
        return self._after(self.engine.space())

    def backspace(self) -> str:
        if not self._before_input():
            return IGNORED
        return self.engine.backspace()

    def delete_word(self) -> str:
        if not self._before_input():
            return IGNORED
        return self.engine.delete_word()

    def _after(self, res: str) -> str:
        if res == FINISHED or self.engine.finished:
            self._finish()
            return FINISHED
        return res

    def pause(self) -> None:
        if self.timer.running and not self.finished:
            self.timer.pause()

    def resume(self) -> None:
        self.timer.resume()

    def finish_free(self) -> bool:
        """End a free-practice run.  Returns False if nothing was typed yet."""
        if self.finished or not self.engine.started:
            return False
        if self.timer.paused:
            self.timer.resume()
        self._finish()
        return True

    # ------------------------------------------------------------------- time
    def tick(self) -> bool:
        """Advance samples / time limit.  Returns True if the test just ended."""
        if self.finished or not self.timer.started:
            return False
        raw_elapsed = self.timer.elapsed()
        limit = float(self.config.amount) if self.config.mode == "time" else None
        horizon = min(raw_elapsed, limit) if limit is not None else raw_elapsed
        while len(self.samples.times) + 1 <= horizon:
            self._sample(float(len(self.samples.times) + 1))
        if limit is not None and raw_elapsed >= limit:
            self._finish()
            return True
        return False

    def _sample(self, at: float, span: float = 1.0) -> None:
        e = self.engine
        counts = e.counts()
        ks_delta = e.keystrokes - self._sampled_keystrokes
        err_delta = e.errors - self._sampled_errors
        self._sampled_keystrokes = e.keystrokes
        self._sampled_errors = e.errors
        self.samples.times.append(at)
        self.samples.wpm.append(st.wpm(counts.correct, at))
        self.samples.raw.append(st.raw_wpm(ks_delta, span))
        self.samples.errors.append(err_delta)

    def _finish(self) -> None:
        if self.finished:
            return
        self.engine.finish()
        self.timer.stop()
        self.finished = True
        elapsed = self.elapsed()
        # record the trailing partial second
        last = self.samples.times[-1] if self.samples.times else 0.0
        if elapsed - last >= 0.25:
            self._sample(elapsed, elapsed - last)
        self.result = self._build_result(elapsed)

    def _build_result(self, elapsed: float) -> TestResult:
        e = self.engine
        s = st.compute(e.counts(), e.keystrokes, e.correct_keystrokes, elapsed)
        raws = self.samples.raw
        # ignore a short trailing partial sample when judging consistency
        cons_vals = raws[:-1] if len(raws) > 2 and (elapsed % 1.0) and (elapsed % 1.0) < 0.5 else raws
        return TestResult(
            ts=time.time(),
            mode=self.config.mode,
            amount=self.config.amount,
            pool=self.config.pool,
            difficulty=self.config.difficulty,
            wpm=s.wpm,
            raw=s.raw,
            lpm=s.lpm,
            lps=s.lps,
            acc=s.accuracy,
            consistency=st.consistency(cons_vals),
            errors=s.errors,
            correct=s.correct_chars,
            incorrect=s.incorrect_chars,
            extra=s.extra_chars,
            missed=s.missed_chars,
            keystrokes=s.keystrokes,
            words=s.words_typed,
            duration=elapsed,
        )

    @property
    def final_stats(self) -> st.Stats:
        e = self.engine
        return st.compute(e.counts(), e.keystrokes, e.correct_keystrokes, self.elapsed())


def is_error(res: str) -> bool:
    return res in (ERROR, BLOCKED)

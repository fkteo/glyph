"""The typing engine: pure state machine for one test.

It knows nothing about time, rendering or the terminal.  Feed it key actions
(:meth:`type_char`, :meth:`space`, :meth:`backspace`, :meth:`delete_word`) and
read back what the user typed and the character counts.

Terminology
-----------
keystrokes
    every character key the user pressed (letters and spaces; never
    backspace).  ``correct_keystrokes`` are the presses that matched the
    expected character at that moment; the difference is ``errors`` —
    every mistake made, including those later corrected.
correct / incorrect / extra / missed characters
    computed from the text as it stands now (after corrections).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional

MAX_EXTRA = 12  # extra characters allowed past the end of a word

# action results
OK = "ok"
ERROR = "error"  # an incorrect keystroke (still accepted)
BLOCKED = "blocked"  # rejected by stop-on-error rules
IGNORED = "ignored"
FINISHED = "finished"


@dataclass
class CharCounts:
    correct: int = 0  # correctly typed characters incl. spaces after correct words
    incorrect: int = 0  # wrong characters typed in place of an expected one
    extra: int = 0  # characters typed past the end of a word
    missed: int = 0  # characters skipped by pressing space early
    correct_words: int = 0
    words_typed: int = 0

    @property
    def typed_wrong(self) -> int:
        return self.incorrect + self.extra


class TypingEngine:
    def __init__(
        self,
        words: List[str],
        *,
        word_limit: Optional[int] = None,
        more_words: Optional[Callable[[int], List[str]]] = None,
        stop_on_word: bool = False,
        stop_on_char: bool = False,
        allow_backspace: bool = True,
    ) -> None:
        """
        ``word_limit`` ends the test after that many words (word mode).  When
        ``more_words`` is given the word list grows on demand (time / free
        modes), so the text never runs out.
        """
        if not words:
            raise ValueError("a test needs at least one word")
        self.words: List[str] = list(words)
        self.word_limit = word_limit
        self.more_words = more_words
        self.stop_on_word = stop_on_word
        self.stop_on_char = stop_on_char
        self.allow_backspace = allow_backspace
        self.inputs: List[str] = [""]
        self.current = 0
        self.keystrokes = 0
        self.correct_keystrokes = 0
        self.finished = False

    # ------------------------------------------------------------- properties
    @property
    def errors(self) -> int:
        return self.keystrokes - self.correct_keystrokes

    @property
    def target(self) -> str:
        return self.words[self.current]

    @property
    def typed(self) -> str:
        return self.inputs[self.current]

    @property
    def started(self) -> bool:
        return self.keystrokes > 0

    def word_is_correct(self, index: int) -> bool:
        return index < len(self.inputs) and self.inputs[index] == self.words[index]

    def ensure_words(self, count: int) -> None:
        """Make sure at least ``count`` words exist (for look-ahead rendering)."""
        if self.more_words is None:
            return
        while len(self.words) < count:
            self.words.extend(self.more_words(max(20, count - len(self.words))))

    # ---------------------------------------------------------------- actions
    def type_char(self, ch: str) -> str:
        if self.finished or len(ch) != 1 or ch == " ":
            return IGNORED
        typed = self.inputs[self.current]
        target = self.words[self.current]
        if len(typed) >= len(target) + MAX_EXTRA:
            return BLOCKED
        pos = len(typed)
        correct = pos < len(target) and target[pos] == ch
        self.keystrokes += 1
        if correct:
            self.correct_keystrokes += 1
        elif self.stop_on_char:
            return BLOCKED
        self.inputs[self.current] = typed + ch
        # The last word of a word-count test finishes as soon as it is correct.
        if self._is_last_word() and self.inputs[self.current] == target:
            self._advance()
            return FINISHED
        return OK if correct else ERROR

    def space(self) -> str:
        if self.finished:
            return IGNORED
        typed = self.inputs[self.current]
        target = self.words[self.current]
        if typed == "":
            return IGNORED  # a space at the start of a word does nothing
        correct = len(typed) == len(target)
        word_ok = typed == target
        if (self.stop_on_word and not word_ok) or (self.stop_on_char and not correct):
            self.keystrokes += 1
            return BLOCKED
        self.keystrokes += 1
        if correct:
            self.correct_keystrokes += 1
        self._advance()
        if self.finished:
            return FINISHED
        return OK if correct else ERROR

    def backspace(self) -> str:
        if self.finished or not self.allow_backspace:
            return IGNORED
        typed = self.inputs[self.current]
        if typed:
            self.inputs[self.current] = typed[:-1]
            return OK
        return OK if self._step_back() else IGNORED

    def delete_word(self) -> str:
        if self.finished or not self.allow_backspace:
            return IGNORED
        if self.inputs[self.current]:
            self.inputs[self.current] = ""
            return OK
        if self._step_back():
            self.inputs[self.current] = ""
            return OK
        return IGNORED

    def finish(self) -> None:
        """Force the test to end (timer expiry, free-mode finish)."""
        self.finished = True

    # -------------------------------------------------------------- internals
    def _is_last_word(self) -> bool:
        return self.word_limit is not None and self.current == self.word_limit - 1

    def _advance(self) -> None:
        self.current += 1
        if self.word_limit is not None and self.current >= self.word_limit:
            self.current = self.word_limit
            self.finished = True
            return
        self.ensure_words(self.current + 1)
        if self.current >= len(self.words):
            # fixed word list exhausted
            self.current = len(self.words)
            self.finished = True
            return
        self.inputs.append("")

    def _step_back(self) -> bool:
        """Move into the previous word, allowed only if it was mistyped."""
        if self.current == 0:
            return False
        prev = self.current - 1
        if self.inputs[prev] == self.words[prev]:
            return False
        self.inputs.pop()
        self.current = prev
        return True

    # ----------------------------------------------------------------- counts
    def counts(self) -> CharCounts:
        c = CharCounts()
        for i, typed in enumerate(self.inputs):
            if i >= len(self.words):
                break
            target = self.words[i]
            committed = i < self.current
            for a, b in zip(typed, target):
                if a == b:
                    c.correct += 1
                else:
                    c.incorrect += 1
            if len(typed) > len(target):
                c.extra += len(typed) - len(target)
            if committed:
                c.words_typed += 1
                if len(typed) < len(target):
                    c.missed += len(target) - len(typed)
                if typed == target:
                    c.correct_words += 1
                    # the space (or final completion) after a correct word
                    if not self._was_final(i):
                        c.correct += 1
        return c

    def _was_final(self, index: int) -> bool:
        """True for the last word of a finished word-count test (no trailing space)."""
        return self.word_limit is not None and index == self.word_limit - 1

"""Random word generation.

Words are drawn from a pool (see :data:`POOLS`) filtered by difficulty, with
frequency-weighted sampling so common words show up more often (like real
text) and no word repeating within a short window.  Every generator is
seeded, so "retry the same test" can replay the identical word sequence.
"""

from __future__ import annotations

import bisect
import random
from typing import Dict, List, Optional

from .data import CODE, COMMON, EXTENDED

POOLS: Dict[str, str] = {
    "common": "common 200",
    "english": "english 1k",
    "extended": "english 2k+",
    "code": "developer",
}
POOL_CHOICES = list(POOLS)
DIFFICULTIES = ["easy", "normal", "hard"]

_REPEAT_WINDOW = 8
_MIN_POOL = 40


def pool_words(pool: str) -> List[str]:
    if pool == "common":
        return COMMON[:200]
    if pool == "english":
        return list(COMMON)
    if pool == "extended":
        return COMMON + EXTENDED
    if pool == "code":
        return list(CODE)
    raise ValueError(f"unknown word pool: {pool!r}")


def _matches(word: str, difficulty: str) -> bool:
    if difficulty == "easy":
        return 2 <= len(word) <= 5 or word == "a"
    if difficulty == "hard":
        return len(word) >= 6
    return True


def build_word_list(pool: str, difficulty: str) -> List[str]:
    """The ordered list of candidate words for a pool + difficulty."""
    base = pool_words(pool)
    words = [w for w in base if _matches(w, difficulty)]
    if len(words) < _MIN_POOL:
        # Small pool after filtering (e.g. "common" + "hard"): top it up from
        # the full dictionary so tests never become repetitive.
        seen = set(words)
        for w in COMMON + EXTENDED:
            if w not in seen and _matches(w, difficulty):
                words.append(w)
                seen.add(w)
            if len(words) >= _MIN_POOL * 3:
                break
    return words


class WordGenerator:
    """Infinite, seeded stream of lowercase words."""

    def __init__(self, pool: str = "english", difficulty: str = "normal", seed: Optional[int] = None) -> None:
        if difficulty not in DIFFICULTIES:
            raise ValueError(f"unknown difficulty: {difficulty!r}")
        self.pool = pool
        self.difficulty = difficulty
        self.seed = seed if seed is not None else random.SystemRandom().randrange(1 << 62)
        self._rng = random.Random(self.seed)
        self.words = build_word_list(pool, difficulty)
        # Frequency-shaped weights: earlier (more common) words are likelier.
        # Hard mode samples uniformly so rarer words surface more often.
        exponent = 0.0 if difficulty == "hard" else (0.75 if difficulty == "easy" else 0.55)
        cum = 0.0
        self._cum: List[float] = []
        for rank in range(len(self.words)):
            cum += 1.0 / ((rank + 20) ** exponent)
            self._cum.append(cum)
        self._recent: List[str] = []

    def _draw(self) -> str:
        total = self._cum[-1]
        r = self._rng.random() * total
        return self.words[min(len(self.words) - 1, bisect.bisect_left(self._cum, r))]

    def next_word(self) -> str:
        word = self._draw()
        for _ in range(12):
            if word not in self._recent:
                break
            word = self._draw()
        self._recent.append(word)
        if len(self._recent) > _REPEAT_WINDOW:
            self._recent.pop(0)
        return word

    def take(self, n: int) -> List[str]:
        return [self.next_word() for _ in range(n)]

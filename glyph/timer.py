"""A pausable monotonic stopwatch.

The clock is injectable so the timer (and everything built on it) can be
tested deterministically.
"""

from __future__ import annotations

import time
from typing import Callable, Optional


class Timer:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._started_at: Optional[float] = None
        self._paused_at: Optional[float] = None
        self._paused_total = 0.0
        self._stopped_at: Optional[float] = None

    @property
    def started(self) -> bool:
        return self._started_at is not None

    @property
    def paused(self) -> bool:
        return self._paused_at is not None

    @property
    def stopped(self) -> bool:
        return self._stopped_at is not None

    @property
    def running(self) -> bool:
        return self.started and not self.paused and not self.stopped

    def now(self) -> float:
        return self._clock()

    def start(self) -> None:
        if self._started_at is None:
            self._started_at = self._clock()

    def pause(self) -> None:
        if self.running:
            self._paused_at = self._clock()

    def resume(self) -> None:
        if self._paused_at is not None:
            self._paused_total += self._clock() - self._paused_at
            self._paused_at = None

    def stop(self) -> None:
        if self.started and not self.stopped:
            if self._paused_at is not None:
                self.resume()
            self._stopped_at = self._clock()

    def elapsed(self) -> float:
        """Seconds of active (un-paused) time since :meth:`start`."""
        if self._started_at is None:
            return 0.0
        if self._stopped_at is not None:
            end = self._stopped_at
        elif self._paused_at is not None:
            end = self._paused_at
        else:
            end = self._clock()
        return max(0.0, end - self._started_at - self._paused_total)

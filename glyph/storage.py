"""Local persistence: file locations, atomic JSON I/O and the stats store.

Everything lives in one folder:

* macOS / Linux: ``$XDG_CONFIG_HOME/glyph`` (default ``~/.config/glyph``)
* Windows: ``%APPDATA%\\glyph``
* anywhere: override with the ``GLYPH_HOME`` environment variable

Files: ``config.json`` (settings) and ``stats.json`` (history, totals and
personal bests).  Writes go to a temp file that is atomically renamed over
the old one, so a crash can never leave a half-written file.  A corrupt file
is moved aside (``*.corrupt-<timestamp>``) instead of crashing the app.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HISTORY_LIMIT = 1000
STATS_VERSION = 1


def data_dir() -> Path:
    override = os.environ.get("GLYPH_HOME")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "glyph"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base_path = Path(xdg).expanduser() if xdg else Path.home() / ".config"
    return base_path / "glyph"


def config_path() -> Path:
    return data_dir() / "config.json"


def stats_path() -> Path:
    return data_dir() / "stats.json"


def crash_log_path() -> Path:
    return data_dir() / "crash.log"


def atomic_write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, indent=2, sort_keys=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_json(path: Path) -> Tuple[Optional[Any], Optional[str]]:
    """Return ``(data, warning)``.  Missing file → ``(None, None)``."""
    if not path.exists():
        return None, None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh), None
    except (OSError, ValueError) as exc:
        backup = path.with_name(f"{path.name}.corrupt-{int(time.time())}")
        try:
            os.replace(path, backup)
            note = f"{path.name} was unreadable ({exc.__class__.__name__}); moved to {backup.name} and reset."
        except OSError:
            note = f"{path.name} is unreadable ({exc.__class__.__name__}); using defaults."
        return None, note


# --------------------------------------------------------------------------
# results & statistics


@dataclass
class TestResult:
    ts: float
    mode: str  # time | words | free
    amount: int  # seconds or words; 0 for free mode
    pool: str
    difficulty: str
    wpm: float
    raw: float
    lpm: float
    lps: float
    acc: float
    consistency: float
    errors: int
    correct: int
    incorrect: int
    extra: int
    missed: int
    keystrokes: int
    words: int
    duration: float

    @property
    def pb_key(self) -> str:
        return pb_key(self.mode, self.amount, self.pool, self.difficulty)

    @property
    def mode_label(self) -> str:
        return mode_label(self.mode, self.amount)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        for k, v in d.items():
            if isinstance(v, float):
                d[k] = round(v, 2)
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "TestResult":
        fields = cls.__dataclass_fields__  # type: ignore[attr-defined]
        kwargs = {}
        for name, f in fields.items():
            if name not in d:
                raise KeyError(name)
            kwargs[name] = d[name]
        return cls(**kwargs)


def pb_key(mode: str, amount: int, pool: str, difficulty: str) -> str:
    return f"{mode}:{amount}:{pool}:{difficulty}"


def mode_label(mode: str, amount: int) -> str:
    if mode == "time":
        return f"time {amount}s"
    if mode == "words":
        return f"words {amount}"
    return "free"


@dataclass
class PBComparison:
    previous: Optional[float]  # previous best wpm for this exact test config
    is_new: bool
    tracked: bool


def _empty_totals() -> Dict[str, float]:
    return {
        "tests": 0,
        "words": 0,
        "chars": 0,
        "keystrokes": 0,
        "seconds": 0.0,
        "wpm_sum": 0.0,
        "acc_sum": 0.0,
        "best_wpm": 0.0,
        "best_acc": 0.0,
    }


class StatsStore:
    """History, lifetime totals and personal bests, persisted to ``stats.json``."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = path or stats_path()
        self.totals: Dict[str, float] = _empty_totals()
        self.pbs: Dict[str, Dict[str, Any]] = {}
        self.history: List[TestResult] = []
        self.warning: Optional[str] = None
        self.last_error: Optional[str] = None

    def load(self) -> "StatsStore":
        data, self.warning = read_json(self.path)
        if not isinstance(data, dict):
            return self
        totals = data.get("totals")
        if isinstance(totals, dict):
            for k in self.totals:
                v = totals.get(k)
                if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0:
                    self.totals[k] = v
        pbs = data.get("pbs")
        if isinstance(pbs, dict):
            for k, v in pbs.items():
                if isinstance(v, dict) and isinstance(v.get("wpm"), (int, float)):
                    self.pbs[str(k)] = v
        hist = data.get("history")
        if isinstance(hist, list):
            for item in hist[-HISTORY_LIMIT:]:
                if isinstance(item, dict):
                    try:
                        self.history.append(TestResult.from_dict(item))
                    except (KeyError, TypeError):
                        continue
        return self

    def save(self) -> bool:
        try:
            atomic_write_json(
                self.path,
                {
                    "version": STATS_VERSION,
                    "totals": self.totals,
                    "pbs": self.pbs,
                    "history": [r.to_dict() for r in self.history[-HISTORY_LIMIT:]],
                },
            )
            self.last_error = None
            return True
        except OSError as exc:
            self.last_error = f"could not save stats: {exc.strerror or exc}"
            return False

    # ----------------------------------------------------------------- update
    def pb_for(self, key: str) -> Optional[Dict[str, Any]]:
        return self.pbs.get(key)

    def record(self, result: TestResult, save_history: bool = True, track_pbs: bool = True) -> PBComparison:
        """Add a finished test.  Returns how it compares with the previous PB."""
        prev = self.pbs.get(result.pb_key)
        prev_wpm = float(prev["wpm"]) if prev else None
        is_new = track_pbs and (prev_wpm is None or result.wpm > prev_wpm)
        if not save_history and not track_pbs:
            return PBComparison(prev_wpm, False, False)
        if track_pbs and is_new:
            self.pbs[result.pb_key] = {
                "wpm": round(result.wpm, 2),
                "raw": round(result.raw, 2),
                "acc": round(result.acc, 2),
                "consistency": round(result.consistency, 2),
                "ts": result.ts,
                "mode": result.mode,
                "amount": result.amount,
                "pool": result.pool,
                "difficulty": result.difficulty,
            }
        if save_history:
            t = self.totals
            t["tests"] += 1
            t["words"] += result.words
            t["chars"] += result.correct
            t["keystrokes"] += result.keystrokes
            t["seconds"] += result.duration
            t["wpm_sum"] += result.wpm
            t["acc_sum"] += result.acc
            t["best_wpm"] = max(t["best_wpm"], result.wpm)
            t["best_acc"] = max(t["best_acc"], result.acc)
            self.history.append(result)
            if len(self.history) > HISTORY_LIMIT:
                del self.history[: len(self.history) - HISTORY_LIMIT]
        self.save()
        return PBComparison(prev_wpm, is_new, track_pbs)

    def clear(self) -> None:
        self.totals = _empty_totals()
        self.pbs = {}
        self.history = []
        self.save()

    # ---------------------------------------------------------------- queries
    @property
    def average_wpm(self) -> float:
        n = self.totals["tests"]
        return self.totals["wpm_sum"] / n if n else 0.0

    @property
    def average_acc(self) -> float:
        n = self.totals["tests"]
        return self.totals["acc_sum"] / n if n else 0.0

    def bests_by_mode(self) -> List[Tuple[str, Dict[str, Any]]]:
        """Best PB for every (mode, amount), across pools and difficulties."""
        best: Dict[Tuple[str, int], Dict[str, Any]] = {}
        for entry in self.pbs.values():
            mode = entry.get("mode", "")
            amount = int(entry.get("amount", 0) or 0)
            k = (mode, amount)
            if k not in best or entry["wpm"] > best[k]["wpm"]:
                best[k] = entry
        order = {"time": 0, "words": 1, "free": 2}
        keys = sorted(best, key=lambda k: (order.get(k[0], 3), k[1]))
        return [(mode_label(m, a), best[(m, a)]) for m, a in keys]

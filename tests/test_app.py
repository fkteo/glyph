"""Integration tests: sessions, persistence and full app flows (headless)."""

from __future__ import annotations

import json
import random
import tempfile
import unittest
from pathlib import Path

from glyph.session import TestConfig, TestSession
from glyph.settings import OPTIONS, Settings
from glyph.storage import StatsStore, TestResult
from glyph.ui.menu import MenuScreen
from glyph.ui.results import INPUT_LOCK, ResultsScreen
from glyph.ui.settings_screen import SettingsScreen
from glyph.ui.stats_screen import HelpScreen, StatsScreen
from glyph.ui.typing import TypingScreen

from .harness import FakeClock, Harness


def tmp() -> Path:
    return Path(tempfile.mkdtemp(prefix="glyph-test-"))


class SessionTests(unittest.TestCase):
    def test_timer_starts_on_first_key_and_time_mode_ends(self):
        clock = FakeClock()
        s = TestSession(TestConfig("time", 15, "english", "normal"), seed=3, clock=clock)
        clock.advance(10)
        self.assertEqual(s.elapsed(), 0)  # idle before typing does not count
        word = s.engine.words[0]
        for ch in word:
            s.type_char(ch)
            clock.advance(0.2)
        s.space()
        clock.advance(20)
        self.assertTrue(s.tick())
        self.assertTrue(s.finished)
        self.assertEqual(s.result.duration, 15)
        self.assertEqual(len(s.samples.wpm), 15)
        # no input accepted once finished
        self.assertEqual(s.type_char("a"), "ignored")

    def test_same_seed_same_words(self):
        cfg = TestConfig("words", 50, "extended", "normal")
        a = TestSession(cfg, seed=99)
        b = TestSession(cfg, seed=99)
        c = TestSession(cfg)
        self.assertEqual(a.engine.words, b.engine.words)
        self.assertNotEqual(a.engine.words, c.engine.words)
        self.assertEqual(len(a.engine.words), 50)

    def test_free_mode(self):
        clock = FakeClock()
        s = TestSession(TestConfig("free", 0, "english", "normal"), clock=clock)
        self.assertFalse(s.finish_free())  # nothing typed yet
        for ch in s.engine.words[0]:
            clock.advance(0.1)
            s.type_char(ch)
        clock.advance(0.1)
        s.space()
        self.assertTrue(s.finish_free())
        self.assertGreater(s.result.wpm, 0)

    def test_pause_excludes_time(self):
        clock = FakeClock()
        s = TestSession(TestConfig("time", 30, "english", "normal"), clock=clock)
        s.type_char(s.engine.words[0][0])
        clock.advance(2)
        s.pause()
        clock.advance(100)
        self.assertFalse(s.tick())
        self.assertAlmostEqual(s.elapsed(), 2)
        s.resume()
        clock.advance(1)
        self.assertAlmostEqual(s.elapsed(), 3)


class PersistenceTests(unittest.TestCase):
    def test_settings_roundtrip_and_validation(self):
        d = tmp()
        s = Settings(d / "config.json")
        s.theme = "void"
        s.time = 60
        s.sound = True
        self.assertTrue(s.save())
        s2 = Settings(d / "config.json").load()
        self.assertEqual((s2.theme, s2.time, s2.sound), ("void", 60, True))
        # invalid values in the file fall back to defaults
        (d / "config.json").write_text(json.dumps({"theme": "nope", "time": 7, "sound": "yes", "mode": "words"}))
        s3 = Settings(d / "config.json").load()
        self.assertEqual(s3.theme, OPTIONS["theme"].default)
        self.assertEqual(s3.time, OPTIONS["time"].default)
        self.assertEqual(s3.sound, OPTIONS["sound"].default)
        self.assertEqual(s3.mode, "words")

    def test_corrupt_config_is_moved_aside(self):
        d = tmp()
        (d / "config.json").write_text("{not json")
        s = Settings(d / "config.json").load()
        self.assertIsNotNone(s.warning)
        self.assertFalse((d / "config.json").exists())
        self.assertTrue(any(p.name.startswith("config.json.corrupt-") for p in d.iterdir()))
        self.assertTrue(s.save())

    def test_override_is_not_persisted(self):
        d = tmp()
        s = Settings(d / "config.json")
        s.override("animations", False)
        s.theme = "dusk"
        s.save()
        data = json.loads((d / "config.json").read_text())
        self.assertTrue(data["animations"])
        self.assertEqual(data["theme"], "dusk")

    def _result(self, wpm, mode="time", amount=30):
        return TestResult(ts=1.0, mode=mode, amount=amount, pool="english", difficulty="normal", wpm=wpm, raw=wpm + 5,
                          lpm=wpm * 5, lps=wpm / 12, acc=95.0, consistency=80.0, errors=3, correct=100, incorrect=2,
                          extra=1, missed=0, keystrokes=110, words=20, duration=30.0)

    def test_stats_store_pbs_and_totals(self):
        d = tmp()
        store = StatsStore(d / "stats.json")
        pb1 = store.record(self._result(80))
        self.assertTrue(pb1.is_new)
        self.assertIsNone(pb1.previous)
        pb2 = store.record(self._result(70))
        self.assertFalse(pb2.is_new)
        self.assertEqual(pb2.previous, 80)
        pb3 = store.record(self._result(90))
        self.assertTrue(pb3.is_new)
        store.record(self._result(50, mode="words", amount=25))
        again = StatsStore(d / "stats.json").load()
        self.assertEqual(again.totals["tests"], 4)
        self.assertAlmostEqual(again.average_wpm, (80 + 70 + 90 + 50) / 4)
        self.assertEqual(again.totals["best_wpm"], 90)
        self.assertEqual(len(again.history), 4)
        labels = [label for label, _ in again.bests_by_mode()]
        self.assertEqual(labels, ["time 30s", "words 25"])
        again.clear()
        self.assertEqual(StatsStore(d / "stats.json").load().totals["tests"], 0)

    def test_history_off_and_pbs_off(self):
        store = StatsStore(tmp() / "stats.json")
        pb = store.record(self._result(80), save_history=False, track_pbs=True)
        self.assertTrue(pb.is_new)
        self.assertEqual(store.totals["tests"], 0)
        pb = store.record(self._result(99), save_history=True, track_pbs=False)
        self.assertFalse(pb.is_new)
        self.assertEqual(store.pbs[self._result(1).pb_key]["wpm"], 80)


class AppFlowTests(unittest.TestCase):
    def h(self, **kw) -> Harness:
        return Harness(**kw).boot()

    def test_menu_to_test_to_results(self):
        h = self.h(mode="words", words=10)
        self.assertIsInstance(h.top, MenuScreen)
        self.assertIn("start test", h.text())
        h.keys("\r")
        self.assertIsInstance(h.top, TypingScreen)
        h.type_words(10)
        self.assertIsInstance(h.top, ResultsScreen)
        r = h.top.result
        self.assertEqual(r.words, 10)
        self.assertEqual(r.errors, 0)
        self.assertEqual(r.acc, 100.0)
        self.assertEqual(h.store.totals["tests"], 1)
        self.assertTrue(json.loads((h.home / "stats.json").read_text())["history"])
        h.wait(1)
        self.assertIn("new personal best", h.text())

    def test_tab_enter_restart_gives_fresh_words_and_resets(self):
        h = self.h(mode="time", time=30)
        h.keys("4")
        scr = h.top
        words = list(scr.session.engine.words[:20])
        h.type_words(3)
        h.keys("\t\r")
        new = h.top
        self.assertIsInstance(new, TypingScreen)
        self.assertIsNot(new, scr)
        self.assertNotEqual(words, new.session.engine.words[:20])
        self.assertEqual(new.session.engine.keystrokes, 0)
        self.assertFalse(new.session.started)
        # tab followed by another key cancels the restart and is processed normally
        h.keys("\t")
        self.assertTrue(new.restart_armed)
        first = new.session.engine.words[0][0]
        h.keys(first)
        self.assertFalse(new.restart_armed)
        self.assertIs(h.top, new)
        self.assertEqual(new.session.engine.typed, first)

    def test_escape_returns_to_menu_and_nothing_saved(self):
        h = self.h()
        h.keys("\r")
        h.type_words(2)
        h.keys("\x1b")
        self.assertIsInstance(h.top, MenuScreen)
        self.assertEqual(len(h.app.stack), 1)
        self.assertEqual(h.store.totals["tests"], 0)

    def test_global_digit_shortcuts(self):
        h = self.h()
        h.keys("1")
        self.assertIsInstance(h.top, HelpScreen)
        h.keys("2")
        self.assertIsInstance(h.top, SettingsScreen)
        h.keys("3")
        self.assertIsInstance(h.top, StatsScreen)
        h.keys("2")  # re-opening an open screen pops back to it
        self.assertIsInstance(h.top, SettingsScreen)
        self.assertEqual(sum(isinstance(s, SettingsScreen) for s in h.app.stack), 1)
        h.keys("4")
        self.assertIsInstance(h.top, TypingScreen)
        self.assertEqual(len(h.app.stack), 2)

    def test_digit_mid_test_pauses_and_resumes(self):
        h = self.h()
        h.keys("\r")
        h.type_words(2)
        scr = h.top
        h.keys("1")
        self.assertIsInstance(h.top, HelpScreen)
        self.assertTrue(scr.session.paused)
        el = scr.session.elapsed()
        h.wait(5)
        h.keys("\x1b")
        self.assertIs(h.top, scr)
        self.assertAlmostEqual(scr.session.elapsed(), el, places=5)
        self.assertIn("paused", h.text())
        h.keys("q")  # any key resumes and is swallowed
        self.assertFalse(scr.session.paused)
        self.assertEqual(scr.session.engine.typed, "")

    def test_changing_test_settings_mid_test_starts_fresh(self):
        h = self.h(mode="time", time=30)
        h.keys("\r")
        h.type_words(2)
        old = h.top
        h.keys("2")
        h.keys("\x1b[B")  # duration row
        h.keys("\x1b[C")  # 30 -> 60
        self.assertEqual(h.settings.time, 60)
        h.keys("\x1b")
        self.assertIsInstance(h.top, TypingScreen)
        self.assertIsNot(h.top, old)
        self.assertEqual(h.top.session.config.amount, 60)
        saved = json.loads((h.home / "config.json").read_text())
        self.assertEqual(saved["time"], 60)

    def test_ctrl_p_pause(self):
        h = self.h()
        h.keys("\r")
        h.type_words(1)
        scr = h.top
        h.keys("\x10")
        self.assertTrue(scr.session.paused)
        h.keys("\x10")
        self.assertFalse(scr.session.paused)

    def test_results_input_lock_and_options(self):
        h = self.h(mode="words", words=10)
        h.keys("\r")
        h.type_words(10, dt=0.05)
        res = h.top
        self.assertIsInstance(res, ResultsScreen)
        words = res.session.engine.words
        # keys typed right after finishing are swallowed
        h.keys("r", dt=0.01)
        h.keys("1", dt=0.01)
        self.assertIs(h.top, res)
        h.wait(INPUT_LOCK)
        h.keys("r")  # retry same words
        self.assertIsInstance(h.top, TypingScreen)
        self.assertEqual(h.top.session.engine.words, words)
        h.type_words(10)
        h.wait(1)
        h.keys("n")  # new random test
        self.assertNotEqual(h.top.session.engine.words, words)
        self.assertEqual(len(h.app.stack), 2)

    def test_results_tab_enter_and_menu(self):
        h = self.h(mode="words", words=10)
        h.keys("\r")
        h.type_words(10)
        h.wait(1)
        h.keys("\t\r")
        self.assertIsInstance(h.top, TypingScreen)
        h.type_words(10)
        h.wait(1)
        h.keys("s")
        self.assertIsInstance(h.top, SettingsScreen)
        h.keys("\x1b")
        self.assertIsInstance(h.top, ResultsScreen)
        h.keys("\x1b")
        self.assertIsInstance(h.top, MenuScreen)

    def test_free_mode_enter_finishes(self):
        h = self.h(mode="free")
        h.keys("\r")
        h.keys("\r")  # nothing typed: stays
        self.assertIsInstance(h.top, TypingScreen)
        self.assertIn("type something first", h.text())
        h.type_words(5)
        h.keys("\r")
        self.assertIsInstance(h.top, ResultsScreen)
        self.assertEqual(h.top.result.words, 5)

    def test_timed_test_finishes_by_clock(self):
        h = self.h(mode="time", time=15)
        h.keys("\r")
        h.type_words(2)
        h.wait(16)
        self.assertIsInstance(h.top, ResultsScreen)
        self.assertEqual(h.top.result.duration, 15)

    def test_menu_changes_config(self):
        h = self.h()
        h.keys("\x1b[B")  # mode row
        h.keys("\x1b[C")  # time -> words
        self.assertEqual(h.settings.mode, "words")
        h.keys("\x1b[B\x1b[C")  # length 25 -> 50
        self.assertEqual(h.settings.words, 50)
        h.keys("\x1b[A\x1b[A\r")  # back to start
        self.assertEqual(h.top.session.config.amount, 50)

    def test_settings_toggle_and_reset(self):
        h = self.h()
        h.keys("2")
        scr = h.top
        # walk to "sound effects" and turn it on
        while not (scr.current[0] == "option" and scr.current[1].key == "sound"):
            h.keys("\x1b[B")
        h.keys("\r")
        self.assertTrue(h.settings.sound)
        h.keys("\x1b[F")  # end -> reset row
        h.keys("\r")
        self.assertTrue(h.settings.sound)  # needs confirmation
        h.keys("\r")
        self.assertFalse(h.settings.sound)

    def test_stats_clear_needs_confirmation(self):
        h = self.h(mode="words", words=10)
        h.keys("\r")
        h.type_words(10)
        h.wait(1)
        h.keys("3")
        self.assertIn("personal bests", h.text())
        h.keys("x")
        self.assertEqual(h.store.totals["tests"], 1)
        h.keys("x")
        self.assertEqual(h.store.totals["tests"], 0)
        self.assertIn("no tests yet", h.text())

    def test_sound_rings_bell_on_error(self):
        h = self.h(sound=True)
        h.keys("\r")
        wrong = "z" if h.top.session.engine.words[0][0] != "z" else "q"
        h.keys(wrong)
        self.assertTrue(h.app._bell_pending)

    def test_welcome_and_splash_flow(self):
        h = Harness()
        h.settings.welcomed = False
        h.settings.animations = True
        h.boot()
        self.assertEqual(type(h.top).__name__, "SplashScreen")
        h.wait(1.2)
        self.assertEqual(type(h.top).__name__, "WelcomeScreen")
        h.keys("\r")
        self.assertIsInstance(h.top, MenuScreen)
        self.assertTrue(json.loads((h.home / "config.json").read_text())["welcomed"])

    def test_quit(self):
        h = self.h()
        h.keys("\x03")
        self.assertFalse(h.app.running)

    def test_too_small_pauses(self):
        h = self.h()
        h.keys("\r")
        h.type_words(1)
        h.app.size = (30, 8)
        h.app.update()
        self.assertIn("terminal too small", h.text())
        self.assertTrue(h.top.session.paused)
        h.keys("abc")  # ignored while too small
        self.assertTrue(h.top.session.paused)

    def test_every_screen_renders_at_many_sizes(self):
        h = self.h()
        sizes = [(40, 12), (50, 16), (80, 24), (100, 30), (132, 43), (200, 60), (41, 40), (200, 12)]
        flows = ["", "\r", "1", "2", "3"]
        for flow in flows:
            for theme in ("midnight", "void"):
                h.settings.theme = theme
                h.app.go_menu()
                if flow:
                    h.keys(flow)
                for w, hh in sizes:
                    h.app.size = (w, hh)
                    canvas = h.frame()
                    self.assertEqual((canvas.width, canvas.height), (w, hh))

    def test_results_render_at_many_sizes(self):
        h = self.h(mode="time", time=15)
        h.keys("\r")
        h.type_words(5)
        h.wait(16)
        for w, hh in [(40, 12), (60, 20), (80, 24), (96, 24), (120, 40), (250, 70)]:
            h.app.size = (w, hh)
            h.frame()

    def test_random_key_fuzz(self):
        rng = random.Random(7)
        pool = list("abcdefghijklmnopqrstuvwxyz      1234") + [
            "\r", "\t", "\x7f", "\x17", "\x1b", "\x1b[A", "\x1b[B", "\x1b[C", "\x1b[D", "\x10", "\x12", "\x08",
        ]
        for mode in ("time", "words", "free"):
            h = self.h(mode=mode, words=10, time=15)
            for i in range(3000):
                h.keys(rng.choice(pool), dt=rng.choice([0.01, 0.05, 0.2]))
                if i % 50 == 0:
                    h.app.size = (rng.randint(30, 160), rng.randint(8, 50))
                    h.frame()
                if not h.app.running:
                    break
            h.frame()

    def test_wrong_and_extra_letters_render(self):
        h = self.h(mode="words", words=10)
        h.keys("\r")
        e = h.top.session.engine
        target = e.words[0]
        h.keys(target + "zz")
        canvas = h.frame()
        self.assertIn(target + "zz", canvas.text())

    def test_uppercase_counts_as_error(self):
        h = self.h()
        h.keys("\r")
        e = h.top.session.engine
        h.keys(e.words[0][0].upper())
        self.assertEqual(e.errors, 1)

    def test_stop_on_error_settings_apply(self):
        h = self.h(stop_on_char=True)
        h.keys("\r")
        e = h.top.session.engine
        bad = "z" if e.words[0][0] != "z" else "q"
        h.keys(bad)
        self.assertEqual(e.typed, "")
        self.assertEqual(e.errors, 1)


if __name__ == "__main__":
    unittest.main()

"""Unit tests for the pure logic: keys, engine, stats, timer, words, render."""

from __future__ import annotations

import unittest

from glyph import keys as K
from glyph import stats as st
from glyph.engine import BLOCKED, ERROR, FINISHED, IGNORED, MAX_EXTRA, OK, TypingEngine
from glyph.keys import Key, KeyParser
from glyph.render import Canvas, Renderer, Style, rgb_to_16, rgb_to_256
from glyph.timer import Timer
from glyph.words import DIFFICULTIES, POOL_CHOICES, WordGenerator
from glyph.words.data import CODE, COMMON, EXTENDED


def type_text(engine: TypingEngine, text: str):
    res = []
    for ch in text:
        res.append(engine.space() if ch == " " else engine.type_char(ch))
    return res


class KeyParserTests(unittest.TestCase):
    def setUp(self):
        self.p = KeyParser()

    def parse(self, s, final=True):
        return self.p.parse(s, final=final)

    def test_printable_and_space(self):
        keys, rest = self.parse("ab c")
        self.assertEqual([k.name for k in keys], [K.CHAR, K.CHAR, K.SPACE, K.CHAR])
        self.assertEqual("".join(k.char for k in keys), "ab c")
        self.assertEqual(rest, "")

    def test_control_keys(self):
        keys, _ = self.parse("\r\n\t\x7f\x03\x10\x17\x15\x12")
        self.assertEqual(
            [k.name for k in keys],
            [K.ENTER, K.ENTER, K.TAB, K.BACKSPACE, K.CTRL_C, K.CTRL_P, K.DELETE_WORD, K.DELETE_WORD, K.CTRL_R],
        )

    def test_ctrl_backspace_depends_on_erase_char(self):
        self.assertEqual(KeyParser("\x7f").parse("\x08")[0][0].name, K.DELETE_WORD)
        self.assertEqual(KeyParser("\x08").parse("\x08")[0][0].name, K.BACKSPACE)

    def test_escape_sequences(self):
        keys, _ = self.parse("\x1b[A\x1b[B\x1b[C\x1b[D\x1bOA\x1b[Z\x1b[5~\x1b[6~\x1b[1;5C\x1b\x7f")
        self.assertEqual(
            [k.name for k in keys],
            [K.UP, K.DOWN, K.RIGHT, K.LEFT, K.UP, K.SHIFT_TAB, K.PGUP, K.PGDN, K.RIGHT, K.DELETE_WORD],
        )

    def test_lone_escape(self):
        keys, rest = self.parse("\x1b", final=False)
        self.assertEqual(keys, [])
        self.assertEqual(rest, "\x1b")
        keys, rest = self.parse("\x1b", final=True)
        self.assertEqual([k.name for k in keys], [K.ESC])

    def test_split_csi_is_kept_for_later(self):
        keys, rest = self.parse("a\x1b[", final=False)
        self.assertEqual([k.char for k in keys], ["a"])
        self.assertEqual(rest, "\x1b[")
        keys, rest = self.parse(rest + "A", final=True)
        self.assertEqual([k.name for k in keys], [K.UP])

    def test_alt_letter_does_not_type(self):
        keys, _ = self.parse("\x1bx")
        self.assertEqual([k.name for k in keys], [K.ESC])

    def test_unicode(self):
        keys, _ = self.parse("é")
        self.assertEqual(keys, [Key(K.CHAR, "é")])


class EngineTests(unittest.TestCase):
    def test_perfect_word_test(self):
        e = TypingEngine(["hello", "world"], word_limit=2)
        res = type_text(e, "hello world")
        self.assertEqual(res[-1], FINISHED)
        self.assertTrue(e.finished)
        c = e.counts()
        # 5 + space + 5 (no space after the final word)
        self.assertEqual(c.correct, 11)
        self.assertEqual((c.incorrect, c.extra, c.missed), (0, 0, 0))
        self.assertEqual(c.words_typed, 2)
        self.assertEqual(e.keystrokes, 11)
        self.assertEqual(e.errors, 0)

    def test_errors_extra_missed(self):
        e = TypingEngine(["cat", "dog", "fish"], word_limit=3)
        type_text(e, "cxt ")  # one wrong letter
        type_text(e, "dogs ")  # one extra letter
        type_text(e, "fi ")  # missed two letters, ends the test (last word + space)
        self.assertTrue(e.finished)
        c = e.counts()
        self.assertEqual(c.incorrect, 1)
        self.assertEqual(c.extra, 1)
        self.assertEqual(c.missed, 2)
        self.assertEqual(c.correct, 2 + 3 + 2)  # no spaces: no word was correct
        self.assertEqual(c.correct_words, 0)
        # keystrokes: 4 + 5 + 3 ; wrong: x, s, space-after-dogs, space-after-fi
        self.assertEqual(e.keystrokes, 12)
        self.assertEqual(e.errors, 4)

    def test_space_at_word_start_is_ignored(self):
        e = TypingEngine(["a", "b"], word_limit=2)
        self.assertEqual(e.space(), IGNORED)
        self.assertEqual(e.keystrokes, 0)

    def test_backspace_and_previous_word_rules(self):
        e = TypingEngine(["one", "two", "three"])
        type_text(e, "one ")
        self.assertEqual(e.backspace(), IGNORED)  # previous word correct: locked
        type_text(e, "twx ")
        self.assertEqual(e.current, 2)
        self.assertEqual(e.backspace(), OK)  # previous word wrong: allowed back
        self.assertEqual(e.current, 1)
        self.assertEqual(e.typed, "twx")
        e.backspace()
        type_text(e, "o")
        self.assertEqual(e.typed, "two")
        # corrections never erase the keystroke history
        self.assertEqual(e.errors, 1)  # only the "x"; the space came at the right position

    def test_delete_word(self):
        e = TypingEngine(["alpha", "beta"])
        type_text(e, "alp")
        self.assertEqual(e.delete_word(), OK)
        self.assertEqual(e.typed, "")
        type_text(e, "alpx ")
        self.assertEqual(e.delete_word(), OK)  # back into the wrong word, cleared
        self.assertEqual((e.current, e.typed), (0, ""))

    def test_backspace_disabled(self):
        e = TypingEngine(["ab"], allow_backspace=False)
        type_text(e, "x")
        self.assertEqual(e.backspace(), IGNORED)
        self.assertEqual(e.delete_word(), IGNORED)
        self.assertEqual(e.typed, "x")

    def test_stop_on_char(self):
        e = TypingEngine(["ab", "cd"], word_limit=2, stop_on_char=True)
        self.assertEqual(e.type_char("x"), BLOCKED)
        self.assertEqual(e.typed, "")
        self.assertEqual(e.errors, 1)
        type_text(e, "a")
        self.assertEqual(e.space(), BLOCKED)  # early space is also a letter error
        type_text(e, "b ")
        self.assertEqual(e.current, 1)

    def test_stop_on_word(self):
        e = TypingEngine(["ab", "cd"], word_limit=2, stop_on_word=True)
        type_text(e, "ax")
        self.assertEqual(e.space(), BLOCKED)
        self.assertEqual(e.current, 0)
        e.backspace()
        type_text(e, "b ")
        self.assertEqual(e.current, 1)

    def test_extra_cap(self):
        e = TypingEngine(["a"])
        for _ in range(MAX_EXTRA + 10):
            e.type_char("z")
        self.assertEqual(len(e.typed), 1 + MAX_EXTRA)

    def test_infinite_words(self):
        e = TypingEngine(["w"], more_words=lambda n: ["w"] * n)
        for _ in range(100):
            type_text(e, "w ")
        self.assertEqual(e.current, 100)
        self.assertFalse(e.finished)

    def test_input_after_finish_is_ignored(self):
        e = TypingEngine(["a"], word_limit=1)
        self.assertEqual(e.type_char("a"), FINISHED)
        self.assertEqual(e.type_char("b"), IGNORED)
        self.assertEqual(e.space(), IGNORED)
        self.assertEqual(e.backspace(), IGNORED)
        self.assertEqual(e.keystrokes, 1)

    def test_wrong_letter_reported(self):
        e = TypingEngine(["ab"])
        self.assertEqual(e.type_char("a"), OK)
        self.assertEqual(e.type_char("x"), ERROR)


class StatsTests(unittest.TestCase):
    def test_formulas(self):
        self.assertAlmostEqual(st.wpm(250, 60), 50.0)
        self.assertAlmostEqual(st.raw_wpm(300, 30), 120.0)
        self.assertAlmostEqual(st.lpm(250, 60), 250.0)
        self.assertAlmostEqual(st.lps(250, 50), 5.0)
        self.assertAlmostEqual(st.accuracy(90, 100), 90.0)

    def test_zero_elapsed_is_safe(self):
        for fn in (st.wpm, st.raw_wpm, st.lpm, st.lps):
            self.assertEqual(fn(100, 0), 0.0)
            self.assertEqual(fn(100, -1), 0.0)
        self.assertEqual(st.accuracy(0, 0), 100.0)

    def test_live_minimum_window(self):
        e = TypingEngine(["abc"])
        e.type_char("a")
        s = st.compute(e.counts(), e.keystrokes, e.correct_keystrokes, 0.001, live=True)
        self.assertLess(s.wpm, 30)  # not 12 000 wpm

    def test_consistency(self):
        self.assertEqual(st.consistency([100, 100, 100]), 100.0)
        self.assertLess(st.consistency([10, 200, 10, 200]), 50)
        self.assertEqual(st.consistency([]), 0.0)


class TimerTests(unittest.TestCase):
    def test_pause_resume(self):
        t = [0.0]
        timer = Timer(lambda: t[0])
        self.assertEqual(timer.elapsed(), 0.0)
        timer.start()
        t[0] = 5
        self.assertEqual(timer.elapsed(), 5)
        timer.pause()
        t[0] = 50
        self.assertEqual(timer.elapsed(), 5)
        timer.resume()
        t[0] = 52
        self.assertEqual(timer.elapsed(), 7)
        timer.stop()
        t[0] = 100
        self.assertEqual(timer.elapsed(), 7)


class WordTests(unittest.TestCase):
    def test_word_lists_are_clean(self):
        for name, words in (("common", COMMON), ("extended", EXTENDED), ("code", CODE)):
            for w in words:
                self.assertTrue(w.isascii() and w.isalpha() and w == w.lower(), f"{name}: {w!r}")
            self.assertEqual(len(words), len(set(words)), name)
        self.assertGreaterEqual(len(COMMON) + len(EXTENDED), 2000)

    def test_generation_is_lowercase_and_seeded(self):
        for pool in POOL_CHOICES:
            for diff in DIFFICULTIES:
                a = WordGenerator(pool, diff, seed=42).take(300)
                b = WordGenerator(pool, diff, seed=42).take(300)
                self.assertEqual(a, b)
                text = " ".join(a)
                self.assertTrue(all(ch.islower() or ch == " " for ch in text))
                self.assertNotIn("  ", text)
                # never the same word twice in a row
                self.assertTrue(all(x != y for x, y in zip(a, a[1:])), (pool, diff))
                # plenty of variety
                self.assertGreater(len(set(a)), 60, (pool, diff))

    def test_difficulty_shapes_word_length(self):
        easy = WordGenerator("english", "easy", seed=1).take(500)
        hard = WordGenerator("english", "hard", seed=1).take(500)
        self.assertTrue(all(len(w) <= 5 for w in easy))
        self.assertTrue(all(len(w) >= 6 for w in hard))

    def test_different_seeds_differ(self):
        self.assertNotEqual(WordGenerator(seed=1).take(30), WordGenerator(seed=2).take(30))


class RenderTests(unittest.TestCase):
    def test_diff_only_writes_changes(self):
        out = []
        r = Renderer(out.append, "truecolor")
        c1 = Canvas(10, 3)
        c1.put(0, 0, "hello")
        first = r.present(c1)
        self.assertEqual(first, 30)
        c2 = Canvas(10, 3)
        c2.put(0, 0, "hellO")
        out.clear()
        self.assertEqual(r.present(c2), 1)
        self.assertIn("O", out[0])
        out.clear()
        r.present(c2)
        self.assertEqual(out, [])

    def test_clipping(self):
        c = Canvas(5, 2)
        c.put(3, 0, "abcdef")
        c.put(-2, 1, "xyz")
        self.assertEqual(c.text_lines(), ["   ab", "z"])

    def test_color_downgrade(self):
        self.assertEqual(rgb_to_256(0, 0, 0), 16)
        self.assertEqual(rgb_to_256(255, 255, 255), 231)
        self.assertEqual(rgb_to_16(255, 0, 0) in (1, 9), True)
        r = Renderer(lambda s: None, "256")
        self.assertIn("38;5;", r.sgr(Style(fg="#ff8800")))
        r16 = Renderer(lambda s: None, "16")
        self.assertNotIn(";5;", r16.sgr(Style(fg="#ff8800", bg="#000000")))


if __name__ == "__main__":
    unittest.main()

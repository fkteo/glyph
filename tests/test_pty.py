"""End-to-end test: run the real program in a pseudo-terminal (POSIX only).

Exercises raw-mode input, rendering, a complete word test, persistence and —
importantly — that the terminal is restored exactly as it was on exit.
"""

from __future__ import annotations

import json
import os
import select
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipIf(os.name == "nt", "pty is POSIX-only")
class PtyEndToEnd(unittest.TestCase):
    def spawn(self, *args, cols=100, rows=30):
        import fcntl
        import pty
        import struct
        import termios

        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        self.original_attrs = termios.tcgetattr(slave)
        self.home = Path(tempfile.mkdtemp(prefix="glyph-pty-"))
        env = dict(os.environ, GLYPH_HOME=str(self.home), TERM="xterm-256color", COLORTERM="truecolor")
        env.pop("GLYPH_COLOR", None)
        proc = subprocess.Popen(
            [sys.executable, "-m", "glyph", *args],
            stdin=slave, stdout=slave, stderr=slave, cwd=str(ROOT), env=env, close_fds=True,
        )
        self.master, self.slave, self.proc = master, slave, proc
        self.output = b""
        return proc

    def tearDown(self):
        if getattr(self, "proc", None) and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()
        for fd in (getattr(self, "master", None), getattr(self, "slave", None)):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass

    def read_for(self, seconds: float) -> bytes:
        end = time.time() + seconds
        chunk = b""
        while time.time() < end:
            r, _, _ = select.select([self.master], [], [], 0.05)
            if r:
                try:
                    data = os.read(self.master, 65536)
                except OSError:
                    break
                chunk += data
        self.output += chunk
        return chunk

    def wait_for(self, needle: bytes, timeout: float = 5.0) -> None:
        end = time.time() + timeout
        while time.time() < end:
            if needle in self.output:
                return
            self.read_for(0.1)
        self.fail(f"timed out waiting for {needle!r}; got tail {self.output[-400:]!r}")

    def wait_exit(self, timeout: float = 5.0) -> int:
        """Keep draining output (the app blocks if the pty buffer fills) until exit."""
        end = time.time() + timeout
        while time.time() < end:
            if self.proc.poll() is not None:
                self.read_for(0.2)
                return self.proc.returncode
            self.read_for(0.05)
        self.fail(f"process did not exit; tail {self.output[-400:]!r}")

    def send(self, data: str, gap: float = 0.0) -> None:
        for ch in data if gap else [data]:
            os.write(self.master, ch.encode())
            if gap:
                self.read_for(gap)

    def test_full_word_test_and_clean_exit(self):
        import termios

        self.spawn("-w", "10", "--no-animations")
        self.wait_for(b"start")  # the typing screen is up
        self.assertIn(b"\x1b[?1049h", self.output)  # alternate screen
        # ten words, each mistyped — every space still advances
        for _ in range(10):
            self.send("qzx ", gap=0.02)
        self.wait_for(b"retry", timeout=5)  # results screen footer
        self.read_for(0.8)  # wait out the results input lock
        self.send("\x1b")  # back to the menu
        self.read_for(0.4)
        self.wait_for(b"start test")
        self.send("\x03")  # ctrl+c
        self.assertEqual(self.wait_exit(), 0, self.output[-500:])
        tail = self.output[-600:]
        self.assertIn(b"\x1b[?1049l", tail)  # left the alternate screen
        self.assertIn(b"\x1b[?25h", tail)  # cursor visible again
        self.assertIn(b"see you next time", tail)
        # termios settings restored exactly
        self.assertEqual(termios.tcgetattr(self.slave), self.original_attrs)
        data = json.loads((self.home / "stats.json").read_text())
        self.assertEqual(len(data["history"]), 1)
        self.assertEqual(data["history"][0]["words"], 10)
        self.assertEqual(data["history"][0]["mode"], "words")
        cfg = json.loads((self.home / "config.json").read_text())
        self.assertTrue(cfg["animations"])  # --no-animations was for this run only

    def test_resize_and_escape_sequences(self):
        import fcntl
        import signal
        import struct
        import termios

        proc = self.spawn("--no-animations", cols=80, rows=24)
        self.wait_for(b"welcome to glyph")  # first launch
        self.send("\r")
        self.wait_for(b"start test")  # main menu
        self.send("\x1b[B\x1b[C")  # arrows: mode row, time -> words
        self.read_for(0.3)
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 140, 0, 0))
        proc.send_signal(signal.SIGWINCH)
        self.read_for(0.5)
        self.send("1")
        self.wait_for(b"how stats are calculated")
        self.send("\x1b")
        self.read_for(0.2)
        self.send("\x03")
        self.assertEqual(self.wait_exit(), 0)
        cfg = json.loads((self.home / "config.json").read_text())
        self.assertEqual(cfg["mode"], "words")

    def test_not_a_tty(self):
        env = dict(os.environ, GLYPH_HOME=tempfile.mkdtemp())
        res = subprocess.run([sys.executable, "-m", "glyph"], cwd=str(ROOT), env=env,
                             stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
        self.assertEqual(res.returncode, 2)
        self.assertIn(b"interactive terminal", res.stderr)


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(os.name == "nt", "pty is POSIX-only")
class PtyScreenContents(PtyEndToEnd):
    """Replays the real output stream through a VT emulator and reads the screen."""

    def screen(self):
        from .vt import replay

        return replay(self.output, 100, 30)

    def current_words(self):
        lines = self.screen().screen.text_lines()
        for i, line in enumerate(lines):
            if line.strip().startswith("0/10"):
                return " ".join(lines[i + 1 : i + 6]).split()
        self.fail("word line not found:\n" + "\n".join(lines))

    def test_typing_screen_shows_progress_and_results(self):
        self.spawn("-w", "10", "--no-animations")
        self.wait_for(b"start")
        self.read_for(0.3)
        words = self.current_words()[:10]
        self.assertEqual(len(words), 10)
        for w in words[:3]:
            self.send(w + " ", gap=0.03)
        self.send(words[3] + "x ", gap=0.03)  # one extra letter
        self.read_for(0.4)
        text = self.screen().text()
        self.assertIn("4/10", text)
        self.assertIn("err 2", text)  # extra "x" + the space that came one letter late
        self.assertIn(words[3] + "x", text)  # the extra letter is shown inline
        for w in words[4:]:
            self.send(w + " ", gap=0.03)
        self.wait_for(b"retry")
        self.read_for(0.8)
        text = self.screen().text()
        for label in ("wpm", "acc", "raw", "lpm", "lps", "consistency", "errors", "correct", "missed", "retry same"):
            self.assertIn(label, text)
        self.assertIn("new personal best", text)
        self.send("\x03")
        self.assertEqual(self.wait_exit(), 0)
        hist = json.loads((self.home / "stats.json").read_text())["history"][0]
        self.assertEqual(hist["errors"], 2)  # the extra "x" and the space after it
        self.assertEqual(hist["extra"], 1)
        self.assertEqual(hist["words"], 10)

    # the inherited tests are not repeated here
    test_full_word_test_and_clean_exit = None
    test_resize_and_escape_sequences = None
    test_not_a_tty = None

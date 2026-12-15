"""Cross-platform raw terminal handling.

* POSIX (macOS, Linux, BSD): ``termios`` raw mode + ``select`` for
  non-blocking reads, ``SIGWINCH`` for resize notifications.
* Windows 10+: ``msvcrt`` for key reads and the console API (via ``ctypes``)
  to enable VT escape sequences and disable Ctrl+C line processing.

The :class:`Terminal` context manager always restores the terminal — normal
screen buffer, visible cursor, cooked mode — even if the app crashes.
"""

from __future__ import annotations

import os
import shutil
import signal
import sys
import time
from typing import List, Optional, Tuple

from .keys import CTRL_C, WINDOWS_SPECIAL, Key, KeyParser, BACKSPACE, DELETE_WORD, UNKNOWN

IS_WINDOWS = os.name == "nt"

# Escape sequences
ALT_SCREEN_ON = "\x1b[?1049h"
ALT_SCREEN_OFF = "\x1b[?1049l"
CURSOR_HIDE = "\x1b[?25l"
CURSOR_SHOW = "\x1b[?25h"
CURSOR_DEFAULT_SHAPE = "\x1b[0 q"
RESET = "\x1b[0m"
CLEAR = "\x1b[2J"
HOME = "\x1b[H"
AUTOWRAP_OFF = "\x1b[?7l"
AUTOWRAP_ON = "\x1b[?7h"


def detect_color_mode() -> str:
    """Return ``"truecolor"``, ``"256"`` or ``"16"`` for the current terminal."""
    forced = os.environ.get("GLYPH_COLOR", "").lower()
    if forced in ("truecolor", "24bit", "256", "16"):
        return "truecolor" if forced == "24bit" else forced
    colorterm = os.environ.get("COLORTERM", "").lower()
    if colorterm in ("truecolor", "24bit"):
        return "truecolor"
    term_program = os.environ.get("TERM_PROGRAM", "")
    if term_program in ("iTerm.app", "WezTerm", "vscode", "Hyper", "ghostty", "Tabby"):
        return "truecolor"
    if os.environ.get("WT_SESSION") or os.environ.get("KITTY_WINDOW_ID"):
        return "truecolor"
    term = os.environ.get("TERM", "")
    if "truecolor" in term or "direct" in term or term in ("xterm-kitty", "xterm-ghostty", "alacritty"):
        return "truecolor"
    if IS_WINDOWS:
        return "truecolor"  # Windows 10+ consoles support 24-bit colour
    if "256" in term or term_program == "Apple_Terminal":
        return "256"
    if term in ("linux", "vt100", "dumb"):
        return "16"
    return "256"


class Terminal:
    """Owns the real terminal for the lifetime of the app."""

    def __init__(self) -> None:
        self.parser = KeyParser()
        self.resized = True
        self._pending = ""
        self._old_attrs = None
        self._fd_in: Optional[int] = None
        self._win_in_mode = None
        self._win_out_mode = None
        self._last_size: Tuple[int, int] = (0, 0)
        self._active = False
        self._old_handlers = {}

    # ------------------------------------------------------------------ setup
    def __enter__(self) -> "Terminal":
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()

    def start(self) -> None:
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            raise RuntimeError("glyph needs an interactive terminal (stdin and stdout must be a TTY).")
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
        if IS_WINDOWS:
            self._start_windows()
        else:
            self._start_posix()
        self._active = True
        self.write(ALT_SCREEN_ON + CURSOR_HIDE + AUTOWRAP_OFF + RESET + CLEAR + HOME)
        self.flush()
        self._last_size = self.size()

    def stop(self) -> None:
        """Restore the terminal.  Safe to call more than once."""
        if not self._active:
            return
        self._active = False
        try:
            self.write(RESET + CURSOR_DEFAULT_SHAPE + AUTOWRAP_ON + CURSOR_SHOW + ALT_SCREEN_OFF)
            self.flush()
        except Exception:
            pass
        if IS_WINDOWS:
            self._stop_windows()
        else:
            self._stop_posix()

    # ------------------------------------------------------------------ POSIX
    def _start_posix(self) -> None:
        import termios

        self._fd_in = sys.stdin.fileno()
        self._old_attrs = termios.tcgetattr(self._fd_in)
        try:
            erase = self._old_attrs[6][termios.VERASE]
            if isinstance(erase, bytes) and erase:
                self.parser = KeyParser(erase.decode("latin-1"))
        except (IndexError, AttributeError):
            pass
        new = termios.tcgetattr(self._fd_in)
        new[0] &= ~(termios.BRKINT | termios.ICRNL | termios.INPCK | termios.ISTRIP | termios.IXON)
        new[2] |= termios.CS8
        new[3] &= ~(termios.ECHO | termios.ICANON | termios.IEXTEN | termios.ISIG)
        new[6][termios.VMIN] = 1
        new[6][termios.VTIME] = 0
        termios.tcsetattr(self._fd_in, termios.TCSAFLUSH, new)

        import codecs

        self._decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")

        def on_winch(_signum, _frame):
            self.resized = True

        def on_term(_signum, _frame):
            raise SystemExit(0)

        for sig, handler in ((signal.SIGWINCH, on_winch), (signal.SIGTERM, on_term), (signal.SIGHUP, on_term)):
            try:
                self._old_handlers[sig] = signal.signal(sig, handler)
            except (ValueError, OSError):
                pass

    def _stop_posix(self) -> None:
        import termios

        for sig, handler in self._old_handlers.items():
            try:
                signal.signal(sig, handler)
            except (ValueError, OSError):
                pass
        if self._old_attrs is not None and self._fd_in is not None:
            try:
                termios.tcsetattr(self._fd_in, termios.TCSAFLUSH, self._old_attrs)
            except Exception:
                pass

    def _read_posix(self, timeout: float) -> List[Key]:
        import select

        fd = self._fd_in
        assert fd is not None
        try:
            ready, _, _ = select.select([fd], [], [], max(0.0, timeout))
        except InterruptedError:  # SIGWINCH interrupts select on some systems
            return []
        except (OSError, ValueError):
            return []
        if not ready and not self._pending:
            return []
        data = self._pending
        self._pending = ""
        if ready:
            try:
                raw = os.read(fd, 4096)
            except InterruptedError:
                raw = b""
            if raw == b"" and ready:
                # stdin closed (EOF): treat as a request to quit
                return [Key(CTRL_C)]
            data += self._decoder.decode(raw)
        keys, leftover = self.parser.parse(data, final=False)
        if leftover:
            # An escape sequence may be split across reads; give the rest of it
            # a moment to arrive before deciding it was a bare Escape key.
            ready, _, _ = select.select([fd], [], [], 0.03)
            if ready:
                more = self._decoder.decode(os.read(fd, 4096))
                more_keys, leftover = self.parser.parse(leftover + more, final=True)
            else:
                more_keys, leftover = self.parser.parse(leftover, final=True)
            keys.extend(more_keys)
        return keys

    # ---------------------------------------------------------------- Windows
    def _start_windows(self) -> None:  # pragma: no cover - exercised on Windows
        import ctypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        STD_INPUT_HANDLE, STD_OUTPUT_HANDLE = -10, -11
        self._h_in = kernel32.GetStdHandle(STD_INPUT_HANDLE)
        self._h_out = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(self._h_out, ctypes.byref(mode)):
            self._win_out_mode = mode.value
            ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
            ENABLE_PROCESSED_OUTPUT = 0x0001
            kernel32.SetConsoleMode(self._h_out, mode.value | ENABLE_VIRTUAL_TERMINAL_PROCESSING | ENABLE_PROCESSED_OUTPUT)
        mode_in = ctypes.c_uint32()
        if kernel32.GetConsoleMode(self._h_in, ctypes.byref(mode_in)):
            self._win_in_mode = mode_in.value
            ENABLE_PROCESSED_INPUT, ENABLE_LINE_INPUT, ENABLE_ECHO_INPUT = 0x0001, 0x0002, 0x0004
            kernel32.SetConsoleMode(
                self._h_in, mode_in.value & ~(ENABLE_PROCESSED_INPUT | ENABLE_LINE_INPUT | ENABLE_ECHO_INPUT)
            )
        try:
            kernel32.SetConsoleOutputCP(65001)
        except Exception:
            pass

    def _stop_windows(self) -> None:  # pragma: no cover - exercised on Windows
        import ctypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        if self._win_out_mode is not None:
            kernel32.SetConsoleMode(self._h_out, self._win_out_mode)
        if self._win_in_mode is not None:
            kernel32.SetConsoleMode(self._h_in, self._win_in_mode)

    def _read_windows(self, timeout: float) -> List[Key]:  # pragma: no cover - exercised on Windows
        import msvcrt

        deadline = time.monotonic() + max(0.0, timeout)
        while not msvcrt.kbhit():  # type: ignore[attr-defined]
            if time.monotonic() >= deadline:
                if self.size() != self._last_size:
                    self.resized = True
                return []
            time.sleep(0.005)
        keys: List[Key] = []
        while msvcrt.kbhit():  # type: ignore[attr-defined]
            ch = msvcrt.getwch()  # type: ignore[attr-defined]
            if ch in ("\x00", "\xe0"):
                code = msvcrt.getwch()  # type: ignore[attr-defined]
                if ch == "\xe0" and code == "\x93":  # Ctrl+Delete
                    keys.append(Key(DELETE_WORD))
                else:
                    keys.append(Key(WINDOWS_SPECIAL.get(code, UNKNOWN)))
            elif ch == "\x08":
                keys.append(Key(BACKSPACE))
            elif ch == "\x7f":
                keys.append(Key(DELETE_WORD))  # Ctrl+Backspace on Windows
            else:
                parsed, _ = self.parser.parse(ch, final=True)
                keys.extend(parsed)
        if self.size() != self._last_size:
            self.resized = True
        return keys

    # ---------------------------------------------------------------- general
    def read_keys(self, timeout: float) -> List[Key]:
        if IS_WINDOWS:
            return self._read_windows(timeout)
        return self._read_posix(timeout)

    def size(self) -> Tuple[int, int]:
        size = shutil.get_terminal_size((80, 24))
        return max(1, size.columns), max(1, size.lines)

    def poll_resize(self) -> bool:
        """Return True (once) when the terminal size changed."""
        size = self.size()
        self.resized = False
        if size != self._last_size:
            self._last_size = size
            return True
        return False

    def write(self, text: str) -> None:
        sys.stdout.write(text)

    def flush(self) -> None:
        try:
            sys.stdout.flush()
        except BlockingIOError:  # pragma: no cover - rare on slow ptys
            time.sleep(0.01)
            sys.stdout.flush()

    def bell(self) -> None:
        self.write("\a")

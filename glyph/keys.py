"""Keyboard events and a platform-neutral escape-sequence parser.

The terminal layer hands raw decoded text to :class:`KeyParser`, which turns
it into :class:`Key` events.  Parsing is a pure function of its input so it is
fully unit-testable without a terminal.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

# Logical key names used throughout the app.
CHAR = "char"
SPACE = "space"
ENTER = "enter"
TAB = "tab"
SHIFT_TAB = "shift+tab"
BACKSPACE = "backspace"
DELETE_WORD = "delete_word"
ESC = "esc"
UP, DOWN, LEFT, RIGHT = "up", "down", "left", "right"
HOME, END, PGUP, PGDN, DELETE = "home", "end", "pgup", "pgdn", "delete"
CTRL_C = "ctrl+c"
CTRL_P = "ctrl+p"
CTRL_R = "ctrl+r"
UNKNOWN = "unknown"


@dataclass(frozen=True)
class Key:
    """A single key press.  ``char`` is set for printable keys and space."""

    name: str
    char: str = ""

    @property
    def is_char(self) -> bool:
        return self.name == CHAR

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"Key({self.name!r}{', ' + repr(self.char) if self.char else ''})"


_CSI_FINAL = {
    "A": UP,
    "B": DOWN,
    "C": RIGHT,
    "D": LEFT,
    "H": HOME,
    "F": END,
    "Z": SHIFT_TAB,
}
_CSI_TILDE = {
    "1": HOME,
    "7": HOME,
    "4": END,
    "8": END,
    "3": DELETE,
    "5": PGUP,
    "6": PGDN,
}
_SS3 = {"A": UP, "B": DOWN, "C": RIGHT, "D": LEFT, "H": HOME, "F": END}


class KeyParser:
    """Turns raw terminal input into :class:`Key` events.

    ``erase_char`` is the terminal's configured backspace character.  On most
    terminals Backspace sends DEL (0x7f) and Ctrl+Backspace sends BS (0x08); a
    few send BS for a plain Backspace, in which case BS must stay a backspace.
    """

    def __init__(self, erase_char: str = "\x7f") -> None:
        self.erase_char = erase_char

    def _control(self, ch: str) -> Key:
        if ch in ("\r", "\n"):
            return Key(ENTER)
        if ch == "\t":
            return Key(TAB)
        if ch == self.erase_char or ch == "\x7f":
            return Key(BACKSPACE)
        if ch == "\x08":
            return Key(DELETE_WORD)
        if ch == "\x03":
            return Key(CTRL_C)
        if ch == "\x10":
            return Key(CTRL_P)
        if ch == "\x12":
            return Key(CTRL_R)
        if ch in ("\x17", "\x15"):  # Ctrl+W, Ctrl+U
            return Key(DELETE_WORD)
        return Key(UNKNOWN)

    def parse(self, data: str, final: bool = True) -> Tuple[List[Key], str]:
        """Parse ``data`` into keys.

        Returns ``(keys, leftover)``.  When ``final`` is False an incomplete
        escape sequence at the end is returned as ``leftover`` so the caller
        can wait briefly for the rest of it; when True a lone ESC is reported
        as the Escape key.
        """
        keys: List[Key] = []
        i = 0
        n = len(data)
        while i < n:
            ch = data[i]
            if ch == "\x1b":
                if i + 1 >= n:
                    if not final:
                        return keys, data[i:]
                    keys.append(Key(ESC))
                    i += 1
                    continue
                nxt = data[i + 1]
                if nxt == "[":
                    # CSI: ESC [ params... final(0x40-0x7e)
                    j = i + 2
                    while j < n and not ("\x40" <= data[j] <= "\x7e"):
                        j += 1
                    if j >= n:
                        if not final:
                            return keys, data[i:]
                        keys.append(Key(ESC))
                        i += 1
                        continue
                    params, fin = data[i + 2 : j], data[j]
                    keys.append(self._csi(params, fin))
                    i = j + 1
                    continue
                if nxt == "O":
                    if i + 2 >= n:
                        if not final:
                            return keys, data[i:]
                        keys.append(Key(ESC))
                        i += 1
                        continue
                    keys.append(Key(_SS3.get(data[i + 2], UNKNOWN)))
                    i += 3
                    continue
                if nxt in ("\x7f", "\x08"):
                    keys.append(Key(DELETE_WORD))  # Alt/Option+Backspace
                    i += 2
                    continue
                if nxt == "\x1b":
                    keys.append(Key(ESC))
                    i += 1
                    continue
                # Alt+<key>: report the plain Escape and drop the modifier key
                # so stray Meta combos never inject text into a test.
                keys.append(Key(ESC))
                i += 2
                continue
            if ch == " ":
                keys.append(Key(SPACE, " "))
            elif ord(ch) < 32 or ch == "\x7f":
                keys.append(self._control(ch))
            else:
                keys.append(Key(CHAR, ch))
            i += 1
        return keys, ""

    @staticmethod
    def _csi(params: str, fin: str) -> Key:
        if fin == "~":
            first = params.split(";")[0]
            return Key(_CSI_TILDE.get(first, UNKNOWN))
        if fin == "u":
            # kitty keyboard protocol style: ESC [ code ; mods u
            code = params.split(";")[0]
            if code == "27":
                return Key(ESC)
            if code == "13":
                return Key(ENTER)
            if code == "9":
                return Key(TAB)
            if code == "127":
                return Key(BACKSPACE)
            return Key(UNKNOWN)
        if fin in _CSI_FINAL:
            name = _CSI_FINAL[fin]
            # Ctrl/Alt+Backspace variants are not CSI; modifiers on arrows are
            # ignored (ESC [ 1 ; 5 C is still "right").
            return Key(name)
        return Key(UNKNOWN)


# Windows ``msvcrt.getwch`` reports special keys as a two-character sequence
# whose first char is "\x00" or "\xe0".
WINDOWS_SPECIAL = {
    "H": UP,
    "P": DOWN,
    "K": LEFT,
    "M": RIGHT,
    "G": HOME,
    "O": END,
    "I": PGUP,
    "Q": PGDN,
    "S": DELETE,
    "\x0f": SHIFT_TAB,
}

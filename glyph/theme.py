"""Colour themes and accent colours.

A :class:`Palette` is the resolved set of colours a screen draws with.  It is
built from a base theme, an optional accent override and the user's
background preference.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Dict, List, Optional, Tuple

from .render import Style, mix


@dataclass(frozen=True)
class Theme:
    name: str
    label: str
    kind: str  # "dark" or "extra dark"
    bg: str
    bg_alt: str  # panels, current-word highlight
    border: str
    sub: str  # muted text: upcoming words, labels
    sub_alt: str  # slightly brighter muted text
    text: str  # bright text: correctly typed characters, values
    error: str
    error_extra: str
    accent: str
    accent2: str  # gradient partner for the accent
    good: str


THEMES: Dict[str, Theme] = {
    t.name: t
    for t in [
        Theme("midnight", "midnight", "dark", "#15171c", "#1d2027", "#2b2f39", "#596070", "#7d8494", "#e8eaf0",
              "#ef5f67", "#8e3339", "#f2b25c", "#f07a5a", "#7fd1a4"),
        Theme("graphite", "graphite", "dark", "#1c1c1e", "#252528", "#333338", "#626268", "#8a8a91", "#ececef",
              "#ff6b6b", "#963c3c", "#7dd3c7", "#5fa8f0", "#9be58f"),
        Theme("dusk", "dusk", "dark", "#1b1823", "#24202f", "#332d42", "#655d7a", "#8b83a3", "#ece8f6",
              "#ff6f91", "#93405a", "#c4a1ff", "#ff8fd0", "#8ee0b5"),
        Theme("forest", "forest", "dark", "#141a16", "#1b231e", "#28332b", "#56685b", "#7b8f80", "#e5efe7",
              "#f0686a", "#8a3a3c", "#9ee08a", "#e6d56c", "#9ee08a"),
        Theme("ocean", "ocean", "dark", "#0f1720", "#16212d", "#21303f", "#4d6378", "#7590a8", "#e2edf6",
              "#f2707a", "#8c3e46", "#5fd0f0", "#7d8cff", "#7fe3b5"),
        Theme("rosewood", "rosewood", "dark", "#1c1618", "#261d20", "#372a2e", "#6e5a60", "#957f85", "#f3e8ea",
              "#ff6b6b", "#96393b", "#f59fb5", "#f6c28b", "#a6e3a1"),
        Theme("void", "void", "extra dark", "#000000", "#0d0d0d", "#1c1c1c", "#424242", "#6a6a6a", "#f5f5f5",
              "#ff5555", "#8a2b2b", "#ff8a5c", "#ffd36b", "#7ee787"),
        Theme("obsidian", "obsidian", "extra dark", "#07080b", "#0f1116", "#1a1d25", "#3c4250", "#626a7c", "#eef1f6",
              "#ff6370", "#8b333b", "#6ee7b7", "#60a5fa", "#6ee7b7"),
        Theme("carbon", "carbon", "extra dark", "#050505", "#101010", "#1e1e1e", "#474747", "#6f6f6f", "#fafafa",
              "#ff4d4d", "#872828", "#e8e8e8", "#9c9c9c", "#8bd88b"),
    ]
}

DEFAULT_THEME = "midnight"

# (accent, gradient partner)
ACCENTS: Dict[str, Tuple[str, str]] = {
    "amber": ("#f2b25c", "#f07a5a"),
    "coral": ("#ff7f66", "#ffb36b"),
    "rose": ("#f59fb5", "#c4a1ff"),
    "violet": ("#b69cff", "#6fb6ff"),
    "sky": ("#5fc6f5", "#7d8cff"),
    "teal": ("#5fd6c6", "#5fa8f0"),
    "mint": ("#7fe3b0", "#5fd6c6"),
    "lime": ("#c3e86b", "#7fe3b0"),
    "ivory": ("#f0eadc", "#b8b2a6"),
}
ACCENT_CHOICES: List[str] = ["theme"] + list(ACCENTS)


@dataclass(frozen=True)
class Palette:
    """Resolved colours + ready-made styles for drawing."""

    theme: Theme
    bg: Optional[str]  # None = terminal's own background
    panel: Optional[str]
    border: str
    sub: str
    sub_alt: str
    text: str
    error: str
    error_extra: str
    accent: str
    accent2: str
    good: str
    caret_text: str

    # -- styles -------------------------------------------------------------
    def st(self, fg: Optional[str] = None, bg: Optional[str] = "inherit", **kw) -> Style:
        return Style(fg=fg, bg=self.bg if bg == "inherit" else bg, **kw)

    @property
    def base(self) -> Style:
        return Style(fg=self.text, bg=self.bg)

    def gradient(self, t: float) -> str:
        return mix(self.accent, self.accent2, t) or self.accent


def build_palette(theme_name: str, accent: str = "theme", transparent: bool = False) -> Palette:
    theme = THEMES.get(theme_name) or THEMES[DEFAULT_THEME]
    if accent in ACCENTS:
        acc, acc2 = ACCENTS[accent]
    else:
        acc, acc2 = theme.accent, theme.accent2
    bg = None if transparent else theme.bg
    panel = None if transparent else theme.bg_alt
    return Palette(
        theme=theme,
        bg=bg,
        panel=panel,
        border=theme.border,
        sub=theme.sub,
        sub_alt=theme.sub_alt,
        text=theme.text,
        error=theme.error,
        error_extra=theme.error_extra,
        accent=acc,
        accent2=acc2,
        good=theme.good,
        caret_text=theme.bg,
    )


def theme_names() -> List[str]:
    return list(THEMES)


__all__ = ["THEMES", "ACCENTS", "ACCENT_CHOICES", "DEFAULT_THEME", "Palette", "Theme", "build_palette", "theme_names", "replace"]

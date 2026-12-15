"""Application core: screen stack, navigation, global shortcuts and the main loop."""

from __future__ import annotations

import time
from typing import Callable, List, Optional, Type

from . import keys as K
from .keys import Key
from .render import Canvas, Renderer
from .session import TestSession
from .settings import Settings
from .storage import PBComparison, StatsStore
from .theme import Palette, build_palette
from .ui.base import Cursor, Screen, ease_out
from .ui.menu import MenuScreen, SplashScreen, WelcomeScreen
from .ui.results import ResultsScreen
from .ui.settings_screen import SettingsScreen
from .ui.stats_screen import HelpScreen, StatsScreen
from .ui.typing import TypingScreen
from .ui.widgets import LOGO_HEIGHT, LOGO_WIDTH, draw_logo, fill_background

MIN_WIDTH = 40
MIN_HEIGHT = 12
MIN_SAVE_SECONDS = 1.0
FPS_ACTIVE = 1 / 30
FPS_IDLE = 0.5


class GoodbyeScreen(Screen):
    allow_global_keys = False
    DURATION = 0.45

    def handle(self, key: Key) -> bool:
        self.app.running = False
        return True

    def update(self, now: float) -> None:
        if self.age() >= self.DURATION:
            self.app.running = False

    def animating(self, now: float) -> bool:
        return True

    def draw(self, c: Canvas, p: Palette) -> Cursor:
        fill_background(c, p)
        t = ease_out(self.age() / self.DURATION)
        y = (c.height - LOGO_HEIGHT) // 2 - 1
        if c.width > LOGO_WIDTH + 2 and c.height > LOGO_HEIGHT + 4:
            draw_logo(c, (c.width - LOGO_WIDTH) // 2, y, p, reveal=1.0 - t * 0.999)
        msg = "see you next time"
        c.put((c.width - len(msg)) // 2, y + LOGO_HEIGHT + 1, msg, p.st(p.sub))
        return None


class App:
    def __init__(
        self,
        settings: Settings,
        store: StatsStore,
        clock: Callable[[], float] = time.monotonic,
        color_mode: str = "truecolor",
    ) -> None:
        self.settings = settings
        self.store = store
        self._clock = clock
        self.color_mode = color_mode
        self.stack: List[Screen] = []
        self.running = True
        self.term = None
        self.renderer: Optional[Renderer] = None
        self.size = (80, 24)
        self.session_results: List[float] = []
        self._palette_key = None
        self._palette: Optional[Palette] = None
        self._notice = settings.warning or store.warning
        self._bell_pending = False

    # ------------------------------------------------------------ basics
    def now(self) -> float:
        return self._clock()

    @property
    def palette(self) -> Palette:
        s = self.settings
        key = (s.theme, s.accent, s.background)
        if key != self._palette_key:
            self._palette = build_palette(s.theme, s.accent, s.background == "terminal")
            self._palette_key = key
        assert self._palette is not None
        return self._palette

    @property
    def top(self) -> Screen:
        return self.stack[-1]

    def startup_notice(self) -> str:
        return self._notice or ""

    def bell(self) -> None:
        self._bell_pending = True

    # -------------------------------------------------------- navigation
    def push(self, screen: Screen) -> None:
        if self.stack:
            self.stack[-1].on_cover()
        self.stack.append(screen)
        screen.on_enter()

    def pop(self) -> None:
        if len(self.stack) > 1:
            self.stack.pop()
            self.top.on_resume()

    def replace(self, old: Screen, new: Screen) -> None:
        if old in self.stack:
            self.stack[self.stack.index(old)] = new
        else:
            self.stack.append(new)
        new.on_enter()

    def _truncate_to(self, index: int) -> None:
        del self.stack[index + 1 :]

    def go_menu(self) -> None:
        self._truncate_to(0)
        self.top.on_resume()

    def _open(self, cls: Type[Screen]) -> None:
        for i, scr in enumerate(self.stack):
            if isinstance(scr, cls):
                if i != len(self.stack) - 1:
                    self._truncate_to(i)
                    scr.on_resume()
                return
        self.push(cls(self))

    def open_help(self) -> None:
        self._open(HelpScreen)

    def open_settings(self) -> None:
        self._open(SettingsScreen)

    def open_stats(self) -> None:
        self._open(StatsScreen)

    # -------------------------------------------------------------- tests
    def _start(self, screen: TypingScreen, replace_screen: Optional[Screen]) -> None:
        if replace_screen is not None and replace_screen in self.stack:
            idx = self.stack.index(replace_screen)
            self._truncate_to(idx)
            self.stack[idx] = screen
            screen.on_enter()
        else:
            self._truncate_to(0)
            self.push(screen)

    def new_test(self, replace_screen: Optional[Screen] = None) -> None:
        """Start a fresh, randomized test with the current settings."""
        self._start(TypingScreen(self), replace_screen)

    restart_test = new_test

    def retry_test(self, session: TestSession, replace_screen: Optional[Screen] = None) -> None:
        """Replay the exact same words with the same test configuration."""
        self._start(TypingScreen(self, config=session.config, seed=session.seed), replace_screen)

    def finish_test(self, screen: TypingScreen) -> None:
        session = screen.session
        result = session.result
        if result is None:
            return
        s = self.settings
        valid = result.keystrokes > 0 and result.duration >= MIN_SAVE_SECONDS
        note = ""
        if valid and (s.save_history or s.save_pbs):
            pb = self.store.record(result, save_history=s.save_history, track_pbs=s.save_pbs)
            saved = s.save_history
            if self.store.last_error:
                note = self.store.last_error
        else:
            prev = self.store.pb_for(result.pb_key)
            pb = PBComparison(float(prev["wpm"]) if prev else None, False, s.save_pbs)
            saved = False
            if not valid:
                note = "test too short to save"
        self.session_results.append(result.wpm)
        self.replace(screen, ResultsScreen(self, session, pb, saved, note))

    # ---------------------------------------------------- settings / flow
    def save_settings(self) -> None:
        self.settings.save()

    def settings_changed(self, key: Optional[str]) -> None:
        self.save_settings()

    def finish_splash(self) -> None:
        if isinstance(self.top, SplashScreen):
            self.stack.pop()
            if not self.settings.welcomed:
                self.push(WelcomeScreen(self))

    def finish_welcome(self, then_settings: bool = False) -> None:
        self.settings.welcomed = True
        self.save_settings()
        if isinstance(self.top, WelcomeScreen):
            self.stack.pop()
        if then_settings:
            self.open_settings()

    def quit(self) -> None:
        if self.settings.animations and self.renderer is not None and not isinstance(self.top, GoodbyeScreen):
            self.push(GoodbyeScreen(self))
        else:
            self.running = False

    # ------------------------------------------------------------- setup
    def boot(self, start_test: bool = False) -> None:
        self.stack = [MenuScreen(self)]
        if start_test:
            if not self.settings.welcomed:
                self.settings.welcomed = True
                self.save_settings()
            self.new_test()
            return
        if self.settings.animations:
            self.push(SplashScreen(self))
        elif not self.settings.welcomed:
            self.push(WelcomeScreen(self))

    # ------------------------------------------------------------- input
    def too_small(self) -> bool:
        w, h = self.size
        return w < MIN_WIDTH or h < MIN_HEIGHT

    def dispatch(self, key: Key) -> None:
        if key.name == K.CTRL_C:
            if isinstance(self.top, GoodbyeScreen):
                self.running = False
            else:
                self.quit()
            return
        if self.too_small():
            return
        top = self.top
        if top.handle(key):
            return
        if not top.allow_global_keys:
            return
        if key.is_char and key.char in "1234":
            {"1": self.open_help, "2": self.open_settings, "3": self.open_stats, "4": self.new_test}[key.char]()

    # ------------------------------------------------------------- frame
    def update(self) -> None:
        now = self.now()
        if self.too_small():
            top = self.top
            if isinstance(top, TypingScreen):
                top.session.pause()
            return
        self.top.update(now)

    def frame(self) -> "tuple[Canvas, Cursor]":
        """Render the top screen into a new canvas."""
        w, h = self.size
        p = self.palette
        c = Canvas(w, h, base=p.base)
        if self.too_small():
            fill_background(c, p)
            lines = ["terminal too small", f"glyph needs at least {MIN_WIDTH}×{MIN_HEIGHT}", f"currently {w}×{h}"]
            y = max(0, h // 2 - 1)
            for i, line in enumerate(lines):
                c.put(max(0, (w - len(line)) // 2), y + i, line, p.st(p.accent if i == 0 else p.sub, bold=i == 0))
            return c, None
        cursor = self.top.draw(c, p)
        return c, cursor

    def wants_fast_frames(self) -> bool:
        return self.top.animating(self.now())

    # -------------------------------------------------------------- loop
    def run(self, terminal) -> None:
        self.term = terminal
        self.renderer = Renderer(terminal.write, self.color_mode)
        self.size = terminal.size()
        cursor_shapes = {"bar": "\x1b[5 q"}
        while self.running:
            timeout = FPS_ACTIVE if self.wants_fast_frames() else FPS_IDLE
            keys = terminal.read_keys(timeout)
            if terminal.poll_resize():
                self.size = terminal.size()
                self.renderer.invalidate()
            for key in keys:
                self.dispatch(key)
                if not self.running:
                    break
            if not self.running:
                break
            self.update()
            if not self.running:
                break
            canvas, cursor = self.frame()
            self.renderer.present(canvas, cursor, cursor_shapes.get(self.settings.caret, ""))
            if self._bell_pending:
                terminal.bell()
                self._bell_pending = False
            terminal.flush()

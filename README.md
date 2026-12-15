# glyph

A minimalist typing test for the terminal. You get a clean, quiet place to type: muted upcoming
words, bright correct letters, red mistakes, a block caret and live stats. When the test ends, a
results screen shows your numbers and how you're progressing.

```
 ◆ glyph                                                time 30 · english 1k · normal

           27
           to pose dog water write complete ha▌ science front company one base be
           island state wear led fast total how saw were paper never me seem hour
           cry an warm guide mountain through keep come character set yard fast

           ━━━━━━━━━──────────────────────────────────────────────────────────────

     wpm 131   raw 147   lpm 657   lps 10.9   acc 91%   err 3   chars 31/3   time 3.1s

    tab+enter restart   esc menu   ctrl+p pause   1 help   2 settings   3 stats
```

- **No dependencies.** It uses only the Python standard library: raw terminal input, a
  double-buffered truecolor renderer, and no curses.
- **Runs on macOS, Linux and Windows 10+.** It needs Python 3.8 or newer.
- **Accurate stats.** WPM, raw WPM, LPM, LPS, accuracy, errors, consistency, and
  correct/incorrect/extra/missed characters.
- **Local history.** Personal bests, lifetime totals and a progress graph are saved on your machine.
- **Configurable.** 9 themes (dark and extra-dark), 9 accent colors, caret styles, layout density,
  error behavior and stats visibility.

---

## Install & run

You need Python 3.8+. Check with `python3 --version`.

**Quick install (macOS / Linux):**

```bash
curl -fsSL https://raw.githubusercontent.com/fkteo/glyph/main/install.sh | sh
```

This downloads the latest release into `~/.local/bin/glyph`. Then run `glyph`.

**Quick install (Windows PowerShell):**

```powershell
iwr https://github.com/fkteo/glyph/releases/latest/download/glyph.pyz -OutFile glyph.pyz; py glyph.pyz
```

**Or install with pipx straight from GitHub:**

```bash
pipx install git+https://github.com/fkteo/glyph.git
```

**Run from the source folder (nothing to install):**

```bash
python3 -m glyph
```

**Install the `glyph` command** (pipx keeps it isolated):

```bash
pipx install .
```

```bash
glyph
```

Plain pip also works: `python3 -m pip install --user .`

**Single-file executable** (see [Building a standalone executable](#building-a-standalone-executable)):

```bash
python3 tools/build_pyz.py
```

```bash
./dist/glyph.pyz
```

### Command-line options

| Option | What it does |
| --- | --- |
| `-t, --time {15,30,60,120}` | start a timed test right away |
| `-w, --words {10,25,50,100}` | start a word-count test right away |
| `-f, --free` | start an untimed practice run |
| `-d, --difficulty {easy,normal,hard}` | word difficulty |
| `-p, --pool {common,english,extended,code}` | word pool |
| `--theme NAME` | color theme |
| `--no-animations` | turn animations off for this run only |
| `--paths` | print where settings and statistics are stored |
| `--reset-settings` | restore default settings |
| `-V, --version` | print the version |

Mode, difficulty, pool and theme flags also become your new defaults.

---

## Keyboard shortcuts

| Key | Action |
| --- | --- |
| **Tab**, then **Enter** | restart with fresh random words |
| **Esc** | back; during a test, abandon it and return to the menu |
| **Ctrl+C** | quit (the terminal is always restored) |
| **1** | help |
| **2** | settings |
| **3** | statistics |
| **4** / **Ctrl+R** | start a new test (quick restart) |

**While typing**

| Key | Action |
| --- | --- |
| letters, **Space** | type; Space moves to the next word (a Space at the start of a word does nothing) |
| **Backspace** | delete a letter; at the start of a word it goes back into the previous word, but only if that word was mistyped |
| **Ctrl+W**, **Alt/Option+Backspace**, **Ctrl+Backspace** | delete the whole word |
| **Ctrl+P** | pause or resume. Any key resumes, and that key is not typed. |
| **Enter** | finish a free-practice run |

Digits never appear in tests, so **1–4** always work as shortcuts. Using one during a test
pauses it, and you pick up where you left off when you come back. If you change a test setting
(mode, length, pool or difficulty) in the meantime, you get a fresh test instead.

**Results screen:** **r** retries the exact same words, **n**/**Enter**/**Tab+Enter** starts a
new test, **s** opens settings, **Esc**/**m** goes to the menu. Keys are ignored for 0.6 s after
a test ends, so the last few keys you type don't trigger anything.

**Menus:** **↑/↓** (or **j/k**) move, **←/→** (or **h/l**) change a value, **Enter**/**Space** select.

---

## How the statistics are calculated

`minutes = elapsed seconds / 60`. The clock starts on your first keystroke.

| Stat | Formula |
| --- | --- |
| **WPM** | correct characters ÷ 5 ÷ minutes |
| **Raw WPM** | typed characters (all keystrokes) ÷ 5 ÷ minutes |
| **LPM** | correct characters ÷ minutes |
| **LPS** | correct characters ÷ seconds |
| **Accuracy** | correct keystrokes ÷ all keystrokes × 100 |
| **Errors** | every wrong keystroke, including ones you later corrected |
| **Correct / incorrect characters** | letters right or wrong in the text as you left it |
| **Extra / missed** | letters typed past the end of a word, or skipped by pressing Space early |
| **Consistency** | 100 × (1 − coefficient of variation of your per-second raw speed) |

"Correct characters" includes the Space after each fully correct word, as most typing tests do.
A Space counts as a correct keystroke when it comes right after the last letter of a word.
Every formula returns 0 for zero elapsed time, so nothing ever divides by zero. Live figures use
a minimum 0.5 s window, so your first keystroke doesn't show 600 WPM.

---

## Settings

Open them with **2**. Changes apply immediately and are saved straight away.

| Section | Setting | Values |
| --- | --- | --- |
| test | test mode | `time`, `words`, `free` |
| | default duration | `15`, `30`, `60`, `120` s |
| | default word count | `10`, `25`, `50`, `100` |
| | word difficulty | `easy` (≤5 letters), `normal`, `hard` (≥6 letters, rarer words) |
| | word pool | `common` (200), `english` (1k), `extended` (2.4k), `code` (developer terms) |
| appearance | theme | dark: `midnight`, `graphite`, `dusk`, `forest`, `ocean`, `rosewood`; extra dark: `void`, `obsidian`, `carbon` |
| | accent color | `theme`, `amber`, `coral`, `rose`, `violet`, `sky`, `teal`, `mint`, `lime`, `ivory` |
| | background | `theme` (painted), `terminal` (keeps a transparent or custom terminal background) |
| | colored feedback | on/off (off = neutral, "blind" typing) |
| | caret style | `block`, `underline`, `bar` (your terminal's native cursor) |
| | animations | on/off (splash, caret blink, count-up results, eased stats) |
| | layout density | `spacious`, `compact` |
| | text width | `narrow`, `normal`, `wide` |
| behavior | stop on word error | Space won't advance until the word is right |
| | stop on letter error | wrong letters are rejected (still counted as errors) |
| | allow backspace | on/off |
| | highlight errors | tint wrong letters and underline mistyped words |
| | sound effects | terminal bell on a wrong keystroke |
| | live statistics | show or hide the stats bar |
| statistics | show wpm / show lpm & lps / show accuracy | choose which live stats appear |
| | save history | store finished tests and lifetime totals |
| | save personal bests | track and celebrate personal bests |

### Where data is stored

| OS | Folder |
| --- | --- |
| macOS / Linux | `$XDG_CONFIG_HOME/glyph`, by default `~/.config/glyph` |
| Windows | `%APPDATA%\glyph` |

Set `GLYPH_HOME` to use a different folder. Run `glyph --paths` to print the exact locations.

- `config.json`: your settings. See [`config.example.json`](config.example.json) for every
  key with its default. Invalid values are ignored and fall back to defaults.
- `stats.json`: lifetime totals, personal bests (per mode, length, pool and difficulty) and
  the last 1000 results.

Files are written atomically. If a file is corrupt, glyph moves it aside as
`*.corrupt-<timestamp>` and starts fresh instead of crashing. If glyph ever crashes, it restores
your terminal and writes the traceback to `crash.log` in the same folder.

Environment variables:

- `GLYPH_HOME`: data folder.
- `GLYPH_COLOR=truecolor|256|16`: forces a color depth. glyph detects it from `COLORTERM`,
  `TERM` and `TERM_PROGRAM`, and falls back to the 256-color palette on terminals without
  24-bit color, such as macOS Terminal.app.

---

## Building a standalone executable

**Zipapp (recommended, no tools needed):**

```bash
python3 tools/build_pyz.py
```

This creates `dist/glyph.pyz`, a single ~60 KiB file that runs anywhere Python 3.8+ is
installed: `./dist/glyph.pyz` on macOS/Linux, or `py dist\glyph.pyz` on Windows.

**Native binary with PyInstaller** (bundles Python itself; build on each target OS):

```bash
python3 -m pip install pyinstaller
```

```bash
pyinstaller --onefile --name glyph glyph/__main__.py
```

The binary ends up at `dist/glyph` (`dist\glyph.exe` on Windows).

---

## Project structure

```
glyph/
├── __main__.py          CLI entry point, crash handling, farewell line
├── app.py               main loop, screen stack and navigation, global shortcuts
├── terminal.py          raw mode (termios / Windows console), key reading, resize
├── keys.py              Key events and the escape-sequence parser
├── render.py            Canvas + diffing renderer, truecolor → 256 → 16 color fallback
├── theme.py             themes, accents, resolved palettes
├── engine.py            typing engine: pure state machine for one test
├── stats.py             statistics formulas (pure functions)
├── timer.py             pausable monotonic stopwatch
├── session.py           one test run: engine + timer + word stream + per-second samples
├── settings.py          settings schema, validation and persistence
├── storage.py           paths, atomic JSON, history / totals / personal bests
├── words/
│   ├── data.py          built-in dictionaries (~2,400 English words + developer terms)
│   └── generator.py     seeded, frequency-weighted, non-repeating word stream
└── ui/
    ├── base.py          Screen base class, scrolling, easing
    ├── widgets.py       logo, big digits, header/footer, braille charts, progress bar
    ├── typing.py        the typing test screen
    ├── results.py       the results screen
    ├── menu.py          main menu, first-launch welcome, startup splash
    ├── settings_screen.py
    └── stats_screen.py  statistics dashboard and help screen
tests/                   unit, headless-app and real-pty end-to-end tests
tools/                   snapshot renderer (HTML previews) and zipapp builder
```

The UI is immediate-mode. Every frame, the active screen draws the whole canvas, and the renderer
sends only the cells that changed to the terminal. This keeps resizing trivial and frames under
1 ms. The engine, stats, timer, word generator and storage have no terminal code, so they're
fully unit-tested.

## Running the tests

```bash
python3 -m unittest discover -s tests -t .
```

The suite covers the engine rules, stat formulas, the key parser and the renderer. It also drives
the real app headlessly through every screen at many terminal sizes, including random-key fuzzing.
On macOS and Linux it runs the actual program in a pseudo-terminal and checks the screen through
a small VT emulator, the saved files, and that the terminal settings are restored exactly.

To render every screen into an HTML page for visual review:

```bash
python3 tools/snapshot.py
```

## Troubleshooting

- **Colors look off:** your terminal may not support 24-bit color. Try
  `GLYPH_COLOR=256 python3 -m glyph`, or pick an extra-dark theme.
- **Boxes or blocks show as "?":** use a font with Unicode box-drawing and braille characters.
  Most modern monospace fonts have them: SF Mono, Menlo, JetBrains Mono, Cascadia, Fira Code.
- **Windows:** use Windows Terminal or the Windows 10+ console. Ctrl+Backspace deletes a word.
- **Backspace deletes whole words:** your terminal sends `^H` for Backspace. glyph reads the
  terminal's erase setting to handle this, so check `stty erase` if it still happens.

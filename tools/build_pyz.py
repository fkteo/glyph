"""Build a single-file executable zipapp: ``dist/glyph.pyz``.

    python3 tools/build_pyz.py
    ./dist/glyph.pyz          # macOS / Linux (needs python3 on PATH)
    py dist\\glyph.pyz         # Windows

The archive bundles the whole app (it has no dependencies) and runs on any
machine with Python 3.8+.
"""

from __future__ import annotations

import shutil
import stat
import tempfile
import zipapp
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    target = dist / "glyph.pyz"
    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp) / "app"
        shutil.copytree(ROOT / "glyph", staging / "glyph", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        zipapp.create_archive(
            staging,
            target=target,
            interpreter="/usr/bin/env python3",
            main="glyph.__main__:main",
            compressed=True,
        )
    target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"built {target} ({target.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()

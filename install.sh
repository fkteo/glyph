#!/bin/sh
# glyph installer: downloads the latest single-file release into ~/.local/bin
#   curl -fsSL https://raw.githubusercontent.com/fkteo/glyph/main/install.sh | sh
set -eu

REPO="${GLYPH_REPO:-fkteo/glyph}"
BIN_DIR="${GLYPH_BIN_DIR:-$HOME/.local/bin}"
URL="https://github.com/$REPO/releases/latest/download/glyph.pyz"

if ! command -v python3 >/dev/null 2>&1; then
    echo "glyph needs Python 3.8+ — install python3 first." >&2
    exit 1
fi
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))'; then
    echo "glyph needs Python 3.8 or newer (found $(python3 --version))." >&2
    exit 1
fi

mkdir -p "$BIN_DIR"
echo "downloading glyph from $URL"
if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$URL" -o "$BIN_DIR/glyph"
else
    wget -qO "$BIN_DIR/glyph" "$URL"
fi
chmod +x "$BIN_DIR/glyph"

echo "installed: $BIN_DIR/glyph"
case ":$PATH:" in
    *":$BIN_DIR:"*) echo "run it with: glyph" ;;
    *)
        echo "add it to your PATH, then run 'glyph':"
        echo "  echo 'export PATH=\"$BIN_DIR:\$PATH\"' >> ~/.zshrc   # or ~/.bashrc"
        ;;
esac

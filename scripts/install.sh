#!/usr/bin/env bash
# Install pdf2md (CLI + GUI) into a project-local Python 3.13 virtualenv.
#
#   ./scripts/install.sh
#
# - creates .venv with uv (installing uv to ~/.local/bin if missing)
# - installs this package in editable mode with the optional GUI extras
# - symlinks pdf2md / pdf2md-gui into ~/.local/bin
# - installs a .desktop entry into ~/.local/share/applications
#
# Nothing is downloaded except the Python packages (~1.7 GB with Paddle and
# PySide6). Model weights are fetched on first use (a few MB for "fast").
set -euo pipefail

HERE="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
cd "$HERE"

if ! command -v uv >/dev/null 2>&1; then
  echo "==> uv not found, installing to ~/.local/bin"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

if [ ! -x .venv/bin/python ]; then
  echo "==> creating Python 3.13 virtualenv in .venv"
  uv venv --python 3.13 .venv
fi

echo "==> installing pdf2md + GUI extras (editable)"
uv pip install --python .venv/bin/python -e ".[gui]"

BIN_DIR="$HOME/.local/bin"
mkdir -p "$BIN_DIR"
ln -sf "$HERE/.venv/bin/pdf2md" "$BIN_DIR/pdf2md"
ln -sf "$HERE/.venv/bin/pdf2md-gui" "$BIN_DIR/pdf2md-gui"
echo "==> symlinked $BIN_DIR/pdf2md and $BIN_DIR/pdf2md-gui"

APPS="$HOME/.local/share/applications"
mkdir -p "$APPS"
sed "s|@EXEC@|$HERE/.venv/bin/pdf2md-gui %f|" assets/pdf2md-gui.desktop.in > "$APPS/pdf2md-gui.desktop"
echo "==> installed desktop entry $APPS/pdf2md-gui.desktop"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "NOTE: $BIN_DIR is not on your PATH; add it or call $HERE/.venv/bin/pdf2md" ;;
esac

echo
echo "Done. Try:"
echo "  pdf2md samples/demo_scan.pdf"
echo "  pdf2md-gui"

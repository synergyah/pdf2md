#!/usr/bin/env bash
# Build a self-contained AppImage of pdf2md (CLI + GUI).
#
# Bundles: relocatable CPython 3.13 (from uv), paddlepaddle, paddleocr,
# paddlex[ocr], pyside6-essentials, pypdfium2 and pdf2md itself.
# Model weights are NOT bundled — the app downloads them on demand (Models
# panel / --download-only), after which it works fully offline.
#
#   ./scripts/build_appimage.sh
#
# Output: release/pdf2md-<version>-x86_64.AppImage
set -euo pipefail

HERE="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"

VERSION=$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml | head -1)
[ -n "$VERSION" ] || { echo "cannot read version from pyproject.toml" >&2; exit 1; }
echo "==> building pdf2md $VERSION AppImage"

BUILD="$HERE/build"
APPDIR="$BUILD/pdf2md.AppDir"
OUT="$HERE/release"
mkdir -p "$OUT"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" \
         "$APPDIR/usr/share/icons/hicolor/256x256/apps"

# --- 0) appimagetool (cached in build/) -----------------------------------
TOOL="$BUILD/appimagetool-x86_64.AppImage"
if [ ! -x "$TOOL" ]; then
  echo "==> fetching appimagetool 1.9.1"
  curl -sL -o "$TOOL" \
    https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi

# --- 1) relocatable CPython from uv ---------------------------------------
PY_ROOT=$("$HERE/.venv/bin/python" -c "import sys; print(sys.base_prefix)")
echo "==> copying Python from $PY_ROOT"
cp -a "$PY_ROOT" "$APPDIR/usr/python"
PYVER=$("$APPDIR/usr/python/bin/python3.13" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
SP="$APPDIR/usr/python/lib/python${PYVER}/site-packages"

# --- 2) dependencies + pdf2md (non-editable) ------------------------------
echo "==> copying site-packages from .venv"
cp -a "$HERE/.venv/lib/python${PYVER}/site-packages/." "$SP/"
# drop the editable-install hook and old metadata; install the real wheel instead
rm -rf "$SP"/__editable__* "$SP"/pdf2md-*.dist-info "$SP"/pdf2md
rm -rf "$SP"/__pycache__ 2>/dev/null || true

echo "==> building wheel and installing it into the AppDir"
uv build --wheel --out-dir "$BUILD/dist" "$HERE" >/dev/null
"$HERE/.venv/bin/python" - "$BUILD/dist" "$SP" "$VERSION" <<'PY'
import glob, sys, zipfile
dist, sp, ver = sys.argv[1], sys.argv[2], sys.argv[3]
whl = glob.glob(f"{dist}/pdf2md-{ver}-*.whl")
assert len(whl) == 1, whl
zipfile.ZipFile(whl[0]).extractall(sp)
print("   extracted", whl[0])
PY

# --- 3) launchers, AppRun, desktop file, icon -----------------------------
cat > "$APPDIR/usr/bin/pdf2md" <<'EOF'
#!/bin/sh
HERE="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
export PYTHONHOME="$HERE/usr/python" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
exec "$HERE/usr/python/bin/python3.13" -m pdf2md "$@"
EOF
cat > "$APPDIR/usr/bin/pdf2md-gui" <<'EOF'
#!/bin/sh
HERE="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
export PYTHONHOME="$HERE/usr/python" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
PX="$HERE/usr/python/lib/python3.13/site-packages/PySide6/Qt/plugins"
export QT_PLUGIN_PATH="$PX" QT_QPA_PLATFORM_PLUGIN_PATH="$PX/platforms"
exec "$HERE/usr/python/bin/python3.13" -m pdf2md.gui "$@"
EOF
chmod +x "$APPDIR/usr/bin/pdf2md" "$APPDIR/usr/bin/pdf2md-gui"

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
# pdf2md AppRun:
#   no arguments        -> GUI
#   --gui [args...]     -> GUI with arguments
#   anything else       -> CLI (pdf2md --help, pdf2md file.pdf, ...)
HERE="${APPDIR:-$(cd "$(dirname "$(readlink -f "$0")")" && pwd)}"
export PYTHONHOME="$HERE/usr/python"
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1
export PATH="$HERE/usr/bin:$PATH"
PX="$HERE/usr/python/lib/python3.13/site-packages/PySide6/Qt/plugins"
export QT_PLUGIN_PATH="$PX"
export QT_QPA_PLATFORM_PLUGIN_PATH="$PX/platforms"

if [ "$#" -eq 0 ]; then
  exec "$HERE/usr/python/bin/python3.13" -m pdf2md.gui
fi
case "$1" in
  --gui)
    shift
    exec "$HERE/usr/python/bin/python3.13" -m pdf2md.gui "$@"
    ;;
  *)
    exec "$HERE/usr/python/bin/python3.13" -m pdf2md "$@"
    ;;
esac
EOF
chmod +x "$APPDIR/AppRun"

cat > "$APPDIR/pdf2md.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=pdf2md (PDF to Markdown)
Comment=Convert scanned PDFs to Markdown locally (PaddleOCR PP-StructureV3)
Exec=pdf2md-gui %F
Icon=pdf2md
Terminal=false
Categories=Office;Graphics;
MimeType=application/pdf;
EOF
cp "$APPDIR/pdf2md.desktop" "$APPDIR/usr/share/applications/pdf2md.desktop"
cp "$HERE/assets/pdf2md.png" "$APPDIR/pdf2md.png"
cp "$HERE/assets/pdf2md.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/pdf2md.png"

# --- 4) pack ---------------------------------------------------------------
echo "==> packaging AppImage"
export ARCH=x86_64
export APPIMAGE_EXTRACT_AND_RUN="${APPIMAGE_EXTRACT_AND_RUN:-1}"
"$TOOL" --no-appstream -n "$APPDIR" "$OUT/pdf2md-${VERSION}-x86_64.AppImage"
ls -lh "$OUT/pdf2md-${VERSION}-x86_64.AppImage"

# pdf2md

**Turn scanned PDFs into Markdown locally** — layout detection, OCR text,
tables, formula/notation blocks, images — using
[PaddleOCR PP-StructureV3](https://www.paddleocr.ai/main/en/version3.x/algorithm/PP-StructureV3/PP-StructureV3.html).
Ships a command-line tool and a small PySide6 desktop GUI. No cloud, no API
keys, everything runs on your machine (CPU is fine; a GPU is optional).

![pdf2md-gui screenshot](docs/screenshot.png)

## Features

- Scanned / image-only PDFs → one **Markdown** file plus extracted images
- Layout-aware: headings, paragraphs, tables, figures, headers/footers removed
- **Fast** by default (≈18 MB of models for English); **Balanced** adds table recognition
  (≈680 MB, one-time download); **Full** adds server-grade models, formulas,
  stamps, orientation and region detection (≈1.9 GB)
- **No silent downloads**: the GUI has a Models panel where you pick what to
  fetch (with sizes, source and license shown); the CLI refuses to convert
  until the needed models are present and prints the exact command to get them
- **112 language codes / 10 scripts** (English default, `--lang en`);
  13 recognition models of 8–17 MB each — only the chosen language's model is
  downloaded. Codes or English names accepted (`--lang English`), full list via
  `pdf2md --list-langs`
- Page selection (`--pages 1-3,7`), DPI control, per-page Markdown/JSON output
- GUI with drag & drop, live progress, cancel, "Open .md" — conversion runs in
  a child process, so a crash can never take the window down
- Models live in `~/.paddlex/official_models` (override with PaddleX's
  `PADDLE_PDX_CACHE_HOME`); copy them in from another machine for offline use

## Download (GitHub Releases)

> **Linux x86_64 only.** The AppImage is a Linux binary (glibc ≥ 2.34) and
> cannot be run directly on Windows or macOS. On Windows, run it inside
> **WSL2 (Ubuntu)** — see [Running on Windows (WSL2)](#running-on-windows-wsl2).

Each release ships:

- **`pdf2md-<version>-x86_64.AppImage`** (~451 MB) — self-contained CLI + GUI:
  CPython 3.13, PaddlePaddle, PaddleOCR, PaddleX, pypdfium2 and PySide6 are
  bundled. Model weights are **not** bundled — pick them in the GUI Models
  panel (or `--download-only`) once, after which the app is fully offline.
- **`SHA256SUMS`** — checksum of the release assets.

Source code is not duplicated as a release asset: GitHub attaches the
**Source code (zip/tar.gz)** archives for the `v<version>` tag automatically
(or clone the repository and run `./scripts/install.sh`).

```bash
chmod +x pdf2md-0.4.1-x86_64.AppImage
./pdf2md-0.4.1-x86_64.AppImage                 # GUI
./pdf2md-0.4.1-x86_64.AppImage --gui file.pdf  # GUI with arguments
./pdf2md-0.4.1-x86_64.AppImage --help          # CLI (any argument -> CLI)
./pdf2md-0.4.1-x86_64.AppImage --list-langs
```

- Linux x86_64, glibc ≥ 2.34 — the AppImage runs on Linux only (on Windows use
  WSL2, below; macOS is not supported). If FUSE is unavailable
  (`./…AppImage` fails to mount), run it with `APPIMAGE_EXTRACT_AND_RUN=1`.
- The AppImage uses the same model cache as a pip install
  (`~/.paddlex/official_models`), so models downloaded once are shared.
  Deleting the AppImage does **not** delete them — see
  [Removing the AppImage and models](#removing-the-appimage-and-models).
- First use: open the GUI → Models panel → **Download** `fast` (~18 MB) →
  convert.

### Running on Windows (WSL2)

The AppImage is a Linux binary; on Windows run it inside **WSL2** with Ubuntu
(Windows 10 2004+ or Windows 11, x86_64). One-time setup, in PowerShell
(admin):

```powershell
wsl --install -d Ubuntu
```

Then in the **Ubuntu** terminal (WSL):

```bash
sudo apt update && sudo apt install -y ca-certificates curl
mkdir -p ~/pdf2md && cd ~/pdf2md
curl -LO https://github.com/synergyah/pdf2md/releases/download/v0.4.1/pdf2md-0.4.1-x86_64.AppImage
curl -LO https://github.com/synergyah/pdf2md/releases/download/v0.4.1/SHA256SUMS
sha256sum -c SHA256SUMS
chmod +x pdf2md-0.4.1-x86_64.AppImage
./pdf2md-0.4.1-x86_64.AppImage --version          # -> pdf2md 0.4.1
./pdf2md-0.4.1-x86_64.AppImage scanned.pdf -o out
```

- **FUSE error** (`dlopen(): error loading libfuse.so.2`): either
  `sudo apt install -y libfuse2`, or run without FUSE:
  `APPIMAGE_EXTRACT_AND_RUN=1 ./pdf2md-0.4.1-x86_64.AppImage ...` (works on
  every WSL2 setup).
- **GUI**: `./pdf2md-0.4.1-x86_64.AppImage` opens the window through **WSLg**
  on Windows 11 (built in). On Windows 10 use an X server (e.g. VcXsrv) and
  set `DISPLAY`; the CLI works without any of this.
- **Files**: put the PDF in the WSL filesystem (`~/pdf2md`, shown in Explorer
  as `\\wsl$\Ubuntu\home\<user>\pdf2md`) for speed, or use a Windows folder
  via `/mnt/c/Users/<you>/...` (slower, but directly visible in Explorer).
  Output `<name>.md` + `imgs/` is written next to the PDF.
- **Models** stay inside WSL in `~/.paddlex/official_models`; deleting the
  AppImage does not remove them — see
  [Removing the AppImage and models](#removing-the-appimage-and-models).

## Install

Requirements: Linux with Python 3.10–3.13 (or use the AppImage above, which
needs none). `uv` is used to fetch Python 3.13 if the system has none.

```bash
git clone https://github.com/synergyah/pdf2md.git pdf2md && cd pdf2md
./scripts/install.sh
```

The script creates `.venv`, installs the package (`pip install -e ".[gui]"`),
symlinks `pdf2md` / `pdf2md-gui` into `~/.local/bin` and adds a desktop entry.

Manual install:

```bash
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -e ".[gui]"   # or just "." for CLI only
.venv/bin/pdf2md --help
```

Models are not bundled and nothing is downloaded until you ask for it:

```bash
pdf2md --download-only --profile fast   # ~18 MB, required for the default profile
```

Model cache: `~/.paddlex/official_models` (or `$PADDLE_PDX_CACHE_HOME/official_models`).

## Usage

### CLI

```bash
pdf2md --list-langs                         # all 112 languages, models and sizes
pdf2md --download-only --profile fast       # fetch the default (English) models (~18 MB) once
pdf2md scanned.pdf                          # → scanned_md/scanned.md + imgs/
pdf2md scanned.pdf -o out --dpi 300         # higher resolution for small print
pdf2md scanned.pdf --pages 1-3,7 --json     # page subset, per-page JSON
pdf2md scanned.pdf --lang de                       # code…
pdf2md scanned.pdf --lang "Serbian (Cyrillic)"     # …or English name
pdf2md --download-only --profile balanced --lang en   # fetch models for another profile/lang
pdf2md scanned.pdf --offline                # never touch the network (fail if models missing)
```

If a required model is missing the CLI exits with code 3, lists the models and
their sizes and prints the `--download-only` command to fetch them; pass
`--allow-download` if you want the old behaviour (PaddleX downloads during the
run).

| Option | Description |
|---|---|
| `-o, --out DIR` | output directory (default: `<pdf_dir>/<stem>_md`) |
| `--profile fast\|balanced\|full` | model preset (default `fast`) |
| `--lang X` | document language code or English name, default `en` (see table below) |
| `--list-langs [PATTERN]` | print supported languages (code, name, group, model, size) and exit |
| `--dpi N` | PDF render resolution, default 200 (300 for small print) |
| `--pages SPEC` | 1-based page selection, e.g. `1-3,7` or `5-` |
| `--table/--no-table`, `--formula`, `--chart`, `--seal`, `--region`, `--orient`, `--unwarp`, `--textline-orient` | enable/disable individual modules (override the profile) |
| `--layout-model`, `--det-model`, `--rec-model` | override model names |
| `--device cpu\|gpu:0` | inference device (default `cpu`) |
| `--mkldnn/--no-mkldnn`, `--cpu-threads N` | CPU tuning |
| `--page-md`, `--json`, `--page-markers` | extra outputs / page separators |
| `--events` | machine-readable `@@EV {...}` lines on stderr (used by the GUI) |
| `--download-only` | download/initialise the models needed by the selected profile + lang, then exit |
| `--offline` | never touch the network; fail (exit 3) if a required model is missing |
| `--allow-download` | let PaddleX fetch missing models automatically during conversion |
| `--quiet`, `--version`, `-h/--help` | |

Output layout:

```
<stem>_md/
├── <stem>.md            # the whole document as one Markdown file
├── imgs/                # figures and tables referenced by the Markdown
├── pages/page_0001.md   # only with --page-md
└── json/page_0001.json  # only with --json (boxes, OCR lines, tables)
```

### GUI

```bash
pdf2md-gui                 # empty window
pdf2md-gui scanned.pdf     # window with a file preselected
```

- **Drop zone**: drag a PDF in (native Wayland drag & drop) or click to pick
  one; shows name, page count and size, plus the output path
- **Language** — searchable dropdown with all 110 languages (`English (en)`
  default; type to filter: `german`, `serb`, `ar`…); **Resolution**;
  **Pages** — persisted in `~/.config/pdf2md/gui.json`
- **Models panel** — one row per profile, computed for the selected language
  (`fast 3 models · 18 MB` for English, `… · 27 MB` for Chinese, `balanced 9 …`,
  `full 12 … · 1.9 GB`) with
  `✓ downloaded` / `not downloaded` / `partial (n/m)` and a **Download** button
  per row; shows the model folder and an **Open folder** button (drop model
  folders there to use them offline). Nothing is downloaded automatically.
- On **Convert** (or when ticking Balanced) the app checks the needed models:
  if any are missing it asks once — listing the models, size, source
  (HuggingFace PaddlePaddle/*) and license (Apache-2.0) — downloads only on
  Yes, then continues the conversion. No keeps everything untouched.
- **Balanced checkbox** — tables as Markdown (uses the pre-downloaded balanced
  models; triggers the same consent dialog if missing)
- After a download: `Models for 'fast' are ready — works offline now ✓`
- **Convert / Cancel**, progress bar (`Page 3/24 — 2.1 s`), live log
- **Open .md** / **Open folder** when done

Test hooks (no clicking): `pdf2md-gui --help` lists `--auto-file`,
`--auto-start`, `--auto-balanced`, `--auto-answer yes|no`,
`--auto-download PROFILE`, `--auto-cancel-after MS`, `--screenshot out.png`,
`--quit-on-done`.

## Profiles and model sizes

| Profile | What it adds | Models downloaded | Speed / page\* |
|---|---|---|---|
| `fast` (default) | `PP-DocLayout-S`, mobile OCR, no tables | ~18 MB | 2–4 s |
| `balanced` | `PP-DocLayout-M` + table recognition | ~684 MB | 5–10 s |
| `full` | `PP-DocLayout_plus-L`, server OCR, tables, formulas, seals, orientation, region detection | ~1.9 GB | 20–60 s |
| `full --chart` | chart parsing (`PP-Chart2Table`) | +1.4 GB | slower |

\* A4 @ 200 dpi, 4 CPU cores, `--mkldnn` on. Without Mkldnn it is ~2× slower.

Without table recognition, a table is exported as an image
(`imgs/img_in_table_box_….jpg`); with `balanced` it becomes a real Markdown
table.

## Models & offline use

- The repository ships **no model weights**. The GUI shows what each profile
  needs and downloads only what you click; the CLI requires `--download-only`
  (or explicit `--allow-download`) before converting.
- Cache location: `~/.paddlex/official_models` (or
  `$PADDLE_PDX_CACHE_HOME/official_models`). The GUI shows the effective path.
- Offline machine: copy the model folders from a machine that has them (or
  from a `--download-only` run in a temp `PADDLE_PDX_CACHE_HOME`), then run
  with `--offline` / just use the GUI.
- Once a profile's models are downloaded, conversion needs no network at all:
  the CLI sets `HF_HUB_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`,
  `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True` before importing PaddleOCR
  (verified by converting inside an isolated network namespace, `unshare -rn`).
  After `--download-only` the CLI prints
  `models ready — conversion now works offline (no network needed)`.
- Missing models are detected per profile, language and optional module
  (`table`, `formula`, `chart`, `seal`, `region`, `orient`, `unwarp`,
  `textline_orient`) — you download only the language's recognition model, e.g.
  `en_PP-OCRv5_mobile_rec` for `--lang en` instead of the Latin one.

### Removing the AppImage and models

The AppImage is a single file — deleting it removes the application, but the
model weights are **not** inside it and stay on disk (in the shared PaddleX
cache, also used by a pip install).

Where they are:

- default: `~/.paddlex/official_models`
- if `PADDLE_PDX_CACHE_HOME` is set: `$PADDLE_PDX_CACHE_HOME/official_models`
  (the GUI Models panel shows the effective path on the `Folder:` line)
- sizes: `fast` ≈18 MB, `balanced` ≈684 MB, `full` ≈1.9 GB, `--chart` +1.4 GB;
  check with `du -sh ~/.paddlex/official_models`

Delete all downloaded models:

```bash
rm -rf ~/.paddlex/official_models
# or, with a custom cache:
rm -rf "${PADDLE_PDX_CACHE_HOME:-$HOME/.paddlex}/official_models"
```

(That removes every PaddleX official model in this account's cache, including
ones used by a separately pip-installed PaddleOCR/PaddleX — the next
`pdf2md --download-only` or GUI **Download** fetches them again.)

Delete only one model — remove its folder inside the cache:

```bash
ls ~/.paddlex/official_models                  # see what is there
rm -rf ~/.paddlex/official_models/en_PP-OCRv5_mobile_rec
```

GUI settings live in `~/.config/pdf2md/gui.json` (language, DPI, pages) —
delete that file too for a clean slate. If you installed with
`./scripts/install.sh` (not the AppImage), also remove the symlinks
`~/.local/bin/pdf2md`, `~/.local/bin/pdf2md-gui`, the
`~/.local/share/applications/pdf2md-gui.desktop` entry and the cloned `.venv`.

## Languages

Default is **`en`**. The CLI and GUI accept the language code (`de`), the
English name (`German`) or both (`German (de)`). All supported languages:

```bash
pdf2md --list-langs            # table: code, language, group, rec model, MB
pdf2md --list-langs serb       # filter
```

112 codes are covered by 13 mobile recognition models (8–17 MB each, Apache-2.0);
only the selected language's model is downloaded.

| Group (codes) | Codes | Recognition model |
|---|---|---|
| English | `en` | `en_PP-OCRv5_mobile_rec` 8 MB |
| Chinese (simplified/traditional), Japanese | `ch`, `chinese_cht`, `japan` | `PP-OCRv5_mobile_rec` 17 MB |
| Korean | `korean` | `korean_PP-OCRv5_mobile_rec` 14 MB |
| Latin script (47 codes) | `af az bs ca cs cy da de es et eu fi fr ga gl hr hu id is it ku la lb lt lv mi ms mt nl no oc pi pl pt qu rm ro rs_latin sk sl sq sv sw tl tr uz vi` (+ aliases `french`, `german`) | `latin_PP-OCRv5_mobile_rec` 8 MB |
| East Slavic Cyrillic | `ru`, `be`, `uk` | `eslav_PP-OCRv5_mobile_rec` 8 MB |
| Cyrillic script (30 codes) | `rs_cyrillic bg mn mk kk ky tg tt ba cv abq ady ava che dar inh kbd lbe lez mhr mo os sah tab tyv udm xal bua kaa kv` | `cyrillic_PP-OCRv5_mobile_rec` 8 MB |
| Arabic script | `ar`, `fa`, `ur`, `ug`, `ps`, `sd`, `bal` | `arabic_PP-OCRv5_mobile_rec` 8 MB |
| Devanagari script | `hi`, `mr`, `ne`, `sa`, `bh`, `mai`, `bho`, `mah`, `sck`, `new`, `gom`, `bgc`, `ang` | `devanagari_PP-OCRv5_mobile_rec` 8 MB |
| Greek, Thai, Telugu, Tamil | `el`, `th`, `te`, `ta` | `el_…`, `th_…`, `te_…`, `ta_PP-OCRv5_mobile_rec` 8 MB each |
| Georgian | `ka` | `ka_PP-OCRv3_mobile_rec` 9 MB |

Notes:

- Serbian (Latin) → `latin_PP-OCRv5_mobile_rec`; Serbian (Cyrillic) →
  `cyrillic_PP-OCRv5_mobile_rec` (verified: љ њ ћ ђ џ ј recognised on the
  sample; occasional case slips like `Љ → љ`).
- `--rec-model PP-OCRv5_server_rec` (85 MB, more accurate, 2–3× slower) can be
  forced for any language.
- Unknown codes produce a suggestion (`Did you mean: en?`) and exit with an
  error; `--list-langs` is the authoritative list.

## Licensing

`pdf2md` is licensed under **Apache License 2.0** — see `LICENSE`, `NOTICE`
and `THIRD_PARTY_LICENSES.md`.

Why Apache-2.0:

- Every model we use (PP-StructureV3 layouts, PP-OCRv5, table stack) is
  published by PaddlePaddle under **Apache-2.0** (`license: apache-2.0` on
  HuggingFace), as are PaddleOCR, PaddleX and PaddlePaddle themselves. That
  means the weights **may** legally be redistributed with the app (keep
  notices and `LICENSE`); we simply don't ship them to keep the repo small.
- Apache-2.0 is compatible with all dependencies: BSD-3 (PDFium/pypdfium2,
  NumPy), MIT (Pillow), Apache-2.0 (OpenCV) and LGPL-3.0 (PySide6, used as a
  separately installed, dynamically linked package).
- It adds an explicit patent grant and a trademark clause — useful for an ML
  app and safer than MIT for contributors and downstream users.

Alternatives: MIT would also work (permissive, short, GPL-compatible), but
you would still have to carry Apache-2.0 notices for the Paddle components
and it grants no explicit patent rights. GPL-3.0 is unnecessary and would
discourage commercial use. **Apache-2.0 is the best fit.**

## Development

```bash
.venv/bin/python -m unittest discover -s tests -v    # unit tests (fast)
python samples/make_samples.py                      # regenerate demo PDFs
./scripts/build_appimage.sh                         # → release/pdf2md-<ver>-x86_64.AppImage
```

Project layout:

```
src/pdf2md/
├── cli.py       # CLI: PDF → pages → PP-StructureV3 → Markdown (+ --events)
├── gui.py       # PySide6 window (spawns `python -m pdf2md` worker)
├── models.py    # profiles, language→model map, model cache helpers
assets/ (icon, desktop template), scripts/install.sh, scripts/build_appimage.sh,
tests/, samples/, docs/
```

## Tested (2026-12-24, Linux x86_64)

- `samples/demo_scan.pdf` (A4 raster image: 3 headings, paragraph with
  č ć ž š đ, a table), 200 dpi, `fast` + `--lang rs_latin`: first page 3–4 s,
  text 100% correct, table exported as an image (expected without `--table`).
  With the default `--lang en` the same Serbian text loses diacritics
  (`IZVETAJ`) — pick the language of your document.
- `samples/demo_cirilica_pages.pdf` (2 pages, Cyrillic), `--lang rs_cyrillic`
  → `cyrillic_PP-OCRv5_mobile_rec`: all lines correct including
  `Слова: љ њ ћ ђ џ ј Ђ љ њ Ћ Џ.` (only a case slip: `Љ → љ`). Older models
  were clearly worse: `eslav_PP-OCRv5` dropped/mismapped Serbian letters, and
  `cyrillic_PP-OCRv3` produced Latin homoglyphs (`HacTaBaK`).
- `--pages`, `--json`, `--page-md`, `--page-markers`, image extraction and
  concatenation across pages — verified.
- Language table (2026-12-24): 112 codes → 13 models, every model has a known
  size (unit-tested); `--list-langs [PATTERN]`, `--lang English` /
  `--lang "Serbian (Cyrillic)"` names, `Did you mean:` suggestions; GUI default
  is `English (en)`, searchable combo with 110 languages, Models panel
  recalculates per language (en 18 MB, zh 27 MB); GUI conversion with
  `rs_cyrillic` from config → correct Cyrillic output.
- AppImage v0.4.1 (built 2026-12-25, 451 MB, `scripts/build_appimage.sh`):
  `--version`, `--help`, `--list-langs` OK; CLI conversion from a different cwd
  with `env -i HOME=… PATH=/usr/bin:/bin` → 531 chars, 4.3 s;
  `APPIMAGE_EXTRACT_AND_RUN=1 unshare -rn …AppImage demo_scan.pdf` (netns,
  cached models) → exit 0, 3.6 s; GUI under Wayland from the AppImage
  (`--gui … --auto-start`) → `Done ✓`, `.md` + `imgs/` written; fresh
  `PADDLE_PDX_CACHE_HOME`: exit 3 with nothing downloaded, then
  `--download-only --profile fast` → 18 MB, 23 s, and offline conversion in
  netns works with that cache.
- v0.4.1 offline hardening (2026-12-24): `apply_network_policy()` env switches
  unit-tested (offline vs download mode); `unshare -rn` + cached `en` models →
  conversion exit 0 (3.8 s); cached conversion with blackholed network → OK;
  `--download-only --profile fast` prints the "conversion now works offline"
  line; GUI after a Models-panel download shows `Models for 'fast' are ready —
  works offline now ✓` (new `--auto-download fast` test hook).
- GUI (`pdf2md-gui`) under Sway/Wayland: Models panel shows per-profile status
  and sizes; Convert with missing models → consent dialog; **No** downloads
  nothing (cache stays empty, no output); **Yes** runs `--download-only
  --profile fast` (~18 MB) and then converts (status `Done ✓`, progress 100%,
  Open buttons enabled); balanced tick + No leaves the checkbox unchecked.
- CLI without silent downloads: empty `PADDLE_PDX_CACHE_HOME` → exit 3 with the
  model list, sizes and the exact `--download-only` command, cache untouched;
  `--download-only --profile fast` → 3 models, 18 MB, 17 s;
  `--offline` with models present converts fine; deleting one model and running
  `--allow-download` fetches only that model (8 MB) and converts.
- `paddlepaddle==3.3.x` crashes with oneDNN on Haswell CPUs
  (`ConvertPirAttribute2RuntimeAttribute not support … pir::DoubleAttribute`)
  → pinned to 3.2.2, where Mkldnn works and is ~2× faster.

Not run end-to-end yet: the full `balanced` model download → table Markdown
(≈650 MB), `--formula`, `--seal`, `--chart`, `--orient`, `--unwarp`.

## Limitations

- CPU-only is slow for the `full` profile; `fast` is the right choice for
  scanned books/documents.
- No semantic cleanup of headers/footers — only what the layout model labels.
- Two-column layouts may occasionally be read out of order.
- Handwriting is not supported (printed text only).
- Serbian Cyrillic works with `cyrillic_PP-OCRv5_mobile_rec`; expect
  occasional letter-case slips — proofread.

## Credits

Built on [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) /
[PaddleX](https://github.com/PaddlePaddle/PaddleX) /
[PaddlePaddle](https://github.com/PaddlePaddle/Paddle), with
[pypdfium2](https://github.com/pypdfium2-team/pypdfium2) for PDF rendering and
[Qt for Python](https://doc.qt.io/qtforpython-6/) for the GUI.

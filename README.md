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
- **Fast** by default (≈18 MB of models); **Balanced** adds table recognition
  (≈680 MB, one-time download); **Full** adds server-grade models, formulas,
  stamps, orientation and region detection (≈1.9 GB)
- **No silent downloads**: the GUI has a Models panel where you pick what to
  fetch (with sizes, source and license shown); the CLI refuses to convert
  until the needed models are present and prints the exact command to get them
- Languages: Serbian (Latin & Cyrillic), English, Croatian, Slovenian, German,
  French, Russian, Chinese and every other PaddleOCR language code
- Page selection (`--pages 1-3,7`), DPI control, per-page Markdown/JSON output
- GUI with drag & drop, live progress, cancel, "Open .md" — conversion runs in
  a child process, so a crash can never take the window down
- Models live in `~/.paddlex/official_models` (override with PaddleX's
  `PADDLE_PDX_CACHE_HOME`); copy them in from another machine for offline use

## Install

Requirements: Linux with Python 3.10–3.13. `uv` is used to fetch Python 3.13
if the system has none.

```bash
git clone <your-repo-url> pdf2md && cd pdf2md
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
pdf2md --download-only --profile fast       # fetch the default models (~18 MB) once
pdf2md scanned.pdf                          # → scanned_md/scanned.md + imgs/
pdf2md scanned.pdf -o out --dpi 300         # higher resolution for small print
pdf2md scanned.pdf --pages 1-3,7 --json     # page subset, per-page JSON
pdf2md scanned.pdf --lang en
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
| `--lang CODE` | document language, default `rs_latin` (see table below) |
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
- **Language / Resolution / Pages** — persisted in `~/.config/pdf2md/gui.json`
- **Models panel** — one row per profile (`fast 3 models · 18 MB`,
  `balanced 9 models · 684 MB`, `full 12 models · 1.9 GB`) with
  `✓ downloaded` / `not downloaded` / `partial (n/m)` and a **Download** button
  per row; shows the model folder and an **Open folder** button (drop model
  folders there to use them offline). Nothing is downloaded automatically.
- On **Convert** (or when ticking Balanced) the app checks the needed models:
  if any are missing it asks once — listing the models, size, source
  (HuggingFace PaddlePaddle/*) and license (Apache-2.0) — downloads only on
  Yes, then continues the conversion. No keeps everything untouched.
- **Balanced checkbox** — tables as Markdown (uses the pre-downloaded balanced
  models; triggers the same consent dialog if missing)
- **Convert / Cancel**, progress bar (`Page 3/24 — 2.1 s`), live log
- **Open .md** / **Open folder** when done

Test hooks (no clicking): `pdf2md-gui --help` lists `--auto-file`,
`--auto-start`, `--auto-balanced`, `--auto-answer yes|no`,
`--auto-cancel-after MS`, `--screenshot out.png`, `--quit-on-done`.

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
- Missing models are detected per profile, language and optional module
  (`table`, `formula`, `chart`, `seal`, `region`, `orient`, `unwarp`,
  `textline_orient`) — you download only the language's recognition model, e.g.
  `en_PP-OCRv5_mobile_rec` for `--lang en` instead of the Latin one.

## Languages

| `--lang` | Recognition model | Notes |
|---|---|---|
| `rs_latin` (default) | `latin_PP-OCRv5_mobile_rec` | Serbian Latin, verified good |
| `en` | `en_PP-OCRv5_mobile_rec` | |
| `de`, `fr`, `hr`, `sl`, … | `latin_PP-OCRv5_mobile_rec` | all Latin-script codes |
| `rs_cyrillic`, `ru`, `uk`, `bg` | `eslav_PP-OCRv5_mobile_rec` | see Limitations |
| `ch` | `PP-OCRv5_mobile_rec` | Chinese + English |

Override with `--rec-model PP-OCRv5_server_rec` (85 MB, more accurate, 2–3×
slower).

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
```

Project layout:

```
src/pdf2md/
├── cli.py       # CLI: PDF → pages → PP-StructureV3 → Markdown (+ --events)
├── gui.py       # PySide6 window (spawns `python -m pdf2md` worker)
├── models.py    # profiles, language→model map, model cache helpers
templates (assets/), scripts/install.sh, tests/, samples/, docs/
```

## Verified on this machine (2026-12-24)

- `samples/demo_scan.pdf` (A4 raster image: 3 headings, paragraph with
  č ć ž š đ, a table), 200 dpi, default `fast`: first page 3–4 s, text 100%
  correct, table exported as an image (expected without `--table`).
- `samples/demo_cirilica_pages.pdf` (2 pages, Cyrillic) with `--lang
  rs_cyrillic`: general Cyrillic OK, but Serbian-specific letters
  љ њ ћ ђ џ ј are confused or dropped (`hирилици`, `лн.`); the PaddleOCR
  `cyrillic_PP-OCRv3_mobile_rec` is worse (Latin homoglyphs like `HacTaBaK`).
  Review Cyrillic output manually.
- `--pages`, `--json`, `--page-md`, `--page-markers`, image extraction and
  concatenation across pages — verified.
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
- Serbian Cyrillic letters (љ њ ћ ђ џ) need manual review.

## Credits

Built on [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) /
[PaddleX](https://github.com/PaddlePaddle/PaddleX) /
[PaddlePaddle](https://github.com/PaddlePaddle/Paddle), with
[pypdfium2](https://github.com/pypdfium2-team/pypdfium2) for PDF rendering and
[Qt for Python](https://doc.qt.io/qtforpython-6/) for the GUI.

# Third-party components and licenses

`pdf2md` is licensed under the **Apache License 2.0** (see `LICENSE`).
It depends on the following third-party software and model weights. None of
them are vendored into this repository; the packages are installed from PyPI
and the model weights are downloaded from Hugging Face **only after the user
explicitly asks for them** (Models panel / `pdf2md --download-only` or
`--allow-download`). The app never downloads models silently.

## Python packages (installed via pip, not bundled)

| Package | Version | License | Role |
|---|---|---|---|
| PaddlePaddle | 3.2.2 | Apache-2.0 | inference framework |
| PaddleOCR | 3.8.0 | Apache-2.0 | PP-StructureV3 pipeline |
| PaddleX | 3.8.0 | Apache-2.0 | pipeline runtime, model host/downloader |
| pypdfium2 | ≥4 | Apache-2.0 / BSD-3-Clause (PDFium) | PDF page rendering |
| OpenCV (contrib) | 4.10.0.84 | Apache-2.0 | image preprocessing |
| NumPy | 2.x | BSD-3-Clause | arrays |
| Pillow | 13.x | MIT-CMU (HPND) | image IO |
| PySide6-Essentials / shiboken6 (optional GUI) | 6.12.1 | LGPL-3.0-only (or GPL-2.0-only / GPL-3.0-only) | desktop GUI |

Notes:
- **PySide6 / Qt** is LGPL-3.0. It is installed as a separate PyPI package
  and linked dynamically, so distributing `pdf2md` under Apache-2.0 is fine:
  users can replace the Qt libraries independently. The full Qt/PySide6
  license texts ship inside the `PySide6-Essentials` wheel.
- PaddleOCR/PaddleX draw in further transitive dependencies (see
  `pip show paddleocr paddlex`); they are mostly Apache-2.0, BSD and MIT.

## Model weights (downloaded on demand, not in this repository)

All model repositories are published by PaddlePaddle on Hugging Face under
**Apache-2.0** (verified via the Hugging Face API on 2026-12-24; every model
listed below reports `license: apache-2.0`):

| Model | Size | Used by |
|---|---|---|
| PP-DocLayout-S / PP-DocLayout-M / PP-DocLayout_plus-L | 5 / 24 / 130 MB | layout detection (`fast` / `balanced` / `full`) |
| PP-OCRv5_mobile_det, PP-OCRv5_server_det | 5 / 88 MB | text detection |
| PP-OCRv5_mobile_rec, PP-OCRv5_server_rec | 17 / 85 MB | Chinese (simplified/traditional) + Japanese + English text recognition |
| en_PP-OCRv5_mobile_rec, latin_PP-OCRv5_mobile_rec, eslav_PP-OCRv5_mobile_rec, cyrillic_PP-OCRv5_mobile_rec, arabic_PP-OCRv5_mobile_rec, devanagari_PP-OCRv5_mobile_rec, korean_PP-OCRv5_mobile_rec, th_PP-OCRv5_mobile_rec, el_PP-OCRv5_mobile_rec, te_PP-OCRv5_mobile_rec, ta_PP-OCRv5_mobile_rec | 8–17 MB each | script/language recognition models (112 language codes in total) |
| ka_PP-OCRv3_mobile_rec | 9 MB | Georgian |
| PP-LCNet_x1_0_table_cls, SLANeXt_wired, SLANet_plus, RT-DETR-L_wired_table_cell_det, RT-DETR-L_wireless_table_cell_det | 640 MB total | table recognition (`balanced`) |
| PP-FormulaNet_plus-L | 736 MB | formula recognition (`full`, `--formula`) |
| PP-Chart2Table | 1.4 GB | chart parsing (`--chart`) |
| PP-OCRv4_server_seal_det | 114 MB | seals/stamps (`full`, `--seal`) |
| PP-DocBlockLayout | 130 MB | region detection (`full`, `--region`) |
| PP-LCNet_x1_0_doc_ori, PP-LCNet_x1_0_textline_ori, UVDoc | 7 / 7 / 32 MB | orientation & unwarping (`--orient`, `--unwarp`) |

**Can the weights be bundled?** Yes. Apache-2.0 allows redistribution in
source or binary form, including inside a larger application, provided you
keep the copyright/license notices and state changes. Attribution: include
`LICENSE`, this file and a `NOTICE` mentioning PaddlePaddle/PaddleOCR/PaddleX.
This project deliberately does not bundle them: the repository stays free of
third-party binary blobs and users choose (and see the size/source/license
before) what gets downloaded. If you ever ship an offline installer or a
release asset with the weights, copy `~/.paddlex/official_models/*` and keep
the same notices.

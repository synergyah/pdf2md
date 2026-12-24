"""Model presets, language-to-recognition-model map and model-cache helpers.

All models referenced here are published by PaddlePaddle (PaddleOCR / PaddleX)
under the Apache License 2.0 and are downloaded on demand into PaddleX's
official-model cache (~/.paddlex/official_models).
"""

from __future__ import annotations

import os
from pathlib import Path

# --------------------------------------------------------------------------
# Language -> text recognition model (PP-OCRv5 unless noted).
# Mirrors paddleocr._pipelines.pp_structurev3._get_ocr_model_names but keeps
# the small "mobile" rec model for every language (faster on CPU).
# --------------------------------------------------------------------------
LATIN_LANGS = {
    "af", "az", "bs", "cs", "cy", "da", "de", "es", "et", "fr", "ga", "hr",
    "hu", "id", "is", "it", "ku", "la", "lt", "lv", "mi", "ms", "mt", "nl",
    "no", "oc", "pi", "pl", "pt", "ro", "rs_latin", "sk", "sl", "sq", "sv",
    "sw", "tl", "tr", "uz", "vi", "french", "german",
}
ESLAV_LANGS = {"ru", "be", "uk"}
CYRILLIC_LANGS = {
    "rs_cyrillic", "bg", "mn", "abq", "ady", "kbd", "ava", "dar", "inh",
    "che", "lbe", "lez", "tab",
}

REC_MOBILE = {
    **{lang: "latin_PP-OCRv5_mobile_rec" for lang in LATIN_LANGS},
    **{lang: "eslav_PP-OCRv5_mobile_rec" for lang in ESLAV_LANGS},
    **{lang: "eslav_PP-OCRv5_mobile_rec" for lang in CYRILLIC_LANGS},
    "en": "en_PP-OCRv5_mobile_rec",
    "ch": "PP-OCRv5_mobile_rec",
    "chinese_cht": "chinese_cht_PP-OCRv3_mobile_rec",
    "japan": "japan_PP-OCRv3_mobile_rec",
    "korean": "korean_PP-OCRv3_mobile_rec",
}

# --------------------------------------------------------------------------
# Model presets. "fast" is the default; "balanced" adds table recognition;
# "full" switches to server-grade models and all optional modules.
# --------------------------------------------------------------------------
PROFILES = {
    "fast": {
        "layout": "PP-DocLayout-S",
        "det": "PP-OCRv5_mobile_det",
        "table": False,
        "formula": False,
        "chart": False,
        "seal": False,
        "region": False,
        "orient": False,
    },
    "balanced": {
        "layout": "PP-DocLayout-M",
        "det": "PP-OCRv5_mobile_det",
        "table": True,
        "formula": False,
        "chart": False,
        "seal": False,
        "region": False,
        "orient": False,
    },
    "full": {
        "layout": "PP-DocLayout_plus-L",
        "det": "PP-OCRv5_server_det",
        "table": True,
        "formula": True,
        "chart": False,   # PP-Chart2Table is 1.4 GB — opt in with --chart
        "seal": True,
        "region": True,
        "orient": True,
    },
}

# Models required by the "balanced" profile (layout + table stack).
BALANCED_MODELS = [
    "PP-DocLayout-M",
    "PP-LCNet_x1_0_table_cls",
    "SLANeXt_wired",
    "SLANet_plus",
    "RT-DETR-L_wired_table_cell_det",
    "RT-DETR-L_wireless_table_cell_det",
]
BALANCED_SIZE_MB = 650

# Approximate download size per model in MB (measured on HuggingFace).
MODEL_SIZES_MB = {
    "PP-DocLayout-S": 5.2,
    "PP-DocLayout-M": 23.8,
    "PP-DocLayout-L": 130.1,
    "PP-DocLayout_plus-L": 130.4,
    "PP-OCRv5_mobile_det": 4.9,
    "PP-OCRv5_server_det": 88.4,
    "PP-OCRv5_mobile_rec": 17.2,
    "PP-OCRv5_server_rec": 85.2,
    "en_PP-OCRv5_mobile_rec": 8.0,
    "latin_PP-OCRv5_mobile_rec": 8.2,
    "eslav_PP-OCRv5_mobile_rec": 8.1,
    "cyrillic_PP-OCRv3_mobile_rec": 9.1,
    "chinese_cht_PP-OCRv3_mobile_rec": 9.0,
    "japanese_PP-OCRv3_mobile_rec": 9.0,
    "korean_PP-OCRv3_mobile_rec": 9.0,
    "PP-LCNet_x1_0_table_cls": 6.9,
    "SLANeXt_wired": 365.8,
    "SLANet_plus": 8.0,
    "RT-DETR-L_wired_table_cell_det": 129.9,
    "RT-DETR-L_wireless_table_cell_det": 129.9,
    "PP-FormulaNet_plus-L": 735.5,
    "PP-Chart2Table": 1434.7,
    "PP-DocBlockLayout": 129.9,
    "PP-LCNet_x1_0_doc_ori": 6.9,
    "UVDoc": 32.3,
    "PP-LCNet_x1_0_textline_ori": 6.9,
    "PP-OCRv4_server_seal_det": 114.3,
}


def model_cache_dir() -> Path:
    """Directory where PaddleX stores downloaded official models."""
    override = os.environ.get("PDF2MD_MODEL_DIR")
    if override:
        return Path(override)
    return Path.home() / ".paddlex" / "official_models"


def rec_model_for(lang: str) -> str | None:
    """Text recognition model name for a PaddleOCR language code."""
    return REC_MOBILE.get(lang)


def models_present(names: list[str]) -> bool:
    """True if every model directory exists in the cache and holds files."""
    root = model_cache_dir()
    for name in names:
        d = root / name
        if not d.is_dir():
            return False
        try:
            if not any(p.is_file() for p in d.rglob("*")):
                return False
        except OSError:
            return False
    return True

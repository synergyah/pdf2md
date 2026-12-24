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

# Models pulled in by table recognition (table_recognition_v2 sub-pipeline).
TABLE_MODELS = [
    "PP-LCNet_x1_0_table_cls",
    "SLANeXt_wired",
    "SLANet_plus",
    "RT-DETR-L_wired_table_cell_det",
    "RT-DETR-L_wireless_table_cell_det",
    "PP-LCNet_x1_0_doc_ori",   # table orientation classification
]
# Models required by the "balanced" profile (layout M + table stack).
BALANCED_MODELS = ["PP-DocLayout-M", *TABLE_MODELS]
BALANCED_SIZE_MB = 680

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
    """Directory where PaddleX stores downloaded official models.

    Honours PaddleX's own PADDLE_PDX_CACHE_HOME (models live in
    <cache_home>/official_models); defaults to ~/.paddlex/official_models.
    """
    cache_home = os.environ.get("PADDLE_PDX_CACHE_HOME")
    root = Path(cache_home) if cache_home else Path.home() / ".paddlex"
    return root / "official_models"


def rec_model_for(lang: str) -> str | None:
    """Text recognition model name for a PaddleOCR language code."""
    return REC_MOBILE.get(lang)


def required_models(
    profile: str = "fast",
    lang: str = "rs_latin",
    *,
    layout: str | None = None,
    det: str | None = None,
    rec: str | None = None,
    table: bool = False,
    formula: bool = False,
    chart: bool = False,
    seal: bool = False,
    region: bool = False,
    orient: bool = False,
    unwarp: bool = False,
    textline_orient: bool = False,
) -> list[str]:
    """Every model that PP-StructureV3 will load for this configuration.

    Used to decide whether a download is needed (nothing is downloaded
    silently) and to show sizes in the GUI's Models panel.
    """
    prof = PROFILES[profile]
    names: list[str] = [layout or prof["layout"], det or prof["det"], rec or rec_model_for(lang)]
    if table:
        names += TABLE_MODELS
    if formula:
        names.append("PP-FormulaNet_plus-L")
    if chart:
        names.append("PP-Chart2Table")
    if seal:
        names.append("PP-OCRv4_server_seal_det")
    if region:
        names.append("PP-DocBlockLayout")
    if orient:
        names.append("PP-LCNet_x1_0_doc_ori")
    if unwarp:
        names.append("UVDoc")
    if textline_orient:
        names.append("PP-LCNet_x1_0_textline_ori")
    out: list[str] = []
    for n in names:
        if n and n not in out:
            out.append(n)
    return out


def profile_models(profile: str = "fast", lang: str = "rs_latin") -> list[str]:
    """Models needed by a profile with its default module switches."""
    prof = PROFILES[profile]
    return required_models(
        profile, lang,
        table=prof["table"], formula=prof["formula"], chart=prof["chart"],
        seal=prof["seal"], region=prof["region"], orient=prof["orient"],
    )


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


def missing_models(names: list[str]) -> list[str]:
    """Subset of `names` that is not in the local model cache."""
    return [n for n in names if not models_present([n])]


def models_size_mb(names: list[str]) -> float:
    """Approximate total download size in MB (0 for unknown names)."""
    return round(sum(MODEL_SIZES_MB.get(n, 0.0) for n in names), 1)


def format_size(mb: float) -> str:
    """'18 MB' / '680 MB' / '1.9 GB'."""
    if mb >= 1000:
        return f"{mb / 1000:.1f} GB"
    return f"{mb:.0f} MB"

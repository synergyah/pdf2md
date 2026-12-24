"""Model presets, language-to-recognition-model map and model-cache helpers.

All models referenced here are published by PaddlePaddle (PaddleOCR / PaddleX)
under the Apache License 2.0 and are downloaded on demand into PaddleX's
official-model cache (~/.paddlex/official_models).
"""

from __future__ import annotations

import os
from pathlib import Path

# --------------------------------------------------------------------------
# Languages. Covers every PaddleOCR language code (~112) with the 13 PP-OCRv5/
# v3 mobile recognition models (8-17 MB each; only the selected one is
# downloaded). Mapping follows paddleocr._pipelines.ocr._get_ocr_model_names
# where a PP-OCRv5 model exists, with two deliberate choices:
#   * "rs_cyrillic" and other Cyrillic codes use cyrillic_PP-OCRv5_mobile_rec
#     (verified better than eslav on Serbian Cyrillic: љ њ ћ ђ џ are recognised)
#   * "ang" is mapped to the Devanagari model exactly like upstream PaddleOCR
# --------------------------------------------------------------------------
DEFAULT_LANG = "en"

_LATIN = [
    ("af", "Afrikaans"), ("az", "Azerbaijani"), ("bs", "Bosnian"), ("ca", "Catalan"),
    ("cs", "Czech"), ("cy", "Welsh"), ("da", "Danish"), ("de", "German"),
    ("es", "Spanish"), ("et", "Estonian"), ("eu", "Basque"), ("fi", "Finnish"),
    ("fr", "French"), ("ga", "Irish"), ("gl", "Galician"), ("hr", "Croatian"),
    ("hu", "Hungarian"), ("id", "Indonesian"), ("is", "Icelandic"), ("it", "Italian"),
    ("ku", "Kurdish"), ("la", "Latin"), ("lb", "Luxembourgish"), ("lt", "Lithuanian"),
    ("lv", "Latvian"), ("mi", "Maori"), ("ms", "Malay"), ("mt", "Maltese"),
    ("nl", "Dutch"), ("no", "Norwegian"), ("oc", "Occitan"), ("pi", "Pali"),
    ("pl", "Polish"), ("pt", "Portuguese"), ("qu", "Quechua"), ("rm", "Romansh"),
    ("ro", "Romanian"), ("rs_latin", "Serbian (Latin)"), ("sk", "Slovak"),
    ("sl", "Slovenian"), ("sq", "Albanian"), ("sv", "Swedish"), ("sw", "Swahili"),
    ("tl", "Tagalog"), ("tr", "Turkish"), ("uz", "Uzbek"), ("vi", "Vietnamese"),
]

_CYRILLIC_ESLAV = [("ru", "Russian"), ("be", "Belarusian"), ("uk", "Ukrainian")]

_CYRILLIC = [
    ("rs_cyrillic", "Serbian (Cyrillic)"), ("bg", "Bulgarian"), ("mn", "Mongolian"),
    ("mk", "Macedonian"), ("kk", "Kazakh"), ("ky", "Kyrgyz"), ("tg", "Tajik"),
    ("tt", "Tatar"), ("ba", "Bashkir"), ("cv", "Chuvash"), ("abq", "Abaza"),
    ("ady", "Adyghe"), ("ava", "Avaric"), ("che", "Chechen"), ("dar", "Dargwa"),
    ("inh", "Ingush"), ("kbd", "Kabardian"), ("lbe", "Lak"), ("lez", "Lezghian"),
    ("mhr", "Meadow Mari"), ("mo", "Moldovan (Cyrillic)"), ("os", "Ossetian"),
    ("sah", "Yakut"), ("tab", "Tabassaran"), ("tyv", "Tuvan"), ("udm", "Udmurt"),
    ("xal", "Kalmyk"), ("bua", "Buryat"), ("kaa", "Karakalpak"), ("kv", "Komi"),
]

_ARABIC = [
    ("ar", "Arabic"), ("fa", "Persian"), ("ur", "Urdu"), ("ug", "Uyghur"),
    ("ps", "Pashto"), ("sd", "Sindhi"), ("bal", "Balochi"),
]

_DEVANAGARI = [
    ("hi", "Hindi"), ("mr", "Marathi"), ("ne", "Nepali"), ("sa", "Sanskrit"),
    ("bh", "Bihari"), ("mai", "Maithili"), ("bho", "Bhojpuri"), ("mah", "Magahi"),
    ("sck", "Sadri"), ("new", "Newari"), ("gom", "Konkani"), ("bgc", "Haryanvi"),
    ("ang", "Old English"),
]

_OTHER = [
    ("el", "Greek"), ("th", "Thai"), ("te", "Telugu"), ("ta", "Tamil"),
    ("ka", "Georgian"),
]

_MAIN = [
    ("en", "English", "en_PP-OCRv5_mobile_rec"),
    ("ch", "Chinese (Simplified)", "PP-OCRv5_mobile_rec"),
    ("chinese_cht", "Chinese (Traditional)", "PP-OCRv5_mobile_rec"),
    ("japan", "Japanese", "PP-OCRv5_mobile_rec"),
    ("korean", "Korean", "korean_PP-OCRv5_mobile_rec"),
]

# (group label, [(code, English name, rec model name), ...]) — used by the GUI
LANG_GROUPS: list[tuple[str, list[tuple[str, str, str]]]] = [
    ("Main languages", _MAIN),
    ("Latin script", [(c, n, "latin_PP-OCRv5_mobile_rec") for c, n in _LATIN]),
    ("Cyrillic script (East Slavic)",
     [(c, n, "eslav_PP-OCRv5_mobile_rec") for c, n in _CYRILLIC_ESLAV]),
    ("Cyrillic script",
     [(c, n, "cyrillic_PP-OCRv5_mobile_rec") for c, n in _CYRILLIC]),
    ("Arabic script", [(c, n, "arabic_PP-OCRv5_mobile_rec") for c, n in _ARABIC]),
    ("Devanagari script",
     [(c, n, "devanagari_PP-OCRv5_mobile_rec") for c, n in _DEVANAGARI]),
    ("Other scripts", [
        ("el", "Greek", "el_PP-OCRv5_mobile_rec"),
        ("th", "Thai", "th_PP-OCRv5_mobile_rec"),
        ("te", "Telugu", "te_PP-OCRv5_mobile_rec"),
        ("ta", "Tamil", "ta_PP-OCRv5_mobile_rec"),
        ("ka", "Georgian", "ka_PP-OCRv3_mobile_rec"),
    ]),
]

# Upstream aliases accepted on the CLI, hidden from the GUI list.
LANG_ALIASES = [
    ("french", "French (alias)", "latin_PP-OCRv5_mobile_rec"),
    ("german", "German (alias)", "latin_PP-OCRv5_mobile_rec"),
]

REC_MOBILE: dict[str, str] = {
    code: model
    for _, items in LANG_GROUPS
    for code, _name, model in items
}
REC_MOBILE.update({code: model for code, _name, model in LANG_ALIASES})

LANG_NAMES: dict[str, str] = {
    code: name for _, items in LANG_GROUPS for code, name, _model in items
}
LANG_NAMES.update({code: name for code, name, _model in LANG_ALIASES})
LANG_GROUP_OF: dict[str, str] = {
    code: group for group, items in LANG_GROUPS for code, _n, _m in items
}
ALL_LANGS: list[str] = list(REC_MOBILE)
DISPLAY_LANGS: list[tuple[str, str, str]] = [
    (code, name, model) for _, items in LANG_GROUPS for code, name, model in items
]
_NAME_TO_CODE = {name.lower(): code for code, name in LANG_NAMES.items()}


def find_lang(text: str) -> str | None:
    """Resolve a language code, English name or 'Name (code)' text to a code."""
    if not text:
        return None
    t = text.strip()
    if t in REC_MOBILE:
        return t
    low = t.lower()
    if low in REC_MOBILE:
        return low
    if low.endswith(")") and "(" in low:
        code = low[low.rfind("(") + 1:-1].strip()
        if code in REC_MOBILE:
            return code
    if low in _NAME_TO_CODE:
        return _NAME_TO_CODE[low]
    return None


def suggest_langs(text: str, limit: int = 3) -> list[str]:
    """Close matches for an unknown language, for error messages."""
    import difflib
    text = (text or "").strip().lower()
    if not text:
        return []
    out: list[str] = []
    # 1) substring matches on names first ("engl" -> English, "serb" -> rs_latin, rs_cyrillic)
    for code, name in LANG_NAMES.items():
        if text in name.lower() or name.lower().startswith(text):
            if code not in out:
                out.append(code)
        if len(out) >= limit:
            return out
    # 2) fuzzy matches on codes and names
    pool = list(REC_MOBILE) + [n.lower() for n in LANG_NAMES.values()]
    for h in difflib.get_close_matches(text, pool, n=limit * 3, cutoff=0.6):
        code = h if h in REC_MOBILE else _NAME_TO_CODE.get(h)
        if code and code not in out:
            out.append(code)
        if len(out) >= limit:
            break
    return out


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
    "cyrillic_PP-OCRv5_mobile_rec": 8.2,
    "arabic_PP-OCRv5_mobile_rec": 8.2,
    "devanagari_PP-OCRv5_mobile_rec": 8.1,
    "korean_PP-OCRv5_mobile_rec": 13.9,
    "th_PP-OCRv5_mobile_rec": 8.1,
    "el_PP-OCRv5_mobile_rec": 8.0,
    "te_PP-OCRv5_mobile_rec": 8.1,
    "ta_PP-OCRv5_mobile_rec": 8.1,
    "ka_PP-OCRv3_mobile_rec": 9.1,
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


def lang_rows() -> list[tuple[str, str, str, str, float]]:
    """(group, code, name, rec model, size MB) for --list-langs."""
    rows = []
    for group, items in LANG_GROUPS:
        for code, name, model in items:
            rows.append((group, code, name, model, MODEL_SIZES_MB.get(model, 0.0)))
    for code, name, model in LANG_ALIASES:
        rows.append(("Aliases", code, name, model, MODEL_SIZES_MB.get(model, 0.0)))
    return rows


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
    lang: str = DEFAULT_LANG,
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


def profile_models(profile: str = "fast", lang: str = DEFAULT_LANG) -> list[str]:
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

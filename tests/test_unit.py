"""Unit tests for the non-paddle parts of pdf2md (run in milliseconds).

    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from pdf2md import __version__
from pdf2md.cli import emit_event, parse_pages
from pdf2md.models import (
    BALANCED_MODELS, BALANCED_SIZE_MB, MODEL_SIZES_MB, PROFILES, TABLE_MODELS,
    format_size, missing_models, model_cache_dir, models_present, models_size_mb,
    profile_models, rec_model_for, required_models,
)


class TestParsePages(unittest.TestCase):
    def test_all(self):
        self.assertEqual(parse_pages(None, 5), [0, 1, 2, 3, 4])
        self.assertEqual(parse_pages("", 3), [0, 1, 2])

    def test_ranges_and_lists(self):
        self.assertEqual(parse_pages("1-3,5", 10), [0, 1, 2, 4])
        self.assertEqual(parse_pages("2-", 4), [1, 2, 3])
        self.assertEqual(parse_pages("-3", 5), [0, 1, 2])
        self.assertEqual(parse_pages("3,3,1", 5), [2, 0])

    def test_out_of_range(self):
        with self.assertRaises(SystemExit):
            parse_pages("6", 5)
        with self.assertRaises(SystemExit):
            parse_pages("0", 5)


class TestModels(unittest.TestCase):
    def test_lang_map(self):
        self.assertEqual(rec_model_for("rs_latin"), "latin_PP-OCRv5_mobile_rec")
        self.assertEqual(rec_model_for("hr"), "latin_PP-OCRv5_mobile_rec")
        self.assertEqual(rec_model_for("rs_cyrillic"), "eslav_PP-OCRv5_mobile_rec")
        self.assertEqual(rec_model_for("ru"), "eslav_PP-OCRv5_mobile_rec")
        self.assertEqual(rec_model_for("en"), "en_PP-OCRv5_mobile_rec")
        self.assertEqual(rec_model_for("ch"), "PP-OCRv5_mobile_rec")
        self.assertIsNone(rec_model_for("klingon"))

    def test_profiles(self):
        self.assertEqual(set(PROFILES), {"fast", "balanced", "full"})
        self.assertFalse(PROFILES["fast"]["table"])
        self.assertTrue(PROFILES["balanced"]["table"])
        self.assertFalse(PROFILES["balanced"]["formula"])
        self.assertFalse(PROFILES["full"]["chart"])  # opt-in via --chart

    def test_required_models_fast(self):
        self.assertEqual(
            required_models("fast", "rs_latin"),
            ["PP-DocLayout-S", "PP-OCRv5_mobile_det", "latin_PP-OCRv5_mobile_rec"],
        )
        self.assertEqual(profile_models("fast", "en"),
                         ["PP-DocLayout-S", "PP-OCRv5_mobile_det", "en_PP-OCRv5_mobile_rec"])

    def test_required_models_balanced_has_table_stack(self):
        names = profile_models("balanced", "rs_latin")
        self.assertEqual(names[0], "PP-DocLayout-M")
        for m in TABLE_MODELS:
            self.assertIn(m, names)
        self.assertEqual(len(names), len(set(names)))
        self.assertNotIn("PP-FormulaNet_plus-L", names)

    def test_required_models_full_and_optionals(self):
        full = profile_models("full", "rs_latin")
        for m in ("PP-DocLayout_plus-L", "PP-OCRv5_server_det", "PP-FormulaNet_plus-L",
                  "PP-OCRv4_server_seal_det", "PP-DocBlockLayout", "PP-LCNet_x1_0_doc_ori"):
            self.assertIn(m, full)
        self.assertNotIn("PP-Chart2Table", full)
        with_chart = required_models("fast", "en", chart=True, unwarp=True, textline_orient=True)
        self.assertIn("PP-Chart2Table", with_chart)
        self.assertIn("UVDoc", with_chart)
        self.assertIn("PP-LCNet_x1_0_textline_ori", with_chart)

    def test_sizes_and_missing_helpers(self):
        self.assertEqual(models_size_mb([]), 0)
        self.assertGreater(models_size_mb(profile_models("balanced", "rs_latin")), 600)
        self.assertEqual(format_size(18.3), "18 MB")
        self.assertEqual(format_size(680.2), "680 MB")
        self.assertEqual(format_size(1850), "1.9 GB")
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["PADDLE_PDX_CACHE_HOME"] = tmp
            try:
                self.assertEqual(model_cache_dir(), Path(tmp) / "official_models")
                root = Path(tmp) / "official_models"
                (root / "A").mkdir(parents=True)
                (root / "A" / "w.bin").write_bytes(b"x")
                self.assertEqual(missing_models(["A", "B"]), ["B"])
                self.assertEqual(missing_models(["A"]), [])
            finally:
                del os.environ["PADDLE_PDX_CACHE_HOME"]

    def test_balanced_sizes_are_known(self):
        missing = [m for m in BALANCED_MODELS if m not in MODEL_SIZES_MB]
        self.assertEqual(missing, [])
        total = sum(MODEL_SIZES_MB[m] for m in BALANCED_MODELS)
        self.assertAlmostEqual(total, BALANCED_SIZE_MB, delta=100)

    def test_models_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["PADDLE_PDX_CACHE_HOME"] = tmp
            try:
                root = model_cache_dir()
                self.assertEqual(root, Path(tmp) / "official_models")
                self.assertFalse(models_present(["A"]))
                (root / "A").mkdir(parents=True)
                self.assertFalse(models_present(["A"]))  # empty dir
                (root / "A" / "w.bin").write_bytes(b"x")
                self.assertTrue(models_present(["A"]))
                self.assertFalse(models_present(["A", "B"]))
            finally:
                del os.environ["PADDLE_PDX_CACHE_HOME"]

    def test_version(self):
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")


class TestEvents(unittest.TestCase):
    def test_emit_event_json(self):
        buf = io.StringIO()
        with redirect_stderr(buf):
            emit_event("page", page=2, done=2, total=3)
        line = buf.getvalue().strip()
        self.assertTrue(line.startswith("@@EV "))
        self.assertEqual(json.loads(line[5:]), {"t": "page", "page": 2, "done": 2, "total": 3})


if __name__ == "__main__":
    unittest.main()

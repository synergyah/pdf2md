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
    BALANCED_MODELS, BALANCED_SIZE_MB, MODEL_SIZES_MB, PROFILES, model_cache_dir,
    models_present, rec_model_for,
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

    def test_balanced_sizes_are_known(self):
        missing = [m for m in BALANCED_MODELS if m not in MODEL_SIZES_MB]
        self.assertEqual(missing, [])
        total = sum(MODEL_SIZES_MB[m] for m in BALANCED_MODELS)
        self.assertAlmostEqual(total, BALANCED_SIZE_MB, delta=100)

    def test_models_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["PDF2MD_MODEL_DIR"] = tmp
            try:
                self.assertEqual(str(model_cache_dir()), tmp)
                self.assertFalse(models_present(["A"]))
                (Path(tmp) / "A").mkdir()
                self.assertFalse(models_present(["A"]))  # empty dir
                (Path(tmp) / "A" / "w.bin").write_bytes(b"x")
                self.assertTrue(models_present(["A"]))
                self.assertFalse(models_present(["A", "B"]))
            finally:
                del os.environ["PDF2MD_MODEL_DIR"]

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

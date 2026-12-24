#!/usr/bin/env python3
"""Regenerate the two sample "scanned" PDFs used for testing.

The PDFs contain only a raster image (no text layer), so they behave like a
real scan. Requires Pillow and a serif font (Noto Serif or DejaVu Serif).

    python samples/make_samples.py
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent

CANDIDATES_SERIF = [
    "/usr/share/fonts/noto/NotoSerif-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/usr/share/fonts/TTF/DejaVuSerif.ttf",
]
CANDIDATES_BOLD = [
    "/usr/share/fonts/noto/NotoSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf",
]


def _font(candidates: list[str], fc_pattern: str) -> str:
    for c in candidates:
        if Path(c).is_file():
            return c
    if shutil.which("fc-match"):
        out = subprocess.run(["fc-match", "-f", "%{file}", fc_pattern],
                             capture_output=True, text=True).stdout.strip()
        if out and Path(out).is_file():
            return out
    raise SystemExit(f"no font found for {fc_pattern!r}; install Noto or DejaVu fonts")


def _wrap(draw, text: str, font, maxw: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make_latin_table(path: Path) -> None:
    serif, bold = _font(CANDIDATES_SERIF, "serif"), _font(CANDIDATES_BOLD, "serif:bold")
    W, H = 1654, 2339  # A4 @ 200 dpi
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)
    f_title, f_h, f_b = (ImageFont.truetype(bold, 64), ImageFont.truetype(bold, 42),
                         ImageFont.truetype(serif, 34))
    y = 160
    d.text((120, y), "PROJECT REPORT", font=f_title, fill=0); y += 130
    d.text((120, y), "1. Introduction", font=f_h, fill=0); y += 80
    para = ("This document is a test of a scanned PDF. The text recognition service should "
            "detect letters like c, c, z, s and d with diacritics (č, ć, ž, š, đ), numbers "
            "and punctuation. The scan is straight and has no embedded text layer.")
    for ln in _wrap(d, para, f_b, W - 240):
        d.text((120, y), ln, font=f_b, fill=0); y += 50
    y += 70
    d.text((120, y), "2. Cost table", font=f_h, fill=0); y += 80
    rows = [("Item", "Qty", "Price"),
            ("A4 paper", "5 pcs", "450.00"),
            ("Scanning", "12 pages", "1,200.00"),
            ("Total", "—", "1,650.00")]
    x0, colw, rh, tb = 120, [560, 400, 400], 70, y
    for row in rows:
        x = x0
        for ci, cell in enumerate(row):
            d.rectangle([x, tb, x + colw[ci], tb + rh], outline=0, width=3)
            d.text((x + 20, tb + 18), cell, font=f_b, fill=0)
            x += colw[ci]
        tb += rh
    y = tb + 100
    d.text((120, y), "3. Conclusion", font=f_h, fill=0); y += 80
    for ln in _wrap(d, "Conversion finished without errors. The document contains headings, "
                       "paragraphs and one table.", f_b, W - 240):
        d.text((120, y), ln, font=f_b, fill=0); y += 50
    img.convert("RGB").save(path, "PDF", resolution=200.0)
    print("wrote", path)


def make_cyrillic_two_pages(path: Path) -> None:
    serif, bold = _font(CANDIDATES_SERIF, "serif"), _font(CANDIDATES_BOLD, "serif:bold")
    W, H = 1240, 1754  # A4 @ 150 dpi
    f_t, f_b = ImageFont.truetype(bold, 48), ImageFont.truetype(serif, 28)

    def page(lines, title):
        img = Image.new("L", (W, H), 255)
        d = ImageDraw.Draw(img)
        y = 120
        d.text((90, y), title, font=f_t, fill=0); y += 110
        for ln in lines:
            d.text((90, y), ln, font=f_b, fill=0); y += 48
        return img.convert("RGB")

    p1 = page(["Ово је тест документа на ћирилици.",
               "Слова: љ њ ћ ђ џ ј Ђ Љ Њ Ћ Џ.",
               "Други пасус са бројевима 12345."], "ПРОЈЕКАТ ЋИРИЛИЦА")
    p2 = page(["Друга страна документа.",
               "Наставак текста на српском језику."], "2. Наставак")
    p1.save(path, "PDF", resolution=150.0, save_all=True, append_images=[p2])
    print("wrote", path)


if __name__ == "__main__":
    make_latin_table(HERE / "demo_scan.pdf")
    make_cyrillic_two_pages(HERE / "demo_cirilica_pages.pdf")

"""Command-line interface: scanned PDF -> Markdown with PP-StructureV3.

PDF pages are rendered with pypdfium2 at --dpi, each page goes through
PaddleOCR's PP-StructureV3 pipeline (layout detection, OCR, optional tables /
formulas / charts / seals) and the results are concatenated into one Markdown
file plus extracted images.
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time
from pathlib import Path

from . import __version__
from .models import (
    DEFAULT_LANG, PROFILES, find_lang, format_size, lang_rows, missing_models,
    model_cache_dir, models_present, models_size_mb, rec_model_for, required_models,
    suggest_langs,
)

def emit_event(kind: str, **data) -> None:
    """Machine-readable progress event on stderr (parsed by the GUI)."""
    print("@@EV " + json.dumps({"t": kind, **data}, ensure_ascii=False), file=sys.stderr, flush=True)


def parse_pages(spec: str | None, total: int) -> list[int]:
    """'1-3,7,10-' -> 0-based indices. None -> all pages."""
    if not spec:
        return list(range(total))
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            start = int(a) if a.strip() else 1
            end = int(b) if b.strip() else total
            out.extend(range(start, end + 1))
        else:
            out.append(int(part))
    idx = []
    for p in out:
        if not 1 <= p <= total:
            raise SystemExit(f"page {p} out of range (document has {total} pages)")
        if p - 1 not in idx:
            idx.append(p - 1)
    return idx


def render_pdf(path: Path, dpi: int, indices: list[int]):
    """Yield (page_number, BGR ndarray) for the selected pages."""
    import numpy as np
    import pypdfium2 as pdfium
    from PIL import Image

    scale = dpi / 72.0
    doc = pdfium.PdfDocument(str(path))
    try:
        for i in indices:
            page = doc[i]
            try:
                bitmap = page.render(scale=scale)
                try:
                    rgb = bitmap.to_numpy()
                finally:
                    bitmap.close()
            finally:
                page.close()
            yield i + 1, np.asarray(Image.fromarray(rgb).convert("RGB"))[:, :, ::-1].copy()
    finally:
        doc.close()


def apply_network_policy(allow_download: bool) -> None:
    """Default to silent, fully offline operation.

    Must run before paddleocr / huggingface_hub are imported (they read these
    environment variables on import). With cached models no network call is made
    at all; the telemetry switches stay off even when downloading is allowed.
    """
    os.environ.setdefault("DO_NOT_TRACK", "1")
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("PADDLE_PDX_MODEL_SOURCE", "huggingface")
    if allow_download:
        return
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")


def resolve_model_names(args) -> tuple[str, str, str]:
    """(layout, detection, recognition) model names for this CLI config."""
    code = find_lang(args.lang)  # accept code, English name or "Name (code)"
    rec = args.rec_model or rec_model_for(code or args.lang)
    if rec is None:
        hints = suggest_langs(args.lang)
        extra = f" Did you mean: {', '.join(hints)}?" if hints else ""
        raise SystemExit(
            f"unknown --lang {args.lang!r}.{extra} "
            f"Run 'pdf2md --list-langs' for all supported codes/names "
            f"(or pass --rec-model explicitly)."
        )
    det = args.det_model or PROFILES[args.profile]["det"]
    layout = args.layout_model or PROFILES[args.profile]["layout"]
    return layout, det, rec


def required_for_args(args) -> list[str]:
    """All models this configuration will load (see models.required_models)."""
    layout, det, rec = resolve_model_names(args)
    return required_models(
        args.profile, args.lang, layout=layout, det=det, rec=rec,
        table=args.table, formula=args.formula, chart=args.chart,
        seal=args.seal, region=args.region, orient=args.orient,
        unwarp=args.unwarp, textline_orient=args.textline_orient,
    )


def build_pipeline(args):
    from paddleocr import PPStructureV3

    layout, det, rec = resolve_model_names(args)

    print(f"[pdf2md] layout={layout}  det={det}  rec={rec}", file=sys.stderr)
    print(f"[pdf2md] table={args.table} formula={args.formula} chart={args.chart} "
          f"seal={args.seal} region={args.region} orient={args.orient} "
          f"unwarp={args.unwarp} textline_orient={args.textline_orient} device={args.device} "
          f"mkldnn={args.mkldnn}",
          file=sys.stderr)

    return PPStructureV3(
        layout_detection_model_name=layout,
        text_detection_model_name=det,
        text_recognition_model_name=rec,
        use_table_recognition=args.table,
        use_formula_recognition=args.formula,
        use_chart_recognition=args.chart,
        use_seal_recognition=args.seal,
        use_region_detection=args.region,
        use_doc_orientation_classify=args.orient,
        use_doc_unwarping=args.unwarp,
        use_textline_orientation=args.textline_orient,
        device=args.device,
        enable_mkldnn=args.mkldnn,
        **({"cpu_threads": args.cpu_threads} if args.cpu_threads else {}),
    )


def resolve_bools(args) -> None:
    prof = PROFILES[args.profile]
    for key in ("table", "formula", "chart", "seal", "region", "orient"):
        if getattr(args, key) is None:
            setattr(args, key, prof[key])
    if args.textline_orient is None:
        args.textline_orient = False
    if args.unwarp is None:
        args.unwarp = False


def main(argv=None) -> int:
    pa = argparse.ArgumentParser(
        prog="pdf2md",
        description="Convert a scanned PDF (or image) to Markdown with PaddleOCR PP-StructureV3.",
    )
    pa.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    pa.add_argument("input", type=Path, nargs="?",
                    help="input PDF (or PNG/JPG/BMP/TIFF/TIFF; optional with --download-only)")
    pa.add_argument("-o", "--out", type=Path, default=None,
                    help="output directory (default: <pdf_dir>/<stem>_md)")
    pa.add_argument("--profile", choices=list(PROFILES), default="fast",
                    help="model preset: fast (~18 MB models, no tables), "
                         "balanced (~670 MB, +tables), full (~1.9 GB, server models; "
                         "+1.4 GB with --chart)")
    pa.add_argument("--lang", default=DEFAULT_LANG,
                    help=f"document language code or English name (default: {DEFAULT_LANG}); "
                         f"~112 codes, see --list-langs")
    pa.add_argument("--list-langs", nargs="?", const="", default=None, metavar="PATTERN",
                    help="print supported languages (code, name, model, size) and exit; "
                         "optional substring filter")
    pa.add_argument("--dpi", type=int, default=200,
                    help="render resolution for PDF pages (default: 200; use 300 for small print)")
    pa.add_argument("--pages", default=None,
                    help="page selection, e.g. '1-3,7' or '5-' (1-based, default: all)")
    pa.add_argument("--device", default="cpu",
                    help="paddle device: cpu (default) or gpu:0 (this machine: cpu only)")
    pa.add_argument("--mkldnn", action=argparse.BooleanOptionalAction, default=True,
                    help="use oneDNN/MKL-DNN on CPU (default: on, ~2x faster; "
                         "paddle 3.2.2 + Haswell)")
    pa.add_argument("--cpu-threads", type=int, default=None,
                    help="paddle CPU threads (default: paddle's own)")

    for key, helptext in (
        ("table", "table structure recognition"),
        ("formula", "formula recognition"),
        ("chart", "chart parsing (1.4 GB model)"),
        ("seal", "seal/stamp text recognition"),
        ("region", "region/block detection (PP-DocBlockLayout, 130 MB)"),
        ("orient", "document orientation classification (rotated scans)"),
        ("unwarp", "document unwarping (UVDoc, curved pages)"),
        ("textline_orient", "text-line orientation classification"),
    ):
        pa.add_argument(f"--{key.replace('_', '-')}", dest=key,
                        action=argparse.BooleanOptionalAction, default=None,
                        help=f"enable/disable {helptext} (default: profile)")
    pa.add_argument("--layout-model", default=None, help="override layout detection model")
    pa.add_argument("--det-model", default=None, help="override text detection model")
    pa.add_argument("--rec-model", default=None, help="override text recognition model")

    pa.add_argument("--page-md", action="store_true", help="also write per-page Markdown files")
    pa.add_argument("--json", action="store_true", help="also save per-page JSON results")
    pa.add_argument("--page-markers", action="store_true",
                    help="insert '<!-- page N -->' markers between pages")
    pa.add_argument("--quiet", action="store_true", help="less logging")
    pa.add_argument("--events", action="store_true",
                    help="emit '@@EV {...}' progress events on stderr (used by the GUI)")
    pa.add_argument("--download-only", action="store_true",
                    help="download/initialise the models needed by the selected profile, then exit")
    pa.add_argument("--offline", action="store_true",
                    help="never touch the network; fail if any required model is missing")
    pa.add_argument("--allow-download", action="store_true",
                    help="let PaddleX download missing models automatically during conversion "
                         "(default: refuse and print the command to fetch them)")
    args = pa.parse_args(argv)
    resolve_bools(args)

    if args.list_langs is not None:
        pat = args.list_langs.strip().lower()
        print(f"{'code':14s} {'language':24s} {'group':26s} {'rec model':34s} {'MB':>5s}")
        n = 0
        for group, code, name, model, mb in lang_rows():
            if pat and pat not in f"{code} {name} {group} {model}".lower():
                continue
            print(f"{code:14s} {name:24s} {group:26s} {model:34s} {mb:5.1f}")
            n += 1
        print(f"\n{n} language(s) shown" + (f" matching {pat!r}" if pat else ""))
        return 0

    if args.offline and args.allow_download:
        pa.error("--offline and --allow-download are mutually exclusive")
    # offline + telemetry-free by default; network only for explicit downloads
    apply_network_policy(allow_download=args.download_only or args.allow_download)

    needed = required_for_args(args)

    if args.download_only:
        if args.offline:
            pa.error("--download-only cannot be combined with --offline")
        missing = missing_models(needed)
        total_mb = models_size_mb(missing) if missing else models_size_mb(needed)
        print(f"[pdf2md] profile={args.profile} lang={args.lang} needs {len(needed)} model(s) "
              f"(~{format_size(models_size_mb(needed))}): {', '.join(needed)}", file=sys.stderr)
        print(f"[pdf2md] already cached: {len(needed) - len(missing)}/{len(needed)}, "
              f"to download: {len(missing)} (~{format_size(models_size_mb(missing))}) -> "
              f"{model_cache_dir()}", file=sys.stderr)
        if args.events:
            emit_event("downloading", profile=args.profile, lang=args.lang,
                       models=missing or needed, size_mb=total_mb,
                       missing=len(missing), cache_dir=str(model_cache_dir()))
        t_dl = time.time()
        try:
            build_pipeline(args)
        except Exception as exc:
            print(f"[pdf2md] model download failed: {exc}", file=sys.stderr)
            if args.events:
                emit_event("error", msg=str(exc))
            return 1
        print(f"[pdf2md] models ready ({time.time() - t_dl:.1f}s) — conversion now works offline "
              f"(no network needed)", file=sys.stderr)
        if args.events:
            emit_event("downloaded", profile=args.profile, seconds=round(time.time() - t_dl, 1),
                       offline_ready=True)
        return 0

    if args.input is None:
        pa.error("the following arguments are required: input")
    src: Path = args.input.expanduser()
    if not src.exists():
        msg = f"input not found: {src}"
        if args.events:
            emit_event("error", msg=msg)
        raise SystemExit(msg)

    # ---- models must already be present unless --allow-download -----------
    missing = missing_models(needed)
    if missing and not args.allow_download:
        mb = models_size_mb(missing)
        print(f"[pdf2md] ERROR: {len(missing)} model(s) needed for profile "
              f"{args.profile!r} (lang {args.lang!r}) are not downloaded "
              f"(~{format_size(mb)} into {model_cache_dir()}):", file=sys.stderr)
        for m in missing:
            print(f"[pdf2md]   - {m} (~{format_size(models_size_mb([m]))})", file=sys.stderr)
        hint = f"pdf2md --download-only --profile {args.profile} --lang {args.lang}"
        print(f"[pdf2md] nothing was downloaded (no silent downloads). Fetch them explicitly "
              f"with:\n[pdf2md]   {hint}\n"
              f"[pdf2md] or re-run with --allow-download to let PaddleX download them now.",
              file=sys.stderr)
        if args.events:
            emit_event("missing_models", models=missing, size_mb=mb,
                       profile=args.profile, lang=args.lang, offline=args.offline,
                       hint=hint)
        return 3
    if missing:
        print(f"[pdf2md] --allow-download: downloading {len(missing)} missing model(s) "
              f"(~{format_size(models_size_mb(missing))}): {', '.join(missing)}", file=sys.stderr)

    out_dir = args.out.expanduser() if args.out else src.parent / f"{src.stem}_md"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src.stem

    # ---- page images ------------------------------------------------------
    if src.suffix.lower() == ".pdf":
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(str(src))
        try:
            total = len(doc)
        finally:
            doc.close()
        indices = parse_pages(args.pages, total)
        print(f"[pdf2md] {src.name}: {total} pages, processing {len(indices)} @ {args.dpi} dpi",
              file=sys.stderr)
        if args.events:
            emit_event("plan", file=str(src), pages=len(indices), total_pages=total,
                       dpi=args.dpi, profile=args.profile, lang=args.lang,
                       out_dir=str(out_dir))
        pages_iter = render_pdf(src, args.dpi, indices)
    else:
        indices = [0]
        print(f"[pdf2md] {src.name}: image input", file=sys.stderr)

        def _one():
            import numpy as np
            from PIL import Image
            with Image.open(src) as im:
                yield 1, np.array(im.convert("RGB"))[:, :, ::-1].copy()

        if args.events:
            emit_event("plan", file=str(src), pages=1, total_pages=1, dpi=args.dpi,
                       profile=args.profile, lang=args.lang, out_dir=str(out_dir))
        pages_iter = _one()

    pipeline = build_pipeline(args)

    markdown_list = []
    images_all: dict = {}
    page_mds: list[tuple[int, str]] = []
    t0 = time.time()

    for n, (page_no, img) in enumerate(pages_iter, start=1):
        t_p = time.time()
        try:
            results = list(pipeline.predict(img))
        except Exception as exc:  # keep going: a broken page should not kill the run
            print(f"[pdf2md] page {page_no}: FAILED ({exc})", file=sys.stderr)
            if args.events:
                emit_event("page_failed", page=page_no, done=n, total=len(indices), msg=str(exc))
            gc.collect()
            continue

        for res in results:
            md_info = res.markdown if hasattr(res, "markdown") else res["markdown"]
            markdown_list.append(md_info)
            if md_info.get("markdown_images"):
                images_all.update(md_info["markdown_images"])
            page_mds.append((page_no, md_info.get("markdown_texts", "")))

            if args.json:
                jdir = out_dir / "json"
                jdir.mkdir(exist_ok=True)
                data = res.json if hasattr(res, "json") else res
                if callable(data):
                    data = data()
                if isinstance(data, dict) and "res" in data:
                    data = data["res"]
                with open(jdir / f"page_{page_no:04d}.json", "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=1, default=str)
            del res

        if not args.quiet:
            print(f"[pdf2md] page {page_no}: done in {time.time() - t_p:.1f}s "
                  f"({n}/{len(indices)})", file=sys.stderr)
        if args.events:
            emit_event("page", page=page_no, done=n, total=len(indices),
                       sec=round(time.time() - t_p, 2))
        del img, results
        gc.collect()

    if not markdown_list:
        print("[pdf2md] no pages processed", file=sys.stderr)
        if args.events:
            emit_event("error", msg="no pages processed")
        return 1

    # ---- single markdown file --------------------------------------------
    try:
        md_text = pipeline.concatenate_markdown_pages(markdown_list)["markdown_texts"]
    except Exception as exc:
        print(f"[pdf2md] concatenate failed ({exc}); joining pages plainly", file=sys.stderr)
        md_text = "\n\n".join(m["markdown_texts"] for m in markdown_list)

    if args.page_markers:
        parts = []
        for page_no, md in page_mds:
            parts.append(f"\n\n<!-- page {page_no} -->\n\n{md}")
        md_text = "".join(parts).strip() + "\n"

    md_text = md_text.strip() + "\n" if md_text.strip() else ""
    md_path = out_dir / f"{stem}.md"
    md_path.write_text(md_text, encoding="utf-8")

    if args.page_md:
        pdir = out_dir / "pages"
        pdir.mkdir(exist_ok=True)
        for page_no, md in page_mds:
            (pdir / f"page_{page_no:04d}.md").write_text(md, encoding="utf-8")

    for rel, image in images_all.items():
        fp = out_dir / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        image.save(fp)

    dt = time.time() - t0
    chars = len(md_text)
    print(f"[pdf2md] wrote {md_path}  ({chars} chars, {len(images_all)} images, "
          f"{len(markdown_list)} pages, {dt:.1f}s)", file=sys.stderr)
    if args.events:
        emit_event("done", md=str(md_path), out_dir=str(out_dir), chars=chars,
                   images=len(images_all), pages=len(markdown_list), sec=round(dt, 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

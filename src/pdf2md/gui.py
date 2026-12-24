"""PySide6 desktop GUI for pdf2md.

Drop (or pick) a scanned PDF and press Convert. Conversion runs in a separate
process (`python -m pdf2md --events`), progress arrives through `@@EV {...}`
lines on stderr. Default profile is "fast"; the Balanced checkbox enables
table recognition (downloads ~650 MB of models the first time it is used).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QTimer, QUrl
from PySide6.QtWidgets import QCompleter
from PySide6.QtGui import QDesktopServices, QFontDatabase
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from . import __version__
from .models import (
    BALANCED_MODELS, BALANCED_SIZE_MB, DEFAULT_LANG, DISPLAY_LANGS, find_lang,
    format_size, missing_models, model_cache_dir, models_present, models_size_mb,
    profile_models, suggest_langs,
)

CONFIG_FILE = Path.home() / ".config" / "pdf2md" / "gui.json"
SUPPORTED_SUFFIX = {".pdf", ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}


ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
SPLIT_RE = re.compile(r"[\r\n]+")

USAGE = """pdf2md-gui — GUI for pdf2md (scanned PDF -> Markdown, PaddleOCR PP-StructureV3)

  pdf2md-gui                 open the window
  pdf2md-gui <file.pdf>      open the window with a file preselected
  pdf2md-gui --version       print version

Debug / test options (no clicking needed):
  --auto-file PATH            preselect a file
  --auto-start                start conversion immediately
  --auto-balanced             tick the Balanced checkbox
  --auto-answer yes|no        answer the model-download dialog automatically
  --auto-download PROFILE     press Download for PROFILE (fast|balanced|full)
  --auto-cancel-after MS      cancel after MS milliseconds
  --screenshot PATH.png       save a window screenshot (after 1.2 s)
  --quit-on-done              close the window when the job finishes
"""


def _cli_command(*extra: str) -> list[str]:
    """Arguments for the worker subprocess: <python> -m pdf2md ..."""
    return [sys.executable, "-m", "pdf2md", *extra]


class DropZone(QFrame):
    """Drag-and-drop target (clicking opens a file dialog)."""

    def __init__(self, on_change, open_dialog):
        super().__init__()
        self._on_change = on_change
        self._open_dialog = open_dialog
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(120)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_label = QLabel("Drop a PDF here or click to choose one")
        f = self.name_label.font()
        f.setPointSize(f.pointSize() + 2)
        f.setBold(True)
        self.name_label.setFont(f)
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.meta_label = QLabel("PDF only (or an image: .png, .jpg, .tiff)")
        self.meta_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.meta_label.setEnabled(False)
        lay.addWidget(self.name_label)
        lay.addWidget(self.meta_label)
        self._set_style(False)

    def _set_style(self, active: bool) -> None:
        col = "#2d7dd2" if active else "#7a8794"
        bg = "rgba(45,125,210,0.10)" if active else "rgba(127,135,143,0.07)"
        self.setStyleSheet(
            f"QFrame#dropzone {{ border: 2px dashed {col}; border-radius: 12px; background: {bg}; }}"
        )

    def set_idle(self):
        self._set_style(False)

    def dragEnterEvent(self, e):
        if self._urls_ok(e.mimeData().urls()):
            e.acceptProposedAction()
            self._set_style(True)
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self._set_style(False)

    def dropEvent(self, e):
        self._set_style(False)
        urls = [u for u in e.mimeData().urls() if u.isLocalFile()]
        if urls:
            self._on_change(Path(urls[0].toLocalFile()))
            e.acceptProposedAction()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._open_dialog()

    @staticmethod
    def _urls_ok(urls) -> bool:
        for u in urls:
            if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in SUPPORTED_SUFFIX:
                return True
        return False


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"pdf2md {__version__} — Scanned PDF to Markdown")
        self.resize(740, 760)
        self.setObjectName("main")
        self.setStyleSheet(
            "QPushButton#primary { font-weight: bold; padding: 8px 22px; }"
        )

        self.pdf: Path | None = None
        self.proc: QProcess | None = None
        self.proc_mode: str = ""        # "convert" | "download"
        self.download_profile: str = ""
        self.models_rows: dict[str, tuple[QLabel, QLabel, QPushButton]] = {}
        self.cancelled = False
        self.after_download: str = ""    # "" | "convert"
        self.md_path: Path | None = None
        self.out_dir: Path | None = None
        self.total_pages: int = 0
        self._buf = ""
        self._last_line = ""
        self._last_dir: Path = Path.home()
        self._screenshot_path: str | None = None
        self._quit_on_done = False

        self._build_ui()
        self._load_config()
        self._set_running(False)

    # ---------------- UI ----------------
    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        v = QVBoxLayout(root)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)

        title = QLabel("Scanned PDF → Markdown")
        tf = title.font()
        tf.setPointSize(tf.pointSize() + 4)
        tf.setBold(True)
        title.setFont(tf)
        v.addWidget(title)

        self.drop = DropZone(self._set_pdf, self._pick_file)
        self.drop.setObjectName("dropzone")
        v.addWidget(self.drop)

        self.out_label = QLabel("")
        self.out_label.setEnabled(False)
        self.out_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(self.out_label)

        # options
        box = QGroupBox("Options")
        grid = QGridLayout(box)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)

        grid.addWidget(QLabel("Language:"), 0, 0)
        self.lang_combo = QComboBox()
        for code, name, _model in DISPLAY_LANGS:
            self.lang_combo.addItem(f"{name} ({code})", code)
        self.lang_combo.setEditable(True)
        self.lang_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        comp = QCompleter(self.lang_combo.model(), self.lang_combo)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)
        comp.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.lang_combo.setCompleter(comp)
        self.lang_combo.setToolTip(
            f"OCR language — {len(DISPLAY_LANGS)} languages; type to filter "
            "(e.g. 'german', 'serb', 'ar'), or see `pdf2md --list-langs`"
        )
        grid.addWidget(self.lang_combo, 0, 1)

        grid.addWidget(QLabel("Resolution:"), 0, 2)
        self.dpi_spin = QSpinBox()
        self.dpi_spin.setRange(100, 400)
        self.dpi_spin.setSingleStep(25)
        self.dpi_spin.setValue(200)
        self.dpi_spin.setSuffix(" dpi")
        self.dpi_spin.setToolTip("300 dpi for small print (slower), 150 dpi for speed")
        grid.addWidget(self.dpi_spin, 0, 3)

        grid.addWidget(QLabel("Pages:"), 1, 0)
        self.pages_edit = QLineEdit()
        self.pages_edit.setPlaceholderText("all (e.g. 1-3,7)")
        self.pages_edit.setToolTip("1-based page selection; empty = all pages")
        grid.addWidget(self.pages_edit, 1, 1, 1, 3)

        self.balanced_cb = QCheckBox(
            f"Balanced — tables in Markdown (extra ~{BALANCED_SIZE_MB} MB of models, downloaded once)"
        )
        self.balanced_cb.setToolTip(
            "PP-DocLayout-M + table recognition (SLANeXt/SLANet/RT-DETR).\n"
            "Without it, tables are exported as images. Models are Apache-2.0, from HuggingFace."
        )
        self.balanced_cb.toggled.connect(self._balanced_toggled)
        grid.addWidget(self.balanced_cb, 2, 0, 1, 4)
        v.addWidget(box)

        # models panel — nothing is downloaded without an explicit click / consent
        mbox = QGroupBox("Models")
        mgrid = QGridLayout(mbox)
        mgrid.setHorizontalSpacing(10)
        mgrid.setVerticalSpacing(6)
        hint = QLabel("Nothing is downloaded automatically. Models come from "
                      "HuggingFace (PaddlePaddle/*, Apache-2.0).")
        hint.setEnabled(False)
        mgrid.addWidget(hint, 0, 0, 1, 4)
        for row, prof in enumerate(("fast", "balanced", "full"), start=1):
            name = QLabel(prof)
            nf = name.font()
            nf.setBold(True)
            name.setFont(nf)
            info = QLabel("")
            status = QLabel("")
            btn = QPushButton("Download")
            btn.clicked.connect(lambda _checked=False, p=prof: self._download_profile(p))
            mgrid.addWidget(name, row, 0)
            mgrid.addWidget(info, row, 1)
            mgrid.addWidget(status, row, 2)
            mgrid.addWidget(btn, row, 3)
            self.models_rows[prof] = (info, status, btn)
        mgrid.setColumnStretch(1, 1)
        folder_row = QHBoxLayout()
        self.models_dir_label = QLabel(f"Folder: {model_cache_dir()}")
        self.models_dir_label.setEnabled(False)
        self.models_dir_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        btn_models_dir = QPushButton("Open folder")
        btn_models_dir.setToolTip("Copy model folders here to use them offline (or set PADDLE_PDX_CACHE_HOME)")
        btn_models_dir.clicked.connect(self._open_models_dir)
        folder_row.addWidget(self.models_dir_label)
        folder_row.addStretch(1)
        folder_row.addWidget(btn_models_dir)
        mgrid.addLayout(folder_row, 4, 0, 1, 4)
        v.addWidget(mbox)

        # buttons
        row = QHBoxLayout()
        self.btn_convert = QPushButton("Convert")
        self.btn_convert.setObjectName("primary")
        self.btn_convert.clicked.connect(self._start_convert)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self._cancel)
        self.btn_open_md = QPushButton("Open .md")
        self.btn_open_md.clicked.connect(self._open_md)
        self.btn_open_dir = QPushButton("Open folder")
        self.btn_open_dir.clicked.connect(self._open_dir)
        row.addWidget(self.btn_convert)
        row.addWidget(self.btn_cancel)
        row.addStretch(1)
        row.addWidget(self.btn_open_md)
        row.addWidget(self.btn_open_dir)
        v.addLayout(row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        v.addWidget(self.progress)

        self.status = QLabel("Choose a PDF and click Convert.")
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(self.status)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(800)
        self.log.setFixedHeight(130)
        self.log.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        v.addWidget(self.log)

        self.lang_combo.currentIndexChanged.connect(lambda _i: self._refresh_models())
        self.lang_combo.activated.connect(lambda _i: self._normalize_lang())
        self.lang_combo.lineEdit().editingFinished.connect(self._normalize_lang)

    # ---------------- config ----------------
    def _load_config(self):
        cfg = {}
        try:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
        lang = find_lang(str(cfg.get("lang", DEFAULT_LANG))) or DEFAULT_LANG
        idx = self.lang_combo.findData(lang)
        if idx >= 0:
            self.lang_combo.setCurrentIndex(idx)
        self.dpi_spin.setValue(int(cfg.get("dpi", 200)))
        pages = cfg.get("pages", "")
        if pages:
            self.pages_edit.setText(str(pages))
        if cfg.get("balanced") and models_present(BALANCED_MODELS):
            self.balanced_cb.blockSignals(True)
            self.balanced_cb.setChecked(True)
            self.balanced_cb.blockSignals(False)
        last_dir = cfg.get("last_dir")
        self._last_dir = Path(last_dir) if last_dir and Path(last_dir).is_dir() else Path.home()

    def _save_config(self):
        cfg = {
            "lang": self._current_lang(),
            "dpi": self.dpi_spin.value(),
            "pages": self.pages_edit.text().strip(),
            "balanced": self.balanced_cb.isChecked(),
            "last_dir": str(self._last_dir),
        }
        try:
            CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:
            pass

    def closeEvent(self, e):
        self._save_config()
        if self.proc and self.proc.state() != QProcess.ProcessState.NotRunning:
            self.proc.kill()
            self.proc.waitForFinished(2000)
        super().closeEvent(e)

    # ---------------- input ----------------
    def _pick_file(self):
        if self._busy():
            return
        f, _ = QFileDialog.getOpenFileName(
            self, "Choose a PDF", str(self._last_dir),
            "PDF and images (*.pdf *.png *.jpg *.jpeg *.bmp *.tif *.tiff);;All files (*)",
        )
        if f:
            self._set_pdf(Path(f))

    def _set_pdf(self, path: Path):
        if self._busy():
            return
        if not path.is_file():
            self._log(f"Not a file: {path}")
            return
        if path.suffix.lower() not in SUPPORTED_SUFFIX:
            self._log(f"Unsupported file type: {path.name} (need PDF or image)")
            return
        self.pdf = path
        self._last_dir = path.parent
        self.md_path = None
        self.out_dir = None
        self.btn_open_md.setEnabled(False)
        self.btn_open_dir.setEnabled(False)
        self.progress.setValue(0)
        self.drop.name_label.setText(path.name)
        meta = [path.suffix.lower().lstrip(".").upper(), f"{path.stat().st_size / 1024:.0f} KB"]
        if path.suffix.lower() == ".pdf":
            try:
                import pypdfium2 as pdfium
                doc = pdfium.PdfDocument(str(path))
                try:
                    meta.insert(1, f"{len(doc)} p.")
                finally:
                    doc.close()
            except Exception as exc:
                meta.append(f"(page count unknown: {exc})")
        self.drop.meta_label.setText(" · ".join(meta))
        self.drop.meta_label.setEnabled(True)
        out = path.parent / f"{path.stem}_md"
        self.out_label.setText(f"Output: {out / (path.stem + '.md')}")
        self.status.setText("Ready. Click Convert.")

    # ---------------- models panel / explicit downloads ----------------
    def _current_lang(self) -> str:
        code = find_lang(self.lang_combo.currentText())
        if code is None:
            code = find_lang(str(self.lang_combo.currentData() or ""))
        return code or DEFAULT_LANG

    def _normalize_lang(self):
        """Turn free text in the Language box into the canonical 'Name (code)' item."""
        code = find_lang(self.lang_combo.currentText())
        if code is None:
            txt = self.lang_combo.currentText().strip()
            if txt:
                hints = suggest_langs(txt)
                extra = f" Did you mean: {', '.join(hints)}?" if hints else ""
                self.status.setText(f"Unknown language: {txt!r}.{extra}")
                self._log(f"[gui] Unknown language {txt!r}.{extra} "
                          f"Use `pdf2md --list-langs` to see all codes.")
            return
        idx = self.lang_combo.findData(code)
        if idx >= 0:
            self.lang_combo.blockSignals(True)
            self.lang_combo.setCurrentIndex(idx)
            self.lang_combo.blockSignals(False)
        self._refresh_models()

    def _refresh_models(self):
        """Update the Models panel (status + Download buttons) for the current language."""
        if not self.models_rows:
            return
        lang = self._current_lang()
        busy = self._busy()
        for prof, (info, status, btn) in self.models_rows.items():
            names = profile_models(prof, lang)
            missing = missing_models(names)
            info.setText(f"{len(names)} models · {format_size(models_size_mb(names))}")
            if not missing:
                status.setText("✓ downloaded")
                btn.setText("Downloaded")
                btn.setEnabled(False)
            else:
                status.setText("not downloaded" if len(missing) == len(names)
                               else f"partial ({len(names) - len(missing)}/{len(names)})")
                btn.setText(f"Download {format_size(models_size_mb(missing))}")
                btn.setEnabled(not busy)
        try:
            self.models_dir_label.setText(f"Folder: {model_cache_dir()}")
        except Exception:
            pass

    def _confirm_download(self, profile: str, missing: list[str]) -> bool:
        """Consent dialog before downloading models; True if the user agreed."""
        size = format_size(models_size_mb(missing))
        shown = missing if len(missing) <= 6 else missing[:6] + [f"… (+{len(missing) - 6} more)"]
        bullets = "\n".join(f"  - {m}" for m in shown)
        r = QMessageBox.question(
            self,
            "Download models",
            f"The '{profile}' profile needs {size} of models that are not downloaded yet:\n\n"
            f"{bullets}\n\n"
            "Source: HuggingFace (PaddlePaddle/*), license Apache-2.0.\n"
            f"They will be stored in {model_cache_dir()}.\n\n"
            "Download now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        return r == QMessageBox.StandardButton.Yes

    def _download_profile(self, profile: str):
        """Download button in the Models panel."""
        if self._busy():
            return
        missing = missing_models(profile_models(profile, self._current_lang()))
        if not missing:
            self.status.setText(f"'{profile}' models are already downloaded.")
            self._refresh_models()
            return
        if profile == "full" and not self._confirm_download(profile, missing):
            return
        self.after_download = ""
        self._start_download(profile)

    def _start_download(self, profile: str):
        self.download_profile = profile
        missing = missing_models(profile_models(profile, self._current_lang()))
        size = format_size(models_size_mb(missing)) if missing else "0 MB"
        args = _cli_command(
            "--download-only", "--profile", profile,
            "--lang", self._current_lang(), "--events",
        )
        self._log(f"[gui] Downloading models for profile '{profile}' (~{size})…")
        self._launch(args, mode="download")

    def _balanced_toggled(self, checked: bool):
        if not checked:
            return
        missing = missing_models(profile_models("balanced", self._current_lang()))
        if not missing:
            self._log(f"[gui] Balanced models already cached in {model_cache_dir()}.")
            return
        if not self._confirm_download("balanced", missing):
            self.balanced_cb.blockSignals(True)
            self.balanced_cb.setChecked(False)
            self.balanced_cb.blockSignals(False)
            return
        self.after_download = ""
        self._start_download("balanced")

    # ---------------- convert ----------------
    def _start_convert(self):
        if self._busy():
            return
        if not self.pdf:
            self.status.setText("Choose a PDF first.")
            return
        if find_lang(self.lang_combo.currentText()) is None:
            self._normalize_lang()
            self._log("[gui] Pick a language from the list before converting.")
            return
        profile = "balanced" if self.balanced_cb.isChecked() else "fast"
        missing = missing_models(profile_models(profile, self._current_lang()))
        if missing:
            if not self._confirm_download(profile, missing):
                self.status.setText("Cancelled — models not downloaded.")
                self._log("[gui] No models downloaded (declined).")
                return
            self.after_download = "convert"
            self._start_download(profile)
            return
        self._run_convert()

    def _run_convert(self, keep_log: bool = False):
        if not self.pdf:
            return
        self._save_config()
        self.md_path = None
        self.out_dir = None
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        if not keep_log:
            self.log.clear()
        args = _cli_command(
            str(self.pdf),
            "--profile", "balanced" if self.balanced_cb.isChecked() else "fast",
            "--lang", self._current_lang(),
            "--dpi", str(self.dpi_spin.value()),
            "--events",
        )
        pages = self.pages_edit.text().strip()
        if pages:
            args += ["--pages", pages]
        self._launch(args, mode="convert")

    def _launch(self, args: list[str], mode: str):
        self.cancelled = False
        self.proc_mode = mode
        self._buf = ""
        self._last_line = ""
        self.total_pages = 0

        proc = QProcess(self)
        proc.setProgram(args[0])
        proc.setArguments(args[1:])
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        proc.setProcessEnvironment(env)
        proc.readyReadStandardError.connect(self._on_stderr)
        proc.readyReadStandardOutput.connect(self._on_stderr)
        proc.finished.connect(self._on_finished)
        proc.errorOccurred.connect(self._on_proc_error)
        self.proc = proc
        self._set_running(True)
        self.progress.setRange(0, 0)  # indeterminate while starting / downloading
        if mode == "download":
            self.status.setText(f"Downloading '{self.download_profile}' models… (may take a few minutes)")
        else:
            self.status.setText("Loading models…")
        proc.start()

    def _cancel(self):
        if self.proc and self.proc.state() != QProcess.ProcessState.NotRunning:
            self.cancelled = True
            self.proc.kill()
            self._log("[gui] Cancelled.")
            self.status.setText("Cancelled.")
        if self.proc_mode == "download":
            self.balanced_cb.blockSignals(True)
            self.balanced_cb.setChecked(False)
            self.balanced_cb.blockSignals(False)

    def _busy(self) -> bool:
        return self.proc is not None and self.proc.state() != QProcess.ProcessState.NotRunning

    def _set_running(self, running: bool):
        self.btn_convert.setEnabled(not running)
        self.btn_cancel.setEnabled(running)
        self.lang_combo.setEnabled(not running)
        self.dpi_spin.setEnabled(not running)
        self.pages_edit.setEnabled(not running)
        self.balanced_cb.setEnabled(not running)
        if not running:
            self.drop.set_idle()
            self.btn_open_md.setEnabled(bool(self.md_path and self.md_path.exists()))
            self.btn_open_dir.setEnabled(bool(self.out_dir and self.out_dir.exists()))
        self._refresh_models()

    # ---------------- process output ----------------
    def _on_stderr(self):
        if not self.proc:
            return
        raw = bytes(self.proc.readAllStandardError()) + bytes(self.proc.readAllStandardOutput())
        if not raw:
            return
        text = ANSI_RE.sub("", raw.decode("utf-8", "replace"))
        self._buf += text
        parts = SPLIT_RE.split(self._buf)
        self._buf = parts[-1]
        for line in parts[:-1]:
            line = line.strip()
            if not line:
                continue
            if line.startswith("@@EV "):
                try:
                    self._handle_event(json.loads(line[5:]))
                except Exception as exc:
                    self._log(f"[gui] cannot parse event: {exc} :: {line[:120]}")
                continue
            if "Fetching " in line and "100%" not in line:
                continue
            if line == self._last_line:
                continue
            self._last_line = line
            self._log(line)

    def _handle_event(self, ev: dict):
        t = ev.get("t")
        if t == "plan":
            self.total_pages = int(ev.get("pages") or 0)
            self.progress.setRange(0, max(1, self.total_pages))
            self.progress.setValue(0)
            self.status.setText(f"0/{self.total_pages} pages — loading models…")
        elif t == "page":
            done, total = int(ev.get("done", 0)), int(ev.get("total", 0)) or self.total_pages
            if total:
                self.progress.setRange(0, total)
                self.progress.setValue(done)
            self.status.setText(
                f"Page {ev.get('page', done)}/{total} — {ev.get('sec', 0)} s (total {done}/{total})"
            )
        elif t == "page_failed":
            self._log(f"[gui] Page {ev.get('page')} failed: {ev.get('msg')}")
        elif t == "done":
            self.md_path = Path(ev["md"])
            self.out_dir = Path(ev.get("out_dir", self.md_path.parent))
            if self.progress.maximum() <= 1:
                self.progress.setRange(0, 1)
                self.progress.setValue(1)
            self.status.setText(
                f"Done ✓  {ev.get('pages')} p., {ev.get('chars')} chars, "
                f"{ev.get('images')} images, {ev.get('sec')} s → {self.md_path.name}"
            )
            self._log(f"[gui] Markdown: {self.md_path}")
        elif t == "downloading":
            models = ev.get("models") or []
            self._log(f"[gui] Fetching {len(models)} model(s) (~{ev.get('size_mb', 0)} MB): "
                      f"{', '.join(models)}")
        elif t == "missing_models":
            models = ev.get("models") or []
            self.status.setText(f"Models not downloaded: {', '.join(models)}")
            self._log(f"[gui] Missing models: {', '.join(models)} — "
                      f"use the Models panel to download them.")
        elif t == "downloaded":
            self._log(f"[gui] Models ready ({ev.get('seconds')} s).")
        elif t == "error":
            self.status.setText(f"Error: {ev.get('msg')}")
            self._log(f"[gui] ERROR: {ev.get('msg')}")

    def _on_proc_error(self, err):
        if self.cancelled:
            return
        self._log(f"[gui] Process error: {err}")

    def _on_finished(self, exit_code: int, exit_status):
        mode = self.proc_mode
        ok = exit_code == 0 and exit_status == QProcess.ExitStatus.NormalExit
        if self.cancelled:
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
            self._set_running(False)
            self._maybe_quit()
            return

        if mode == "download":
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
            prof = self.download_profile or "fast"
            ready = ok and models_present(profile_models(prof, self._current_lang()))
            if ready:
                self.status.setText(f"Models for '{prof}' are ready — works offline now ✓")
                self._log(f"[gui] '{prof}' download finished ✓ — conversion now works offline "
                          f"(no network needed)")
                self._set_running(False)
                if self.after_download == "convert":
                    self.after_download = ""
                    self._run_convert(keep_log=True)
                    return
            else:
                self.status.setText(f"Model download for '{prof}' failed (see log).")
                self._log(f"[gui] '{prof}' download failed — nothing was activated.")
                self._set_running(False)
            self._maybe_quit()
            return

        # convert
        if ok and self.md_path:
            self.progress.setValue(self.progress.maximum())
        elif not ok:
            self.status.setText(f"Conversion failed (exit {exit_code}) — see log.")
        self._set_running(False)
        self._maybe_quit()

    def _maybe_quit(self):
        if self._quit_on_done:
            QTimer.singleShot(500, self._final_shot)

    def _final_shot(self):
        if self._screenshot_path:
            try:
                self.grab().save(self._screenshot_path + ".done.png")
            except Exception:
                pass
        self.close()

    # ---------------- helpers ----------------
    def _log(self, text: str):
        for ln in str(text).splitlines() or [""]:
            self.log.appendPlainText(ln)
            self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def _open_md(self):
        if self.md_path and self.md_path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.md_path)))

    def _open_dir(self):
        if self.out_dir and self.out_dir.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.out_dir)))

    def _open_models_dir(self):
        d = model_cache_dir()
        try:
            d.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(d)))

    def _schedule_screenshot(self, path: str):
        self._screenshot_path = path

        def shot():
            self._save_config()
            ok = self.grab().save(path)
            print(f"[gui] screenshot {'-> ' + path if ok else 'FAILED'}")
            if not self._busy():
                self.close()

        QTimer.singleShot(1200, shot)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "-h" in argv or "--help" in argv:
        print(USAGE)
        return 0
    if "--version" in argv:
        print(f"pdf2md-gui {__version__}")
        return 0

    auto_file = None
    auto_start = False
    screenshot = None
    auto_cancel_ms = 0
    auto_balance = False
    auto_answer = None
    auto_download = None
    quit_on_done = False
    rest = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--auto-file" and i + 1 < len(argv):
            auto_file = argv[i + 1]; i += 2
        elif a == "--auto-start":
            auto_start = True; i += 1
        elif a == "--screenshot" and i + 1 < len(argv):
            screenshot = argv[i + 1]; i += 2
        elif a == "--auto-cancel-after" and i + 1 < len(argv):
            auto_cancel_ms = int(argv[i + 1]); i += 2
        elif a == "--auto-balanced":
            auto_balance = True; i += 1
        elif a == "--auto-answer" and i + 1 < len(argv):
            auto_answer = argv[i + 1]; i += 2
        elif a == "--auto-download" and i + 1 < len(argv):
            auto_download = argv[i + 1]; i += 2
        elif a == "--quit-on-done":
            quit_on_done = True; i += 1
        elif a and not a.startswith("-") and Path(a).is_file():
            auto_file = a; i += 1
        else:
            rest.append(a); i += 1

    if auto_answer in ("yes", "no"):
        btn = QMessageBox.StandardButton.Yes if auto_answer == "yes" else QMessageBox.StandardButton.No
        QMessageBox.question = staticmethod(lambda *a, **k: btn)  # test hook

    app = QApplication([sys.argv[0]] + rest)
    app.setApplicationName("pdf2md-gui")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("pdf2md-gui")
    w = MainWindow()
    w._quit_on_done = quit_on_done
    w.show()
    if auto_file:
        w._set_pdf(Path(auto_file).expanduser())
    if auto_balance:
        w.balanced_cb.setChecked(True)
    if auto_download:
        QTimer.singleShot(300, lambda: w._download_profile(auto_download))
    if auto_cancel_ms:
        QTimer.singleShot(auto_cancel_ms, w._cancel)
    if auto_start:
        QTimer.singleShot(400, w._start_convert)
    if screenshot:
        w._schedule_screenshot(screenshot)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

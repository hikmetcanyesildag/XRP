# -*- coding: utf-8 -*-
"""İşlem kuyruğu sayfası — dosya listesi, kontroller, sürükle bırak."""
import os

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QMessageBox, QPushButton,
    QRadioButton, QScrollArea, QVBoxLayout, QWidget,
)

from app.constants import (
    SUPPORTED_EXTS, STATUS_COMPLETED, STATUS_ERROR, STATUS_PENDING,
    STATUS_PAUSED, STATUS_CANCELED,
)
from app.core import media
from app.ui.widgets import (
    DropArea, PageHeader, StatusChip, file_icon_name, human_duration,
    human_size, qta_icon,
)


class QueueItemWidget(QWidget):
    """Kuyruktaki tek dosyayı gösteren kart."""

    remove_requested = Signal(int)
    retry_requested = Signal(int)
    preview_requested = Signal(int)
    open_folder_requested = Signal(int)
    stream_select_requested = Signal(int)

    def __init__(self, item: dict, page, parent=None):
        super().__init__(parent)
        self.item_id = item["id"]
        self.page = page
        self.setAutoFillBackground(False)

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 10, 10, 10)
        root.setSpacing(12)

        # dosya simgesi
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(34, 34)
        root.addWidget(self.icon_label)

        # orta kısım
        mid = QVBoxLayout()
        mid.setSpacing(4)
        top_row = QHBoxLayout()
        self.name_label = QLabel(os.path.basename(item["path"]))
        self.name_label.setStyleSheet("font-weight: 600; font-size: 13.5px;")
        self.status_chip = StatusChip(item.get("status"))
        top_row.addWidget(self.name_label, 1)
        top_row.addWidget(self.status_chip)
        mid.addLayout(top_row)

        from PySide6.QtWidgets import QProgressBar
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(int(item.get("progress") or 0))
        mid.addWidget(self.progress)

        self.meta_label = QLabel(self._meta_text(item))
        self.meta_label.setStyleSheet("color: #8b93a7; font-size: 11.5px;")
        self.meta_label.setWordWrap(True)
        mid.addWidget(self.meta_label)
        root.addLayout(mid, 1)

        # sağ butonlar
        btns = QVBoxLayout()
        btns.setSpacing(4)
        row1 = QHBoxLayout()
        self.btn_retry = self._tool_btn("fa5s.redo", "Yeniden işle")
        self.btn_remove = self._tool_btn("fa5s.times", "Kuyruktan kaldır")
        self.btn_stream = self._tool_btn("fa5s.sliders-h", "Ses kanalı seç")
        row1.addWidget(self.btn_retry)
        row1.addWidget(self.btn_stream)
        row1.addWidget(self.btn_remove)
        row2 = QHBoxLayout()
        self.btn_preview = self._tool_btn("fa5s.eye", "Önizle")
        self.btn_folder = self._tool_btn("fa5s.folder-open", "Çıktı klasörünü aç")
        row2.addWidget(self.btn_preview)
        row2.addWidget(self.btn_folder)
        btns.addLayout(row1)
        btns.addLayout(row2)
        root.addLayout(btns)

        self.btn_retry.clicked.connect(lambda: self.retry_requested.emit(self.item_id))
        self.btn_remove.clicked.connect(lambda: self.remove_requested.emit(self.item_id))
        self.btn_preview.clicked.connect(lambda: self.preview_requested.emit(self.item_id))
        self.btn_folder.clicked.connect(lambda: self.open_folder_requested.emit(self.item_id))
        self.btn_stream.clicked.connect(lambda: self.stream_select_requested.emit(self.item_id))

        self.refresh(item)

    def _tool_btn(self, icon, tooltip):
        from PySide6.QtWidgets import QToolButton
        b = QToolButton()
        b.setToolTip(tooltip)
        b.setIcon(qta_icon(icon, "#8b93a7"))
        b.setStyleSheet("QToolButton { background: transparent; border: none; padding: 4px; }"
                        "QToolButton:hover { background: rgba(139,92,246,0.12); border-radius: 6px; }")
        b.setAutoRaise(True)
        return b

    def _meta_text(self, item: dict) -> str:
        parts = []
        if item.get("file_size"):
            parts.append(human_size(item["file_size"]))
        if item.get("duration_sec"):
            parts.append(human_duration(item["duration_sec"]))
        if item.get("model"):
            parts.append(f"Model: {item['model']}")
        if item.get("device"):
            parts.append("GPU" if item["device"] == "gpu" else "CPU")
        if item.get("error"):
            parts.append(f"Hata: {item['error'][:120]}")
        if item.get("output_paths"):
            parts.append(f"{len(item['output_paths'])} çıktı dosyası")
        return "  •  ".join(parts) if parts else os.path.dirname(item["path"])

    def refresh(self, item: dict):
        status = item.get("status")
        self.status_chip.set_status(status)
        self.progress.setValue(int(item.get("progress") or 0))
        self.meta_label.setText(self._meta_text(item))
        color = "#8b93a7"
        self.icon_label.setPixmap(qta_icon(file_icon_name(item["path"]), color).pixmap(30, 30))
        self.btn_retry.setVisible(status in (STATUS_ERROR, STATUS_CANCELED, STATUS_COMPLETED))
        self.btn_preview.setVisible(status == STATUS_COMPLETED and bool(item.get("segments")))
        self.btn_folder.setVisible(status == STATUS_COMPLETED and bool(item.get("output_paths")))
        self.btn_stream.setVisible(status in (STATUS_PENDING,))

    def set_progress(self, info: dict):
        pct = info.get("pct")
        if pct is not None:
            self.progress.setValue(int(min(100, pct)))
            pct_text = f"%{pct:.1f}"
        else:
            pct_text = "…"
        processed = human_duration(info.get("processed"))
        elapsed = info.get("elapsed") or 0
        el_text = f"{int(elapsed // 60)}:{int(elapsed % 60):02d}"
        eta = info.get("eta")
        # ETA henüz hesaplanamıyorsa yanıltıcı süre gösterme
        if eta is not None:
            self.meta_label.setText(
                f"İşlenen ses: {processed}  •  Geçen: {el_text}  •  "
                f"Tahmini kalan: {int(eta // 60)}:{int(eta % 60):02d}  •  {pct_text}")
        else:
            self.meta_label.setText(
                f"İşlenen ses: {processed}  •  Geçen: {el_text}  •  {pct_text}")

    def set_detail(self, status: str, detail: str):
        self.status_chip.set_status(status)
        if detail:
            self.meta_label.setText(f"{detail}")


class QueuePage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx  # MainWindow: settings, db, worker erişimi
        self.item_widgets = {}
        self.uses_gpu = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        layout.addWidget(PageHeader(
            "İşlem Kuyruğu",
            "Dosyaları sürükleyin, klasör ekleyin veya aşağıdaki butonları kullanın"))

        # ---- kontrol çubuğu ----
        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.btn_add = self._button("Dosya Ekle", "fa5s.plus", "primary")
        self.btn_folder = self._button("Klasör Ekle", "fa5s.folder-open", "")
        self.btn_start = self._button("Kuyruğu Başlat", "fa5s.play", "primary")
        self.btn_pause = self._button("Duraklat", "fa5s.pause", "")
        self.btn_resume = self._button("Devam Et", "fa5s.forward", "")
        self.btn_cancel = self._button("Seçili İşlemi İptal Et", "fa5s.ban", "")
        self.btn_stop = self._button("Tümünü Durdur", "fa5s.stop", "danger")
        self.btn_clear_pending = self._button("Bekleyenleri Temizle", "fa5s.eraser", "ghost")
        self.btn_clear_done = self._button("Tamamlananları Temizle", "fa5s.check-double", "ghost")
        self.btn_retry_errors = self._button("Hatalıları Yeniden İşle", "fa5s.redo", "ghost")
        self.btn_open_out = self._button("Çıktı Klasörünü Aç", "fa5s.external-link-alt", "ghost")
        self.btn_zip = self._button("Tümünü ZIP Olarak Kaydet", "fa5s.file-archive", "ghost")

        from PySide6.QtWidgets import QMenu
        self.btn_cancel.setText("İptal")
        self.btn_stop.setText("Durdur")
        self.btn_start.setText("Başlat")
        for b in (self.btn_add,self.btn_folder,self.btn_start,self.btn_pause,self.btn_resume,self.btn_cancel,self.btn_stop):
            controls.addWidget(b)
        controls.addStretch()
        more=QPushButton("Diğer")
        menu=QMenu(more)
        for b in (self.btn_open_out,self.btn_zip,self.btn_retry_errors,self.btn_clear_done,self.btn_clear_pending):
            b.setParent(self)
            b.hide()
            menu.addAction(b.text(),b.click)
        more.setMenu(menu)
        controls.addWidget(more)
        layout.addLayout(controls)

        self.drop_area = DropArea()
        self.drop_area.files_dropped.connect(self.add_files)
        layout.addWidget(self.drop_area)

        # ---- liste ----
        self.list_widget = QListWidget()
        self.list_widget.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.list_widget.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.list_widget.setUniformItemSizes(False)
        self.list_widget.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list_widget.model().rowsMoved.connect(self._on_rows_moved)
        layout.addWidget(self.list_widget, 1)

        self.empty_label = QLabel("Kuyruk boş. Dosya ekleyerek başlayın.")
        self.empty_label.setStyleSheet("color: #8b93a7; font-size: 14px;")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_label)
        self.empty_label.hide()

        # buton bağlantıları
        self.btn_add.clicked.connect(self.choose_files)
        self.btn_folder.clicked.connect(self.choose_folder)
        self.btn_start.clicked.connect(ctx.start_queue)
        self.btn_pause.clicked.connect(ctx.pause_queue)
        self.btn_resume.clicked.connect(ctx.resume_queue)
        self.btn_cancel.clicked.connect(ctx.cancel_current)
        self.btn_stop.clicked.connect(ctx.stop_queue)
        self.btn_clear_pending.clicked.connect(self.clear_pending)
        self.btn_clear_done.clicked.connect(self.clear_completed)
        self.btn_retry_errors.clicked.connect(ctx.retry_errors)
        self.btn_open_out.clicked.connect(ctx.open_output_folder)
        self.btn_zip.clicked.connect(ctx.save_all_as_zip)

        self.refresh()

    # ------------------------------------------------------------------
    def _button(self, text, icon, kind=""):
        b = QPushButton(text)
        if kind:
            b.setObjectName(kind)
        b.setIcon(qta_icon(icon, "#ffffff" if kind == "primary" else "#c7cdd9"))
        return b

    # ------------------------------------------------------------------
    # Dosya ekleme
    # ------------------------------------------------------------------
    def add_files(self, paths: list[str]):
        added = 0
        for p in paths:
            if os.path.splitext(p)[1].lower() not in SUPPORTED_EXTS:
                continue
            if self.ctx.db.add_item(p):
                added += 1
        if added:
            self.ctx.worker.wake_up()
            self.refresh()
            self.ctx.update_stats()
        self.ctx.switch_page("queue")
        if not added: self.ctx.statusBar().showMessage("Dosya zaten kuyrukta veya biçimi desteklenmiyor.",5000)

    def choose_files(self):
        exts = " ".join(f"*{e}" for e in sorted(SUPPORTED_EXTS))
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Dosya seç", "", f"Desteklenen medya ({exts})")
        if paths:
            self.add_files(paths)

    def choose_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Klasör seç")
        if not d:
            return
        include_sub = self.ctx.settings.get("include_subfolders")
        found = []
        if include_sub:
            for root, _dirs, files in os.walk(d):
                for f in files:
                    p = os.path.join(root, f)
                    if os.path.splitext(p)[1].lower() in SUPPORTED_EXTS:
                        found.append(p)
        else:
            for f in os.listdir(d):
                p = os.path.join(d, f)
                if os.path.isfile(p) and os.path.splitext(p)[1].lower() in SUPPORTED_EXTS:
                    found.append(p)
        if not found:
            QMessageBox.information(self, "Transkript Studio",
                                    "Seçilen klasörde desteklenen dosya bulunamadı.")
            return
        self.add_files(found)

    # ------------------------------------------------------------------
    # Liste yönetimi
    # ------------------------------------------------------------------
    def refresh(self):
        items = self.ctx.db.get_items()
        self.item_widgets.clear()
        self.list_widget.clear()
        self._loading = True
        for item in items:
            lw = QListWidgetItem(self.list_widget)
            lw.setSizeHint(QSize(100, 96))
            widget = QueueItemWidget(item, self)
            widget.remove_requested.connect(self.remove_item)
            widget.retry_requested.connect(self.retry_item)
            widget.preview_requested.connect(self.preview_item)
            widget.open_folder_requested.connect(self.open_item_folder)
            widget.stream_select_requested.connect(self.select_stream)
            self.list_widget.setItemWidget(lw, widget)
            self.item_widgets[item["id"]] = widget
        self._loading = False
        self.empty_label.setVisible(not items)
        self.list_widget.setVisible(bool(items))
        self._update_buttons()

    def _update_buttons(self):
        running = self.ctx.worker.running
        paused = self.ctx.worker.control.paused
        self.btn_start.setVisible(not running)
        self.btn_pause.setVisible(running and not paused)
        self.btn_resume.setVisible(running and paused)
        self.btn_cancel.setVisible(running)
        self.btn_stop.setVisible(running)
        self.btn_start.setEnabled(not running)
        self.btn_pause.setEnabled(running and not paused)
        self.btn_resume.setEnabled(running and paused)
        self.btn_cancel.setEnabled(running)
        self.btn_stop.setEnabled(running)

    def _on_rows_moved(self, *args):
        if getattr(self, "_loading", False):
            return
        ids = []
        for i in range(self.list_widget.count()):
            w = self.list_widget.itemWidget(self.list_widget.item(i))
            if w:
                ids.append(w.item_id)
        self.ctx.db.reorder(ids)

    def remove_item(self, item_id: int):
        self.ctx.db.remove(item_id)
        self.refresh()
        self.ctx.update_stats()

    def retry_item(self, item_id: int):
        self.ctx.db.requeue_item(item_id)
        self.ctx.worker._attempts.pop(item_id, None)
        self.ctx.worker.wake_up()
        self.refresh()
        self.ctx.update_stats()

    def clear_pending(self):
        self.ctx.db.clear_by_status([STATUS_PENDING, STATUS_PAUSED])
        self.refresh()
        self.ctx.update_stats()

    def clear_completed(self):
        self.ctx.db.clear_by_status([STATUS_COMPLETED])
        self.refresh()
        self.ctx.update_stats()

    # ------------------------------------------------------------------
    # Öğe eylemleri
    # ------------------------------------------------------------------
    def open_item_folder(self, item_id: int):
        item = self.ctx.db.get_item(item_id)
        if item and item.get("output_paths"):
            path = item["output_paths"][0]
            self.ctx.open_in_explorer(path)

    def preview_item(self, item_id: int):
        item = self.ctx.db.get_item(item_id)
        if item and item.get("segments"):
            self.ctx.open_editor(item)

    def select_stream(self, item_id: int):
        item = self.ctx.db.get_item(item_id)
        if not item:
            return
        try:
            info = media.probe(item["path"])
        except media.MediaError as e:
            QMessageBox.warning(self, "Transkript Studio", str(e))
            return
        streams = info["audio_streams"]
        if len(streams) <= 1:
            QMessageBox.information(
                self, "Transkript Studio",
                "Bu dosyada tek bir ses kanalı var.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Ses kanalı seç")
        dlg.setMinimumWidth(420)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(f"{os.path.basename(item['path'])} — {len(streams)} ses kanalı:"))
        radios = []
        for s in streams:
            text = (f"Kanal {s['index']} — {s['codec']}, {s['channels']} kanal"
                    + (f" ({s['title'] or s['language']})" if (s["title"] or s["language"]) else ""))
            r = QRadioButton(text)
            current = item.get("audio_stream", -1)
            r.setChecked(s["index"] == (current if current != -1 else streams[0]["index"]))
            radios.append(r)
            lay.addWidget(r)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            for i, r in enumerate(radios):
                if r.isChecked():
                    self.ctx.db.update(item_id, audio_stream=streams[i]["index"])
                    break

    # ------------------------------------------------------------------
    # Worker sinyalleri
    # ------------------------------------------------------------------
    def on_item_status(self, item_id: int, status: str, detail: str):
        w = self.item_widgets.get(item_id)
        item = self.ctx.db.get_item(item_id)
        if w:
            if item:
                w.refresh(item)
                if detail:
                    w.set_detail(status, detail)
        self._update_buttons()
        self.ctx.update_stats()

    def on_item_progress(self, item_id: int, info: dict):
        w = self.item_widgets.get(item_id)
        if w:
            w.set_progress(info)

    def on_queue_finished(self):
        self._update_buttons()
        self.refresh()

# -*- coding: utf-8 -*-
"""Model yöneticisi sayfası — indirme, silme, seçim, profiller."""
import os

from PySide6.QtCore import Qt, QThread, Signal
import threading
from PySide6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLabel, QMessageBox, QProgressBar,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from app.constants import MODELS, PROFILES
from app.core.models import model_manager, DownloadCanceled
from app.ui.widgets import PageHeader, qta_icon


class ModelDownloadWorker(QThread):
    progress = Signal(str, object, object, str)   # model, done, total, file
    finished_ok = Signal(str)
    failed = Signal(str, str)

    def __init__(self, model_name: str, parent=None):
        super().__init__(parent)
        self.model_name = model_name
        self._cancel_event = threading.Event()

    def cancel(self):
        self._cancel_event.set()

    def run(self):
        try:
            mm = model_manager()

            def prog(done, total, fname):
                self.progress.emit(self.model_name, done, total, fname)

            mm.download(self.model_name, prog, self._cancel_event)
            self.finished_ok.emit(self.model_name)
        except DownloadCanceled:
            # iptal — arayüzü temizlemek için bitmiş gibi haber ver
            self.finished_ok.emit(self.model_name)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(self.model_name, str(e))


class ModelCard(QWidget):
    def __init__(self, name: str, page, parent=None):
        super().__init__(parent)
        self.name = name
        self.page = page
        self.setObjectName("card")
        self.setStyleSheet("#card { border-radius: 14px; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        info = MODELS[name]
        title_row = QHBoxLayout()
        self.title = QLabel(info["label"])
        self.title.setStyleSheet("font-size: 16px; font-weight: 700;")
        self.badge = QLabel()
        self.badge.setStyleSheet("font-size: 11px; font-weight: 600; padding: 3px 10px;"
                                 "border-radius: 10px;")
        title_row.addWidget(self.title)
        title_row.addStretch(1)
        title_row.addWidget(self.badge)
        layout.addLayout(title_row)

        stats = QLabel(
            f"İndirme: ~{info['size_mb']} MB   •   VRAM: {info['vram_gb']}   •   "
            f"Hız: {info['speed']}   •   {info['quality']}")
        stats.setStyleSheet("color: #8b93a7; font-size: 12px;")
        stats.setWordWrap(True)
        layout.addWidget(stats)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.hide()
        self.progress_label = QLabel()
        self.progress_label.setStyleSheet("color: #8b93a7; font-size: 11px;")
        self.progress_label.hide()
        layout.addWidget(self.progress)
        layout.addWidget(self.progress_label)

        btns = QHBoxLayout()
        self.btn_use = QPushButton("Bu modeli kullan")
        self.btn_use.setObjectName("primary")
        self.btn_use.setIcon(qta_icon("fa5s.check", "#ffffff"))
        self.btn_download = QPushButton("İndir")
        self.btn_download.setIcon(qta_icon("fa5s.download", "#c7cdd9"))
        self.btn_delete = QPushButton("Sil")
        self.btn_delete.setObjectName("danger")
        self.btn_delete.setIcon(qta_icon("fa5s.trash", "#f2555a"))
        btns.addWidget(self.btn_use)
        btns.addWidget(self.btn_download)
        btns.addWidget(self.btn_delete)
        layout.addLayout(btns)

        self.btn_use.clicked.connect(lambda: page.select_model(name))
        self.btn_download.clicked.connect(lambda: page.download_model(name))
        self.btn_delete.clicked.connect(lambda: page.delete_model(name))
        self.refresh()

    def refresh(self):
        mm = model_manager()
        downloaded = mm.is_downloaded(self.name)
        current = self.page.ctx.settings.get("model") == self.name
        if downloaded:
            self.badge.setText(f"İndirildi ({mm.local_size_mb(self.name)} MB)")
            self.badge.setStyleSheet(
                "font-size: 11px; font-weight: 600; padding: 3px 10px;"
                "border-radius: 10px; background: rgba(62,207,111,0.15); color: #3ecf6f;")
            self.btn_download.hide()
            self.btn_delete.show()
            self.btn_use.setEnabled(True)
        else:
            self.badge.setText("İndirilmedi")
            self.badge.setStyleSheet(
                "font-size: 11px; font-weight: 600; padding: 3px 10px;"
                "border-radius: 10px; background: rgba(139,147,167,0.15); color: #8b93a7;")
            self.btn_download.show()
            self.btn_delete.hide()
            self.btn_use.setEnabled(False)
        if current:
            self.title.setText(f"{MODELS[self.name]['label']}  ✓")
            self.setStyleSheet(
                "#card { border-radius: 14px; border: 2px solid rgba(139,92,246,0.6); }")
        else:
            self.title.setText(MODELS[self.name]["label"])
            self.setStyleSheet("#card { border-radius: 14px; }")


class ModelsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.download_workers = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)
        layout.addWidget(PageHeader(
            "Model Yöneticisi",
            "Modeller ilk kullanımda indirilir ve yerel olarak saklanır — tekrar indirilmez"))

        # hazır profiller
        prof_row = QHBoxLayout()
        prof_label = QLabel("Hazır profiller:")
        prof_label.setStyleSheet("font-weight: 600;")
        prof_row.addWidget(prof_label)
        for key, prof in PROFILES.items():
            b = QPushButton(f"{prof['label']} ({MODELS[prof['model']]['label']})")
            b.setToolTip(prof["desc"])
            b.clicked.connect(lambda _=False, m=prof["model"]: self.select_model(m))
            prof_row.addWidget(b)
        prof_row.addStretch(1)
        layout.addLayout(prof_row)

        # model kartları
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; }")
        holder = QWidget()
        grid = QGridLayout(holder)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(14)
        self.cards = {}
        for i, name in enumerate(MODELS):
            card = ModelCard(name, self)
            self.cards[name] = card
            grid.addWidget(card, i // 2, i % 2)
        scroll.setWidget(holder)
        layout.addWidget(scroll, 1)

    def refresh(self):
        for card in self.cards.values():
            card.refresh()

    def select_model(self, name: str):
        self.ctx.settings.set("model", name)
        self.ctx.settings.save()
        self.refresh()

    def download_model(self, name: str):
        if name in self.download_workers:
            return
        card = self.cards[name]
        card.progress.show()
        card.progress_label.show()
        card.btn_download.setText("İptal")

        worker = ModelDownloadWorker(name, self)
        self.download_workers[name] = (worker, card)

        def on_progress(_n, done, total, fname):
            if total > 0:
                card.progress.setRange(0, 100)
                card.progress.setValue(int(done / total * 100))
                card.progress_label.setText(
                    f"İndiriliyor: {fname} — {done / (1024*1024):.0f} / {total / (1024*1024):.0f} MB")
            else:
                card.progress.setRange(0, 0)  # belirsiz
                card.progress_label.setText(f"İndiriliyor: {fname}")

        def on_ok(n):
            self._cleanup_download(n)
            self.refresh()

        def on_fail(n, msg):
            self._cleanup_download(n)
            QMessageBox.warning(self, "Transkript Studio",
                                f"Model indirilemedi:\n{msg}")
            self.refresh()

        worker.progress.connect(on_progress)
        worker.finished_ok.connect(on_ok)
        worker.failed.connect(on_fail)
        card.btn_download.clicked.disconnect()
        card.btn_download.clicked.connect(worker.cancel)
        worker.start()

    def _cleanup_download(self, name: str):
        if name in self.download_workers:
            worker, card = self.download_workers.pop(name)
            card.progress.hide()
            card.progress_label.hide()
            card.btn_download.setText("İndir")
            try:
                card.btn_download.clicked.disconnect()
            except RuntimeError:
                pass
            card.btn_download.clicked.connect(lambda: self.download_model(name))

    def delete_model(self, name: str):
        if name == self.ctx.settings.get("model"):
            QMessageBox.warning(self, "Transkript Studio",
                                "Kullanımdaki model silinemez. Önce başka bir model seçin.")
            return
        mm = model_manager()
        if mm.delete(name):
            self.refresh()

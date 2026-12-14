# -*- coding: utf-8 -*-
"""Sistem bilgileri sayfası."""
import shutil

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout, QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout,
    QWidget,
)

from app import __version__
from app.constants import APP_DATA_DIR, MODELS_DIR, DB_PATH, SETTINGS_PATH, MODELS, PROFILES
from app.core.hardware import hardware_info
from app.core.models import model_manager
from app.ui.widgets import PageHeader, human_size


class SystemInfoPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.addWidget(PageHeader(
            "Sistem Bilgileri",
            "Uygulama başlatıldığında donanım otomatik denetlenir"))
        layout.addSpacing(8)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; }")
        holder = QWidget()
        col = QVBoxLayout(holder)
        col.setSpacing(14)
        col.setContentsMargins(0, 0, 8, 0)

        hw = hardware_info()
        col.addWidget(self._section("Donanım", [
            ("İşlemci", hw["cpu"]),
            ("Mimari", hw["cpu_arch"]),
            ("RAM", f"{hw['ram_gb']} GB"),
            ("Ekran kartı", hw["gpu_name"] or "NVIDIA GPU bulunamadı"),
            ("GPU belleği", f"{hw['gpu_vram_mb'] / 1024:.1f} GB" if hw["gpu_vram_mb"] else "—"),
            ("Sürücü", hw["gpu_driver"] or "—"),
            ("CUDA (CTranslate2)", f"Kullanılabilir ({hw['cuda_devices']} aygıt)"
             if hw["cuda_available"] else "Kullanılamıyor — CPU modunda çalışır"),
            ("Uygun hassasiyetler", ", ".join(hw["supported_precisions"])),
        ]))

        col.addWidget(self._section("Yazılım", [
            ("Uygulama", f"Transkript Studio {__version__}"),
            ("İşletim sistemi", hw["os"]),
            ("Python", hw["python"]),
            ("Arayüz", "PySide6 (Qt 6)"),
            ("Transkripsiyon", "Faster-Whisper / CTranslate2"),
            ("Ses/video çözücü", "PyAV (FFmpeg)"),
        ]))

        mm = model_manager()
        disk_free = shutil.disk_usage(APP_DATA_DIR).free
        col.addWidget(self._section("Depolama", [
            ("Veri klasörü", APP_DATA_DIR),
            ("Model klasörü", MODELS_DIR),
            ("Veritabanı", DB_PATH),
            ("Ayar dosyası", SETTINGS_PATH),
            ("İndirilen modeller",
             ", ".join(f"{MODELS[m]['label']} ({mm.local_size_mb(m)} MB)"
                       for m in MODELS if mm.is_downloaded(m)) or "Yok"),
            ("Boş disk alanı", human_size(disk_free)),
        ]))

        gpu_note = QLabel(
            "Not: GPU hızlandırması için NVIDIA sürücüsü ve uyumlu CUDA/cuDNN "
            "kütüphaneleri gerekir. GPU kullanılamazsa uygulama otomatik olarak "
            "CPU (int8) ile devam eder, kilitlenmez.")
        gpu_note.setWordWrap(True)
        gpu_note.setStyleSheet("color: #8b93a7; font-size: 12px;")
        col.addWidget(gpu_note)
        col.addStretch(1)

        scroll.setWidget(holder)
        layout.addWidget(scroll, 1)

    def _section(self, title: str, rows: list[tuple[str, str]]) -> QFrame:
        frame = QFrame()
        frame.setObjectName("card")
        outer = QVBoxLayout(frame)
        outer.setContentsMargins(16, 14, 16, 14)
        t = QLabel(title)
        t.setStyleSheet("font-size: 15px; font-weight: 700;")
        outer.addWidget(t)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setSpacing(8)
        for key, val in rows:
            k = QLabel(key)
            k.setStyleSheet("color: #8b93a7;")
            v = QLabel(str(val))
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            form.addRow(k, v)
        outer.addLayout(form)
        return frame

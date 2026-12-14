# -*- coding: utf-8 -*-
"""Ayarlar sayfası — değişiklikler anında uygulanır ve kaydedilir."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
    QLabel, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from app.constants import MODELS, FORMATS, FORMAT_LABELS
from app.ui.widgets import PageHeader


def card(title: str) -> tuple[QFrame, QFormLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    outer = QVBoxLayout(frame)
    outer.setContentsMargins(16, 14, 16, 16)
    label = QLabel(title)
    label.setStyleSheet("font-size: 15px; font-weight: 700;")
    outer.addWidget(label)
    form = QFormLayout()
    form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
    form.setSpacing(10)
    outer.addLayout(form)
    return frame, form


class SettingsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        s = ctx.settings

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.addWidget(PageHeader("Ayarlar", "Tüm değişiklikler otomatik olarak kaydedilir"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; }")
        holder = QWidget()
        col = QVBoxLayout(holder)
        col.setSpacing(14)
        col.setContentsMargins(0, 0, 8, 0)

        # ---- Model ve Donanım ----
        c1, f1 = card("Model ve Donanım")
        self.model = QComboBox()
        for name, info in MODELS.items():
            self.model.addItem(f"{info['label']} (~{info['size_mb']} MB)", name)
        self._set_combo(self.model, s.get("model"))
        self.model.currentIndexChanged.connect(
            lambda: self._set("model", self.model.currentData()))

        self.device = QComboBox()
        self.device.addItem("Otomatik (donanıma göre)", "auto")
        self.device.addItem("GPU (NVIDIA CUDA)", "gpu")
        self.device.addItem("CPU", "cpu")
        self._set_combo(self.device, s.get("device"))
        self.device.currentIndexChanged.connect(
            lambda: self._set("device", self.device.currentData()))

        self.compute = QComboBox()
        for label, val in (("Otomatik", "auto"), ("float16 (GPU)", "float16"),
                           ("int8 (CPU)", "int8"), ("int8_float16", "int8_float16")):
            self.compute.addItem(label, val)
        self._set_combo(self.compute, s.get("compute_type"))
        self.compute.currentIndexChanged.connect(
            lambda: self._set("compute_type", self.compute.currentData()))
        f1.addRow("Model", self.model)
        f1.addRow("Donanım", self.device)
        f1.addRow("İşlem hassasiyeti", self.compute)
        col.addWidget(c1)

        # ---- Dil ----
        c2, f2 = card("Dil")
        self.language = QComboBox()
        for label, val in (("Türkçe", "tr"), ("Otomatik algıla", "auto"),
                           ("İngilizce", "en"), ("Almanca", "de"),
                           ("Arapça", "ar"), ("Fransızca", "fr")):
            self.language.addItem(label, val)
        self._set_combo(self.language, s.get("language"))
        self.language.currentIndexChanged.connect(
            lambda: self._set("language", self.language.currentData()))
        f2.addRow("Transkripsiyon dili", self.language)
        col.addWidget(c2)

        # ---- Çıktı ----
        c3, f3 = card("Çıktı")
        self.output_mode = QComboBox()
        for label, val in (("İndirilenler klasörü", "downloads"),
                           ("Kaynak dosyanın klasörü", "source"),
                           ("Masaüstü", "desktop"),
                           ("Özel klasör", "custom")):
            self.output_mode.addItem(label, val)
        self._set_combo(self.output_mode, s.get("output_mode"))
        self.output_mode.currentIndexChanged.connect(
            lambda: self._set("output_mode", self.output_mode.currentData()))

        dir_row = QHBoxLayout()
        self.custom_dir_label = QLabel(s.get("custom_output_dir") or "Seçilmedi")
        btn_dir = QPushButton("Klasör Seç…")
        btn_dir.clicked.connect(self._choose_dir)
        dir_row.addWidget(self.custom_dir_label, 1)
        dir_row.addWidget(btn_dir)
        f3.addRow("Çıktı konumu", self.output_mode)
        f3.addRow("Özel klasör", dir_row)

        fmts_row = QWidget()
        fmts_lay = QHBoxLayout(fmts_row)
        fmts_lay.setContentsMargins(0, 0, 0, 0)
        self.format_checks = {}
        for fmt in FORMATS:
            cb = QCheckBox(FORMAT_LABELS[fmt])
            cb.setChecked(fmt in (s.get("formats") or ["txt"]))
            cb.stateChanged.connect(
                lambda _st, f=fmt: self._toggle_format(f))
            self.format_checks[fmt] = cb
            fmts_lay.addWidget(cb)
        f3.addRow("Çıktı formatları", fmts_row)

        self.collision = QComboBox()
        for label, val in (("Her seferinde sor", "ask"), ("Üzerine yaz", "overwrite"),
                           ("Atla", "skip"), ("Alternatif klasöre kaydet", "alt")):
            self.collision.addItem(label, val)
        self._set_combo(self.collision, s.get("overwrite_policy"))
        self.collision.currentIndexChanged.connect(self._collision_changed)
        f3.addRow("Dosya adı çakışması", self.collision)

        self.transcript_mode = QComboBox()
        self.transcript_mode.addItem("Ham Transkript", "ham")
        self.transcript_mode.addItem("Temizlenmiş Transkript", "temiz")
        self._set_combo(self.transcript_mode, s.get("transcript_mode"))
        self.transcript_mode.currentIndexChanged.connect(
            lambda: self._set("transcript_mode", self.transcript_mode.currentData()))
        f3.addRow("Transkript modu", self.transcript_mode)

        self.keep_raw = QCheckBox("Temizlenmiş modda ham metni ayrıca koru")
        self.keep_raw.setChecked(bool(s.get("keep_raw_when_cleaned")))
        self.keep_raw.stateChanged.connect(
            lambda: self._set("keep_raw_when_cleaned", self.keep_raw.isChecked()))
        f3.addRow("", self.keep_raw)

        self.timestamps = QCheckBox("TXT içinde zaman kodları göster")
        self.timestamps.setChecked(bool(s.get("timestamps_in_txt")))
        self.timestamps.stateChanged.connect(
            lambda: self._set("timestamps_in_txt", self.timestamps.isChecked()))
        f3.addRow("", self.timestamps)

        self.zip_done = QCheckBox("Tüm işlemler bitince ZIP arşivi öner")
        self.zip_done.setChecked(bool(s.get("zip_on_complete")))
        self.zip_done.stateChanged.connect(
            lambda: self._set("zip_on_complete", self.zip_done.isChecked()))
        f3.addRow("", self.zip_done)

        self.subfolders = QCheckBox("Klasör eklerken alt klasörleri dahil et")
        self.subfolders.setChecked(bool(s.get("include_subfolders")))
        self.subfolders.stateChanged.connect(
            lambda: self._set("include_subfolders", self.subfolders.isChecked()))
        f3.addRow("", self.subfolders)
        col.addWidget(c3)

        # ---- Transkripsiyon kalitesi ----
        c4, f4 = card("Transkripsiyon Kalitesi")
        self.vad = QCheckBox("Ses aktivitesi algılama (VAD) — sessizlik uydurmalarını azaltır")
        self.vad.setChecked(bool(s.get("vad_filter")))
        self.vad.stateChanged.connect(lambda: self._set("vad_filter", self.vad.isChecked()))
        f4.addRow("", self.vad)

        self.beam = QSpinBox()
        self.beam.setRange(1, 10)
        self.beam.setValue(int(s.get("beam_size", 5)))
        self.beam.valueChanged.connect(lambda v: self._set("beam_size", v))
        f4.addRow("Işın boyutu (doğruluk/hız)", self.beam)

        self.cond_prev = QCheckBox("Önceki metni koşulla (tekrar döngüsü riski)")
        self.cond_prev.setChecked(bool(s.get("condition_on_previous_text")))
        self.cond_prev.stateChanged.connect(
            lambda: self._set("condition_on_previous_text", self.cond_prev.isChecked()))
        f4.addRow("", self.cond_prev)

        self.word_ts = QCheckBox("Kelime düzeyinde zaman kodları (JSON)")
        self.word_ts.setChecked(bool(s.get("word_timestamps")))
        self.word_ts.stateChanged.connect(
            lambda: self._set("word_timestamps", self.word_ts.isChecked()))
        f4.addRow("", self.word_ts)
        col.addWidget(c4)

        # ---- Bağlam ----
        c5, f5 = card("Bağlam (Prompt)")
        from PySide6.QtWidgets import QTextEdit
        self.extra_prompt = QTextEdit()
        self.extra_prompt.setPlainText(s.get("extra_prompt") or "")
        self.extra_prompt.setMaximumHeight(80)
        self.extra_prompt.textChanged.connect(
            lambda: self._set("extra_prompt", self.extra_prompt.toPlainText()))
        f5.addRow("Ek bağlam", self.extra_prompt)
        col.addWidget(c5)

        # ---- Bildirimler ----
        c6, f6 = card("Bildirimler")
        self.notify_file = QCheckBox("Her dosya tamamlandığında Windows bildirimi göster")
        self.notify_file.setChecked(bool(s.get("notify_per_file")))
        self.notify_file.stateChanged.connect(
            lambda: self._set("notify_per_file", self.notify_file.isChecked()))
        f6.addRow("", self.notify_file)
        self.notify_done = QCheckBox("Tüm kuyruk bitince bildir")
        self.notify_done.setChecked(bool(s.get("notify_queue_done")))
        self.notify_done.stateChanged.connect(
            lambda: self._set("notify_queue_done", self.notify_done.isChecked()))
        f6.addRow("", self.notify_done)
        self.sound_done = QCheckBox("Kuyruk bitince sesli uyarı")
        self.sound_done.setChecked(bool(s.get("sound_on_complete")))
        self.sound_done.stateChanged.connect(
            lambda: self._set("sound_on_complete", self.sound_done.isChecked()))
        f6.addRow("", self.sound_done)
        self.tray_min = QCheckBox("Kapat yerine sistem tepsisine küçült")
        self.tray_min.setChecked(bool(s.get("minimize_to_tray")))
        self.tray_min.stateChanged.connect(
            lambda: self._set("minimize_to_tray", self.tray_min.isChecked()))
        f6.addRow("", self.tray_min)
        col.addWidget(c6)

        # ---- Görünüm ----
        c7, f7 = card("Görünüm")
        self.theme = QComboBox()
        self.theme.addItem("Koyu", "dark")
        self.theme.addItem("Açık", "light")
        self._set_combo(self.theme, s.get("theme"))
        self.theme.currentIndexChanged.connect(self._theme_changed)

        self.accent = QComboBox()
        self.accent.addItem("Mor", "mor")
        self.accent.addItem("Mavi", "mavi")
        self.accent.addItem("Turkuaz", "turkuaz")
        self._set_combo(self.accent, s.get("accent"))
        self.accent.currentIndexChanged.connect(self._theme_changed)
        f7.addRow("Tema", self.theme)
        f7.addRow("Vurgu rengi", self.accent)
        col.addWidget(c7)

        col.addStretch(1)
        scroll.setWidget(holder)
        layout.addWidget(scroll, 1)

    # ------------------------------------------------------------------
    def _set_combo(self, combo, value):
        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def _set(self, key, value):
        self.ctx.settings.set(key, value)
        self.ctx.settings.save()

    def _toggle_format(self, fmt):
        selected = [f for f, cb in self.format_checks.items() if cb.isChecked()]
        if not selected:
            selected = ["txt"]
            self.format_checks["txt"].setChecked(True)
        self._set("formats", selected)

    def _collision_changed(self):
        self._set("overwrite_policy", self.collision.currentData())
        self.ctx.worker.collision_policy = self.collision.currentData()

    def _choose_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Çıktı klasörü seç")
        if d:
            self._set("custom_output_dir", d)
            self.custom_dir_label.setText(d)

    def _theme_changed(self):
        self._set("theme", self.theme.currentData())
        self._set("accent", self.accent.currentData())
        self.ctx.apply_theme()

    def refresh(self):
        self._set_combo(self.model, self.ctx.settings.get("model"))

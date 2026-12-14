# -*- coding: utf-8 -*-
"""Özel kelimeler sayfası — Whisper prompt'una bağlam sağlar."""
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton,
    QTextEdit, QVBoxLayout, QWidget,
)

from app.ui.widgets import PageHeader, qta_icon

EXAMPLE_WORDS = [
    "Business Channel Türk TV", "İşkolik", "Perspektif", "Vizyon",
    "Al Sana İş",
]


class VocabularyPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)
        layout.addWidget(PageHeader(
            "Özel Kelimeler",
            "Marka adları, konuk isimleri ve mesleki terimler — transkripsiyon "
            "motoruna bağlam olarak iletilir"))

        add_row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Yeni kelime veya terim yazın ve Enter'a basın…")
        self.input.returnPressed.connect(self.add_word)
        btn_add = QPushButton("Ekle")
        btn_add.setObjectName("primary")
        btn_add.setIcon(qta_icon("fa5s.plus", "#ffffff"))
        btn_add.clicked.connect(self.add_word)
        add_row.addWidget(self.input, 1)
        add_row.addWidget(btn_add)
        layout.addLayout(add_row)

        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        layout.addWidget(self.list, 1)

        btns = QHBoxLayout()
        btn_remove = QPushButton("Seçilenleri Sil")
        btn_remove.setObjectName("danger")
        btn_remove.setIcon(qta_icon("fa5s.trash", "#f2555a"))
        btn_remove.clicked.connect(self.remove_selected)
        btn_import = QPushButton("Listeyi İçe Aktar (TXT)")
        btn_import.clicked.connect(self.import_list)
        btn_export = QPushButton("Listeyi Dışa Aktar (TXT)")
        btn_export.clicked.connect(self.export_list)
        btn_example = QPushButton("Örnek Terimleri Ekle")
        btn_example.clicked.connect(self.add_examples)
        btns.addWidget(btn_remove)
        btns.addStretch(1)
        btns.addWidget(btn_example)
        btns.addWidget(btn_import)
        btns.addWidget(btn_export)
        layout.addLayout(btns)

        prompt_box = QVBoxLayout()
        prompt_title = QLabel("Transkripsiyona gönderilen bağlam (önizleme):")
        prompt_title.setStyleSheet("font-weight: 600;")
        self.prompt_preview = QTextEdit()
        self.prompt_preview.setReadOnly(True)
        self.prompt_preview.setMaximumHeight(100)
        prompt_box.addWidget(prompt_title)
        prompt_box.addWidget(self.prompt_preview)
        layout.addLayout(prompt_box)

        self.refresh()

    def refresh(self):
        self.list.clear()
        words = self.ctx.db.get_vocabulary()
        self.list.addItems(words)
        extra = self.ctx.settings.get("extra_prompt") or ""
        if words:
            preview = "Sık geçen terimler: " + ", ".join(words[:120])
            if extra:
                preview = extra + " " + preview
        else:
            preview = extra or "(henüz kelime eklenmedi)"
        self.prompt_preview.setPlainText(preview)

    def add_word(self):
        text = self.input.text().strip()
        if not text:
            return
        self.ctx.db.add_word(text)
        self.input.clear()
        self.refresh()

    def remove_selected(self):
        for item in self.list.selectedItems():
            self.ctx.db.remove_word(item.text())
        self.refresh()

    def add_examples(self):
        for w in EXAMPLE_WORDS:
            self.ctx.db.add_word(w)
        self.refresh()

    def import_list(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Kelime listesi seç", "", "Metin dosyası (*.txt)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    for word in line.strip().split(","):
                        self.ctx.db.add_word(word)
        except OSError as e:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Transkript Studio", f"Dosya okunamadı: {e}")
        self.refresh()

    def export_list(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Kelime listesini kaydet", "kelimeler.txt", "Metin dosyası (*.txt)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.ctx.db.get_vocabulary()))

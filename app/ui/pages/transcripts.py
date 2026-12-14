# -*- coding: utf-8 -*-
"""Transkriptler sayfası — tamamlanan kayıtların listesi."""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.constants import STATUS_COMPLETED
from app.ui.widgets import PageHeader, human_duration, qta_icon
from app.ui.pages.editor import TranscriptEditor


class TranscriptsPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)
        layout.addWidget(PageHeader(
            "Transkriptler",
            "Tamamlanan transkriptleri görüntüleyin ve düzenleyin (çift tıklayarak açın)"))

        search_row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Dosya adına göre ara…")
        self.search.textChanged.connect(self.refresh)
        search_row.addWidget(self.search, 1)
        layout.addLayout(search_row)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Dosya", "Süre", "Dil", "Çıktılar"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(self._open_editor)
        layout.addWidget(self.table, 1)

        self.empty = QLabel("Henüz tamamlanmış transkript yok.")
        self.empty.setStyleSheet("color: #8b93a7; font-size: 14px;")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty)

        self._items = []
        self.refresh()

    def refresh(self):
        term = self.search.text().strip().lower()
        items = self.ctx.db.get_items([STATUS_COMPLETED])
        if term:
            items = [i for i in items if term in os.path.basename(i["path"]).lower()]
        self._items = items
        self.table.setRowCount(len(items))
        for row, item in enumerate(items):
            name = QTableWidgetItem(os.path.basename(item["path"]))
            name.setToolTip(item["path"])
            dur = QTableWidgetItem(human_duration(item.get("duration_sec")))
            lang = QTableWidgetItem(item.get("language") or "—")
            outs = item.get("output_paths") or []
            out_text = ", ".join(os.path.basename(p) for p in outs)
            outs_item = QTableWidgetItem(out_text)
            outs_item.setToolTip("\n".join(outs))
            self.table.setItem(row, 0, name)
            self.table.setItem(row, 1, dur)
            self.table.setItem(row, 2, lang)
            self.table.setItem(row, 3, outs_item)
        self.empty.setVisible(not items)
        self.table.setVisible(bool(items))

    def _open_editor(self, index):
        item = self._items[index.row()] if index.row() < len(self._items) else None
        if item and item.get("segments"):
            dlg = TranscriptEditor(item, self.ctx.settings, self)
            dlg.exec()

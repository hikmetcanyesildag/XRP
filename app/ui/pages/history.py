# -*- coding: utf-8 -*-
"""İşlem geçmişi sayfası."""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QHeaderView, QLabel, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.constants import STATUS_LABELS
from app.ui.widgets import PageHeader, human_duration


class HistoryPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)
        layout.addWidget(PageHeader(
            "İşlem Geçmişi",
            "Tüm işlemler SQLite veritabanında kalıcı olarak saklanır"))

        top = QHBoxLayout()
        self.filter = QComboBox()
        self.filter.addItem("Tümü", None)
        for status, label in STATUS_LABELS.items():
            self.filter.addItem(label, status)
        self.filter.currentIndexChanged.connect(self.refresh)
        top.addWidget(QLabel("Durum:"))
        top.addWidget(self.filter)
        top.addStretch(1)
        layout.addLayout(top)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Dosya", "Durum", "Kayıt süresi", "Model", "Donanım", "Çıktı klasörü", "Tarih"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)

        self.empty = QLabel("Geçmiş kaydı yok.")
        self.empty.setStyleSheet("color: #8b93a7; font-size: 14px;")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty)

        self._items = []
        self.refresh()

    def refresh(self):
        status = self.filter.currentData()
        items = self.ctx.db.get_items([status] if status else None)
        self._items = items
        self.table.setRowCount(len(items))
        for row, item in enumerate(items):
            values = [
                os.path.basename(item["path"]),
                STATUS_LABELS.get(item.get("status"), item.get("status", "")),
                human_duration(item.get("duration_sec")),
                item.get("model") or "—",
                ("GPU" if item.get("device") == "gpu" else "CPU") if item.get("device") else "—",
                (os.path.dirname(item["output_paths"][0])
                 if item.get("output_paths") else "—"),
                (item.get("finished_at") or item.get("added_at") or "—"),
            ]
            for col, val in enumerate(values):
                cell = QTableWidgetItem(str(val))
                if col == 0:
                    cell.setToolTip(item["path"])
                if item.get("status") == "error" and col == 1:
                    cell.setToolTip(item.get("error") or "")
                self.table.setItem(row, col, cell)
        self.empty.setVisible(not items)
        self.table.setVisible(bool(items))

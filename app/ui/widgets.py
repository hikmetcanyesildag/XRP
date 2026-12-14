# -*- coding: utf-8 -*-
"""Yeniden kullanılabilir arayüz parçaları."""
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from app.constants import (
    STATUS_COLORS, STATUS_LABELS, VIDEO_EXTS, SUPPORTED_EXTS,
)
from app.ui.theme import ACCENTS, PALETTES


def human_size(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(num) < 1024:
            return f"{num:.1f} {unit}" if unit != "B" else f"{int(num)} B"
        num /= 1024
    return f"{num:.1f} PB"


def human_duration(seconds: float) -> str:
    if not seconds or seconds <= 0:
        return "—"
    s = int(seconds)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h} sa {m} dk"
    if m:
        return f"{m} dk {sec} sn"
    return f"{sec} sn"


def accent_color(settings) -> str:
    return ACCENTS.get(settings.get("accent", "mor"), ACCENTS["mor"])["primary"]


def file_icon_name(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext in VIDEO_EXTS:
        return "fa5s.film"
    if ext in SUPPORTED_EXTS:
        return "fa5s.file-audio"
    return "fa5s.file"


def qta_icon(name: str, color: str = "#ffffff", size: int = 18):
    import qtawesome as qta
    return qta.icon(name, color=color)


class StatCard(QFrame):
    def __init__(self, title: str, icon_name: str, parent=None):
        super().__init__(parent)
        self.setObjectName("statCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        top = QHBoxLayout()
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(30, 30)
        self.value_label = QLabel("0")
        self.value_label.setObjectName("statValue")
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTrailing | Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(self.icon_label)
        top.addStretch(1)
        top.addWidget(self.value_label)
        title_label = QLabel(title)
        title_label.setObjectName("statTitle")
        layout.addLayout(top)
        layout.addWidget(title_label)
        self.set_icon(icon_name)

    def set_icon(self, icon_name: str, color: str = "#8b93a7"):
        self.icon_label.setPixmap(qta_icon(icon_name, color).pixmap(26, 26))

    def set_value(self, value: str):
        self.value_label.setText(value)


class StatusChip(QLabel):
    def __init__(self, status: str = "pending", parent=None):
        super().__init__(parent)
        self.setObjectName("chip")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_status(status)

    def set_status(self, status: str):
        color = STATUS_COLORS.get(status, "#8b93a7")
        self.setText(STATUS_LABELS.get(status, status))
        self.setStyleSheet(
            f"background: {color}22; color: {color};"
            "padding: 3px 10px; border-radius: 10px;"
            "font-size: 11px; font-weight: 600;")


class DropArea(QFrame):
    """Sürükle bırak alanı."""
    files_dropped = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("dropArea")
        self.setAcceptDrops(True)
        self.setMinimumHeight(110)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon = QLabel()
        icon.setPixmap(qta_icon("fa5s.cloud-download-alt", "#8b93a7").pixmap(34, 34))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Dosyaları buraya sürükleyip bırakın")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 15px; font-weight: 600; background: transparent; border: none;")
        sub = QLabel("MP4, MOV, MKV, MP3, WAV, M4A ve diğer ses/video dosyaları")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet("color: #8b93a7; font-size: 12px; background: transparent; border: none;")
        layout.addStretch(1)
        layout.addWidget(icon)
        layout.addSpacing(6)
        layout.addWidget(title)
        layout.addWidget(sub)
        layout.addStretch(1)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setProperty("dragging", True)
            self.style().unpolish(self)
            self.style().polish(self)

    def dragLeaveEvent(self, event):
        self.setProperty("dragging", False)
        self.style().unpolish(self)
        self.style().polish(self)

    def dropEvent(self, event: QDropEvent):
        self.setProperty("dragging", False)
        self.style().unpolish(self)
        self.style().polish(self)
        paths = []
        for url in event.mimeData().urls():
            p = url.toLocalFile()
            if p and os.path.isfile(p):
                paths.append(p)
        if paths:
            self.files_dropped.emit(paths)


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 4)
        t = QLabel(title)
        t.setObjectName("pageHeader")
        s = QLabel(subtitle)
        s.setObjectName("pageSub")
        layout.addWidget(t)
        layout.addWidget(s)

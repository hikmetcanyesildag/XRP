# -*- coding: utf-8 -*-
"""Transkript editörü — düzenleme, arama, değiştirme, medya oynatma."""
import os

from PySide6.QtCore import Qt, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QSplitter,
    QVBoxLayout,
)

from app.core import outputs, textclean
from app.ui.widgets import qta_icon


class TranscriptEditor(QDialog):
    """Tamamlanmış bir transkripti düzenlemek için editör."""

    def __init__(self, item: dict, settings, parent=None):
        super().__init__(parent)
        self.item = item
        self.settings = settings
        self.segments = item.get("segments") or []
        self.source_path = item["path"]

        self.setWindowTitle(f"Transkript — {os.path.basename(self.source_path)}")
        self.resize(1000, 680)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        # ---- araç çubuğu ----
        toolbar = QHBoxLayout()
        self.btn_play = QPushButton("Oynat")
        self.btn_play.setIcon(qta_icon("fa5s.play", "#ffffff"))
        self.btn_play.setObjectName("primary")
        self.btn_copy = QPushButton("Metni Kopyala")
        self.btn_copy.setIcon(qta_icon("fa5s.copy", "#c7cdd9"))
        self.btn_save_txt = QPushButton("TXT Kaydet")
        self.btn_save_txt.setIcon(qta_icon("fa5s.file-alt", "#c7cdd9"))
        self.btn_save_docx = QPushButton("Word Kaydet")
        self.btn_save_docx.setIcon(qta_icon("fa5s.file-word", "#c7cdd9"))
        self.btn_clean = QPushButton("Temizlenmiş Kopya Oluştur")
        self.btn_clean.setIcon(qta_icon("fa5s.broom", "#c7cdd9"))
        self.btn_toggle_ts = QPushButton("Zaman Kodları")
        self.btn_toggle_ts.setCheckable(True)
        self.btn_toggle_ts.setChecked(bool(settings.get("timestamps_in_txt")))
        for b in (self.btn_play, self.btn_copy, self.btn_toggle_ts,
                  self.btn_clean, self.btn_save_txt, self.btn_save_docx):
            toolbar.addWidget(b)
        toolbar.addStretch(1)
        layout.addLayout(toolbar)

        # ---- bul / değiştir ----
        findbar = QHBoxLayout()
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("Ara…")
        self.replace_edit = QLineEdit()
        self.replace_edit.setPlaceholderText("Değiştir…")
        btn_replace = QPushButton("Değiştir")
        btn_replace_all = QPushButton("Tümünü Değiştir")
        findbar.addWidget(self.find_edit, 2)
        findbar.addWidget(self.replace_edit, 2)
        findbar.addWidget(btn_replace)
        findbar.addWidget(btn_replace_all)
        layout.addLayout(findbar)

        # ---- orta alan ----
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.segment_list = QListWidget()
        self.segment_list.setWordWrap(True)
        self.segment_list.itemClicked.connect(self._on_segment_clicked)
        splitter.addWidget(self.segment_list)

        self.text_edit = QPlainTextEdit()
        splitter.addWidget(self.text_edit)
        splitter.setSizes([320, 680])
        layout.addWidget(splitter, 1)

        # ---- durum çubuğu ----
        status = QHBoxLayout()
        self.count_label = QLabel()
        status.addWidget(self.count_label)
        status.addStretch(1)
        self.media_label = QLabel()
        status.addWidget(self.media_label)
        layout.addLayout(status)

        # ---- medya oynatıcı ----
        self.player = QMediaPlayer(self)
        self.audio_out = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_out)
        if os.path.isfile(self.source_path):
            self.player.setSource(QUrl.fromLocalFile(self.source_path))
        else:
            self.btn_play.setEnabled(False)
            self.media_label.setText("Kaynak dosya taşınmış — oynatma devre dışı")
        self.player.positionChanged.connect(self._on_position)

        # içerik
        self.btn_toggle_ts.toggled.connect(self._render_text)
        self._render_segments()
        self._render_text()

        self.btn_play.clicked.connect(self._toggle_play)
        self.btn_copy.clicked.connect(self._copy_all)
        self.btn_save_txt.clicked.connect(self._save_txt)
        self.btn_save_docx.clicked.connect(self._save_docx)
        self.btn_clean.clicked.connect(self._make_clean_copy)
        btn_replace.clicked.connect(self._replace_once)
        btn_replace_all.clicked.connect(self._replace_all)
        self.find_edit.textChanged.connect(self._highlight_find)
        self.text_edit.textChanged.connect(self._update_counts)

        self._update_counts()

    # ------------------------------------------------------------------
    def _render_segments(self):
        self.segment_list.clear()
        for i, seg in enumerate(self.segments):
            text = seg.get("text", "").strip()
            if not text:
                continue
            item = QListWidgetItem(
                f"[{outputs.fmt_full_clock(seg.get('start', 0))}]  {text}")
            item.setData(Qt.ItemDataRole.UserRole, seg.get("start", 0))
            self.segment_list.addItem(item)

    def _render_text(self):
        show_ts = self.btn_toggle_ts.isChecked()
        self.text_edit.setPlainText(
            outputs.render_txt(self.segments, timestamps=show_ts).rstrip("\n"))

    def _update_counts(self):
        text = self.text_edit.toPlainText()
        words = len(text.split())
        chars = len(text)
        self.count_label.setText(f"{words} kelime  •  {chars} karakter")

    # ------------------------------------------------------------------
    # Arama / değiştirme
    # ------------------------------------------------------------------
    def _highlight_find(self):
        term = self.find_edit.text()
        if not term:
            return
        doc = self.text_edit.document()
        cursor = self.text_edit.textCursor()
        from PySide6.QtGui import QTextCursor
        find_cursor = doc.find(term, cursor)
        if not find_cursor.isNull():
            self.text_edit.setTextCursor(find_cursor)

    def _replace_once(self):
        term = self.find_edit.text()
        repl = self.replace_edit.text()
        if not term:
            return
        cursor = self.text_edit.textCursor()
        if cursor.hasSelection() and cursor.selectedText() == term:
            cursor.insertText(repl)
        else:
            from PySide6.QtGui import QTextCursor
            found = self.text_edit.document().find(term, cursor)
            if not found.isNull():
                self.text_edit.setTextCursor(found)
                found.insertText(repl)

    def _replace_all(self):
        term = self.find_edit.text()
        repl = self.replace_edit.text()
        if not term:
            return
        text = self.text_edit.toPlainText()
        self.text_edit.setPlainText(text.replace(term, repl))

    # ------------------------------------------------------------------
    # Medya
    # ------------------------------------------------------------------
    def _toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.btn_play.setText("Oynat")
        else:
            self.player.play()
            self.btn_play.setText("Duraklat")

    def _on_segment_clicked(self, item: QListWidgetItem):
        start = item.data(Qt.ItemDataRole.UserRole) or 0
        if self.player.source().isValid() and os.path.isfile(self.source_path):
            self.player.setPosition(int(start * 1000))
            self.player.play()
            self.btn_play.setText("Duraklat")

    def _on_position(self, ms: int):
        self.media_label.setText(
            f"{outputs.fmt_full_clock(ms / 1000)} / "
            f"{outputs.fmt_full_clock(self.player.duration() / 1000)}")

    # ------------------------------------------------------------------
    # Kaydetme
    # ------------------------------------------------------------------
    def _default_save_path(self, ext: str) -> str:
        out_paths = self.item.get("output_paths") or []
        for p in out_paths:
            if p.lower().endswith(ext):
                return p
        stem = os.path.splitext(os.path.basename(self.source_path))[0]
        return os.path.join(os.path.dirname(self.source_path), stem + ext)

    def _save_txt(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "TXT olarak kaydet", self._default_save_path(".txt"),
            "Metin dosyası (*.txt)")
        if not path:
            return
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(self.text_edit.toPlainText() + "\n")
        QMessageBox.information(self, "Transkript Studio", f"Kaydedildi:\n{path}")

    def _save_docx(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Word olarak kaydet", self._default_save_path(".docx"),
            "Word belgesi (*.docx)")
        if not path:
            return
        title = os.path.splitext(os.path.basename(self.source_path))[0]
        # düzenlenmiş metni paragraflarla kaydet
        from docx import Document
        doc = Document()
        doc.core_properties.title = title
        for para in self.text_edit.toPlainText().split("\n\n"):
            if para.strip():
                doc.add_paragraph(para.strip().replace("\n", " "))
        doc.save(path)
        QMessageBox.information(self, "Transkript Studio", f"Kaydedildi:\n{path}")

    def _make_clean_copy(self):
        cleaned = textclean.clean_segments(self.segments)
        self.segments = cleaned
        self._render_segments()
        self._render_text()
        self._update_counts()

    def _copy_all(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.text_edit.toPlainText())

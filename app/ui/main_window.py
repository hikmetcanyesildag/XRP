# -*- coding: utf-8 -*-
"""Ana pencere — kenar menü, istatistik çubuğu, sayfalar, sistem tepsisi."""
import os
import zipfile

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
    QMainWindow, QMenu, QMessageBox, QPushButton, QStackedWidget,
    QSystemTrayIcon, QVBoxLayout, QWidget,
)

from app import __version__
from app.constants import (
    APP_NAME, STATUS_COMPLETED, BASE_DIR,
)
from app.core.database import Database
from app.core.settings import Settings
from app.core.worker import QueueWorker
from app.ui.pages.home import HomePage
from app.ui.pages.history import HistoryPage
from app.ui.pages.models_page import ModelsPage
from app.ui.pages.queue_page import QueuePage
from app.ui.pages.settings_page import SettingsPage
from app.ui.pages.system_info import SystemInfoPage
from app.ui.pages.transcripts import TranscriptsPage
from app.ui.pages.vocabulary import VocabularyPage
from app.ui.theme import build_qss
from app.ui.widgets import StatCard, human_duration, qta_icon

NAV_ITEMS = [
    ("Ana Sayfa", "fa5s.home", "home"),
    ("İşlem Kuyruğu", "fa5s.list-ul", "queue"),
    ("Transkriptler", "fa5s.file-alt", "transcripts"),
    ("İşlem Geçmişi", "fa5s.history", "history"),
    ("Model Yöneticisi", "fa5s.microchip", "models"),
    ("Özel Kelimeler", "fa5s.book", "vocabulary"),
    ("Ayarlar", "fa5s.cog", "settings"),
    ("Sistem Bilgileri", "fa5s.info-circle", "system"),
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1180, 760)
        self.setMinimumSize(980, 640)

        self.settings = Settings()
        from app.core.models import model_manager
        mm=model_manager()
        try: mm.repair_vocab("large-v3-turbo")
        except Exception as e: print(e)
        if not self.settings.get("checked_models"):
            if not mm.is_downloaded(self.settings.get("model")):
                for name in ("large-v3-turbo","small","tiny"):
                    if mm.is_downloaded(name):
                        self.settings.set("model", name)
                        break
            self.settings.set("vad_filter",False)
            self.settings.set("word_timestamps",True)
            self.settings.set("checked_models",True)
            self.settings.save()
        self.db = Database()
        self.db.reset_active_on_startup()

        self.worker = QueueWorker(self.db, self.settings)
        self.worker.collision_policy = self.settings.get("overwrite_policy", "ask")

        icon_path = os.path.join(BASE_DIR, "resources", "icon.ico")
        if not os.path.isfile(icon_path):
            icon_path = os.path.join(BASE_DIR, "resources", "icon.png")
        if os.path.isfile(icon_path):
            self.app_icon = QIcon(icon_path)
            self.setWindowIcon(self.app_icon)
        else:
            self.app_icon = self.windowIcon()

        self._build_ui()
        self._build_tray()
        self._connect_worker()
        self.apply_theme()
        self.update_stats()

        if self.settings.get("window_geometry"):
            try:
                from PySide6.QtCore import QByteArray
                self.restoreGeometry(QByteArray.fromBase64(
                    self.settings.get("window_geometry").encode()))
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------
    # Arayüz kurulumu
    # ------------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- kenar menü ---
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(216)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(10, 8, 10, 12)
        sb.setSpacing(2)
        title = QLabel(APP_NAME)
        title.setObjectName("appTitle")
        ver = QLabel(f"Sürüm {__version__}")
        ver.setObjectName("appVersion")
        sb.addWidget(title)
        sb.addWidget(ver)
        sb.addSpacing(10)

        self.nav_buttons = {}
        for label, icon, key in NAV_ITEMS:
            b = QPushButton(f"  {label}")
            b.setObjectName("navButton")
            b.setCheckable(True)
            b.setIcon(qta_icon(icon, "#8b93a7", size=20))
            b.clicked.connect(lambda _=False, k=key: self.switch_page(k))
            sb.addWidget(b)
            self.nav_buttons[key] = b
        sb.addStretch(1)
        root.addWidget(sidebar)

        # --- içerik ---
        content = QWidget()
        content.setObjectName("content")
        cl = QVBoxLayout(content)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)

        # istatistik çubuğu
        stats = QWidget()
        stats.setStyleSheet("background: transparent;")
        sl = QHBoxLayout(stats)
        sl.setContentsMargins(24, 16, 24, 4)
        sl.setSpacing(14)
        self.card_total = StatCard("Toplam Dosya", "fa5s.folder")
        self.card_done = StatCard("Tamamlanan", "fa5s.check-circle")
        self.card_pending = StatCard("Bekleyen", "fa5s.clock")
        self.card_error = StatCard("Hatalı", "fa5s.exclamation-circle")
        self.card_duration = StatCard("İşlenen Kayıt Süresi", "fa5s.wave-square")
        for c in (self.card_total, self.card_done, self.card_pending,
                  self.card_error, self.card_duration):
            sl.addWidget(c, 1)
        cl.addWidget(stats)

        # sayfalar
        self.stack = QStackedWidget()
        cl.addWidget(self.stack, 1)

        self.pages = {}
        self.home_page = HomePage(self)
        self.queue_page = QueuePage(self)
        for widget, key in (
            (self.home_page, "home"),
            (self.queue_page, "queue"),
            (TranscriptsPage(self), "transcripts"),
            (HistoryPage(self), "history"),
            (ModelsPage(self), "models"),
            (VocabularyPage(self), "vocabulary"),
            (SettingsPage(self), "settings"),
            (SystemInfoPage(self), "system"),
        ):
            self.stack.addWidget(widget)
            self.pages[key] = widget

        root.addWidget(content, 1)
        self.switch_page("home")

        # pencere geneli sürükle-bırak
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = []
        for url in event.mimeData().urls():
            p = url.toLocalFile()
            if p and os.path.isfile(p):
                paths.append(p)
        if paths:
            self.queue_page.add_files(paths)
            self.switch_page("queue")

    def switch_page(self, key: str):
        for k, b in self.nav_buttons.items():
            b.setChecked(k == key)
        self.stack.setCurrentWidget(self.pages[key])
        page = self.pages[key]
        if hasattr(page, "refresh"):
            try:
                page.refresh()
            except Exception:  # noqa: BLE001
                pass

    # ------------------------------------------------------------------
    # Sistem tepsisi
    # ------------------------------------------------------------------
    def _build_tray(self):
        self.tray = QSystemTrayIcon(self.app_icon, self)
        menu = QMenu()
        act_show = menu.addAction("Göster")
        act_show.triggered.connect(self.showNormal)
        act_quit = menu.addAction("Çıkış")
        act_quit.triggered.connect(self.quit_from_tray)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: self.showNormal()
            if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.tray.show()  # Windows bildirimleri için görünür olmalı

    # ------------------------------------------------------------------
    # Worker bağlantıları
    # ------------------------------------------------------------------
    def _connect_worker(self):
        self.worker.item_status.connect(self._on_item_status)
        self.worker.item_progress.connect(self.queue_page.on_item_progress)
        self.worker.item_finished.connect(self._on_item_finished)
        self.worker.item_error.connect(self._on_item_error)
        self.worker.model_progress.connect(self._on_model_progress)
        self.worker.info_message.connect(
            lambda msg: self.statusBar().showMessage(msg, 8000))
        self.worker.collision_asked.connect(self._on_collision_asked)
        self.worker.queue_finished.connect(self._on_queue_finished)
        self.worker.queue_paused_changed.connect(self._on_paused_changed)

    def _on_item_status(self, item_id, status, detail):
        self.queue_page.on_item_status(item_id, status, detail)
        self.update_stats()

    def _on_item_finished(self, item_id, paths, summary):
        self.queue_page.on_item_status(item_id, STATUS_COMPLETED, "")
        self.update_stats()
        if self.settings.get("notify_per_file") and self.tray.isVisible():
            self.tray.showMessage(
                APP_NAME,
                f"Tamamlandı: {summary.get('name', '')} "
                f"({len(paths)} çıktı dosyası)",
                QSystemTrayIcon.MessageIcon.Information, 4000)

    def _on_item_error(self, item_id, message):
        self.update_stats()

    def _on_model_progress(self, model, done, total, fname):
        self.statusBar().showMessage(
            f"Model indiriliyor: {fname} — {done / (1024 * 1024):.0f} MB", 3000)

    def _on_paused_changed(self, paused: bool):
        self.queue_page._update_buttons()
        self.statusBar().showMessage(
            "Kuyruk duraklatıldı" if paused else "Kuyruk devam ediyor", 3000)
        # aktif dosyanın durumunu güncelle
        cid = self.worker.current_id
        if cid:
            from app.constants import STATUS_PAUSED, STATUS_TRANSCRIBING
            self.db.update(cid, status=STATUS_PAUSED if paused else STATUS_TRANSCRIBING)
            self.queue_page.on_item_status(
                cid, STATUS_PAUSED if paused else STATUS_TRANSCRIBING, "")

    def _on_queue_finished(self, completed_any: bool):
        self.queue_page.on_queue_finished()
        self.update_stats()
        if completed_any:
            if self.settings.get("notify_queue_done") and self.tray.isVisible():
                self.tray.showMessage(
                    APP_NAME, "Tüm işlemler tamamlandı.",
                    QSystemTrayIcon.MessageIcon.Information, 5000)
            if self.settings.get("sound_on_complete"):
                QApplication.beep()
            if self.settings.get("zip_on_complete"):
                self.save_all_as_zip()

    # ------------------------------------------------------------------
    # Kuyruk kontrol API'si (sayfalardan çağrılır)
    # ------------------------------------------------------------------
    def start_queue(self):
        if not self.worker.running:
            self.worker.collision_policy = self.settings.get("overwrite_policy", "ask")
            self.worker.start()
            from PySide6.QtCore import QTimer
            QTimer.singleShot(150,self.queue_page._update_buttons)
        self.queue_page._update_buttons()

    def pause_queue(self):
        self.worker.pause()

    def resume_queue(self):
        self.worker.resume()

    def cancel_current(self):
        if self.worker.current_id:
            self.worker.cancel_current()

    def stop_queue(self):
        ret = QMessageBox.question(
            self, APP_NAME,
            "Tüm işlemler durdurulsun mu? Aktif dosya iptal edilecek, "
            "bekleyen dosyalar kuyrukta kalacak.")
        if ret == QMessageBox.StandardButton.Yes:
            self.worker.request_stop()

    def retry_errors(self):
        n = self.db.retry_errors()
        if n:
            self.worker._attempts.clear()
            self.worker.wake_up()
        self.queue_page.refresh()
        self.update_stats()

    # ------------------------------------------------------------------
    # Çakışma diyalogu
    # ------------------------------------------------------------------
    def _on_collision_asked(self, item_id: int, target: str):
        dlg = QDialog(self)
        dlg.setWindowTitle("Dosya Adı Çakışması")
        dlg.setMinimumWidth(460)
        lay = QVBoxLayout(dlg)
        lay.setSpacing(12)
        info = QLabel(
            f"Şu dosya zaten mevcut:\n\n{target}\n\nNe yapmak istersiniz?")
        info.setWordWrap(True)
        lay.addWidget(info)
        apply_all = QCheckBox("Bu kararı bu oturumdaki tüm çakışmalara uygula")
        lay.addWidget(apply_all)

        btns = QHBoxLayout()
        b_over = QPushButton("Üzerine Yaz")
        b_over.setObjectName("primary")
        b_skip = QPushButton("Atla")
        b_alt = QPushButton("Farklı Klasöre Kaydet")
        btns.addWidget(b_over)
        btns.addWidget(b_skip)
        btns.addWidget(b_alt)
        lay.addLayout(btns)

        answer = {"value": "skip"}

        def choose(v):
            if v == "alt":
                d = QFileDialog.getExistingDirectory(
                    dlg, "Alternatif klasör seç")
                if not d:
                    return  # iptal — diyalog açık kalsın
                self.worker.alt_output_dir = d
            answer["value"] = v
            if apply_all.isChecked():
                self.worker.collision_policy = v
            dlg.accept()

        b_over.clicked.connect(lambda: choose("overwrite"))
        b_skip.clicked.connect(lambda: choose("skip"))
        b_alt.clicked.connect(lambda: choose("alt"))
        dlg.exec()
        self.worker.answer_collision(answer["value"])

    # ------------------------------------------------------------------
    # Yardımcı eylemler
    # ------------------------------------------------------------------
    def update_stats(self):
        s = self.db.stats()
        self.card_total.set_value(str(s["total"]))
        self.card_done.set_value(str(s["completed"]))
        self.card_pending.set_value(str(s["pending"]))
        self.card_error.set_value(str(s["error"]))
        self.card_duration.set_value(human_duration(s["processed_seconds"]))

    def open_output_folder(self):
        out_dir = self.settings.resolve_output_dir()
        if os.path.isdir(out_dir):
            os.startfile(out_dir)  # noqa: S606
        else:
            QMessageBox.information(self, APP_NAME, "Çıktı klasörü henüz oluşturulmadı.")

    def open_in_explorer(self, path: str):
        if os.path.isfile(path):
            os.system(f'explorer /select,"{path}"')  # noqa: S605
        elif os.path.isdir(path):
            os.startfile(path)  # noqa: S606

    def open_editor(self, item: dict):
        from app.ui.pages.editor import TranscriptEditor
        dlg = TranscriptEditor(item, self.settings, self)
        dlg.exec()

    def save_all_as_zip(self):
        items = self.db.get_items([STATUS_COMPLETED])
        files = []
        for it in items:
            files.extend(it.get("output_paths") or [])
        files = [f for f in files if os.path.isfile(f)]
        if not files:
            QMessageBox.information(self, APP_NAME, "ZIP'e eklenecek dosya yok.")
            return
        default_name = os.path.join(
            self.settings.resolve_output_dir(), "transkriptler.zip")
        path, _ = QFileDialog.getSaveFileName(
            self, "ZIP olarak kaydet", default_name, "ZIP arşivi (*.zip)")
        if not path:
            return
        try:
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
                for f in files:
                    zf.write(f, os.path.basename(f))
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, f"ZIP oluşturulamadı: {e}")
            return
        QMessageBox.information(self, APP_NAME, f"ZIP oluşturuldu:\n{path}")

    # ------------------------------------------------------------------
    # Tema
    # ------------------------------------------------------------------
    def apply_theme(self):
        qss = build_qss(self.settings.get("theme", "dark"),
                        self.settings.get("accent", "mor"))
        QApplication.instance().setStyleSheet(qss)
        # nav ikon renklerini tazele
        for (label, icon, key), b in zip(NAV_ITEMS, self.nav_buttons.values()):
            b.setIcon(qta_icon(icon, "#8b93a7", size=20))

    # ------------------------------------------------------------------
    # Kapatma
    # ------------------------------------------------------------------
    def closeEvent(self, event):
        if not getattr(self,"closing",False) and self.settings.get("minimize_to_tray") and self.worker.running:
            event.ignore()
            self.hide()
            self.tray.show()
            self.tray.showMessage(
                APP_NAME, "Uygulama arka planda çalışmaya devam ediyor.",
                QSystemTrayIcon.MessageIcon.Information, 3000)
            return
        if self.worker.isRunning():
            event.ignore()
            self.worker.request_stop()
            self.statusBar().showMessage("İşlem durduruluyor…")
            from PySide6.QtCore import QTimer
            QTimer.singleShot(400,self.close)
            return
        self._really_quit()
        event.accept()

    def quit_from_tray(self):
        self.show()
        self.worker.request_stop()
        self.closing=True
        self.close()

    def _really_quit(self):
        self.settings.set("window_geometry",
                          self.saveGeometry().toBase64().data().decode())
        self.settings.save()
        if self.worker.running:
            self.worker.request_stop()
            self.worker.wait(5000)
        self.db.close()
        QApplication.instance().quit()

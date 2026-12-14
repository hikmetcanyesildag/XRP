# -*- coding: utf-8 -*-
"""Kuyruk worker entegrasyon testi — gerçek transkripsiyon ile.

İki ses dosyası üretir, worker'ı çalıştırır, otomatik TXT kaydını ve
aynı-isim kuralını doğrular. GUI gerektirmez (QCoreApplication).

Çalıştırma:  python tests/test_queue_worker.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QCoreApplication, QTimer

from app.core.settings import Settings
from app.core.database import Database
from app.core.worker import QueueWorker


def make_tts_wav(path: str, text: str) -> bool:
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.SetOutputToWaveFile('{path}'); "
        f"$s.Speak('{text}'); "
        "$s.Dispose()"
    )
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, timeout=120,
            creationflags=subprocess.CREATE_NO_WINDOW)
        return r.returncode == 0 and os.path.isfile(path) and os.path.getsize(path) > 10000
    except (OSError, subprocess.SubprocessError):
        return False


class QueueWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="ts_queue_")
        cls.out_dir = os.path.join(cls.tmp, "cikti")
        os.makedirs(cls.out_dir, exist_ok=True)

        cls.src1 = os.path.join(cls.tmp, "Röportaj Bir.wav")
        cls.src2 = os.path.join(cls.tmp, "Röportaj İki.wav")
        ok1 = make_tts_wav(cls.src1, "Hello. This is the first test recording.")
        ok2 = make_tts_wav(cls.src2, "Hello. This is the second test recording.")
        if not (ok1 and ok2):
            raise unittest.SkipTest("SAPI ses sentezi yok — kuyruk testi atlandı")

        # izole ayarlar (kalıcı dosya yazmadan)
        cls.settings = Settings(os.path.join(cls.tmp, "settings.json"))
        cls.settings.set("model", "tiny")
        cls.settings.set("device", "cpu")
        cls.settings.set("compute_type", "int8")
        cls.settings.set("language", "en")
        cls.settings.set("output_mode", "custom")
        cls.settings.set("custom_output_dir", cls.out_dir)
        cls.settings.set("formats", ["txt", "srt"])
        cls.settings.set("beam_size", 1)
        cls.settings.set("max_retries", 0)
        cls.settings.set("notify_per_file", False)

        cls.db = Database(os.path.join(cls.tmp, "test_queue.db"))

    def test_full_queue_run(self):
        self.assertIsNotNone(self.db.add_item(self.src1))
        self.assertIsNotNone(self.db.add_item(self.src2))

        app = QCoreApplication.instance() or QCoreApplication(sys.argv)
        worker = QueueWorker(self.db, self.settings)
        worker.collision_policy = "overwrite"

        done = {"finished": False}
        worker.queue_finished.connect(lambda ok: done.__setitem__("finished", True))

        worker.start()
        # event loop'u döndür (worker sinyalleri için) — en fazla 10 dk
        deadline_timer = QTimer()
        deadline_timer.setSingleShot(True)
        deadline_timer.timeout.connect(app.quit)
        worker.queue_finished.connect(app.quit)
        deadline_timer.start(600_000)
        app.exec()
        worker.wait(10000)

        self.assertTrue(done["finished"], "Kuyruk zamanında bitmedi")

        # iki dosya da tamamlanmış olmalı — tek hatayı diğeri durdurmamalı
        items = {os.path.basename(i["path"]): i for i in self.db.get_items()}
        self.assertEqual(items["Röportaj Bir.wav"]["status"], "completed")
        self.assertEqual(items["Röportaj İki.wav"]["status"], "completed")

        # aynı isim kuralı + otomatik kayıt
        self.assertTrue(os.path.isfile(os.path.join(self.out_dir, "Röportaj Bir.txt")))
        self.assertTrue(os.path.isfile(os.path.join(self.out_dir, "Röportaj İki.txt")))
        self.assertTrue(os.path.isfile(os.path.join(self.out_dir, "Röportaj Bir.srt")))
        # Türkçe karakterler korunmuş
        with open(os.path.join(self.out_dir, "Röportaj İki.txt"), encoding="utf-8") as f:
            content = f.read()
        self.assertTrue(len(content.strip()) > 0, "TXT içeriği boş")

        # transkript gerçekten doğru bir şey içermeli
        self.assertIn("test", content.lower())

    @classmethod
    def tearDownClass(cls):
        try:
            cls.db.close()
        except Exception:  # noqa: BLE001
            pass
        shutil.rmtree(cls.tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)

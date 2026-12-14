# -*- coding: utf-8 -*-
"""Veritabanı (kuyruk kalıcılığı) testleri."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.constants import (
    STATUS_PENDING, STATUS_COMPLETED, STATUS_ERROR, STATUS_CANCELED,
    STATUS_PAUSED,
)
from app.core.database import Database


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        fd, path = tempfile.mkstemp(prefix="ts_db_", suffix=".db")
        os.close(fd)
        os.unlink(path)
        self.db = Database(path)
        self.dir = tempfile.mkdtemp(prefix="ts_files_")
        # sahte medya dosyaları
        self.paths = []
        for name in ("Kayıt 01.mp4", "Kayıt 02.mp3", "Türkçe Dosya Adı.mov"):
            p = os.path.join(self.dir, name)
            with open(p, "wb") as f:
                f.write(b"\0" * 1024)
            self.paths.append(p)

    def tearDown(self):
        self.db.close()

    def test_add_and_list(self):
        for p in self.paths:
            self.assertIsNotNone(self.db.add_item(p))
        items = self.db.get_items()
        self.assertEqual(len(items), 3)

    def test_duplicate_not_added(self):
        self.db.add_item(self.paths[0])
        self.assertIsNone(self.db.add_item(self.paths[0]))

    def test_order_and_reorder(self):
        ids = [self.db.add_item(p) for p in self.paths]
        ordered = self.db.get_items()
        self.assertEqual([i["id"] for i in ordered], ids)
        # sırayı ters çevir
        self.db.reorder(list(reversed(ids)))
        ordered = self.db.get_items()
        self.assertEqual([i["id"] for i in ordered], list(reversed(ids)))

    def test_next_pending_respects_order(self):
        ids = [self.db.add_item(p) for p in self.paths]
        self.assertEqual(self.db.next_pending()["id"], ids[0])
        self.db.update(ids[0], status=STATUS_COMPLETED)
        self.assertEqual(self.db.next_pending()["id"], ids[1])

    def test_error_requeue(self):
        iid = self.db.add_item(self.paths[0])
        self.db.update(iid, status=STATUS_ERROR, error="test hatası")
        # hatalı dosyayı yeniden ekle
        self.assertEqual(self.db.add_item(self.paths[0]), iid)
        item = self.db.get_item(iid)
        self.assertEqual(item["status"], STATUS_PENDING)
        self.assertIsNone(item["error"])

    def test_retry_errors(self):
        for p in self.paths:
            iid = self.db.add_item(p)
        items = self.db.get_items()
        self.db.update(items[0]["id"], status=STATUS_ERROR)
        self.db.update(items[1]["id"], status=STATUS_CANCELED)
        n = self.db.retry_errors()
        self.assertEqual(n, 2)
        statuses = {i["status"] for i in self.db.get_items()}
        self.assertEqual(statuses, {STATUS_PENDING})

    def test_clear_by_status(self):
        for p in self.paths:
            self.db.add_item(p)
        items = self.db.get_items()
        self.db.update(items[0]["id"], status=STATUS_COMPLETED)
        removed = self.db.clear_by_status([STATUS_COMPLETED])
        self.assertEqual(removed, 1)
        remaining = self.db.get_items()
        self.assertEqual(len(remaining), 2)

    def test_startup_reset(self):
        iid = self.db.add_item(self.paths[0])
        self.db.update(iid, status="transcribing", progress=42.0)
        self.db.reset_active_on_startup()
        item = self.db.get_item(iid)
        self.assertEqual(item["status"], STATUS_PENDING)

    def test_stats(self):
        for p in self.paths:
            self.db.add_item(p)
        items = self.db.get_items()
        self.db.update(items[0]["id"], status=STATUS_COMPLETED, duration_sec=120)
        s = self.db.stats()
        self.assertEqual(s["total"], 3)
        self.assertEqual(s["completed"], 1)
        self.assertEqual(s["pending"], 2)
        self.assertEqual(s["processed_seconds"], 120)

    def test_segments_checkpoint_roundtrip(self):
        iid = self.db.add_item(self.paths[0])
        segs = [{"start": 0.5, "end": 2.0, "text": "kontrol noktası"}]
        self.db.update(iid, segments=segs)
        item = self.db.get_item(iid)
        self.assertEqual(item["segments"], segs)

    def test_vocabulary(self):
        self.assertTrue(self.db.add_word("İşkolik"))
        self.assertTrue(self.db.add_word("Perspektif"))
        self.assertFalse(self.db.add_word("İşkolik"))  # yinelenen
        words = self.db.get_vocabulary()
        self.assertEqual(set(words), {"İşkolik", "Perspektif"})
        self.db.remove_word("İşkolik")
        self.assertEqual(self.db.get_vocabulary(), ["Perspektif"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

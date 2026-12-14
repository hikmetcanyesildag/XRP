# -*- coding: utf-8 -*-
"""SQLite tabanlı kalıcı işlem kuyruğu ve geçmiş."""
import json
import os
import sqlite3
import threading
from datetime import datetime

from app.constants import (
    DB_PATH, STATUS_PENDING, ACTIVE_STATUSES, STATUS_ERROR, STATUS_COMPLETED,
    STATUS_PAUSED, STATUS_CANCELED,
)


class Database:
    _schema = """
    CREATE TABLE IF NOT EXISTS queue_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        path TEXT UNIQUE NOT NULL,
        position INTEGER NOT NULL DEFAULT 0,
        audio_stream INTEGER DEFAULT -1,
        status TEXT DEFAULT 'pending',
        added_at TEXT,
        started_at TEXT,
        finished_at TEXT,
        duration_sec REAL,
        file_size INTEGER,
        processed_sec REAL DEFAULT 0,
        progress REAL DEFAULT 0,
        language TEXT,
        model TEXT,
        device TEXT,
        error TEXT,
        output_paths TEXT,
        segments TEXT,
        output_dir TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_queue_position ON queue_items(position);
    CREATE TABLE IF NOT EXISTS vocabulary (
        word TEXT PRIMARY KEY
    );
    """

    def __init__(self, path: str = DB_PATH):
        self._path = path
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(self._schema)
            self._conn.commit()

    # ------------------------------------------------------------------
    # Yardımcılar
    # ------------------------------------------------------------------
    @staticmethod
    def _now() -> str:
        return datetime.now().isoformat(timespec="seconds")

    def _row_to_item(self, row) -> dict:
        item = dict(row)
        for key in ("output_paths", "segments"):
            if item.get(key):
                try:
                    item[key] = json.loads(item[key])
                except ValueError:
                    item[key] = None
            else:
                item[key] = None
        return item

    # ------------------------------------------------------------------
    # Kuyruk işlemleri
    # ------------------------------------------------------------------
    def add_item(self, path: str, audio_stream: int = -1) -> int | None:
        path = os.path.abspath(path)
        with self._lock:
            try:
                cur = self._conn.execute(
                    "SELECT id, status FROM queue_items WHERE path = ?", (path,))
                row = cur.fetchone()
                if row:
                    # Aynı dosya daha önce hata/iptal ile bitmişse yeniden kuyruğa al
                    if row["status"] in (STATUS_ERROR, STATUS_CANCELED):
                        self._conn.execute(
                            "UPDATE queue_items SET status=?, error=NULL, progress=0, "
                            "processed_sec=0, segments=NULL, output_paths=NULL WHERE id=?",
                            (STATUS_PENDING, row["id"]))
                        self._conn.commit()
                        return row["id"]
                    return None  # zaten kuyrukta
                cur = self._conn.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM queue_items")
                pos = cur.fetchone()[0]
                size = None
                try:
                    size = os.path.getsize(path)
                except OSError:
                    pass
                cur = self._conn.execute(
                    "INSERT INTO queue_items (path, position, audio_stream, status, added_at, file_size) "
                    "VALUES (?,?,?,?,?,?)",
                    (path, pos, audio_stream, STATUS_PENDING, self._now(), size))
                self._conn.commit()
                return cur.lastrowid
            except sqlite3.Error:
                return None

    def get_items(self, statuses=None) -> list[dict]:
        q = "SELECT * FROM queue_items"
        params = []
        if statuses:
            q += " WHERE status IN (%s)" % ",".join("?" * len(statuses))
            params = list(statuses)
        q += " ORDER BY position"
        with self._lock:
            rows = self._conn.execute(q, params).fetchall()
        return [self._row_to_item(r) for r in rows]

    def get_item(self, item_id: int) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM queue_items WHERE id=?", (item_id,)).fetchone()
        return self._row_to_item(row) if row else None

    def next_pending(self) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM queue_items WHERE status=? ORDER BY position LIMIT 1",
                (STATUS_PENDING,)).fetchone()
        return self._row_to_item(row) if row else None

    def update(self, item_id: int, **fields):
        if not fields:
            return
        for key in ("output_paths", "segments"):
            if key in fields and fields[key] is not None and not isinstance(fields[key], str):
                fields[key] = json.dumps(fields[key], ensure_ascii=False)
        cols = ",".join(f"{k}=?" for k in fields)
        with self._lock:
            self._conn.execute(f"UPDATE queue_items SET {cols} WHERE id=?",
                               (*fields.values(), item_id))
            self._conn.commit()

    def remove(self, item_id: int):
        with self._lock:
            self._conn.execute("DELETE FROM queue_items WHERE id=?", (item_id,))
            self._conn.commit()

    def remove_many(self, item_ids):
        with self._lock:
            for iid in item_ids:
                self._conn.execute("DELETE FROM queue_items WHERE id=?", (iid,))
            self._conn.commit()

    def clear_by_status(self, statuses: list[str]) -> int:
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM queue_items WHERE status IN (%s)" % ",".join("?" * len(statuses)),
                statuses)
            self._conn.commit()
            return cur.rowcount

    def reorder(self, ordered_ids: list[int]):
        with self._lock:
            for pos, iid in enumerate(ordered_ids, start=1):
                self._conn.execute("UPDATE queue_items SET position=? WHERE id=?", (pos, iid))
            self._conn.commit()

    def retry_errors(self) -> int:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE queue_items SET status=?, error=NULL, progress=0, processed_sec=0, "
                "segments=NULL WHERE status IN (?,?)", (STATUS_PENDING, STATUS_ERROR, STATUS_CANCELED))
            self._conn.commit()
            return cur.rowcount

    def requeue_item(self, item_id: int):
        self.update(item_id, status=STATUS_PENDING, error=None, progress=0,
                    processed_sec=0, segments=None, output_paths=None)

    def reset_active_on_startup(self):
        """Program kapatılırsa yarıda kalan işleri bekleyen durumuna al."""
        with self._lock:
            self._conn.execute(
                "UPDATE queue_items SET status=? WHERE status IN (%s)" %
                ",".join("?" * len(ACTIVE_STATUSES)),
                [STATUS_PENDING, *ACTIVE_STATUSES])
            self._conn.commit()

    def stats(self) -> dict:
        with self._lock:
            rows = self._conn.execute(
                "SELECT status, COUNT(*) as n, COALESCE(SUM(duration_sec),0) as dur FROM queue_items "
                "GROUP BY status").fetchall()
        by = {r["status"]: r["n"] for r in rows}
        total_processed = sum(r["dur"] for r in rows if r["status"] == STATUS_COMPLETED)
        return {
            "total": sum(by.values()),
            "completed": by.get(STATUS_COMPLETED, 0),
            "pending": by.get(STATUS_PENDING, 0) + by.get(STATUS_PAUSED, 0),
            "error": by.get(STATUS_ERROR, 0),
            "processed_seconds": total_processed,
        }

    # ------------------------------------------------------------------
    # Özel kelime listesi
    # ------------------------------------------------------------------
    def get_vocabulary(self) -> list[str]:
        with self._lock:
            rows = self._conn.execute("SELECT word FROM vocabulary ORDER BY word").fetchall()
        return [r["word"] for r in rows]

    def add_word(self, word: str) -> bool:
        word = word.strip()
        if not word:
            return False
        with self._lock:
            try:
                cur = self._conn.execute(
                    "INSERT OR IGNORE INTO vocabulary (word) VALUES (?)", (word,))
                self._conn.commit()
                return cur.rowcount > 0
            except sqlite3.Error:
                return False

    def remove_word(self, word: str):
        with self._lock:
            self._conn.execute("DELETE FROM vocabulary WHERE word=?", (word,))
            self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.close()

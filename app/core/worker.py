# -*- coding: utf-8 -*-
"""Arka plan transkripsiyon worker'ı — GUI thread'ini bloklamaz."""
import os
import threading

from PySide6.QtCore import QThread, Signal

from app.constants import (
    STATUS_PENDING, STATUS_PREPARING, STATUS_SAVING, STATUS_COMPLETED,
    STATUS_ERROR, STATUS_CANCELED,
)
from app.core import outputs, textclean
from app.core.applog import log
from app.core.database import Database
from app.core.engine import (
    Callbacks, ControlState, TranscriptionEngine, CanceledError,
)
from app.core.media import MediaError
from app.core.settings import Settings


class QueueWorker(QThread):
    """Kuyruğu sırayla işleyen arka plan iş parçacığı."""

    item_status = Signal(int, str, str)          # id, durum, detay
    item_progress = Signal(int, dict)             # id, ilerleme bilgisi
    item_finished = Signal(int, list, dict)       # id, çıktı yolları, özet bilgi
    item_error = Signal(int, str)                 # id, hata mesajı
    model_progress = Signal(str, object, object, str)   # model, indirilen, toplam, dosya
    info_message = Signal(str)                    # kullanıcıya bilgi
    collision_asked = Signal(int, str)            # id, hedef dosya yolu (karar bekleniyor)
    queue_finished = Signal(bool)                 # tamamlandı mı (yoksa durduruldu)
    queue_paused_changed = Signal(bool)

    def __init__(self, db: Database, settings: Settings, parent=None):
        super().__init__(parent)
        self.db = db
        self.settings = settings
        self.control = ControlState()
        self.engine = None
        self._stop = threading.Event()
        self._new_item = threading.Event()
        self._running = False
        self._current_id = None
        self._attempts = {}          # id -> deneme sayısı
        self._collision_lock = threading.Lock()
        self._collision_answer = None
        self._collision_event = threading.Event()
        # ask / overwrite / skip / alt
        self.collision_policy = "ask"
        self.alt_output_dir = ""     # "alt" politikası için hedef klasör

    # ------------------------------------------------------------------
    # Dış kontroller (ana thread'den çağrılır)
    # ------------------------------------------------------------------
    def wake_up(self):
        self._new_item.set()

    def request_stop(self):
        """Tüm işlemleri durdur (aktif dosya iptal edilir)."""
        self._stop.set()
        self.control.request_cancel()
        self._new_item.set()

    def pause(self):
        self.control.request_pause()
        self.queue_paused_changed.emit(True)

    def resume(self):
        self.control.request_resume()
        self.queue_paused_changed.emit(False)

    def cancel_current(self):
        self.control.request_cancel()

    @property
    def running(self) -> bool:
        return self._running

    @property
    def current_id(self):
        return self._current_id

    def answer_collision(self, answer: str):
        with self._collision_lock:
            self._collision_answer = answer
        self._collision_event.set()

    # ------------------------------------------------------------------
    # Ana döngü
    # ------------------------------------------------------------------
    def run(self):  # noqa: C901
        self._stop.clear()
        self.control = ControlState()
        self._attempts.clear()
        self._running = True
        self.engine = TranscriptionEngine()
        completed_any = False
        try:
            while not self._stop.is_set():
                if self.control.paused:
                    self._new_item.wait(timeout=0.5)
                    self._new_item.clear()
                    continue

                item = self.db.next_pending()
                if item is None:
                    # kuyruk boş — yeni dosya bekle
                    if not self._new_item.wait(timeout=1.0):
                        break  # eklenecek iş yok → kuyruk bitti
                    self._new_item.clear()
                    continue

                self._new_item.clear()
                if self._process_item(item):
                    completed_any = True
        finally:
            self.engine.release_model()
            self.engine = None
            self._running = False
            self.queue_finished.emit(completed_any and not self._stop.is_set())

    # ------------------------------------------------------------------
    # Tek dosya işleme
    # ------------------------------------------------------------------
    def _process_item(self, item: dict) -> bool:  # noqa: C901
        item_id = item["id"]
        self._current_id = item_id
        success = False
        settings_snapshot = self.settings.as_dict()
        vocabulary = self.db.get_vocabulary()
        model_name = settings_snapshot.get("model", "small")

        self.db.update(item_id, status=STATUS_PREPARING, started_at=Database._now(),
                       model=model_name, error=None, progress=0, processed_sec=0)
        self.item_status.emit(item_id, STATUS_PREPARING, "")

        cb = self._make_callbacks(item_id)

        try:
            result = self.engine.transcribe(
                item, settings_snapshot, vocabulary, cb, self.control)

            if self.control.cancel_event.is_set():
                raise CanceledError()

            # ---- kaydetme aşaması ----
            self.item_status.emit(item_id, STATUS_SAVING, "")
            self.db.update(item_id, status=STATUS_SAVING)

            out_dir = self._resolve_output_dir(item, settings_snapshot)
            fmts = list(settings_snapshot.get("formats") or ["txt"])
            timestamps = bool(settings_snapshot.get("timestamps_in_txt"))
            mode = settings_snapshot.get("transcript_mode", "ham")

            raw_segments = result["segments"]
            if not raw_segments:
                raise MediaError("Konuşma algılanamadı. Ses kanalını kontrol edin veya Ayarlar’dan sessizlik filtresini kapatın.")
            final_segments = raw_segments
            if mode == "temiz":
                final_segments = textclean.clean_segments(raw_segments)

            meta = {
                "kaynak": os.path.basename(item["path"]),
                "model": model_name,
                "dil": result.get("language", ""),
                "sure_saniye": round(result.get("duration", 0), 2),
                "mod": mode,
            }

            written = []
            for fmt in fmts:
                target = outputs.target_path(item["path"], out_dir, fmt)
                decision = self._collision_decision(item_id, target)
                if decision == "skip":
                    continue
                write_dir = out_dir
                if decision == "alt":
                    write_dir = self._alt_dir_for(out_dir)
                path = outputs.write_output(
                    item["path"], write_dir, fmt, final_segments,
                    meta=meta, timestamps=timestamps)
                written.append(path)

            # Temizlenmiş modda ham transkripti de koru
            if mode == "temiz" and settings_snapshot.get("keep_raw_when_cleaned") \
                    and "txt" in fmts:
                raw_dir = os.path.join(out_dir, "ham")
                written.append(outputs.write_output(
                    item["path"], raw_dir, "txt", raw_segments, meta=meta))

            duration = result.get("duration", item.get("duration_sec") or 0)
            if written:
                from pathlib import Path
                notes=[]
                cursor=0
                for seg in raw_segments:
                    if seg["start"]-cursor>=7:
                        notes.append(f"{outputs.fmt_full_clock(cursor)} – {outputs.fmt_full_clock(seg['start'])}  Metin yok. Sessizlik veya müzik olabilir.")
                    if seg.get("review"):
                        notes.append(f"{outputs.fmt_full_clock(seg['start'])}  Dinleyerek kontrol edin: {seg['text']}")
                    cursor=max(cursor,seg['end'])
                if duration-cursor>=7:
                    notes.append(f"{outputs.fmt_full_clock(cursor)} – {outputs.fmt_full_clock(duration)}  Metin yok. Kaydın sonunu kontrol edin.")
                if notes:
                    p=Path(written[0]).with_suffix(".kontrol.txt")
                    n=1
                    while p.exists():
                        n+=1
                        p=Path(written[0]).with_suffix(f".kontrol-{n}.txt")
                    p.write_text("\n".join(notes),encoding="utf-8-sig")
                    written.append(str(p))
            self.db.update(
                item_id, status=STATUS_COMPLETED, progress=100.0,
                finished_at=Database._now(), output_paths=written,
                duration_sec=duration, segments=final_segments,
                language=result.get("language", ""),
                device=(self.engine.current_model_key[1]
                        if self.engine.current_model_key else ""),
                processed_sec=duration)
            self.item_status.emit(item_id, STATUS_COMPLETED, "")
            self.item_finished.emit(item_id, written, {
                "name": os.path.basename(item["path"]),
                "duration": duration,
                "model": model_name,
                "language": result.get("language", ""),
            })
            success = True

        except CanceledError:
            self.db.update(item_id, status=STATUS_CANCELED,
                           finished_at=Database._now())
            self.item_status.emit(item_id, STATUS_CANCELED, "")
        except MediaError as e:
            # bozuk dosya / ses kanalı yok → yeniden deneme anlamsız
            self._handle_error(item_id, item, str(e), settings_snapshot,
                               retryable=False)
        except Exception as e:  # noqa: BLE001
            log.exception(f"Dosya işlenirken hata: {item['path']}")
            self._handle_error(item_id, item, str(e), settings_snapshot,
                               retryable=True)
        finally:
            self._current_id = None
            self.control.cancel_event.clear()  # sonraki dosya için sıfırla
        return success

    def _handle_error(self, item_id, item, message, settings_snapshot,
                      retryable: bool = True):
        attempts = self._attempts.get(item_id, 0) + 1
        self._attempts[item_id] = attempts
        max_retries = int(settings_snapshot.get("max_retries", 1))
        log.error(f"#{item_id} hata (deneme {attempts}): {message}")
        if retryable and attempts <= max_retries:
            # geçici hata olabilir → bir kez daha dene
            self.db.update(item_id, status=STATUS_PENDING, error=message)
            self.item_status.emit(
                item_id, STATUS_PENDING,
                f"Yeniden deneniyor ({attempts}/{max_retries})…")
            return
        self.db.update(item_id, status=STATUS_ERROR, error=message,
                       finished_at=Database._now())
        self.item_status.emit(item_id, STATUS_ERROR, message)
        self.item_error.emit(item_id, message)

    def _make_callbacks(self, item_id: int) -> Callbacks:
        cb = Callbacks()
        cb.on_status = lambda s, d="": self.item_status.emit(item_id, s, d)
        cb.on_progress = lambda pct, proc, el, eta: self.item_progress.emit(
            item_id, {"pct": pct, "processed": proc, "elapsed": el, "eta": eta})
        cb.on_segments = lambda batch: None  # canlı akış ileride kullanılacak
        cb.on_checkpoint = lambda segs: self.db.update(
            item_id, segments=[dict(s) for s in segs])
        cb.on_model_progress = lambda done, total, fname: self.model_progress.emit(
            self.settings.get("model", ""), done, total, fname)
        cb.on_info = lambda msg: self.info_message.emit(msg)
        return cb

    # ------------------------------------------------------------------
    # Çıktı yolu / çakışma çözümü
    # ------------------------------------------------------------------
    def _resolve_output_dir(self, item: dict, snapshot: dict) -> str:
        mode = snapshot.get("output_mode", "downloads")
        if mode == "source":
            return os.path.dirname(os.path.abspath(item["path"]))
        if mode == "desktop":
            from app.constants import DESKTOP_DIR
            return DESKTOP_DIR
        if mode == "custom":
            d = snapshot.get("custom_output_dir") or ""
            if d:
                return d
        from app.constants import DOWNLOADS_DIR
        return DOWNLOADS_DIR

    def _collision_decision(self, item_id: int, target: str) -> str:
        """Hedef dosya varsa politikaya göre karar verir."""
        if not os.path.exists(target):
            return "write"
        policy = self.collision_policy
        if policy in ("overwrite", "skip", "alt"):
            return policy
        # ask → GUI'ye sor, cevabı bekle (Qt sinyalleri cross-thread kuyruklanır)
        self._collision_event.clear()
        with self._collision_lock:
            self._collision_answer = None
        self.item_status.emit(item_id, STATUS_SAVING,
                              "Dosya adı çakışıyor, karar bekleniyor…")
        self.collision_asked.emit(item_id, target)
        while not self._collision_event.wait(timeout=0.2):
            if self.control.cancel_event.is_set() or self._stop.is_set(): raise CanceledError()
        with self._collision_lock:
            answer = self._collision_answer
        return answer or "skip"

    def _alt_dir_for(self, out_dir: str) -> str:
        if self.alt_output_dir:
            return self.alt_output_dir
        return os.path.join(out_dir, "Transkriptler")

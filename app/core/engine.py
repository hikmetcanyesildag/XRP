# -*- coding: utf-8 -*-
"""Transkripsiyon motoru — GUI'ye bağımsız, geri çağırmalı tasarım.

Faster-Whisper + CTranslate2 kullanır. Model kuyruk boyunca bellekte tutulur,
her dosyada yeniden yüklenmez. Uzun dosyalarda segment segment işlenir,
ilerleme gerçek zaman kodlarından hesaplanır.
"""
import os
import tempfile
import threading
import time

from app.constants import (
    STATUS_PREPARING, STATUS_LOADING_MODEL, STATUS_TRANSCRIBING,
)
from app.core import media
from app.core.applog import log
from app.core.models import model_manager
from app.core.hardware import cuda_device_count


class CanceledError(Exception):
    """Kullanıcı iptali."""


class PauseRequested(Exception):
    pass


class ControlState:
    """Worker ile motor arasındaki duraklat/iptal iletişimi."""

    def __init__(self):
        self._lock = threading.Lock()
        self._paused = False
        self.cancel_event = threading.Event()
        self._resume_event = threading.Event()

    def request_pause(self):
        with self._lock:
            self._paused = True

    def request_resume(self):
        with self._lock:
            self._paused = False
            self._resume_event.set()

    def request_cancel(self):
        self.cancel_event.set()
        self._resume_event.set()

    @property
    def paused(self) -> bool:
        with self._lock:
            return self._paused

    def wait_if_paused(self):
        """Duraklatma istenmişse devam edilene dek bekler."""
        while True:
            with self._lock:
                if not self._paused:
                    return
            if self.cancel_event.is_set():
                return
            self._resume_event.wait(timeout=0.3)
            self._resume_event.clear()


class Callbacks:
    """Motor olayları — tümü isteğe bağlı."""
    def on_status(self, status: str, detail: str = ""):
        pass

    def on_progress(self, pct: float | None, processed_sec: float,
                    elapsed_sec: float, eta_sec: float | None):
        pass

    def on_segments(self, batch: list[dict]):
        pass

    def on_checkpoint(self, segments: list[dict]):
        pass

    def on_model_progress(self, done_bytes: int, total_bytes: int, file_name: str):
        pass

    def on_info(self, message: str):
        pass


class TranscriptionEngine:
    """Tek bir model örneğini yöneten ve dosyaları işleyen motor."""

    def __init__(self):
        self._model = None
        self._model_key = None  # (name, device, compute)

    # ------------------------------------------------------------------
    # Model yönetimi
    # ------------------------------------------------------------------
    def resolve_device(self, requested: str) -> str:
        if requested == "gpu":
            return "gpu"
        if requested == "cpu":
            return "cpu"
        if os.name=="nt":
            import ctypes
            try: ctypes.WinDLL("cublas64_12.dll")
            except OSError: return "cpu"
        return "gpu" if cuda_device_count() > 0 else "cpu"

    def resolve_compute(self, device: str, requested: str) -> str:
        if requested and requested != "auto":
            return requested
        return "float16" if device == "gpu" else "int8"

    def ensure_model(self, model_name: str, device: str, compute_type: str,
                     callbacks: Callbacks | None = None,
                     control: ControlState | None = None):
        key = (model_name, device, compute_type)
        if self._model is not None and self._model_key == key:
            return self._model

        # farklı ayarlar → eski modeli bırak
        self.release_model()

        mm = model_manager()
        cb = callbacks or Callbacks()

        if not mm.is_downloaded(model_name):
            cb.on_status(STATUS_LOADING_MODEL, f"{model_name} modeli indiriliyor…")
            total_hint = None
            from app.constants import MODELS
            total_hint = MODELS.get(model_name, {}).get("size_mb", 0) * 1024 * 1024

            def prog(done, total, fname):
                cb.on_model_progress(done, total or total_hint or 0, fname)

            mm.download(model_name, prog, control.cancel_event if control else None)

        cb.on_status(STATUS_LOADING_MODEL, f"{model_name} modeli yükleniyor…")
        from faster_whisper import WhisperModel
        model_dir = mm.model_dir(model_name)
        try:
            self._model = WhisperModel(model_dir, device=("cuda" if device=="gpu" else device), compute_type=compute_type)
        except Exception as e:  # noqa: BLE001
            # GPU belleği / CUDA hatası → CPU'ya düş
            if device == "gpu":
                msg = (f"GPU üzerinde model yüklenemedi ({e}). CPU (int8) ile devam ediliyor.")
                log.warning(msg)
                cb.on_info(msg)
                device = "cpu"
                compute_type = "int8"
                self._model = WhisperModel(model_dir, device=("cuda" if device=="gpu" else device), compute_type=compute_type)
            else:
                raise
        self._model_key = (model_name, device, compute_type)
        return self._model

    @property
    def current_model_key(self):
        return self._model_key

    def release_model(self):
        if self._model is not None:
            try:
                del self._model
            except Exception:  # noqa: BLE001
                pass
        self._model = None
        self._model_key = None

    # ------------------------------------------------------------------
    # Dosya işleme
    # ------------------------------------------------------------------
    def transcribe(self, job: dict, settings: dict, vocabulary: list[str],
                   callbacks: Callbacks | None = None,
                   control: ControlState | None = None) -> dict:
        """Tek dosyayı transkribe eder.

        job: {path, audio_stream, duration?, ...}
        Dönen: {"segments": [...], "language": str, "duration": float, "audio_path": str}
        """
        cb = callbacks or Callbacks()
        ctl = control or ControlState()
        path = job["path"]

        cb.on_status(STATUS_PREPARING, "Medya inceleniyor…")
        info = media.probe(path)
        if not info["has_audio"]:
            raise media.MediaError(
                "Bu video dosyasında ses kanalı bulunamadı.")

        duration = info["duration"]
        audio_path = path
        temp_wav = None

        # Kullanıcı farklı bir ses kanalı seçtiyse ayrıştır
        chosen = job.get("audio_stream", -1)
        default_idx = info["default_audio_index"]
        if chosen not in (-1, None) and chosen != default_idx:
            cb.on_status(STATUS_PREPARING, "Seçilen ses kanalı çıkarılıyor…")
            temp_wav = media.extract_audio(path, chosen)
            audio_path = temp_wav
        elif chosen not in (-1, None) and chosen == default_idx and len(info["audio_streams"]) > 1:
            # İlk kanar açıkça seçildiyse de tutarlılık için doğrudan kullan
            pass

        try:
            model_name = settings.get("model", "small")
            device = self.resolve_device(settings.get("device", "auto"))
            compute = self.resolve_compute(device, settings.get("compute_type", "auto"))

            model = self.ensure_model(model_name, device, compute, cb, ctl)
            if ctl.cancel_event.is_set():
                raise CanceledError()

            # Prompt: özel kelimeler + kullanıcı bağlamı
            prompt_parts = []
            extra = (settings.get("extra_prompt") or "").strip()
            if extra:
                prompt_parts.append(extra)
            if vocabulary:
                prompt_parts.append("Sık geçen terimler: " + ", ".join(vocabulary[:120]))
            initial_prompt = " ".join(prompt_parts) if prompt_parts else None

            lang = settings.get("language", "tr")
            if lang in ("auto", "", None):
                lang = None

            opts = dict(
                vad_parameters={"threshold":0.33,"speech_pad_ms":450,"min_silence_duration_ms":1000},
                language=lang,
                beam_size=int(settings.get("beam_size", 5)),
                vad_filter=bool(settings.get("vad_filter", True)),
                condition_on_previous_text=bool(settings.get("condition_on_previous_text", False)),
                word_timestamps=bool(settings.get("word_timestamps", False)),
                initial_prompt=initial_prompt,
                temperature=(0.0,0.2,0.4) if settings.get("temperature_fallback",True) else 0.0,
                
            )

            try:
                return self._run_pipeline(
                    model, audio_path, opts, duration, lang, cb, ctl, settings)
            except CanceledError:
                raise
            except Exception as e:  # noqa: BLE001
                # GPU belleği / CUDA hatası → CPU int8 ile tek seferlik yeniden dene
                if device == "gpu":
                    msg = (f"GPU üzerinde işlem başarısız ({e}). "
                           "CPU (int8) ile yeniden deneniyor…")
                    log.warning(msg)
                    cb.on_info(msg)
                    self.release_model()
                    model = self.ensure_model(model_name, "cpu", "int8", cb, ctl)
                    return self._run_pipeline(
                        model, audio_path, opts, duration, lang, cb, ctl, settings)
                raise
        finally:
            if temp_wav:
                try:
                    os.unlink(temp_wav)
                except OSError:
                    pass

    def _run_pipeline(self, model, audio_path: str, opts: dict,
                      duration: float, lang, cb: Callbacks,
                      ctl: ControlState, settings: dict) -> dict:
        """Model.transcribe çağrısını çalıştırır ve segmentleri tüketir."""
        cb.on_status(STATUS_TRANSCRIBING)
        segments_iter, tinfo = model.transcribe(audio_path, **opts)

        detected_lang = getattr(tinfo, "language", lang or "?")
        audio_duration = float(getattr(tinfo, "duration", duration) or duration)

        segments = []
        batch = []
        start_time = time.monotonic()
        last_checkpoint = 0
        ckpt_every = max(5, int(settings.get("checkpoint_interval", 20)))
        word_ts = opts.get("word_timestamps", False)

        for seg in segments_iter:
            ctl.wait_if_paused()
            if ctl.cancel_event.is_set():
                raise CanceledError()

            entry = {
                "start": float(seg.start),
                "end": float(seg.end),
                "text": seg.text.strip(),
                "review": getattr(seg,"avg_logprob",0)<-0.52 or getattr(seg,"no_speech_prob",0)>0.6 or any(w.probability<0.58 for w in (getattr(seg,"words",None) or [])),
            }
            if word_ts and getattr(seg, "words", None):
                entry["words"] = [
                    {"start": float(w.start), "end": float(w.end), "word": w.word}
                    for w in seg.words
                ]
            segments.append(entry)
            batch.append(entry)

            processed = float(seg.end)
            elapsed = time.monotonic() - start_time
            pct = min(100.,processed / audio_duration * 100.0) if audio_duration > 0 else None
            # ETA yalnızca yeterli veri varsa (yanıltıcı süre gösterme)
            eta = None
            if processed > 10 and elapsed > 3:
                rate = elapsed / processed
                eta = max(0.0, (audio_duration - processed) * rate)
            cb.on_progress(pct, processed, elapsed, eta)

            if len(batch) >= 8:
                cb.on_segments(list(batch))
                batch.clear()

            if len(segments) - last_checkpoint >= ckpt_every:
                last_checkpoint = len(segments)
                cb.on_checkpoint(list(segments))

        if batch:
            cb.on_segments(list(batch))

        # Uydurma/tekrar segmentleri azalt
        segments = self._postprocess(segments)
        if lang=="tr" and word_ts and not opts.get("vad_filter") and audio_duration>7:
            gaps=[]
            cursor=0
            for item in segments+[{"start":audio_duration,"end":audio_duration}]:
                if item["start"]-cursor>=7:
                    gaps.append((cursor,item["start"]))
                cursor=max(cursor,item["end"])
            if gaps:
                from faster_whisper.audio import decode_audio
                import numpy as np
                audio=decode_audio(audio_path)
                for i,(left,right) in enumerate(gaps):
                    cb.on_status(STATUS_TRANSCRIBING,f"Boşluklar kontrol ediliyor  {i+1}/{len(gaps)}")
                    while left<right-1:
                        ctl.wait_if_paused()
                        if ctl.cancel_event.is_set(): raise CanceledError()
                        end=min(left+20,right)
                        base=max(0,left-3)
                        clip=audio[int(base*16000):int((end+5)*16000)]
                        if len(clip) and np.max(np.abs(clip))>0.004:
                            extra,_=model.transcribe(clip,**dict(opts,temperature=0.0,condition_on_previous_text=False))
                            for part in extra:
                                if part.no_speech_prob>0.65 or part.avg_logprob< -1.0: continue
                                words=[dict(start=max(left,base+w.start),end=min(end,base+w.end),word=w.word) for w in part.words or [] if left<=base+(w.start+w.end)/2<end and w.end>w.start]
                                if not words: continue
                                line="".join(w["word"] for w in words).strip()
                                if line.lower().strip(" .!") in ("izlediğiniz için teşekkürler","abone olmayı unutmayın","i̇zlediğiniz için teşekkürler"): continue
                                segments.extend(self._postprocess([dict(start=words[0]["start"],end=words[-1]["end"],text=line,words=words,review=True)]))
                        left=end
                segments.sort(key=lambda s:s["start"])

        return {
            "segments": segments,
            "language": detected_lang,
            "duration": audio_duration,
            "audio_path": audio_path,
        }

    # ------------------------------------------------------------------
    def _postprocess(self, segments: list[dict]) -> list[dict]:
        """Sessizlik uydurmalarını ve tekrar döngülerini azaltır."""
        out = []
        repeat_count = 0
        for seg in segments:
            text = seg.get("text", "").strip()
            # Ardışık aynı metin döngüsü: ilk tekrar korunur
            if out and text and text == out[-1].get("text", "").strip():
                repeat_count += 1
                if repeat_count >= 2:  # 3+ tekrar → kesin uydurma döngüsü
                    continue
            else:
                repeat_count = 0
            import re
            key=re.sub("[^a-zçğıöşü]","",text.casefold().replace("ı","i"))
            if re.fullmatch(r"(?:(?:çeviri(?:ve)?)?altyazi(?:mk|k|m)|altyazimk(?:altyazimk)+)",key):
                continue
            if text:
                out.append(seg)
        return out

# -*- coding: utf-8 -*-
"""PyAV tabanlı medya inceleme ve ses çıkarma."""
import os
import tempfile

import av

from app.constants import SUPPORTED_EXTS, VIDEO_EXTS
from app.core.applog import log


class MediaError(Exception):
    pass


def is_supported(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in SUPPORTED_EXTS


def probe(path: str) -> dict:
    """Dosyayı inceler; süre, boyut, ses kanalları bilgilerini döndürür."""
    if not os.path.isfile(path):
        raise MediaError("Dosya bulunamadı.")
    try:
        container = av.open(path)
    except Exception as e:  # noqa: BLE001
        raise MediaError(f"Dosya açılamadı (bozuk veya desteklenmiyor olabilir): {e}") from e

    with container:
        duration = float(container.duration or 0) / 1_000_000
        if duration <= 0:
            # Süre bilinmiyorsa ilk ses akışından tahmin et
            for s in container.streams.audio:
                if s.duration:
                    duration = float(s.duration) * float(s.time_base or 0)
                    break

        audio_streams = []
        for s in container.streams.audio:
            try:
                meta = dict(s.metadata or {})
            except Exception:  # noqa: BLE001
                meta = {}
            audio_streams.append({
                "index": s.index,
                "codec": s.codec_context.name if s.codec_context else "?",
                "channels": s.channels or 0,
                "title": meta.get("title", ""),
                "language": meta.get("language", ""),
            })

        has_video = len(container.streams.video) > 0
        size = os.path.getsize(path)

        return {
            "path": path,
            "duration": duration,
            "size": size,
            "has_video": has_video,
            "is_video": os.path.splitext(path)[1].lower() in VIDEO_EXTS,
            "has_audio": len(audio_streams) > 0,
            "audio_streams": audio_streams,
            "default_audio_index": audio_streams[0]["index"] if audio_streams else None,
        }


def extract_audio(path: str, stream_index: int, out_path: str | None = None) -> str:
    """Belirtilen ses akışını 16 kHz mono WAV olarak çıkarır.

    faster-whisper varsayılan olarak ilk ses akışını kullanır; kullanıcı farklı
    bir akış seçtiğinde veya doğrudan çözme hatasında bu fonksiyon kullanılır.
    """
    if out_path is None:
        fd, out_path = tempfile.mkstemp(prefix="ts_audio_", suffix=".wav")
        os.close(fd)
        os.unlink(out_path)  # av.open kendi oluşturacak
    try:
        container = av.open(path)
    except Exception as e:  # noqa: BLE001
        raise MediaError(f"Ses çıkarılamadı: {e}") from e

    out_container = None
    try:
        stream = None
        for s in container.streams.audio:
            if s.index == stream_index:
                stream = s
                break
        if stream is None:
            raise MediaError("Seçilen ses kanalı bulunamadı.")

        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        out_container = av.open(out_path, "w")
        out_stream = out_container.add_stream("pcm_s16le", rate=16000)
        out_stream.layout = "mono"

        for frame in container.decode(stream):
            resampled = resampler.resample(frame)
            if not isinstance(resampled, list):
                resampled = [resampled]
            for r_frame in resampled:
                if r_frame is None:
                    continue
                for packet in out_stream.encode(r_frame):
                    out_container.mux(packet)
        # kalan paketleri boşalt
        for packet in out_stream.encode(None):
            out_container.mux(packet)
        out_container.close()
        out_container = None
    except MediaError:
        raise
    except Exception as e:  # noqa: BLE001
        raise MediaError(f"Ses çıkarılırken hata: {e}") from e
    finally:
        try:
            container.close()
        except Exception:  # noqa: BLE001
            pass
        if out_container is not None:
            try:
                out_container.close()
            except Exception:  # noqa: BLE001
                pass
    return out_path

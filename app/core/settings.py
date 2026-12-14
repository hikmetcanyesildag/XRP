# -*- coding: utf-8 -*-
"""JSON tabanlı kullanıcı ayarları."""
import json
import os
import threading

from app.constants import SETTINGS_PATH, DOWNLOADS_DIR, DESKTOP_DIR

DEFAULTS = {
    "checked_models": False,
    "model": "small",                 # tiny/base/small/medium/large-v3/large-v3-turbo
    "device": "auto",                 # auto / gpu / cpu
    "compute_type": "auto",           # auto / float16 / int8 ...
    "language": "tr",                 # tr / auto / en ...
    "output_mode": "downloads",       # downloads / source / desktop / custom
    "custom_output_dir": "",
    "formats": ["txt"],
    "overwrite_policy": "ask",        # ask / overwrite / skip / alt
    "transcript_mode": "ham",         # ham / temiz
    "timestamps_in_txt": False,       # TXT içinde zaman kodları
    "keep_raw_when_cleaned": True,    # temizlenmiş modda ham metni de koru
    "vad_filter": True,               # ses aktivite algılama
    "beam_size": 5,
    "temperature_fallback": True,     # düşük güvenilirlikte sıcaklık yükselt
    "condition_on_previous_text": False,  # tekrar döngülerini azaltır
    "extra_prompt": "",               # ek bağlam promptu
    "notify_per_file": True,
    "notify_queue_done": True,
    "sound_on_complete": True,
    "minimize_to_tray": False,
    "zip_on_complete": False,
    "include_subfolders": True,       # klasör eklerken alt klasörler
    "word_timestamps": False,
    "checkpoint_interval": 20,        # kaç segmentte bir kontrol noktası
    "max_retries": 1,                 # hata durumunda otomatik yeniden deneme
    "theme": "dark",                  # dark / light
    "accent": "mor",                  # mor / mavi / turkuaz
    "temp_dir": "",                   # boşsa sistem geçici dizini
    "first_run": True,
    "window_geometry": None,
}


class Settings:
    """Basit iş parçacığı güvenli ayar deposu."""

    def __init__(self, path: str = SETTINGS_PATH):
        self._path = path
        self._lock = threading.RLock()
        self._data = dict(DEFAULTS)
        self._load()

    def _load(self):
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self._data.update({k: v for k, v in data.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass

    def save(self):
        with self._lock:
            tmp = self._path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self._path)

    # dict benzeri erişim
    def get(self, key, default=None):
        with self._lock:
            return self._data.get(key, DEFAULTS.get(key, default))

    def set(self, key, value):
        with self._lock:
            self._data[key] = value

    def as_dict(self) -> dict:
        with self._lock:
            return dict(self._data)

    def resolve_output_dir(self, source_path: str = "") -> str:
        """Ayarlanan çıktı klasörü tercihine göre hedef dizini döndürür."""
        mode = self.get("output_mode")
        if mode == "source" and source_path:
            return os.path.dirname(os.path.abspath(source_path))
        if mode == "desktop":
            return DESKTOP_DIR
        if mode == "custom":
            d = self.get("custom_output_dir") or DOWNLOADS_DIR
            return d
        return DOWNLOADS_DIR

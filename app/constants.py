# -*- coding: utf-8 -*-
"""Transkript Studio — sabitler ve tanımlar."""
import os
import sys

APP_NAME = "Transkript Studio"
APP_ID = "TranskriptStudio"
VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# Dizinler
# ---------------------------------------------------------------------------
if getattr(sys, "frozen", False):  # PyInstaller EXE
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

APP_DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_ID)
MODELS_DIR = os.environ.get("TS_MODELS_DIR", os.path.join(APP_DATA_DIR, "models"))
LOG_DIR = os.path.join(APP_DATA_DIR, "logs")
os.makedirs(APP_DATA_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

DB_PATH = os.path.join(APP_DATA_DIR, "studio.db")
SETTINGS_PATH = os.path.join(APP_DATA_DIR, "settings.json")
LOG_PATH = os.path.join(LOG_DIR, f"transkript-studio-{__import__('time').strftime('%Y-%m')}.log")

DOWNLOADS_DIR = os.path.join(os.path.expanduser("~"), "Downloads")
DESKTOP_DIR = os.path.join(os.path.expanduser("~"), "Desktop")

# ---------------------------------------------------------------------------
# İşlem durumları
# ---------------------------------------------------------------------------
STATUS_PENDING = "pending"
STATUS_PREPARING = "preparing"
STATUS_LOADING_MODEL = "loading_model"
STATUS_TRANSCRIBING = "transcribing"
STATUS_SAVING = "saving"
STATUS_COMPLETED = "completed"
STATUS_PAUSED = "paused"
STATUS_CANCELED = "canceled"
STATUS_ERROR = "error"

ACTIVE_STATUSES = {STATUS_PREPARING, STATUS_LOADING_MODEL, STATUS_TRANSCRIBING, STATUS_SAVING}

STATUS_LABELS = {
    STATUS_PENDING: "Bekliyor",
    STATUS_PREPARING: "Hazırlanıyor",
    STATUS_LOADING_MODEL: "Model yükleniyor",
    STATUS_TRANSCRIBING: "Transkript çıkarılıyor",
    STATUS_SAVING: "Kaydediliyor",
    STATUS_COMPLETED: "Tamamlandı",
    STATUS_PAUSED: "Duraklatıldı",
    STATUS_CANCELED: "İptal edildi",
    STATUS_ERROR: "Hata oluştu",
}

# Durum → renk (tema aksanı ile uyumlu çip renkleri)
STATUS_COLORS = {
    STATUS_PENDING: "#8b93a7",
    STATUS_PREPARING: "#e8a33d",
    STATUS_LOADING_MODEL: "#b48be8",
    STATUS_TRANSCRIBING: "#3fa7ff",
    STATUS_SAVING: "#3fd0c9",
    STATUS_COMPLETED: "#3ecf6f",
    STATUS_PAUSED: "#e8a33d",
    STATUS_CANCELED: "#8b93a7",
    STATUS_ERROR: "#f2555a",
}

# ---------------------------------------------------------------------------
# Desteklenen dosya türleri
# ---------------------------------------------------------------------------
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".mpeg", ".mpg", ".wmv", ".m4v", ".mxf"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".wma", ".opus"}
SUPPORTED_EXTS = VIDEO_EXTS | AUDIO_EXTS

# ---------------------------------------------------------------------------
# Modeller (faster-whisper / CTranslate2 dönüştürülmüş ağırlıklar)
# ---------------------------------------------------------------------------
MODELS = {
    "tiny": {
        "label": "Tiny",
        "repos": ["Systran/faster-whisper-tiny"],
        "size_mb": 75,
        "vram_gb": "~1 GB",
        "speed": "Çok hızlı",
        "quality": "Temel doğruluk",
    },
    "base": {
        "label": "Base",
        "repos": ["Systran/faster-whisper-base"],
        "size_mb": 142,
        "vram_gb": "~1 GB",
        "speed": "Çok hızlı",
        "quality": "Düşük doğruluk",
    },
    "small": {
        "label": "Small",
        "repos": ["Systran/faster-whisper-small"],
        "size_mb": 466,
        "vram_gb": "~2 GB",
        "speed": "Hızlı",
        "quality": "İyi doğruluk",
    },
    "medium": {
        "label": "Medium",
        "repos": ["Systran/faster-whisper-medium"],
        "size_mb": 1530,
        "vram_gb": "~5 GB",
        "speed": "Orta",
        "quality": "Yüksek doğruluk",
    },
    "large-v3": {
        "label": "Large-v3",
        "repos": ["Systran/faster-whisper-large-v3"],
        "size_mb": 2950,
        "vram_gb": "~6 GB",
        "speed": "Yavaş",
        "quality": "En yüksek doğruluk",
    },
    "large-v3-turbo": {
        "label": "Large-v3-turbo",
        "repos": ["Systran/faster-whisper-large-v3-turbo", "deepdml/faster-whisper-large-v3-turbo-ct2"],
        "size_mb": 1620,
        "vram_gb": "~4 GB",
        "speed": "Hızlı",
        "quality": "Çok yüksek doğruluk",
    },
}

PROFILES = {
    "hizli": {"label": "Hızlı", "model": "small", "desc": "Small model — hızlı işlem, iyi doğruluk"},
    "dengeli": {"label": "Dengeli", "model": "large-v3-turbo", "desc": "Large-v3-turbo — hız ve kalite dengesi"},
    "maksimum": {"label": "Maksimum Kalite", "model": "large-v3", "desc": "Large-v3 — en yavaş, en doğru sonuç"},
}

# ---------------------------------------------------------------------------
# Çıktı formatları
# ---------------------------------------------------------------------------
FORMATS = ["txt", "docx", "srt", "vtt", "json", "csv", "pdf"]
FORMAT_LABELS = {
    "txt": "TXT — Düz metin",
    "docx": "DOCX — Microsoft Word",
    "srt": "SRT — Premiere / YouTube altyazısı",
    "vtt": "VTT — Web altyazısı",
    "json": "JSON — Zaman kodlu veri",
    "csv": "CSV — Zaman kodlu tablo",
    "pdf": "PDF — Okunabilir belge",
}

TRANSCRIPT_MODES = {
    "ham": "Ham Transkript",
    "temiz": "Temizlenmiş Transkript",
}

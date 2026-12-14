# -*- coding: utf-8 -*-
"""Whisper model yöneticisi: indirme, saklama, silme, doğrulama."""
import os
import shutil

import requests

from app.constants import MODELS, MODELS_DIR
from app.core.applog import log


class ModelManager:
    """Modeller yerel klasörde tutulur: %APPDATA%/TranskriptStudio/models/<ad>/"""

    # Her model deposunda bulunması beklenen / olabilir dosyalar
    REQUIRED_FILES = ["config.json", "model.bin", "tokenizer.json"]
    OPTIONAL_FILES = ["vocabulary.json", "vocabulary.txt", "preprocessor_config.json"]

    def __init__(self, models_dir: str = MODELS_DIR):
        self.models_dir = models_dir

    def model_dir(self, name: str) -> str:
        return os.path.join(self.models_dir, name)

    def is_downloaded(self, name: str) -> bool:
        if name not in MODELS:
            return False
        d = self.model_dir(name)
        if not os.path.isdir(d):
            return False
        for f in self.REQUIRED_FILES:
            p = os.path.join(d, f)
            if not os.path.isfile(p) or os.path.getsize(p) < 10:
                return False
        return any(os.path.isfile(os.path.join(d,f)) and os.path.getsize(os.path.join(d,f))>100 for f in ("vocabulary.json","vocabulary.txt"))

    def repair_vocab(self,name):
        import json
        from pathlib import Path
        from tokenizers import Tokenizer
        d=Path(self.model_dir(name))
        if not all((d/f).is_file() for f in self.REQUIRED_FILES) or self.is_downloaded(name):
            return
        t=Tokenizer.from_file(str(d/"tokenizer.json"))
        words=[t.id_to_token(i) for i in range(t.get_vocab_size())]
        if len(words) in (51865,51866) and words[-1]=="<|30.00|>" and all(words):
            tmp=d/"vocabulary.json.new"
            tmp.write_text(json.dumps(words),encoding="utf8")
            tmp.replace(d/"vocabulary.json")

    def local_size_mb(self, name: str) -> float:
        d = self.model_dir(name)
        total = 0
        for root, _dirs, files in os.walk(d):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
        return round(total / (1024 * 1024), 1)

    def delete(self, name: str) -> bool:
        d = self.model_dir(name)
        if os.path.isdir(d):
            shutil.rmtree(d, ignore_errors=True)
            log.info(f"Model silindi: {name}")
            return True
        return False

    def download(self, name: str, progress_cb=None, cancel_flag=None) -> str:
        """Modeli indirir. progress_cb(done_mb, total_mb, file_name) şeklinde çağrılır.
        Dönen değer model dizinidir. İptal edilirse DownloadCanceled yükseltir."""
        if name not in MODELS:
            raise ValueError(f"Bilinmeyen model: {name}")
        self.repair_vocab(name)
        if self.is_downloaded(name):
            return self.model_dir(name)

        last_err = None
        for repo in MODELS[name]["repos"]:
            try:
                self._download_repo(name, repo, progress_cb, cancel_flag)
                if self.is_downloaded(name):
                    log.info(f"Model indirildi: {name} ({repo})")
                    return self.model_dir(name)
            except DownloadCanceled:
                raise
            except Exception as e:  # noqa: BLE001
                last_err = e
                log.warning(f"{repo} indirilemedi: {e}")
                # bozuk klasörü temizle, sıradaki depoyu dene
                continue
        raise RuntimeError(f"Model indirilemedi: {last_err}")

    def _download_repo(self, name: str, repo: str, progress_cb, cancel_flag):
        target = self.model_dir(name)
        os.makedirs(target, exist_ok=True)
        files = list(self.REQUIRED_FILES) + list(self.OPTIONAL_FILES)
        for fname in files:
            dest = os.path.join(target, fname)
            url = f"https://huggingface.co/{repo}/resolve/main/{fname}"
            self._download_file(url, dest, fname, progress_cb, cancel_flag)

    def _download_file(self, url: str, dest: str, fname: str, progress_cb, cancel_flag):
        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            return  # daha önce indirilmiş
        tmp = dest + ".part"
        try:
            with requests.get(url, stream=True, timeout=60, allow_redirects=True) as r:
                if r.status_code == 404:
                    # isteğe bağlı dosya olabilir; zorunluysa is_downloaded yakalar
                    if os.path.exists(tmp):
                        os.unlink(tmp)
                    return
                r.raise_for_status()
                total = int(r.headers.get("content-length", 0) or 0)
                done = 0
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 512):
                        if cancel_flag is not None and cancel_flag.is_set():
                            raise DownloadCanceled()
                        f.write(chunk)
                        done += len(chunk)
                        if progress_cb:
                            progress_cb(done, total, fname)
            os.replace(tmp, dest)
        except DownloadCanceled:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
        except Exception:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise


class DownloadCanceled(Exception):
    pass


_model_manager = None


def model_manager() -> ModelManager:
    global _model_manager
    if _model_manager is None:
        _model_manager = ModelManager()
    return _model_manager

# -*- coding: utf-8 -*-
"""Uçtan uca transkripsiyon testi (gerçek model, gerçek ses).

Önce Windows SAPI ile bir konuşma WAV'ı üretir, ardından tiny modelle
transkribe eder ve çıktı dosyalarını doğrular.

Çalıştırma:  python tests/test_e2e.py
İlk çalıştırmada tiny model (~75 MB) indirilir.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import outputs
from app.core.engine import TranscriptionEngine, Callbacks, ControlState


def make_tts_wav(path: str, text: str) -> bool:
    """Windows SAPI ile konuşma sentezi (PowerShell üzerinden)."""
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


class E2ETests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="ts_e2e_")
        cls.wav = os.path.join(cls.tmp, "Türkçe Deneme Kaydı.wav")
        if not make_tts_wav(cls.wav, "Hello. This is a test of the transcription system. "
                                     "The weather is nice today."):
            raise unittest.SkipTest(
                "Ses sentezi yapılamadı (SAPI sesi yok) — e2e testi atlandı")

    def test_transcribe_and_save(self):
        engine = TranscriptionEngine()
        control = ControlState()
        events = {"statuses": [], "progress": []}

        cb = Callbacks()
        cb.on_status = lambda s, d="": events["statuses"].append(s)
        cb.on_progress = lambda pct, proc, el, eta: events["progress"].append(
            (pct, proc, el, eta))

        settings = {
            "model": "tiny",
            "device": "cpu",          # her ortamda çalışsın
            "compute_type": "int8",
            "language": "en",
            "vad_filter": True,
            "beam_size": 1,
            "condition_on_previous_text": False,
            "word_timestamps": False,
            "extra_prompt": "",
        }
        job = {"path": self.wav, "audio_stream": -1}
        result = engine.transcribe(job, settings, [], cb, control)

        # transkript boş olmamalı
        self.assertGreater(len(result["segments"]), 0,
                           "Transkript segmentleri boş kaldı")
        full_text = " ".join(s["text"] for s in result["segments"]).lower()
        self.assertIn("test", full_text)
        self.assertIn("transcription", full_text)

        # ilerleme gerçek zaman kodlarından hesaplanmalı
        # (VAD sondaki sessizliği kırptığı için son segment ~%90+ civarında biter;
        #  işçi tamamlanmada %100'e yükseltir)
        pcts = [p[0] for p in events["progress"] if p[0] is not None]
        self.assertTrue(pcts, "İlerleme sinyali gelmedi")
        self.assertGreaterEqual(pcts[-1], 90.0)

        # durum geçişleri
        self.assertIn("preparing", events["statuses"])
        self.assertIn("transcribing", events["statuses"])

        # ---- aynı isimle TXT kaydı ----
        out_dir = os.path.join(self.tmp, "cikti")
        txt_path = outputs.write_output(self.wav, out_dir, "txt", result["segments"])
        self.assertEqual(os.path.basename(txt_path), "Türkçe Deneme Kaydı.txt")
        self.assertTrue(os.path.isfile(txt_path))
        with open(txt_path, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("transcription", content.lower())

        # SRT + JSON da üretilebilmeli
        srt_path = outputs.write_output(self.wav, out_dir, "srt", result["segments"])
        json_path = outputs.write_output(self.wav, out_dir, "json", result["segments"])
        self.assertTrue(os.path.isfile(srt_path))
        self.assertTrue(os.path.isfile(json_path))

        engine.release_model()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)

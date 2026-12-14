# -*- coding: utf-8 -*-
"""Çıktı modülü testleri — adlandırma, formatlar, temizleme."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core import outputs, textclean


SEGMENTS = [
    {"start": 0.0, "end": 2.5, "text": "Merhaba, bu bir deneme kaydıdır."},
    {"start": 3.0, "end": 6.2, "text": "Türkçe karakterler: ğüşıöç ĞÜŞİÖÇ."},
    {"start": 7.5, "end": 10.0, "text": "İkinci paragraf testi."},
]


class NamingTests(unittest.TestCase):
    """Kesin kural: dosya adı birebir korunur, yalnızca uzantı değişir."""

    def test_same_name_txt(self):
        self.assertEqual(
            os.path.basename(outputs.target_path("Mehmet Yılmaz.mp4", "C:/out", "txt")),
            "Mehmet Yılmaz.txt")

    def test_same_name_various(self):
        cases = {
            "İşkolik 125.mp3": "İşkolik 125.txt",
            "Perspektif - Ayşe Demir.mov": "Perspektif - Ayşe Demir.txt",
            "001 - Röportaj.mp4": "001 - Röportaj.txt",
            "Rapor (final_v2) [TR].mkv": "Rapor (final_v2) [TR].txt",
        }
        for src, expected in cases.items():
            self.assertEqual(
                os.path.basename(outputs.target_path(src, "C:/out", "txt")), expected)

    def test_extensions(self):
        self.assertEqual(os.path.basename(
            outputs.target_path("a b c.mp4", "x", "srt")), "a b c.srt")
        self.assertEqual(os.path.basename(
            outputs.target_path("a b c.mp4", "x", "docx")), "a b c.docx")
        self.assertEqual(os.path.basename(
            outputs.target_path("a b c.mp4", "x", "pdf")), "a b c.pdf")

    def test_no_added_words(self):
        """transcript/whisper/output/tarih gibi ekler eklenmemeli."""
        for fmt in ("txt", "srt", "vtt", "json", "csv", "docx", "pdf"):
            name = os.path.basename(outputs.target_path("Deneme.mp4", "x", fmt))
            for forbidden in ("transcript", "whisper", "output", "2026", "2025"):
                self.assertNotIn(forbidden, name.lower())


class FormatTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="ts_test_")
        self.src = os.path.join(self.tmp, "Test Kayıt 01.mp4")

    def test_txt_utf8(self):
        path = outputs.write_output(self.src, self.tmp, "txt", SEGMENTS)
        self.assertTrue(os.path.isfile(path))
        self.assertEqual(os.path.basename(path), "Test Kayıt 01.txt")
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Türkçe karakterler: ğüşıöç ĞÜŞİÖÇ.", content)
        self.assertIn("Merhaba", content)

    def test_txt_timestamps(self):
        path = outputs.write_output(self.src, self.tmp, "txt", SEGMENTS,
                                    timestamps=True)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("[00:00:00 - 00:00:02]", content)

    def test_srt(self):
        path = outputs.write_output(self.src, self.tmp, "srt", SEGMENTS)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("1\n00:00:00,000 --> 00:00:02,500", content)
        self.assertIn("2\n00:00:03,000 --> 00:00:06,200", content)

    def test_vtt(self):
        path = outputs.write_output(self.src, self.tmp, "vtt", SEGMENTS)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertTrue(content.startswith("WEBVTT"))
        self.assertIn("00:00:00.000 --> 00:00:02.500", content)

    def test_json(self):
        path = outputs.write_output(self.src, self.tmp, "json", SEGMENTS)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(len(data["segments"]), 3)
        self.assertEqual(data["segments"][0]["text"], SEGMENTS[0]["text"])

    def test_csv(self):
        path = outputs.write_output(self.src, self.tmp, "csv", SEGMENTS)
        with open(path, encoding="utf-8-sig") as f:
            lines = f.read().strip().split("\n")
        self.assertEqual(len(lines), 4)
        self.assertIn("baslangic", lines[0])

    def test_docx(self):
        path = outputs.write_output(self.src, self.tmp, "docx", SEGMENTS)
        self.assertTrue(os.path.isfile(path))
        self.assertGreater(os.path.getsize(path), 3000)

    def test_pdf(self):
        path = outputs.write_output(self.src, self.tmp, "pdf", SEGMENTS)
        self.assertTrue(os.path.isfile(path))
        self.assertGreater(os.path.getsize(path), 1000)


class CleanTextTests(unittest.TestCase):
    def test_filler_removed(self):
        self.assertEqual(textclean.clean_text("Eee, bugün hava güzel."), "Bugün hava güzel.")

    def test_repeated_word_collapsed(self):
        self.assertEqual(textclean.clean_text("yani yani yani böyle oldu"),
                         "yani böyle oldu")

    def test_meaning_preserved(self):
        # gerçek anlamlı kelimeler korunmalı
        self.assertEqual(textclean.clean_text("Bir şeyler anlatmak istiyorum."),
                         "Bir şeyler anlatmak istiyorum.")

    def test_no_new_content(self):
        original = "Bu cümle olduğu gibi kalmalı."
        self.assertEqual(textclean.clean_text(original), original)


class ParagraphTests(unittest.TestCase):
    def test_gap_creates_paragraphs(self):
        # segment boşlukları 0.5s ve 1.3s — gap=0.4 ikisini de kesmeye yeter
        paras = outputs.build_paragraphs(SEGMENTS, gap=0.4)
        self.assertEqual(len(paras), 3)

    def test_single_paragraph(self):
        paras = outputs.build_paragraphs(SEGMENTS, gap=100.0)
        self.assertEqual(len(paras), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)

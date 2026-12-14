# -*- coding: utf-8 -*-
"""Muhafazakâr Türkçe metin temizleme.

Amaç: anlamı DEĞİŞTİRMEDEN bariz dolgu seslerini ve tekrarları azaltmak.
Yeni içerik üretilmez; yalnızca çıkarma/birleştirme yapılır.
"""
import re

# Ardışık kelime tekrarları: "yani yani yani" -> "yani"
_RE_REPEAT_WORD = re.compile(r"\b(\S+)( \1\b)+", re.IGNORECASE | re.UNICODE)

# Bağımsız dolgu sesleri (yalnızca tek başına / virgülle çevriliyken)
_FILLERS = [
    r"eee+", r"ııı+", r"iiı+", r"aaa+", r"ööö+", r"üüü+",
    r"hmm+", r"hıhı", r"ıhı", r"mm+",
]
_RE_FILLER = re.compile(
    r"(?:(?<=^)|(?<=[\s,]))(" + "|".join(_FILLERS) + r")(?=[\s,]|$)",
    re.IGNORECASE | re.UNICODE)

# Segment başındaki "Şey," kalıbı (gerçek "bir şey" kullanımı korunur)
_RE_SEY_START = re.compile(r"^şey[,.]?\s+", re.IGNORECASE)


def clean_text(text: str) -> str:
    """Temizlenmiş transkript metni üretir (kaynağı değiştirmez)."""
    if not text:
        return text
    out = text
    out = _RE_REPEAT_WORD.sub(r"\1", out)
    out = _RE_FILLER.sub("", out)
    out = _RE_SEY_START.sub("", out)
    # çift boşluk / boş noktalama düzelt
    out = re.sub(r"\s{2,}", " ", out)
    out = re.sub(r"\s+([,.!?;:])", r"\1", out)
    out = re.sub(r"^[\s,.]+", "", out)
    out = out.strip()
    # baştaki dolgu sesi kaldırıldıysa cümle büyük harfle başlasın
    if out and out[0].islower() and text[:1].isupper():
        out = out[0].upper() + out[1:]
    return out


def clean_segments(segments: list[dict]) -> list[dict]:
    """Segment listesinin temizlenmiş kopyasını döndürür."""
    result = []
    for seg in segments:
        cleaned = clean_text(seg.get("text", ""))
        if not cleaned:
            continue
        new_seg = dict(seg)
        new_seg["text"] = cleaned
        result.append(new_seg)
    return result

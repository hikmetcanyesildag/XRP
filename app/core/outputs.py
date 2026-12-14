# -*- coding: utf-8 -*-
"""Çıktı yazıcılar: TXT, SRT, VTT, JSON, CSV, DOCX, PDF.

Adlandırma kuralı (kesin kural):
    Kaynak dosya adı birebir korunur, yalnızca uzantı değişir.
    "Mehmet Yılmaz.mp4" -> "Mehmet Yılmaz.txt"
"""
import csv
import json
import os


# ---------------------------------------------------------------------------
# Zaman biçimleri
# ---------------------------------------------------------------------------
def fmt_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    h, rem = divmod(ms, 3600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def fmt_vtt_time(seconds: float) -> str:
    return fmt_srt_time(seconds).replace(",", ".")


def fmt_clock(seconds: float) -> str:
    """00:01:23 biçiminde okunabilir saat."""
    s = int(max(0.0, seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h:02d}:{m:02d}:{sec:02d}"
    return f"{m:02d}:{sec:02d}"


def fmt_full_clock(seconds: float) -> str:
    s = int(max(0.0, seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{sec:02d}"


# ---------------------------------------------------------------------------
# TXT
# ---------------------------------------------------------------------------
def build_paragraphs(segments: list[dict], max_chars: int = 450, gap: float = 2.0) -> list[str]:
    """Segmentleri okunabilir paragraflara gruplandırır."""
    paragraphs = []
    current = ""
    last_end = None
    for seg in segments:
        text = seg.get("text", "").strip()
        if not text:
            continue
        start_new = (
            last_end is not None and (seg.get("start", 0) - last_end) > gap
        ) or len(current) + len(text) + 1 > max_chars
        if start_new and current:
            paragraphs.append(current)
            current = text
        else:
            current = f"{current} {text}".strip()
        last_end = seg.get("end", 0)
    if current:
        paragraphs.append(current)
    return paragraphs


def render_txt(segments: list[dict], timestamps: bool = False) -> str:
    if timestamps:
        lines = []
        for seg in segments:
            text = seg.get("text", "").strip()
            if not text:
                continue
            lines.append(f"[{fmt_full_clock(seg.get('start', 0))} - "
                         f"{fmt_full_clock(seg.get('end', 0))}] {text}")
        return "\n".join(lines) + ("\n" if lines else "")
    return "\n\n".join(build_paragraphs(segments)) + "\n"


# ---------------------------------------------------------------------------
# Altyazı formatları
# ---------------------------------------------------------------------------
def render_srt(segments: list[dict]) -> str:
    out = []
    for i, seg in enumerate(segments, 1):
        text = seg.get("text", "").strip()
        if not text:
            continue
        out.append(f"{i}\n{fmt_srt_time(seg.get('start', 0))} --> "
                   f"{fmt_srt_time(seg.get('end', 0))}\n{text}\n")
    return "\n".join(out)


def render_vtt(segments: list[dict]) -> str:
    out = ["WEBVTT\n"]
    for seg in segments:
        text = seg.get("text", "").strip()
        if not text:
            continue
        out.append(f"{fmt_vtt_time(seg.get('start', 0))} --> "
                   f"{fmt_vtt_time(seg.get('end', 0))}\n{text}\n")
    return "\n".join(out)


def render_json(segments: list[dict], meta: dict | None = None) -> str:
    data = {
        "meta": meta or {},
        "segments": [
            {
                "start": round(seg.get("start", 0), 3),
                "end": round(seg.get("end", 0), 3),
                "text": seg.get("text", "").strip(),
                **({"words": seg["words"]} if seg.get("words") else {}),
            }
            for seg in segments if seg.get("text", "").strip()
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def render_csv(segments: list[dict]) -> str:
    import io
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["baslangic", "bitis", "baslangic_saati", "bitis_saati", "metin"])
    for seg in segments:
        text = seg.get("text", "").strip()
        if not text:
            continue
        writer.writerow([
            f"{seg.get('start', 0):.3f}", f"{seg.get('end', 0):.3f}",
            fmt_full_clock(seg.get("start", 0)), fmt_full_clock(seg.get("end", 0)),
            text,
        ])
    return buf.getvalue()


def render_docx_bytes(segments: list[dict], title: str, timestamps: bool = False) -> bytes:
    import io
    from docx import Document
    doc = Document()
    doc.core_properties.title = title
    if timestamps:
        for seg in segments:
            text = seg.get("text", "").strip()
            if not text:
                continue
            p = doc.add_paragraph()
            run = p.add_run(f"[{fmt_full_clock(seg.get('start', 0))} - "
                            f"{fmt_full_clock(seg.get('end', 0))}] ")
            run.bold = True
            p.add_run(text)
    else:
        for para in build_paragraphs(segments):
            doc.add_paragraph(para)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def render_pdf_bytes(segments: list[dict], title: str, timestamps: bool = False) -> bytes:
    import io
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    # Türkçe karakter destekli yazı tipi (Windows standart)
    font = "Helvetica"
    for name, path in (("ArialTR", r"C:\Windows\Fonts\arial.ttf"),
                       ("SegoeTR", r"C:\Windows\Fonts\segoeui.ttf")):
        if os.path.isfile(path):
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                font = name
                break
            except Exception:  # noqa: BLE001
                pass

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm,
                            title=title)
    styles = {
        "title": ParagraphStyle("t", fontName=font, fontSize=14, spaceAfter=12),
        "body": ParagraphStyle("b", fontName=font, fontSize=10.5, leading=15),
        "seg": ParagraphStyle("s", fontName=font, fontSize=10, leading=14),
    }
    story = [Paragraph(title, styles["title"]), Spacer(1, 6)]
    if timestamps:
        for seg in segments:
            text = seg.get("text", "").strip()
            if not text:
                continue
            story.append(Paragraph(
                f"<b>[{fmt_full_clock(seg.get('start', 0))}]</b> "
                f"{_xml_escape(text)}", styles["seg"]))
    else:
        for para in build_paragraphs(segments):
            story.append(Paragraph(_xml_escape(para), styles["body"]))
    doc.build(story)
    return buf.getvalue()


def _xml_escape(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


# ---------------------------------------------------------------------------
# Ana yazım fonksiyonu
# ---------------------------------------------------------------------------
EXTENSIONS = {"txt": ".txt", "docx": ".docx", "srt": ".srt", "vtt": ".vtt",
              "json": ".json", "csv": ".csv", "pdf": ".pdf"}


def target_path(source_path: str, out_dir: str, fmt: str) -> str:
    """Aynı isim kuralı: yalnızca uzantı değişir."""
    stem = os.path.splitext(os.path.basename(source_path))[0]
    return os.path.join(out_dir, stem + EXTENSIONS[fmt])


def write_output(source_path: str, out_dir: str, fmt: str, segments: list[dict],
                 meta: dict | None = None, timestamps: bool = False,
                 overwrite: bool = True) -> str:
    """Belirtilen formatta çıktıyı yazar ve yolunu döndürür."""
    os.makedirs(out_dir, exist_ok=True)
    path = target_path(source_path, out_dir, fmt)
    title = os.path.splitext(os.path.basename(source_path))[0]

    if fmt == "txt":
        content = render_txt(segments, timestamps=timestamps)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
    elif fmt == "srt":
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(render_srt(segments))
    elif fmt == "vtt":
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(render_vtt(segments))
    elif fmt == "json":
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(render_json(segments, meta))
    elif fmt == "csv":
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            f.write(render_csv(segments))
    elif fmt == "docx":
        with open(path, "wb") as f:
            f.write(render_docx_bytes(segments, title, timestamps))
    elif fmt == "pdf":
        with open(path, "wb") as f:
            f.write(render_pdf_bytes(segments, title, timestamps))
    else:
        raise ValueError(f"Desteklenmeyen format: {fmt}")
    return path

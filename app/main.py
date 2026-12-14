# -*- coding: utf-8 -*-
"""Transkript Studio — uygulama giriş noktası."""
import sys


def main():
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from app.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Transkript Studio")
    app.setOrganizationName("Transkript Studio")
    app.setFont(QFont("Segoe UI", 9))

    window = MainWindow()
    if "--verify" in sys.argv:
        import tempfile,os
        from app.core.engine import TranscriptionEngine
        from app.core.outputs import write_output
        from app.core.models import model_manager
        with tempfile.TemporaryDirectory() as d:
            for page in window.pages: window.switch_page(page)
            model="large-v3-turbo"
            if not model_manager().is_downloaded(model): raise RuntimeError("Turbo modeli eksik")
            data=TranscriptionEngine().transcribe({"path":sys.argv[-1]},dict(model=model,device="cpu",language="tr",word_timestamps=True,vad_filter=False),[])
            if not data["segments"]: raise ValueError("Ses algılanmadı")
            for fmt in ("txt","docx"):
                write_output(sys.argv[-1],d,fmt,data["segments"])
        window.close()
        return
    window.show()

    # Yüksek DPI ölçekleme Qt6'da otomatiktir; titreşimi azalt
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""Modern QSS tema sistemi — koyu/açık tema, mor/mavi/turkuaz aksanlar."""

ACCENTS = {
    "mor": {
        "primary": "#6752dc",
        "hover": "#7763ed",
        "pressed": "#7c3aed",
        "soft": "rgba(139, 92, 246, 0.16)",
    },
    "mavi": {
        "primary": "#3b82f6",
        "hover": "#60a5fa",
        "pressed": "#2563eb",
        "soft": "rgba(59, 130, 246, 0.16)",
    },
    "turkuaz": {
        "primary": "#14b8a6",
        "hover": "#2dd4bf",
        "pressed": "#0d9488",
        "soft": "rgba(20, 184, 166, 0.16)",
    },
}

PALETTES = {
    "dark": {
        "bg": "#101421",
        "bg2": "#12161f",
        "card": "#1b2234",
        "card_hover": "#1c2231",
        "border": "#252c3d",
        "text": "#e7eaf1",
        "muted": "#a8b4cb",
        "input": "#12161f",
        "selection": "rgba(139, 92, 246, 0.25)",
    },
    "light": {
        "bg": "#f2f4f8",
        "bg2": "#eef0f5",
        "card": "#ffffff",
        "card_hover": "#f6f7fb",
        "border": "#dfe3ec",
        "text": "#1b1f2a",
        "muted": "#67707f",
        "input": "#ffffff",
        "selection": "rgba(139, 92, 246, 0.18)",
    },
}


def build_qss(theme: str = "dark", accent: str = "mor") -> str:
    p = PALETTES.get(theme, PALETTES["dark"])
    a = ACCENTS.get(accent, ACCENTS["mor"])
    return f"""
* {{
    font-family: Segoe UI;
    font-size: 13px;
    color: {p["text"]};
}}
QMainWindow, QWidget#root {{ background: {p["bg"]}; }}
QWidget#sidebar {{
    background: {p["bg2"]};
    border-right: 1px solid {p["border"]};
}}
QWidget#content {{ background: {p["bg"]}; }}
QLabel#appTitle {{ font-size: 17px; font-weight: 700; padding: 18px 6px 4px 6px; }}
QLabel#appVersion {{ color: {p["muted"]}; font-size: 11px; padding: 0 16px 12px 16px; }}
QLabel#pageHeader {{ font-size: 20px; font-weight: 700; }}
QLabel#pageSub {{ color: {p["muted"]}; font-size: 12px; }}
QLabel.muted {{ color: {p["muted"]}; }}

/* ---- kenar menü ---- */
QPushButton#navButton {{
    text-align: left; padding: 10px 14px; border: none; border-radius: 10px;
    background: transparent; color: {p["muted"]}; font-size: 13.5px;
}}
QPushButton#navButton:hover {{ background: {p["card_hover"]}; color: {p["text"]}; }}
QPushButton#navButton:checked {{
    background: {a["soft"]}; color: {a["hover"]}; font-weight: 600;
}}

/* ---- kartlar ---- */
QFrame#card, QFrame.card {{
    background: {p["card"]}; border: 1px solid {p["border"]};
    border-radius: 14px;
}}
QFrame#statCard {{
    background: {p["card"]}; border: 1px solid {p["border"]};
    border-radius: 14px; padding: 14px;
}}
QLabel#statValue {{ font-size: 22px; font-weight: 700; }}
QLabel#statTitle {{ color: {p["muted"]}; font-size: 11.5px; }}

/* ---- butonlar ---- */
QPushButton {{
    background: {p["card"]}; border: 1px solid {p["border"]};
    border-radius: 9px; padding: 7px 14px; font-weight: 500;
}}
QPushButton:hover {{ background: {p["card_hover"]}; border-color: {a["primary"]}; }}
QPushButton:disabled {{ color: {p["muted"]}; border-color: {p["border"]}; }}

QPushButton#primary {{
    background: {a["primary"]}; border: none; color: #ffffff; font-weight: 600;
}}
QPushButton#primary:hover {{ background: {a["hover"]}; }}
QPushButton#primary:pressed {{ background: {a["pressed"]}; }}
QPushButton#primary:disabled {{ background: {p["border"]}; color: {p["muted"]}; }}

QPushButton#danger {{ background: transparent; border: 1px solid #f2555a; color: #f2555a; }}
QPushButton#danger:hover {{ background: rgba(242, 85, 90, 0.12); }}

QPushButton#ghost {{ background: transparent; border: 1px solid {p["border"]}; }}
QPushButton#ghost:hover {{ border-color: {a["primary"]}; }}

/* ---- girişler ---- */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {p["input"]}; border: 1px solid {p["border"]};
    border-radius: 9px; padding: 7px 10px; selection-background-color: {a["primary"]};
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {a["primary"]}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{
    background: {p["card"]}; border: 1px solid {p["border"]};
    selection-background-color: {a["soft"]}; selection-color: {p["text"]};
    outline: none;
}}
QCheckBox, QRadioButton {{ spacing: 8px; }}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 17px; height: 17px; border-radius: 5px;
    border: 1px solid {p["border"]}; background: {p["input"]};
}}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background: {a["primary"]}; border-color: {a["primary"]};
}}

/* ---- kuyruk listesi ---- */
QListWidget, QListView, QTableWidget, QTreeView {{
    background: {p["bg"]}; border: none; outline: none;
}}
QListWidget::item {{ margin: 0; padding: 0; }}
QListWidget::item:selected {{ background: {p["selection"]}; border-radius: 12px; }}
QTableWidget {{
    background: {p["card"]}; border: 1px solid {p["border"]}; border-radius: 12px;
}}
QHeaderView::section {{
    background: {p["bg2"]}; color: {p["muted"]}; border: none;
    border-bottom: 1px solid {p["border"]}; padding: 8px; font-weight: 600;
}}
QTableWidget::item {{ padding: 6px; }}
QTableWidget::item:selected {{ background: {p["selection"]}; }}

/* ---- ilerleme ---- */
QProgressBar {{
    background: {p["bg2"]}; border: none; border-radius: 6px;
    height: 10px; text-align: center; color: transparent;
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {a["primary"]}, stop:1 {a["hover"]});
    border-radius: 6px;
}}

/* ---- sürükle bırak alanı ---- */
QFrame#dropArea {{
    background: {p["card"]}; border: 2px dashed {p["border"]};
    border-radius: 16px;
}}
QFrame#dropArea:hover, QFrame#dropArea[dragging="true"] {{
    border-color: {a["primary"]}; background: {a["soft"]};
}}

/* ---- durum çipleri ---- */
QLabel#chip {{
    padding: 3px 10px; border-radius: 10px; font-size: 11px; font-weight: 600;
}}

/* ---- kaydırma çubukları ---- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{
    background: {p["border"]}; border-radius: 5px; min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: {a["primary"]}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{
    background: {p["border"]}; border-radius: 5px; min-width: 30px;
}}

/* ---- sekmeler, menüler, ipuçları ---- */
QTabWidget::pane {{ border: 1px solid {p["border"]}; border-radius: 10px; top: -1px; }}
QTabBar::tab {{
    padding: 8px 16px; color: {p["muted"]}; border: none;
}}
QTabBar::tab:selected {{ color: {a["hover"]}; font-weight: 600; }}
QMenu {{
    background: {p["card"]}; border: 1px solid {p["border"]};
    border-radius: 10px; padding: 6px;
}}
QMenu::item {{ padding: 8px 24px; border-radius: 7px; }}
QMenu::item:selected {{ background: {a["soft"]}; }}
QToolTip {{
    background: {p["card"]}; color: {p["text"]};
    border: 1px solid {p["border"]}; border-radius: 6px; padding: 6px;
}}
QSplitter::handle {{ background: {p["border"]}; width: 1px; }}
QStatusBar {{ background: {p["bg2"]}; color: {p["muted"]}; }}
"""

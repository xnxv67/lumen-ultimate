"""
ui/theme.py
Серая нейтральная тема.
"""

from PyQt6.QtCore import QObject, pyqtSignal


DARK = {
    "BG_MAIN":     "#191a1a",
    "BG_SIDEBAR":  "#141414",
    "BG_HOVER":    "#242424",
    "BG_INPUT":    "#1f1f1f",
    "BG_ACTIVE":   "#2a2a2a",
    "BG_CARD":     "#1c1c1c",

    "GLASS_1":     "rgba(255,255,255,0.04)",
    "GLASS_2":     "rgba(255,255,255,0.07)",
    "GLASS_HOVER": "rgba(255,255,255,0.11)",

    "BORDER":       "rgba(255,255,255,0.12)",
    "BORDER_FOCUS": "rgba(255,255,255,0.30)",

    "TEXT":        "#f0f0f0",
    "TEXT_DIM":    "#a0a0a0",
    "TEXT_MUTED":  "#808080",

    "ACCENT":       "#ffffff",
    "ACCENT_HOVER": "#e8e8e8",
    "ACCENT_PRESS": "#d0d0d0",
    "ACCENT_TEXT":  "#111111",

    "SUCCESS":      "#4ade80",
    "WARNING":      "#f5a524",
    "DANGER":       "#ef4444",
    "DANGER_HOVER": "#f87171",
}


class ThemeManager(QObject):
    theme_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._current_name = "dark"
        self._current = DARK

    def set_theme(self, name: str):
        pass

    def get_name(self) -> str:
        return "dark"

    def get_palette(self) -> dict:
        return DARK


_manager = ThemeManager()


WINDOW_WIDTH  = 1200
WINDOW_HEIGHT = 760
SIDEBAR_WIDTH = 220
TOPBAR_HEIGHT = 52
BUTTON_HEIGHT = 34
INPUT_HEIGHT  = 34
RADIUS        = 10
RADIUS_SM     = 6
FONT_MAIN     = 13
FONT_SMALL    = 11
FONT_TITLE    = 15

USE_STAR_BG = False


def __getattr__(name: str):
    if name in DARK:
        return DARK[name]

    if name in ("WINDOW_WIDTH", "WINDOW_HEIGHT", "SIDEBAR_WIDTH",
                "TOPBAR_HEIGHT", "BUTTON_HEIGHT", "INPUT_HEIGHT",
                "RADIUS", "RADIUS_SM", "FONT_MAIN", "FONT_SMALL",
                "FONT_TITLE", "USE_STAR_BG"):
        return globals()[name]

    raise AttributeError(f"theme has no attribute '{name}'")


def set_theme(name: str):
    pass


def get_theme_name() -> str:
    return "dark"


def get_manager() -> ThemeManager:
    return _manager


def get_stylesheet() -> str:
    p = DARK
    return f"""
        QWidget {{
            background: transparent;
            color: {p['TEXT']};
            font-family: 'Segoe UI', 'Inter', sans-serif;
            font-size: {FONT_MAIN}px;
        }}

        QMainWindow {{
            background-color: {p['BG_MAIN']};
        }}

        QListWidget {{
            background: transparent;
            border: none;
            outline: none;
            padding: 4px;
        }}
        QListWidget::item {{
            padding: 8px 12px;
            border-radius: {RADIUS_SM}px;
            color: {p['TEXT']};
        }}
        QListWidget::item:hover {{
            background-color: {p['GLASS_HOVER']};
        }}
        QListWidget::item:selected {{
            background-color: {p['BG_ACTIVE']};
            color: {p['TEXT']};
        }}

        QLineEdit {{
            background-color: {p['GLASS_2']};
            border: 1px solid {p['BORDER']};
            border-radius: {RADIUS_SM}px;
            padding: 8px 12px;
            color: {p['TEXT']};
            selection-background-color: {p['ACCENT']};
            selection-color: {p['ACCENT_TEXT']};
        }}
        QLineEdit:focus {{
            border: 1px solid {p['BORDER_FOCUS']};
            background-color: {p['GLASS_HOVER']};
        }}

        QScrollBar:vertical {{
            background: transparent;
            width: 8px;
            border-radius: 4px;
            margin: 0;
        }}
        QScrollBar::handle:vertical {{
            background: rgba(255,255,255,0.18);
            border-radius: 4px;
            min-height: 32px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: rgba(255,255,255,0.30);
        }}
        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {{ background: transparent; }}

        QScrollBar:horizontal {{
            background: transparent;
            height: 8px;
            border-radius: 4px;
        }}
        QScrollBar::handle:horizontal {{
            background: rgba(255,255,255,0.18);
            border-radius: 4px;
            min-width: 32px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background: rgba(255,255,255,0.30);
        }}
        QScrollBar::add-line:horizontal,
        QScrollBar::sub-line:horizontal {{ width: 0; }}
        QScrollBar::add-page:horizontal,
        QScrollBar::sub-page:horizontal {{ background: transparent; }}

        QToolTip {{
            background-color: #1f1f1f;
            color: {p['TEXT']};
            border: 1px solid {p['BORDER']};
            border-radius: {RADIUS_SM}px;
            padding: 8px 10px;
            font-size: 11px;
        }}

        QMessageBox {{
            background-color: #1c1c1c;
        }}
        QMessageBox QLabel {{
            color: {p['TEXT']};
        }}
        QMessageBox QPushButton {{
            background-color: rgba(255,255,255,0.08);
            color: {p['TEXT']};
            border: 1px solid {p['BORDER']};
            border-radius: {RADIUS_SM}px;
            padding: 6px 16px;
            min-width: 80px;
        }}
        QMessageBox QPushButton:hover {{
            background-color: rgba(255,255,255,0.15);
        }}

        QCheckBox {{
            color: {p['TEXT']};
            spacing: 8px;
        }}
    """

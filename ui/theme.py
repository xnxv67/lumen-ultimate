"""
ui/theme.py
"""
from PyQt6.QtCore import QObject, pyqtSignal

DARK = {
    "BG_MAIN": "#0a0a0c",
    "BG_SIDEBAR": "#050506",
    # ⚠ Эти цвета были вырезаны из темы, а вкладки их используют:
    # ProcessesTab падал с AttributeError просто на клике по фильтру.
    "BG_CARD": "rgba(14, 14, 18, 0.72)",
    "BG_HOVER": "rgba(0, 234, 255, 0.09)",
    "BG_ACTIVE": "rgba(0, 234, 255, 0.14)",
    "BG_INPUT": "#111116",
    "GLASS_1": "rgba(0, 234, 255, 0.04)",
    "GLASS_2": "rgba(0, 234, 255, 0.08)",
    "GLASS_HOVER": "rgba(0, 234, 255, 0.15)",
    "BORDER": "rgba(0, 234, 255, 0.25)",
    "BORDER_FOCUS": "rgba(0, 234, 255, 0.9)",
    "TEXT": "#e6ffff",
    "TEXT_DIM": "#9dd",
    "TEXT_MUTED": "#7aa",
    "ACCENT": "#00eaff",
    "ACCENT_HOVER": "#33f0ff",
    "ACCENT_PRESS": "#00b8cc",
    "ACCENT_TEXT": "#000000",
    "SUCCESS": "#00ff9d",
    "WARNING": "#ffd93b",
    "DANGER": "#ff3366",
    "DANGER_HOVER": "#ff5c85",
}

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 820
SIDEBAR_WIDTH = 272
TOPBAR_HEIGHT = 44
BUTTON_HEIGHT = 38
INPUT_HEIGHT = 34
RADIUS = 14
RADIUS_SM = 10
FONT_MAIN = 13
FONT_SMALL = 11
FONT_TITLE = 16

USE_STAR_BG = False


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
        QScrollBar:vertical {{
            background: transparent;
            width: 8px;
            border-radius: 4px;
            margin: 0;
        }}
        QScrollBar::handle:vertical {{
            background: rgba(0, 234, 255, 0.35);
            border-radius: 4px;
            min-height: 32px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: rgba(0, 234, 255, 0.6);
        }}
        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {{ background: transparent; }}
        QToolTip {{
            background-color: #0f0f14;
            color: {p['TEXT']};
            border: 1px solid {p['BORDER']};
            border-radius: {RADIUS_SM}px;
            padding: 8px 10px;
            font-size: 11px;
        }}
    """

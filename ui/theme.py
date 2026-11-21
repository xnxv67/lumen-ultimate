"""
ui/theme.py
Тема «Aurora glass» — глубокий синеватый фон, индиго-акцент.
"""
from PyQt6.QtCore import QObject, pyqtSignal

"""
Палитра «Aurora glass»: глубокий тёмно-синий фон, мягкие
стеклянные карточки, один индиго-акцент. Никакого кислотного
неона — спокойные приглушённые тона, читаемые тексты.
"""
DARK = {
    "BG_MAIN": "#0b0d14",
    "BG_SIDEBAR": "#07080d",
    # ⚠ Эти цвета были вырезаны из темы, а вкладки их используют:
    # ProcessesTab падал с AttributeError просто на клике по фильтру.
    "BG_CARD": "rgba(20, 24, 34, 0.70)",
    "BG_HOVER": "rgba(129, 140, 248, 0.10)",
    "BG_ACTIVE": "rgba(129, 140, 248, 0.16)",
    "BG_INPUT": "rgba(12, 15, 24, 0.85)",
    "GLASS_1": "rgba(99, 102, 241, 0.05)",
    "GLASS_2": "rgba(99, 102, 241, 0.09)",
    "GLASS_HOVER": "rgba(99, 102, 241, 0.16)",
    "BORDER": "rgba(148, 163, 184, 0.16)",
    "BORDER_FOCUS": "rgba(129, 140, 248, 0.65)",
    "TEXT": "#f1f3f9",
    "TEXT_DIM": "#aab0c0",
    "TEXT_MUTED": "#6f7688",
    "ACCENT": "#6366f1",
    "ACCENT_HOVER": "#818cf8",
    "ACCENT_PRESS": "#4f46e5",
    "ACCENT_TEXT": "#ffffff",
    "SUCCESS": "#34d399",
    "WARNING": "#fbbf24",
    "DANGER": "#f43f5e",
    "DANGER_HOVER": "#fb7185",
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
        QLineEdit, QPlainTextEdit, QTextEdit {{
            background-color: {p['BG_INPUT']};
            color: {p['TEXT']};
            border: 1px solid {p['BORDER']};
            border-radius: {RADIUS_SM}px;
            padding: 6px 10px;
            selection-background-color: {p['ACCENT']};
            selection-color: {p['ACCENT_TEXT']};
        }}
        QLineEdit:focus {{
            border: 1px solid {p['BORDER_FOCUS']};
        }}
        QComboBox {{
            background-color: {p['BG_INPUT']};
            color: {p['TEXT']};
            border: 1px solid {p['BORDER']};
            border-radius: {RADIUS_SM}px;
            padding: 5px 10px;
        }}
        QComboBox:hover {{
            border: 1px solid {p['BORDER_FOCUS']};
        }}
        QComboBox QAbstractItemView {{
            background-color: #12151f;
            color: {p['TEXT']};
            border: 1px solid {p['BORDER']};
            border-radius: {RADIUS_SM}px;
            selection-background-color: {p['GLASS_HOVER']};
            selection-color: {p['TEXT']};
        }}
        QCheckBox, QRadioButton {{
            color: {p['TEXT_DIM']};
            spacing: 8px;
        }}
        QCheckBox::indicator, QRadioButton::indicator {{
            width: 16px; height: 16px;
        }}
        QPushButton {{
            background-color: {p['GLASS_2']};
            color: {p['TEXT']};
            border: 1px solid {p['BORDER']};
            border-radius: {RADIUS_SM}px;
            padding: 7px 16px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            background-color: {p['GLASS_HOVER']};
            border: 1px solid {p['BORDER_FOCUS']};
        }}
        QPushButton:pressed {{ background-color: {p['BG_ACTIVE']}; }}
        QScrollBar:vertical {{
            background: transparent;
            width: 10px;
            border-radius: 5px;
            margin: 0;
        }}
        QScrollBar::handle:vertical {{
            background: rgba(148, 163, 184, 0.25);
            border-radius: 5px;
            min-height: 32px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: rgba(129, 140, 248, 0.55);
        }}
        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {{ background: transparent; }}
        QScrollBar:horizontal {{
            background: transparent;
            height: 10px;
            border-radius: 5px;
            margin: 0;
        }}
        QScrollBar::handle:horizontal {{
            background: rgba(148, 163, 184, 0.25);
            border-radius: 5px;
            min-width: 32px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background: rgba(129, 140, 248, 0.55);
        }}
        QScrollBar::add-line:horizontal,
        QScrollBar::sub-line:horizontal {{ width: 0; }}
        QScrollBar::add-page:horizontal,
        QScrollBar::sub-page:horizontal {{ background: transparent; }}
        QToolTip {{
            background-color: #12151f;
            color: {p['TEXT']};
            border: 1px solid {p['BORDER']};
            border-radius: {RADIUS_SM}px;
            padding: 8px 10px;
            font-size: 11px;
        }}
    """

"""
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QGuiApplication, QFont, QPixmap, QPainter, QColor

from . import theme


class LiteSplash(QWidget):
    """
    Простой splash без WebEngine.
    Показывается на слабых ПК.
    """

    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.SplashScreen
        )
        self.setFixedSize(360, 200)
        self.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Лого
        logo = QLabel("LUMEN ULTIMATE")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 32px;
            font-weight: 700;
            letter-spacing: 4px;
            background: transparent;
            padding: 20px;
        """)
        layout.addWidget(logo)

        # Подпись
        subtitle = QLabel("Загрузка...")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet(f"""
            color: {theme.ACCENT};
            font-size: 14px;
            background: transparent;
        """)
        layout.addWidget(subtitle)

        # Анимация точек
        self._dots = 0
        self._dots_timer = QTimer(self)
        self._dots_timer.timeout.connect(self._animate_dots)
        self._dots_timer.start(400)

        self._subtitle = subtitle

        self._center()

    def _animate_dots(self):
        self._dots = (self._dots + 1) % 4
        self._subtitle.setText("Загрузка" + "." * self._dots)

    def _center(self):
        screen = QGuiApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            x = (geo.width() - self.width()) // 2
            y = (geo.height() - self.height()) // 2
            self.move(x, y)

    def close_splash(self):
        try:
            self._dots_timer.stop()
        except Exception:
            pass
        self.close()


def is_weak_pc() -> bool:
    """Проверяет, слабый ли ПК."""
    try:
        import psutil
        # Проверка CPU
        cores = psutil.cpu_count(logical=False) or 1
        if cores < 4:
            return True

        # Проверка RAM
        ram_gb = psutil.virtual_memory().total / (1024 ** 3)
        if ram_gb < 8:
            return True
    except Exception:
        pass

    # Проверка, есть ли WebEngine
    try:
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        return False
    except ImportError:
        return True

    return False

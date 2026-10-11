"""
core/tray.py
Иконка в трее + Telegram-канал.
"""

import sys
from pathlib import Path

from PyQt6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QBrush
from PyQt6.QtCore import Qt, QSize, QUrl
from PyQt6.QtGui import QDesktopServices

from .config import _base_dir


# В собранном .exe файлы во временной папке — берём путь рядом с exe
BASE_DIR = _base_dir()
ICON_PATH = BASE_DIR / "assets" / "icon.ico"

TELEGRAM_URL = "https://t.me/lumen_tgk"


def _make_default_icon() -> QIcon:
    from PyQt6.QtGui import QConicalGradient
    from PyQt6.QtCore import QRectF

    size = 64
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    rect = QRectF(0, 0, size, size)
    center = rect.center()

    grad = QConicalGradient(center, 0)
    grad.setColorAt(0.00, QColor("#ba42ff"))
    grad.setColorAt(0.50, QColor("#4dd8ff"))
    grad.setColorAt(1.00, QColor("#ba42ff"))

    painter.setBrush(QBrush(grad))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(rect.adjusted(2, 2, -2, -2))

    painter.setBrush(QBrush(QColor(36, 36, 36)))
    painter.drawEllipse(rect.adjusted(18, 18, -18, -18))

    painter.end()
    return QIcon(pixmap)


def get_app_icon() -> QIcon:
    if ICON_PATH.exists():
        try:
            icon = QIcon(str(ICON_PATH))
            if not icon.isNull():
                return icon
        except Exception as e:
            print(f"[tray] icon load: {e}")

    return _make_default_icon()


class Tray:
    def __init__(self, window):
        self.window = window

        self.tray = QSystemTrayIcon()
        self.tray.setIcon(get_app_icon())
        self.tray.setToolTip("Lumen — нажми чтобы открыть")

        menu = QMenu()

        act_open = menu.addAction("🚀  Открыть")
        act_open.triggered.connect(self.show_window)

        act_hide = menu.addAction("🙈  Скрыть")
        act_hide.triggered.connect(self.hide_window)

        menu.addSeparator()

        act_quick = menu.addAction("⚡  Быстрая оптимизация")
        act_quick.triggered.connect(self._quick_opt)

        menu.addSeparator()

        # Telegram — реклама
        act_tg = menu.addAction("📢  Telegram-канал Lumen")
        act_tg.triggered.connect(self._open_telegram)

        menu.addSeparator()

        act_quit = menu.addAction("❌  Выход")
        act_quit.triggered.connect(self.quit_app)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_activated)
        self.tray.show()

    def _open_telegram(self):
        """Открывает Telegram-приложение. Если нет — веб-версию."""
        try:
            tg_app_url = QUrl("tg://resolve?domain=lumen_tgk")
            if QDesktopServices.openUrl(tg_app_url):
                return
            QDesktopServices.openUrl(QUrl(TELEGRAM_URL))
        except Exception:
            try:
                QDesktopServices.openUrl(QUrl(TELEGRAM_URL))
            except Exception as e:
                print(f"[tray] telegram: {e}")

    def _quick_opt(self):
        """
        Быстрая очистка из трея.

        ⚠ Раньше здесь вызывалась quick_optimize.empty_standby_list()
        — принудительная чистка standby-кэша. Она удалена из
        проекта: вытеснение закэшированных страниц заставляет
        систему перечитывать файлы с диска и даёт микрофризы.

        Теперь трей чистит только временные файлы — это безопасно
        и не трогает то, что Windows держит в памяти.
        """
        try:
            from core import quick_optimize
            ok, msg, freed = quick_optimize.clean_temp()
            if freed:
                msg = f"{msg} (~{freed / (1024 ** 2):.0f} МБ)"
            self.notify("Lumen Ultimate", msg if ok else f"Ошибка: {msg}")
        except Exception as e:
            self.notify("Lumen Ultimate", f"Ошибка: {e}")

    def _on_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_window()

    def show_window(self):
        self.window.showNormal()
        self.window.activateWindow()
        self.window.raise_()

    def hide_window(self):
        self.window.hide()

    def toggle_window(self):
        if self.window.isVisible():
            self.hide_window()
        else:
            self.show_window()

    def quit_app(self):
        self.tray.hide()
        QApplication.quit()

    def notify(self, title: str, message: str):
        try:
            self.tray.showMessage(title, message, self.tray.icon(), 3000)
        except Exception as e:
            print(f"[tray] notify: {e}")
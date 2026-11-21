"""
ui/license_tab.py
Заглушка для разделов Lumen Ultimate без действующей лицензии.

⚠ Текст без обещаний «+40% FPS». Здесь только факты: какой раздел
   закрыт, что именно нужно сделать и где взять ключ.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QMessageBox, QSizePolicy,
)
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices

from . import theme
from .widgets import LineButton, SectionTitle
from core import licensing, version

BUY_URL = getattr(version, "__telegram__", "https://t.me/lumen_tgk")


class LicenseLockedTab(QFrame):
    """Экран «раздел доступен после активации»."""

    def __init__(self, feature: str = "", title: str = "", parent=None):
        super().__init__(parent)
        self._feature = feature
        self._title = title or "Этот раздел"

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(0)
        root.addStretch(1)

        card = QFrame()
        card.setObjectName("licenseCard")
        card.setMaximumWidth(760)
        card.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Fixed)
        card.setStyleSheet(f"""
            QFrame#licenseCard {{
                background-color: rgba(20, 24, 34, 0.82);
                border: 1px solid rgba(99, 102, 241, 0.32);
                border-radius: {theme.RADIUS}px;
            }}
        """)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(10)

        icon = QLabel("🔒")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet("font-size: 34px; background: transparent;")
        lay.addWidget(icon)

        head = QLabel(f"{self._title} — раздел Lumen Ultimate")
        head.setAlignment(Qt.AlignmentFlag.AlignCenter)
        head.setWordWrap(True)
        head.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_TITLE + 2}px;
            font-weight: 800;
            background: transparent;
        """)
        lay.addWidget(head)

        text = QLabel(
            "Чтобы открыть этот раздел и остальные премиум-функции, "
            "положите файл <b>license.key</b> рядом с "
            "<b>LumenUltimate.exe</b> и перезапустите программу.\n\n"
            "Ключ выдаётся после покупки Ultimate. Один ключ — один "
            "компьютер; перенос делается вручную через продавца."
        )
        text.setTextFormat(Qt.TextFormat.RichText)
        text.setWordWrap(True)
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_MAIN}px;
            line-height: 1.45;
            background: transparent;
        """)
        lay.addWidget(text)

        lay.addWidget(SectionTitle("Где искать ключ"))

        hint = QLabel(licensing.license_hint())
        hint.setWordWrap(True)
        hint.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        hint.setStyleSheet(f"""
            color: {theme.ACCENT_HOVER};
            font-size: {theme.FONT_SMALL}px;
            background-color: rgba(99, 102, 241, 0.08);
            border: 1px solid rgba(99, 102, 241, 0.18);
            border-radius: {theme.RADIUS_SM}px;
            padding: 8px 10px;
        """)
        lay.addWidget(hint)

        # Если ключ уже лежит, но не подошёл — объясняем почему.
        state = licensing.status()
        if state.get("path") and not state.get("active"):
            warn = QLabel(f"Найденный ключ не принят: {state.get('reason')}")
            warn.setWordWrap(True)
            warn.setStyleSheet(f"""
                color: {theme.WARNING};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            """)
            lay.addWidget(warn)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)

        pick = QPushButton("Выбрать license.key")
        pick.setCursor(Qt.CursorShape.PointingHandCursor)
        pick.setMinimumHeight(theme.BUTTON_HEIGHT)
        pick.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.ACCENT};
                color: {theme.ACCENT_TEXT};
                border: none;
                border-radius: {theme.RADIUS_SM}px;
                padding: 7px 18px;
                font-size: {theme.FONT_MAIN}px;
                font-weight: 700;
            }}
            QPushButton:hover {{ background-color: {theme.ACCENT_HOVER}; }}
            QPushButton:pressed {{ background-color: {theme.ACCENT_PRESS}; }}
        """)
        pick.clicked.connect(self._pick_license)
        buttons.addWidget(pick)

        buy = LineButton("Купить Ultimate")
        buy.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(BUY_URL)))
        buttons.addWidget(buy)

        folder = LineButton("Открыть папку программы")
        folder.clicked.connect(self._open_app_dir)
        buttons.addWidget(folder)

        buttons.addStretch(1)
        lay.addLayout(buttons)

        note = QLabel(
            "Free-версия продолжает работать без ключа. Активация "
            "открывает только разделы Ultimate и не включает скрытую "
            "телеметрию или рекламу."
        )
        note.setWordWrap(True)
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        note.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        lay.addWidget(note)

        root.addWidget(card, 0, Qt.AlignmentFlag.AlignHCenter)
        root.addStretch(1)

    # ------------------------------------------------------------------
    def _pick_license(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите файл license.key",
            str(Path.home()),
            "Ключ Lumen (*.key);;Все файлы (*)",
        )
        if not path:
            return

        try:
            text = Path(path).read_text(encoding="utf-8-sig",
                                        errors="replace")
        except OSError as e:
            QMessageBox.warning(
                self, "Не удалось прочитать ключ", str(e))
            return

        ok, reason = licensing.validate_key(text)
        if not ok:
            QMessageBox.warning(self, "Ключ не принят", reason)
            return

        try:
            saved = licensing.save_key(text)
        except (OSError, ValueError) as e:
            QMessageBox.warning(
                self, "Не удалось сохранить ключ",
                f"{e}\n\nМожно вручную положить license.key рядом "
                f"с LumenUltimate.exe:\n{licensing.license_hint()}")
            return

        QMessageBox.information(
            self, "Ключ принят",
            f"Ключ сохранён:\n{saved}\n\n"
            "Перезапустите Lumen Ultimate — премиум-разделы "
            "откроются автоматически."
        )

    def _open_app_dir(self):
        QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(licensing.app_dir())))

"""
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
)
from PyQt6.QtCore import Qt, QTimer

from . import theme


class ConfirmDialog(QDialog):
    """
    # d = ConfirmDialog("Заголовок", "Текст", timeout=10, parent=self)
    # if d.exec() == QDialog.DialogCode.Accepted:
    # # юзер подтвердил
    """

    def __init__(self, title: str, message: str,
                 timeout: int = 10, parent=None):
        super().__init__(parent)
        self.timeout = timeout
        self.remaining = timeout

        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {theme.BG_SIDEBAR};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Заголовок
        t = QLabel(title)
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 16px;
            font-weight: 700;
            background: transparent;
        """)
        layout.addWidget(t)

        # Сообщение
        m = QLabel(message)
        m.setWordWrap(True)
        m.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_MAIN}px;
            background: transparent;
        """)
        layout.addWidget(m)

        # Таймер
        self.timer_lbl = QLabel("")
        self.timer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.timer_lbl.setStyleSheet(f"""
            color: {theme.ACCENT};
            font-size: 32px;
            font-weight: 700;
            background: transparent;
            padding: 8px;
        """)
        layout.addWidget(self.timer_lbl)

        # Кнопки
        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch()

        btn_cancel = QPushButton("Отменить")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setMinimumHeight(36)
        btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {theme.TEXT};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
                padding: 6px 20px;
                font-size: {theme.FONT_MAIN}px;
            }}
            QPushButton:hover {{
                background-color: {theme.BG_HOVER};
            }}
        """)
        btn_cancel.clicked.connect(self.reject)
        btns.addWidget(btn_cancel)

        btn_ok = QPushButton("Всё работает")
        btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ok.setMinimumHeight(36)
        btn_ok.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.ACCENT};
                color: #ffffff;
                border: none;
                border-radius: {theme.RADIUS}px;
                padding: 6px 20px;
                font-weight: 600;
                font-size: {theme.FONT_MAIN}px;
            }}
            QPushButton:hover {{
                background-color: {theme.ACCENT_HOVER};
            }}
        """)
        btn_ok.clicked.connect(self.accept)
        btns.addWidget(btn_ok)

        layout.addLayout(btns)

        # Таймер
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)
        self._update_timer_label()

    def _tick(self):
        self.remaining -= 1
        if self.remaining <= 0:
            self.timer.stop()
            self.reject()
            return
        self._update_timer_label()

    def _update_timer_label(self):
        self.timer_lbl.setText(f"{self.remaining}")

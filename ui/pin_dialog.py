"""
ui/pin_dialog.py
Запрос PIN перед открытием главного окна.

⚠ Окно модальное и небольшое: оно не показывает ни версию, ни
профиль, ни состояние твиков. До ввода PIN человек не должен
видеть, что настроено на машине.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
)

from . import theme
from core import pin as _pin


class PinDialog(QDialog):
    def __init__(self, parent=None, attempts: int = 5):
        super().__init__(parent)
        self._left = max(1, int(attempts))
        self.setWindowTitle("Lumen — PIN")
        self.setModal(True)
        self.setMinimumWidth(340)
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {theme.BG_MAIN};
            }}
            QLabel {{
                color: {theme.TEXT};
                background: transparent;
            }}
            QLineEdit {{
                background-color: {theme.BG_INPUT};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS_SM}px;
                padding: 8px 10px;
                color: {theme.TEXT};
                font-size: {theme.FONT_MAIN}px;
            }}
            QLineEdit:focus {{
                border: 1px solid {theme.BORDER_FOCUS};
            }}
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)

        title = QLabel("🔒  Введите PIN")
        title.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_TITLE}px; "
            f"font-weight: 700; background: transparent;")
        lay.addWidget(title)

        hint = QLabel(
            f"Осталось попыток: {self._left}. PIN задан в настройках "
            f"Lumen.")
        hint.setWordWrap(True)
        hint.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; "
            f"background: transparent;")
        lay.addWidget(hint)
        self._hint = hint

        self.edit = QLineEdit()
        self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit.setMaxLength(12)
        self.edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.edit.returnPressed.connect(self._try)
        lay.addWidget(self.edit)

        self._error = QLabel("")
        self._error.setWordWrap(True)
        self._error.setStyleSheet(
            f"color: {theme.DANGER}; font-size: {theme.FONT_SMALL}px; "
            f"background: transparent;")
        lay.addWidget(self._error)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch()
        btn_cancel = QPushButton("Выход")
        btn_cancel.clicked.connect(self.reject)
        row.addWidget(btn_cancel)

        self.btn_ok = QPushButton("Открыть")
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self._try)
        row.addWidget(self.btn_ok)
        lay.addLayout(row)

        self.edit.setFocus()

    def _try(self):
        value = self.edit.text()
        if _pin.verify(value):
            self.accept()
            return

        self._left -= 1
        self.edit.clear()
        self.edit.setFocus()
        if self._left <= 0:
            self._error.setText("Попытки закончились.")
            self.btn_ok.setEnabled(False)
            self.reject()
            return
        self._error.setText("Неверный PIN.")
        self._hint.setText(f"Осталось попыток: {self._left}.")


def ask_pin(parent=None) -> bool:
    """
    Спросить PIN, если он задан.

    Возвращает True, когда можно продолжать: PIN верный или не
    задан вовсе.
    """
    if not _pin.has_pin():
        return True
    dialog = PinDialog(parent)
    return dialog.exec() == QDialog.DialogCode.Accepted

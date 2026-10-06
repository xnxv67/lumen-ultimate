"""
ui/tab_interrupts.py
Вкладка Прерывания — обёртка над fps_interrupts.
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout

from .fps_interrupts import InterruptsTab


class TabInterrupts(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("background: transparent;")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(0)

        inner = InterruptsTab()
        inner.setStyleSheet("background: transparent;")
        root.addWidget(inner)
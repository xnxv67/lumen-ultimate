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

        # ⚠ inner раньше была локальной переменной: виджет её
        # держал, но вне кода до неё было не дотянуться. А внутри
        # неё живёт AnalyzeThread (QThread) — до него тоже нельзя
        # было добраться, чтобы корректно дождаться при закрытии
        # вкладки. Из-за этого закрытие вкладки во время анализа
        # роняло процесс: «QThread: Destroyed while thread is
        # still running». Ссылка на внутреннюю вкладку нужна.
        self.inner = InterruptsTab()
        self.inner.setStyleSheet("background: transparent;")
        root.addWidget(self.inner)

    def shutdown(self):
        """Дождаться фонового анализа перед разрушением вкладки."""
        thread = getattr(self.inner, "thread", None)
        if thread is not None and thread.isRunning():
            thread.wait(15000)
"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox, QPushButton
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle
from core import system_actions


class SysActionsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        info = Card()
        info.setFixedHeight(60)
        info_lay = QVBoxLayout(info)
        info_lay.setContentsMargins(16, 10, 16, 10)
        info_lay.setSpacing(2)
        t = QLabel("🛠️  Системные действия")
        t.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; font-weight: 600; background: transparent;")
        info_lay.addWidget(t)
        d = QLabel("Перезагрузка, выключение, сон, блокировка")
        d.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; background: transparent;")
        info_lay.addWidget(d)
        root.addWidget(info)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self.actions_lay = QVBoxLayout(container)
        self.actions_lay.setContentsMargins(0, 0, 0, 0)
        self.actions_lay.setSpacing(8)

        # ===== ПИТАНИЕ =====
        self.actions_lay.addWidget(SectionTitle("⚡ Питание"))

        self.actions_lay.addWidget(self._make_action_row(
            "🔄", "Перезагрузить ПК",
            "shutdown /r /t 60 — задержка 60 секунд",
            self._restart, danger=False
        ))

        self.actions_lay.addWidget(self._make_action_row(
            "⏻", "Выключить ПК",
            "shutdown /s /t 60 — задержка 60 секунд",
            self._shutdown, danger=True
        ))

        self.actions_lay.addWidget(self._make_action_row(
            "❌", "Отменить (shutdown /a)",
            "Отменяет запланированное выключение",
            self._cancel, danger=False
        ))

        self.actions_lay.addWidget(self._make_action_row(
            "😴", "Спящий режим",
            "Sleep — быстрый сон",
            self._sleep, danger=False
        ))

        self.actions_lay.addWidget(self._make_action_row(
            "💤", "Гибернация",
            "Hibernate — полное выключение с сохранением",
            self._hibernate, danger=False
        ))

        # ===== БЛОКИРОВКА =====
        self.actions_lay.addSpacing(12)
        self.actions_lay.addWidget(SectionTitle("🔒 Пользователь"))

        self.actions_lay.addWidget(self._make_action_row(
            "🔒", "Заблокировать ПК",
            "Win + L — мгновенная блокировка",
            self._lock, danger=False
        ))

        self.actions_lay.addWidget(self._make_action_row(
            "🚪", "Выйти из системы",
            "Log off — завершение сеанса",
            self._logoff, danger=True
        ))

        # ===== БЫСТРЫЕ ДЕЙСТВИЯ =====
        self.actions_lay.addSpacing(12)
        self.actions_lay.addWidget(SectionTitle("🧹 Быстрые действия"))

        self.actions_lay.addWidget(self._make_action_row(
            "🔄", "Перезапустить Проводник",
            "Полезно после твиков интерфейса",
            self._restart_explorer, danger=False
        ))

        self.actions_lay.addWidget(self._make_action_row(
            "🗑️", "Очистить корзину",
            "Безвозвратно удалить всё из корзины",
            self._clear_recycle, danger=False
        ))

        self.actions_lay.addWidget(self._make_action_row(
            "🧹", "Очистить Temp",
            "Удалить временные файлы пользователя",
            self._empty_temp, danger=False
        ))

        self.actions_lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

    def _make_action_row(self, emoji, name, desc, callback, danger=False) -> QFrame:
        row = QFrame()
        row.setStyleSheet(f"""
            QFrame {{
                background-color: {theme.BG_SIDEBAR};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
            }}
            QFrame:hover {{
                background-color: {theme.BG_HOVER};
            }}
        """)
        row.setFixedHeight(64)

        h = QHBoxLayout(row)
        h.setContentsMargins(14, 10, 14, 10)
        h.setSpacing(12)

        em = QLabel(emoji)
        em.setStyleSheet("font-size: 22px; background: transparent;")
        em.setFixedWidth(32)
        h.addWidget(em)

        txt = QVBoxLayout()
        txt.setSpacing(2)

        n = QLabel(name)
        n.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; font-weight: 600; background: transparent;")
        txt.addWidget(n)

        d = QLabel(desc)
        d.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: 11px; background: transparent; font-family: 'Consolas', monospace;")
        txt.addWidget(d)

        h.addLayout(txt, 1)

        color = theme.DANGER if danger else theme.ACCENT
        btn = QPushButton("Выполнить")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFixedHeight(32)
        btn.setMinimumWidth(110)
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {color};
                border: 1px solid {color};
                border-radius: {theme.RADIUS}px;
                padding: 4px 14px;
                font-weight: 600;
                font-size: {theme.FONT_SMALL}px;
            }}
            QPushButton:hover {{
                background-color: {color};
                color: #ffffff;
            }}
        """)
        btn.clicked.connect(callback)
        h.addWidget(btn)

        return row

    def _restart(self):
        a = QMessageBox.question(
            self, "Перезагрузить?",
            "Перезагрузить ПК через 60 секунд?\n\n"
            "Отмена: Win+R → shutdown /a",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a == QMessageBox.StandardButton.Yes:
            system_actions.restart(60)
            QMessageBox.information(self, "Готово",
                                    "Перезагрузка через 60 секунд.\n"
                                    "Отмена: shutdown /a")

    def _shutdown(self):
        a = QMessageBox.question(
            self, "Выключить?",
            "Выключить ПК через 60 секунд?\n\n"
            "Отмена: Win+R → shutdown /a",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a == QMessageBox.StandardButton.Yes:
            system_actions.shutdown(60)
            QMessageBox.information(self, "Готово",
                                    "Выключение через 60 секунд.\n"
                                    "Отмена: shutdown /a")

    def _cancel(self):
        system_actions.cancel_shutdown()
        QMessageBox.information(self, "Готово", "Отменено.")

    def _sleep(self):
        system_actions.sleep()

    def _hibernate(self):
        system_actions.hibernate()

    def _lock(self):
        system_actions.lock()

    def _logoff(self):
        a = QMessageBox.question(
            self, "Выйти?",
            "Завершить сеанс?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a == QMessageBox.StandardButton.Yes:
            system_actions.logoff()

    def _restart_explorer(self):
        system_actions.restart_explorer()
        QMessageBox.information(self, "Готово", "Проводник перезапущен.")

    def _clear_recycle(self):
        a = QMessageBox.question(
            self, "Очистить корзину?",
            "Удалить все файлы из корзины безвозвратно?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a == QMessageBox.StandardButton.Yes:
            system_actions.clear_recycle_bin()
            QMessageBox.information(self, "Готово", "Корзина очищена.")

    def _empty_temp(self):
        a = QMessageBox.question(
            self, "Очистить Temp?",
            "Удалить временные файлы пользователя?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a == QMessageBox.StandardButton.Yes:
            system_actions.empty_temp()
            QMessageBox.information(self, "Готово", "Temp очищен.")

"""
ui/tab_danger.py
Вкладка «Опасные твики» — те, что НЕ входят в «Применить ВСЁ».

Причины разные: обход блокировок, MPO, HPET, RAM, камера/микрофон.
Юзер сам решает что включать.
"""

import importlib

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import Card, PrimaryButton, LineButton, SectionTitle, ToggleSwitch
from core import manual_tweaks as _mt


class DangerRow(QFrame):
    """Строка одного опасного твика."""

    def __init__(self, tweak: dict, parent=None):
        super().__init__(parent)
        self._tweak = tweak
        self._toggle_widget = None

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            DangerRow {{
                background-color: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-left: 3px solid {self._risk_color()};
                border-radius: {theme.RADIUS}px;
            }}
        """)

        h = QHBoxLayout(self)
        h.setContentsMargins(14, 10, 14, 10)
        h.setSpacing(12)

        txt = QVBoxLayout()
        txt.setSpacing(2)

        title = QLabel(f"{tweak['emoji']}  {tweak['label']}   {tweak['risk']}")
        title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        txt.addWidget(title)

        desc = QLabel(tweak["reason"])
        desc.setWordWrap(True)
        desc.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        txt.addWidget(desc)

        h.addLayout(txt, 1)

        self._toggle_widget = ToggleSwitch()
        self._toggle_widget.toggled.connect(self._on_toggle)
        h.addWidget(self._toggle_widget)

        self._refresh()

    def _risk_color(self) -> str:
        return "#f87171" if self._tweak["risk"] == "🔴" else "#ffb84d"

    def _module(self):
        """Импортирует модуль по имени."""
        try:
            return importlib.import_module(f"core.{self._tweak['module']}")
        except Exception as e:
            print(f"[danger_tab] import {self._tweak['module']}: {e}")
            return None

    def _refresh(self):
        try:
            mod = self._module()
            if mod is None:
                self._toggle_widget.setChecked(False)
                return

            get_name = self._tweak.get("get")
            if not get_name:
                self._toggle_widget.setChecked(False)
                return

            fn = getattr(mod, get_name, None)
            if fn is None:
                self._toggle_widget.setChecked(False)
                return

            active = bool(fn())
            self._toggle_widget.blockSignals(True)
            self._toggle_widget.setChecked(active)
            self._toggle_widget.blockSignals(False)
        except Exception as e:
            print(f"[danger_tab] refresh {self._tweak['id']}: {e}")

    def _on_toggle(self, state: bool):
        tweak = self._tweak
        mod = self._module()
        if mod is None:
            QMessageBox.warning(self, "Ошибка", f"Модуль {tweak['module']} не найден")
            return

        fn_name = tweak["on"] if state else tweak["off"]
        fn = getattr(mod, fn_name, None)

        if fn is None:
            QMessageBox.warning(self, "Ошибка", f"Функция {fn_name} не найдена")
            self._refresh()
            return

        try:
            fn()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            self._refresh()

    def apply(self):
        """Внешний вызов: включить твик."""
        if self._toggle_widget.isChecked():
            return
        self._toggle_widget.setChecked(True)
        self._on_toggle(True)

    def revert(self):
        """Внешний вызов: выключить твик."""
        if not self._toggle_widget.isChecked():
            return
        self._toggle_widget.setChecked(False)
        self._on_toggle(False)


class DangerTab(QWidget):
    def __init__(self):
        super().__init__()
        self._rows = []
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # --- Красная плашка с предупреждением ---
        warn = QFrame()
        warn.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        warn.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(239, 68, 68, 0.10);
                border: 1px solid rgba(239, 68, 68, 0.45);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        wl = QVBoxLayout(warn)
        wl.setContentsMargins(18, 14, 18, 14)
        wl.setSpacing(6)

        wt = QLabel("⚠  Опасные твики")
        wt.setStyleSheet(f"""
            color: #f87171;
            font-size: {theme.FONT_MAIN + 2}px;
            font-weight: 800;
            background: transparent;
        """)
        wl.addWidget(wt)

        wd = QLabel(
            "Эти твики НЕ применяются через кнопку «🔥 Применить ВСЁ». "
            "Каждый может сломать что-то конкретное: обход блокировок, "
            "скрины, камеру, гибернацию, меню выбора ОС.\n\n"
            "Включай только если понимаешь что делает твик. "
            "Всё обратимо — жми тот же тумблер чтобы выключить."
        )
        wd.setWordWrap(True)
        wd.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        wl.addWidget(wd)

        root.addWidget(warn)

        # --- Большие кнопки ---
        btns = QHBoxLayout()
        btns.setSpacing(8)

        self.btn_apply_all = PrimaryButton("⚠  Применить ВСЕ опасные")
        self.btn_apply_all.setMinimumHeight(38)
        self.btn_apply_all.clicked.connect(self._apply_all)
        btns.addWidget(self.btn_apply_all, 1)

        self.btn_revert_all = LineButton("⟲  Откатить ВСЕ опасные")
        self.btn_revert_all.setMinimumHeight(38)
        self.btn_revert_all.clicked.connect(self._revert_all)
        btns.addWidget(self.btn_revert_all, 1)

        root.addLayout(btns)

        # --- Скролл со списком ---
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        lay.addWidget(SectionTitle(f"Список · {_mt.count()} твиков"))

        for tweak in _mt.list_all():
            row = DangerRow(tweak)
            lay.addWidget(row)
            self._rows.append(row)

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

    def _apply_all(self):
        reply = QMessageBox.question(
            self, "Применить все опасные?",
            "⚠ Это включит ВСЕ опасные твики:\n\n"
            "• Отключит IPv6, Teredo, ECN, TCP Timestamps, QoS\n"
            "• Сменит DNS на Cloudflare/Google\n"
            "• Отключит камеру и микрофон глобально\n"
            "• Отключит гибернацию и USB Selective Suspend\n"
            "• MPO off, HPET off, PagingExec on, LargeSysCache on\n\n"
            "⚠ Может сломать обход блокировок, Discord, скрины.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        for row in self._rows:
            try:
                row.apply()
            except Exception as e:
                print(f"[danger_tab] apply all: {e}")

        QMessageBox.information(self, "Готово", "Все опасные твики применены.")

    def _revert_all(self):
        reply = QMessageBox.question(
            self, "Откатить все опасные?",
            "⟲ Вернуть всё в дефолт Windows?\n\n"
            "IPv6, DNS, камера, микрофон, гибернация, "
            "MPO, HPET — всё вернётся как было.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        for row in self._rows:
            try:
                row.revert()
            except Exception as e:
                print(f"[danger_tab] revert all: {e}")

        QMessageBox.information(self, "Готово", "Все опасные твики откатаны.")

    def refresh(self):
        for row in self._rows:
            try:
                row._refresh()
            except Exception:
                pass
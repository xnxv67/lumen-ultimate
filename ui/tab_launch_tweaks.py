"""
ui/tab_launch_tweaks.py
Вкладка «Загрузка»: Prefetch, ReadyBoot, Boot menu, Win32Priority, Startup Delay.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox, QComboBox, QSpinBox
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle
from core import launch_tweaks as _lt


class TweakCard(QFrame):
    """Карточка твика с тумблером Apply/Revert."""

    def __init__(self, emoji: str, title: str, description: str,
                 get_fn, on_fn, off_fn, parent=None):
        super().__init__(parent)
        self._get = get_fn
        self._on = on_fn
        self._off = off_fn

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: {theme.RADIUS}px;
            }}
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(8)

        t = QLabel(f"{emoji}  {title}")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        head.addWidget(t, 1)

        self.status = QLabel("")
        head.addWidget(self.status)

        lay.addLayout(head)

        d = QLabel(description)
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        lay.addWidget(d)

        btns = QHBoxLayout()
        btns.setSpacing(8)

        self.btn_on = PrimaryButton("Включить")
        self.btn_on.setMinimumHeight(32)
        self.btn_on.clicked.connect(self._do_on)

        self.btn_off = LineButton("Откатить")
        self.btn_off.setMinimumHeight(32)
        self.btn_off.clicked.connect(self._do_off)

        btns.addWidget(self.btn_on, 1)
        btns.addWidget(self.btn_off, 1)
        lay.addLayout(btns)

        self._refresh()

    def _refresh(self):
        try:
            active = self._get()
            if active:
                self.status.setText("✓ включено")
                self.status.setStyleSheet(f"""
                    color: #4caf50;
                    font-size: {theme.FONT_SMALL}px;
                    font-weight: 600;
                    background: transparent;
                """)
            else:
                self.status.setText("○ выключено")
                self.status.setStyleSheet(f"""
                    color: {theme.TEXT_MUTED};
                    font-size: {theme.FONT_SMALL}px;
                    background: transparent;
                """)
        except Exception:
            self.status.setText("—")

    def _do_on(self):
        try:
            self._on()
            self._refresh()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _do_off(self):
        try:
            self._off()
            self._refresh()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))


class Win32PriorityCard(QFrame):
    """Карточка выбора Win32PrioritySeparation с пресетами."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: {theme.RADIUS}px;
            }}
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        head = QHBoxLayout()
        t = QLabel("⚙️  Win32 Priority Separation")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        head.addWidget(t, 1)

        self.current_label = QLabel("")
        head.addWidget(self.current_label)
        lay.addLayout(head)

        d = QLabel(
            "Управляет длиной кванта времени и приоритетом активного окна. "
            "Влияет на отзывчивость в играх и ровность фреймтайма."
        )
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        lay.addWidget(d)

        # ComboBox с пресетами
        row = QHBoxLayout()
        row.setSpacing(8)

        lbl = QLabel("Пресет:")
        lbl.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        row.addWidget(lbl)

        self.combo = QComboBox()
        self.combo.setMinimumHeight(34)
        self.combo.setStyleSheet(f"""
            QComboBox {{
                background-color: rgba(255, 255, 255, 0.05);
                color: {theme.TEXT};
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: {theme.RADIUS_SM}px;
                padding: 4px 12px;
                font-size: {theme.FONT_MAIN}px;
            }}
            QComboBox:hover {{
                border-color: rgba(255, 255, 255, 0.30);
            }}
            QComboBox::drop-down {{
                border: none;
                width: 24px;
            }}
            QComboBox QAbstractItemView {{
                background-color: #1f1f1f;
                color: {theme.TEXT};
                border: 1px solid rgba(255, 255, 255, 0.14);
                selection-background-color: rgba(255, 255, 255, 0.10);
                padding: 4px;
            }}
        """)

        # Заполняем пресетами
        self._presets = list(_lt.WIN32_PRESETS.items())
        for value, (label, desc) in self._presets:
            self.combo.addItem(f"{value} — {label}", value)

        # Отдельный пункт «Custom»
        self.combo.addItem("Custom (ввести число)", -1)

        self.combo.currentIndexChanged.connect(self._on_combo_changed)
        row.addWidget(self.combo, 1)

        self.spin = QSpinBox()
        self.spin.setRange(0, 63)
        self.spin.setMinimumHeight(34)
        self.spin.setMinimumWidth(80)
        self.spin.setVisible(False)
        self.spin.setStyleSheet(f"""
            QSpinBox {{
                background-color: rgba(255, 255, 255, 0.05);
                color: {theme.TEXT};
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: {theme.RADIUS_SM}px;
                padding: 4px 10px;
                font-size: {theme.FONT_MAIN}px;
            }}
        """)
        row.addWidget(self.spin)

        lay.addLayout(row)

        # Описание выбранного пресета
        self.desc = QLabel("")
        self.desc.setWordWrap(True)
        self.desc.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        lay.addWidget(self.desc)

        # Кнопка применить
        self.btn_apply = PrimaryButton("Применить значение")
        self.btn_apply.setMinimumHeight(36)
        self.btn_apply.clicked.connect(self._apply_value)
        lay.addWidget(self.btn_apply)

        self._refresh_current()

    def _refresh_current(self):
        try:
            v = _lt.get_win32_priority()
            self.current_label.setText(f"Сейчас: {v}")
            self.current_label.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            """)

            # Выбираем соответствующий пресет в combo
            for i, (value, _) in enumerate(self._presets):
                if value == v:
                    self.combo.blockSignals(True)
                    self.combo.setCurrentIndex(i)
                    self.combo.blockSignals(False)
                    self.spin.setVisible(False)
                    break
            else:
                # Не нашли в пресетах — Custom
                self.combo.blockSignals(True)
                self.combo.setCurrentIndex(len(self._presets))
                self.combo.blockSignals(False)
                self.spin.setValue(v)
                self.spin.setVisible(True)

            self._update_desc()
        except Exception as e:
            print(f"[launch_tab] refresh_current: {e}")

    def _on_combo_changed(self, idx: int):
        if idx < 0 or idx >= len(self._presets) + 1:
            return
        is_custom = (idx == len(self._presets))
        self.spin.setVisible(is_custom)
        self._update_desc()

    def _update_desc(self):
        idx = self.combo.currentIndex()
        if idx < len(self._presets):
            _, (_, desc) = self._presets[idx] if False else (None, self._presets[idx][1])
            self.desc.setText(self._presets[idx][1][1])
        else:
            self.desc.setText(
                "Custom: от 0 до 63. Стандартные значения — 2, 26, 40, 42."
            )

    def _apply_value(self):
        idx = self.combo.currentIndex()
        try:
            if idx < len(self._presets):
                value = self._presets[idx][0]
            else:
                value = self.spin.value()

            _lt.set_win32_priority(value)
            self._refresh_current()
            QMessageBox.information(
                self, "Применено",
                f"Win32PrioritySeparation = {value}\n\n"
                "Изменение вступит в силу после перезагрузки."
            )
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))


class LaunchTweaksTab(QWidget):
    def __init__(self):
        super().__init__()
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # Заголовок
        header = Card()
        header.setFixedHeight(60)
        hl = QVBoxLayout(header)
        hl.setContentsMargins(16, 10, 16, 10)
        hl.setSpacing(2)

        t = QLabel("🚀  Ускорение загрузки")
        t.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; font-weight: 600; background: transparent;")
        hl.addWidget(t)

        d = QLabel("Prefetch, ReadyBoot, Boot menu, Win32 Priority, Startup Delay")
        d.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; background: transparent;")
        hl.addWidget(d)

        root.addWidget(header)

        # Скролл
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
        lay.setSpacing(10)

        # --- Win32 Priority — первый, потому что важный ---
        lay.addWidget(SectionTitle("Приоритет процессора"))
        lay.addWidget(Win32PriorityCard())

        # --- Кнопка быстро поставить 26 ---
        quick_row = QHBoxLayout()
        quick_row.setSpacing(8)

        for value, label in [(2, "Default (2)"), (26, "Gaming (26)"),
                             (40, "Long (40)"), (42, "Aggressive (42)")]:
            btn = LineButton(label)
            btn.setMinimumHeight(32)
            btn.clicked.connect(lambda _, v=value: self._quick_set(v))
            quick_row.addWidget(btn)

        lay.addLayout(quick_row)

        lay.addSpacing(8)

        # --- Остальные твики ---
        lay.addWidget(SectionTitle("Прочее"))

        lay.addWidget(TweakCard(
            "📂", "Prefetch / Superfetch",
            "Windows заранее грузит часто используемые приложения в RAM. "
            "На SSD бесполезно, на HDD ускоряет запуск.",
            _lt.prefetch_get, _lt.prefetch_auto, _lt.prefetch_on,
        ))

        lay.addWidget(TweakCard(
            "⚡", "ReadyBoot",
            "Увеличивает буфер trace-анализа загрузки. Ускоряет boot на HDD.",
            _lt.readyboot_get, _lt.readyboot_on, _lt.readyboot_off,
        ))

        lay.addWidget(TweakCard(
            "🖥️", "Boot menu policy",
            "Убирает задержку выбора ОС при загрузке. Windows грузится сразу.",
            _lt.bootmenu_get, _lt.bootmenu_off, _lt.bootmenu_on,
        ))

        lay.addWidget(TweakCard(
            "🚀", "Startup Delay = 0",
            "Убирает искусственную задержку Win11 для приложений из автозагрузки.",
            _lt.startup_delay_get, _lt.startup_delay_on, _lt.startup_delay_off,
        ))

        lay.addWidget(TweakCard(
            "⏱️", "WaitToKillServiceTimeout = 5000",
            "Windows быстрее закрывает службы при выключении. Быстрее шатдаун.",
            _lt.waittokill_get, _lt.waittokill_on, _lt.waittokill_off,
        ))

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

    def _quick_set(self, value: int):
        try:
            _lt.set_win32_priority(value)
            QMessageBox.information(
                self, "Применено",
                f"Win32PrioritySeparation = {value}\n\n"
                "Изменение вступит в силу после перезагрузки."
            )
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def refresh(self):
        pass
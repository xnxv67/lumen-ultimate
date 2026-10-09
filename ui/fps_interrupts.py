"""
# - Умный автоанализ
# - Кнопка «Применить»
# - Откат
# - Инфо-кнопка с описанием метода
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QMessageBox, QPushButton
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle, InfoButton
from .confirm_dialog import ConfirmDialog
from core import interrupt_affinity, backup_manager


INTERRUPTS_TOOLTIP = """📋 Interrupt Affinity
━━━━━━━━━━━━━━━━━━━━━━━━━━

📌 Путь:
HKLM\\SYSTEM\\CurrentControlSet\\Enum\\<device>\\Device Parameters\\Interrupt Management\\Affinity Policy

🎯 БЫЛО ДО ПЕРВОГО ЗАПУСКА:
не задано (Windows сам распределяет)

🔌 СЕЙЧАС В СИСТЕМЕ:
смотри список ниже

💬 ПО УМОЛЧАНИЮ:
Windows автоматически распределяет прерывания по всем ядрам

💡 Что делает:
Привязывает прерывания устройств (GPU, сеть, USB) к отдельным ядрам CPU.
GPU → отдельное ядро, сеть → отдельное, USB → отдельное.
Это уменьшает конфликты и даёт более стабильный FPS.

🔄 Требует перезагрузки: ДА ⚠️
"""


class AnalyzeThread(QThread):
    done = pyqtSignal(dict)

    def run(self):
        try:
            result = interrupt_affinity.smart_assign()
            self.done.emit(result)
        except Exception as e:
            print(f"[intr] analyze: {e}")
            self.done.emit({})


class InterruptsTab(QWidget):
    def __init__(self):
        super().__init__()
        self.analysis = {}
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # ===== Инфо =====
        info = Card()
        info.setFixedHeight(80)
        info_lay = QVBoxLayout(info)
        info_lay.setContentsMargins(16, 10, 16, 10)
        info_lay.setSpacing(3)

        title_row = QHBoxLayout()
        title_row.setSpacing(6)

        t = QLabel("🎯  Interrupt Affinity — привязка устройств к ядрам CPU")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        title_row.addWidget(t)

        info_btn = InfoButton(INTERRUPTS_TOOLTIP)
        title_row.addWidget(info_btn)

        title_row.addStretch()
        info_lay.addLayout(title_row)

        d = QLabel(
            "Распределяет прерывания GPU и сети на разные ядра — "
            "меньше конфликтов, стабильнее FPS."
        )
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        info_lay.addWidget(d)
        root.addWidget(info)

        # ===== Результат анализа =====
        self.result_lbl = QLabel("🔍 Анализирую систему...")
        self.result_lbl.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_MAIN}px;
            padding: 4px;
            background: transparent;
        """)
        root.addWidget(self.result_lbl)

        root.addWidget(SectionTitle("Рекомендация"))

        # ===== Скролл =====
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.devices_lay = QVBoxLayout(self.container)
        self.devices_lay.setContentsMargins(0, 0, 0, 0)
        self.devices_lay.setSpacing(6)
        self.devices_lay.addStretch()

        scroll.setWidget(self.container)
        root.addWidget(scroll, 1)

        # ===== Кнопки =====
        btns = QHBoxLayout()
        btns.setSpacing(8)

        self.btn_apply = PrimaryButton("✓  Применить")
        self.btn_apply.clicked.connect(self._apply)
        self.btn_apply.setEnabled(False)
        btns.addWidget(self.btn_apply, 1)

        self.btn_reset = LineButton("Сбросить")
        self.btn_reset.clicked.connect(self._reset)
        btns.addWidget(self.btn_reset)

        root.addLayout(btns)

    def _start_analyze(self):
        self.result_lbl.setText("🔍 Анализирую систему...")
        self.btn_apply.setEnabled(False)

        self.thread = AnalyzeThread(self)
        self.thread.done.connect(self._on_analyzed)
        self.thread.start()

    def _on_analyzed(self, result: dict):
        if not result or not result.get("devices"):
            self.result_lbl.setText(
                "⚠️  Устройства не найдены. Убедись что Lumen "
                "запущен от администратора."
            )
            return

        self.analysis = result
        self.btn_apply.setEnabled(True)

        cpu = result.get("cpu", {})
        physical = cpu.get("physical", 0)
        self.result_lbl.setText(
            f"💻 Найдено устройств: {len(result['devices'])}   ·   "
            f"CPU: {physical} физических ядер"
        )

        self._render_devices(result)

    def _render_devices(self, result: dict):
        # Чистим
        while self.devices_lay.count() > 1:
            it = self.devices_lay.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        for a in result["devices"]:
            row = self._make_device_row(a)
            self.devices_lay.insertWidget(self.devices_lay.count() - 1, row)

        # Reasoning
        reasoning = result.get("reasoning", "")
        if reasoning:
            r_lbl = QLabel(f"💡 {reasoning}")
            r_lbl.setWordWrap(True)
            r_lbl.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_SMALL}px;
                background-color: {theme.BG_SIDEBAR};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
                padding: 12px;
                margin-top: 12px;
            """)
            self.devices_lay.insertWidget(
                self.devices_lay.count() - 1, r_lbl
            )

    def _make_device_row(self, a: dict) -> QFrame:
        row = QFrame()
        row.setStyleSheet(f"""
            QFrame {{
                background-color: {theme.BG_SIDEBAR};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
            }}
        """)
        row.setFixedHeight(64)

        h = QHBoxLayout(row)
        h.setContentsMargins(14, 8, 14, 8)
        h.setSpacing(12)

        # Иконка категории
        cat_icons = {
            "gpu": "🎮",
            "network": "🌐",
            "usb": "🔌",
            "audio": "🔊",
        }
        cat = a["device"]["category"]
        emoji = cat_icons.get(cat, "🔧")

        em = QLabel(emoji)
        em.setStyleSheet("font-size: 22px; background: transparent;")
        em.setFixedWidth(30)
        h.addWidget(em)

        # Инфо
        txt = QVBoxLayout()
        txt.setSpacing(2)

        n = QLabel(a["device"]["name"])
        n.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        txt.addWidget(n)

        core = a["core"]
        mask = a["mask"]
        d = QLabel(f"Привязать к ядру {core}   ·   Маска: 0x{mask:X}")
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        txt.addWidget(d)

        h.addLayout(txt, 1)

        # Плашка «рекомендуется»
        badge = QLabel("рекомендуется")
        badge.setStyleSheet(f"""
            color: {theme.ACCENT};
            font-size: 10px;
            background-color: rgba(186, 66, 255, 20);
            border: 1px solid {theme.ACCENT};
            border-radius: 4px;
            padding: 2px 8px;
        """)
        h.addWidget(badge)

        return row

    def _apply(self):
        if not self.analysis or not self.analysis.get("devices"):
            return

        a = QMessageBox.question(
            self, "Применить?",
            f"Привязать {len(self.analysis['devices'])} устройств к ядрам?\n\n"
            "⚠️ Требуется ПЕРЕЗАГРУЗКА.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        backup_manager.create_backup("Interrupt Affinity")

        ok, err = interrupt_affinity.apply_affinity(self.analysis["devices"])

        if ok == 0:
            QMessageBox.warning(
                self, "Ошибка",
                "Не удалось применить.\n"
                "Запусти Lumen от имени администратора."
            )
            return

        d = ConfirmDialog(
            "Interrupt Affinity применён",
            f"Устройств настроено: {ok}\n"
            f"Ошибок: {err}\n\n"
            "⚠️ Изменения заработают ПОСЛЕ ПЕРЕЗАГРУЗКИ.\n\n"
            "Если после перезагрузки что-то сломалось — "
            "запусти Lumen и нажми «Сбросить».",
            timeout=15,
            parent=self
        )
        if d.exec() != 1:
            interrupt_affinity.reset_affinity()
            QMessageBox.information(self, "Откат",
                                    "Изменения отменены.")
        else:
            QMessageBox.information(
                self, "Готово",
                "Перезагрузи ПК чтобы изменения заработали."
            )

    def _reset(self):
        a = QMessageBox.question(
            self, "Сбросить?",
            "Вернуть настройки прерываний к стандартным Windows?\n\n"
            "Требуется перезагрузка.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        ok, err = interrupt_affinity.reset_affinity()
        QMessageBox.information(
            self, "Готово",
            f"Сброшено: {ok}\n"
            f"Ошибок: {err}\n\n"
            f"Перезагрузи ПК."
        )

        self._start_analyze()

    def showEvent(self, event):
        """
        Запускает сбор данных только когда вкладку открыли.

        ⚠ Раньше работа начиналась в __init__, а вкладки создаются
        все сразу при сборке окна. Три вкладки дёргали PowerShell
        до появления окна: 43 вызова, 4–7 секунд молчания, и
        пользователь успевал решить, что программа зависла.

        Теперь пока вкладку не открыли — она ничего не делает.
        """
        super().showEvent(event)
        if not getattr(self, "_lazy_started", False):
            self._lazy_started = True
            QTimer.singleShot(0, self._start_analyze)

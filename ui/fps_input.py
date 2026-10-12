"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QMessageBox, QGridLayout
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import (
    Card, LineButton, PrimaryButton, SectionTitle, TweakRow, build_tooltip
)
from core import input_tweaks, backup_manager, config


INPUT_TWEAKS = [
    {"id": "mouse_accel", "emoji": "🖱️", "name": "Ускорение мыши OFF",
     "short": "Курсор двигается 1:1",
     "path": r"HKCU\Control Panel\Mouse",
     "default": "включено", "restart": False},
    {"id": "mouse_1to1", "emoji": "🎯", "name": "Мышь 1:1 (SmoothMouse)",
     "short": "Идеальная точность курсора",
     "path": r"HKCU\Control Panel\Mouse",
     "default": "включено", "restart": False},
    {"id": "keyboard_fast", "emoji": "⌨️", "name": "Клавиатура быстрая",
     "short": "Мгновенный отклик клавиш",
     "path": r"HKCU\Control Panel\Keyboard",
     "default": "KeyboardDelay=1, Speed=31", "restart": False},
    {"id": "keyboard_buffer", "emoji": "📦", "name": "Большой буфер клавы",
     "short": "Меньше пропусков нажатий",
     "path": r"HKLM\...\Kbdclass\Parameters",
     "default": "KeyboardDataQueueSize=16", "restart": False},
    {"id": "accessibility", "emoji": "🚫", "name": "Sticky/Mouse/Toggle OFF",
     "short": "Отключает залипания",
     "path": r"HKCU\Control Panel\Accessibility",
     "default": "включено", "restart": False},
]


APPLY_FUNC = {
    "mouse_accel": (input_tweaks.mouse_accel_off, input_tweaks.mouse_accel_on),
    "mouse_1to1": (input_tweaks.mouse_1to1_on, input_tweaks.mouse_1to1_off),
    "keyboard_fast": (input_tweaks.keyboard_fast_on, input_tweaks.keyboard_fast_off),
    "keyboard_buffer": (input_tweaks.keyboard_buffer_on, input_tweaks.keyboard_buffer_off),
    "accessibility": (input_tweaks.accessibility_off, input_tweaks.accessibility_on),
}


class InputTab(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = {}
        TweakRow.clear_instances()
        self._init_ui()
        self._load_status()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        info = Card()
        info.setFixedHeight(50)
        info_lay = QHBoxLayout(info)
        info_lay.setContentsMargins(16, 8, 16, 8)
        t = QLabel("⌨️  Мышь и клавиатура")
        t.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; font-weight: 600; background: transparent;")
        info_lay.addWidget(t, 1)
        d = QLabel("🟢 совместимо  •  🟡 осторожно  •  🔴 недоступно")
        d.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; background: transparent;")
        info_lay.addWidget(d)
        root.addWidget(info)

        top = QHBoxLayout()
        top.setSpacing(8)
        btn_all_on = PrimaryButton("✓  Включить всё")
        btn_all_on.clicked.connect(self._all_on)
        top.addWidget(btn_all_on, 1)
        btn_all_off = LineButton("Выключить всё")
        btn_all_off.clicked.connect(self._all_off)
        top.addWidget(btn_all_off)
        root.addLayout(top)

        root.addWidget(SectionTitle("Input твики"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        grid = QGridLayout()
        grid.setSpacing(8)
        for i, tweak in enumerate(INPUT_TWEAKS):
            row = TweakRow(
                tweak_id=tweak["id"],
                emoji=tweak["emoji"],
                name=tweak["name"],
                short=tweak["short"],
                tooltip_text=build_tooltip(tweak),
                on_toggle=self._on_toggle,
            )
            self.rows[tweak["id"]] = row
            grid.addWidget(row, i // 2, i % 2)
        lay.addLayout(grid)

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        btn_save = PrimaryButton("💾  Применить всё")
        btn_save.clicked.connect(self._apply_and_save)
        bottom.addWidget(btn_save, 1)
        btn_reset = LineButton("Сбросить")
        btn_reset.clicked.connect(self._reset_all)
        bottom.addWidget(btn_reset)
        root.addLayout(bottom)

    def _load_status(self):
        try:
            status = input_tweaks.get_all_status()
            for tid, row in self.rows.items():
                if tid in status:
                    row.setChecked(status[tid])
        except Exception as e:
            print(f"[input] {e}")

    def _on_toggle(self, tid, state):
        try:
            on_func, off_func = APPLY_FUNC[tid]
            if state:
                on_func()
            else:
                off_func()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _all_on(self):
        for row in self.rows.values():
            if not row.isChecked():
                row.setChecked(True)
                self._on_toggle(row.tweak_id, True)

    def _all_off(self):
        for row in self.rows.values():
            if row.isChecked():
                row.setChecked(False)
                self._on_toggle(row.tweak_id, False)

    def _apply_and_save(self):
        selected = {tid: row.isChecked() for tid, row in self.rows.items()}
        if not any(selected.values()):
            QMessageBox.information(self, "Ничего не выбрано", "Включи хотя бы один твик.")
            return

        backup_manager.create_backup("Input: применить всё")

        # ⚠ Раньше здесь стояло `on_func()` без проверки, а в
        # конце безусловно QMessageBox «Готово». Функции
        # возвращают bool, но результат игнорировался: при отказе
        # в доступе к реестру пользователю сообщалось, что всё
        # применилось.
        ok_list, fail_list = [], []
        for tid, is_on in selected.items():
            on_func, off_func = APPLY_FUNC[tid]
            try:
                done = on_func() if is_on else off_func()
            except Exception as e:
                print(f"[input] {tid}: {{e}}")
                fail_list.append(f"{{tid}} — {{e}}")
                continue
            if done is False:
                fail_list.append(tid)
            else:
                ok_list.append(tid)

        settings = config.load_settings()
        settings["input_tweaks"] = selected
        config.save_settings(settings)

        if fail_list:
            QMessageBox.warning(
                self, "Применено частично",
                f"Успешно: {len(ok_list)} из "
                f"{len(selected)}\n\nНе получилось:\n"
                + "\n".join(fail_list[:12])
                + ("\n…" if len(fail_list) > 12 else "")
                + "\n\nСкорее всего, программа запущена "
                  "без прав администратора.")
        else:
            QMessageBox.information(
                self, "Готово",
                f"Применено: {len(ok_list)} из "
                f"{len(selected)} — Твики применены.")

    def _reset_all(self):
        a = QMessageBox.question(
            self, "Сбросить?", "Отключить все Input твики?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        try:
            input_tweaks.revert_all()
        except Exception as e:
            print(f"[input reset] {e}")

        for row in self.rows.values():
            row.setChecked(False)

        settings = config.load_settings()
        settings["input_tweaks"] = {}
        config.save_settings(settings)

        QMessageBox.information(self, "Готово", "Input твики отключены.")

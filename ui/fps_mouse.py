"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QMessageBox
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import (
    Card, LineButton, PrimaryButton, SectionTitle, TweakRow, build_tooltip
)
from core import input_tweaks, backup_manager, config


MOUSE_TWEAKS = [
    {"id": "mouse_accel", "emoji": "🖱️", "name": "Ускорение мыши OFF",
     "short": "Курсор двигается 1:1 без ускорения",
     "path": r"HKCU\Control Panel\Mouse",
     "default": "включено", "restart": False},
    {"id": "mouse_1to1", "emoji": "🎯", "name": "Мышь 1:1 (SmoothMouse)",
     "short": "Идеальная точность курсора (кривые)",
     "path": r"HKCU\Control Panel\Mouse",
     "default": "включено", "restart": False},
]


APPLY_FUNC = {
    "mouse_accel": (input_tweaks.mouse_accel_off, input_tweaks.mouse_accel_on),
    "mouse_1to1": (input_tweaks.mouse_1to1_on, input_tweaks.mouse_1to1_off),
}


class MouseTab(QWidget):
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
        t = QLabel("🖱️  Точный прицел")
        t.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; font-weight: 600; background: transparent;")
        info_lay.addWidget(t, 1)
        d = QLabel("🟢 совместимо  •  🟡 осторожно  •  🔴 недоступно")
        d.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; background: transparent;")
        info_lay.addWidget(d)
        root.addWidget(info)

        root.addWidget(SectionTitle("Настройки мыши"))

        for tweak in MOUSE_TWEAKS:
            row = TweakRow(
                tweak_id=tweak["id"],
                emoji=tweak["emoji"],
                name=tweak["name"],
                short=tweak["short"],
                tooltip_text=build_tooltip(tweak),
                on_toggle=self._on_toggle,
            )
            self.rows[tweak["id"]] = row
            root.addWidget(row)

        root.addStretch()

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btn_apply = PrimaryButton("🎯  ПРИМЕНИТЬ")
        btn_apply.clicked.connect(self._apply)
        btns.addWidget(btn_apply, 1)
        btn_reset = LineButton("Сбросить")
        btn_reset.clicked.connect(self._reset)
        btns.addWidget(btn_reset)
        root.addLayout(btns)

    def _load_status(self):
        try:
            status = input_tweaks.get_all_status()
            for tid, row in self.rows.items():
                if tid in status:
                    row.setChecked(status[tid])
        except Exception as e:
            print(f"[mouse] {e}")

    def _on_toggle(self, tid, state):
        try:
            on_func, off_func = APPLY_FUNC[tid]
            if state:
                on_func()
            else:
                off_func()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _apply(self):
        # ⚠ Раньше здесь стояло `mouse_accel_off()` и
        # `mouse_1to1_on()` без проверки, а потом безусловно
        # «Готово». Обе функции возвращают bool, но результат
        # игнорировался: при отказе в доступе к HKCU
        # пользователю сообщалось, что ускорение отключено.
        try:
            ok1 = input_tweaks.mouse_accel_off()
            ok2 = input_tweaks.mouse_1to1_on()
            self._load_status()
            failed = []
            if ok1 is False:
                failed.append("ускорение мыши")
            if ok2 is False:
                failed.append("1:1")
            if failed:
                QMessageBox.warning(
                    self, "Применено частично",
                    "Не получилось применить: " + ", ".join(failed)
                    + ".\n\nСкорее всего, программа запущена без "
                      "прав администратора.")
            else:
                QMessageBox.information(
                    self, "Готово",
                    "Ускорение мыши отключено.\nКурсор 1:1.")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _reset(self):
        try:
            input_tweaks.mouse_accel_on()
            input_tweaks.mouse_1to1_off()
            self._load_status()
            QMessageBox.information(self, "Сброс",
                                    "Настройки мыши сброшены.")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

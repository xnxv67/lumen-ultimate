"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QMessageBox, QGridLayout
)
from PyQt6.QtCore import Qt, QTimer

from . import theme
from .widgets import (
    Card, LineButton, PrimaryButton, SectionTitle, TweakRow, build_tooltip
)
from core import power_tweaks, backup_manager, config


POWER_TWEAKS = [
    {"id": "ultimate", "emoji": "⚡", "name": "Ultimate Power Plan",
     "short": "Максимальный план питания (Watchdog держит)",
     "path": "powercfg /getactivescheme",
     "default": "Сбалансированный", "restart": False},
    {"id": "power_throttling", "emoji": "🔋", "name": "Power Throttling OFF",
     "short": "Отключает энергосбережение CPU",
     "path": r"HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
     "default": "отключено", "restart": False},
    {"id": "dpc", "emoji": "⏱️", "name": "DPC-ISR Latency",
     "short": "Снижает DPC latency",
     "path": r"HKLM\...\Session Manager\kernel",
     "default": "отключено", "restart": True},
    {"id": "mmcss", "emoji": "🎮", "name": "MMCSS Games Profile",
     "short": "Приоритет играм",
     "path": r"HKLM\...\Multimedia\SystemProfile\Games",
     "default": "отключено", "restart": False},
]


APPLY_FUNC = {
    "ultimate": (power_tweaks.power_plan_ultimate, power_tweaks.power_plan_balanced),
    "power_throttling": (power_tweaks.power_throttling_off, power_tweaks.power_throttling_on),
    "dpc": (power_tweaks.dpc_off, power_tweaks.dpc_on),
    "mmcss": (power_tweaks.mmcss_on, power_tweaks.mmcss_off),
}


class PowerTab(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = {}
        TweakRow.clear_instances()
        self._init_ui()
        QTimer.singleShot(100, self._load_status)

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        info = Card()
        info.setFixedHeight(50)
        info_lay = QHBoxLayout(info)
        info_lay.setContentsMargins(16, 8, 16, 8)
        t = QLabel("🔋  Питание, DPC, MMCSS")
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

        root.addWidget(SectionTitle("Power твики"))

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
        for i, tweak in enumerate(POWER_TWEAKS):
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
            status = power_tweaks.get_all_status()
            for tid, row in self.rows.items():
                if tid in status:
                    row.setChecked(status[tid])
        except Exception as e:
            print(f"[power] {e}")

    # ⚠ Раньше здесь стояли _start_watchdog() / _stop_watchdog(),
    # вызывавшие game_booster.start/stop_power_watchdog(). Обе эти
    # функции были пустыми (pass) и не делали ничего. Удалены
    # вместе с вызовами — «сторож питания» не существует.

    def _on_toggle(self, tid, state):
        try:
            on_func, off_func = APPLY_FUNC[tid]
            done = on_func() if state else off_func()
            if done is False:
                QMessageBox.warning(
                    self, "Не получилось",
                    f"{tid}: не удалось изменить. Скорее всего, "
                    f"нет прав администратора.")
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

        backup_manager.create_backup("Power: применить всё")

        # ⚠ Раньше здесь стояло `on_func()` без проверки, а в
        # конце безусловно QMessageBox «Power твики применены».
        # Функции возвращают bool, но результат игнорировался:
        # при отказе в доступе к реестру пользователю сообщалось,
        # что всё применилось.
        ok_list, fail_list = [], []
        for tid, is_on in selected.items():
            on_func, off_func = APPLY_FUNC[tid]
            try:
                done = on_func() if is_on else off_func()
            except Exception as e:
                print(f"[power] {tid}: {e}")
                fail_list.append(f"{tid} — {e}")
                continue
            if done is False:
                fail_list.append(tid)
            else:
                ok_list.append(tid)

        settings = config.load_settings()
        settings["power_tweaks"] = selected
        config.save_settings(settings)

        if fail_list:
            # ⚠ Раньше «сторож питания» вызывался здесь, хотя такой
            # функции не было — она была пустой. Удалено.
            QMessageBox.warning(
                self, "Применено частично",
                f"Успешно: {len(ok_list)} из {len(selected)}\n\n"
                f"Не получилось:\n" + "\n".join(fail_list[:12]) +
                ("\n…" if len(fail_list) > 12 else "") +
                "\n\nСкорее всего, программа запущена без прав "
                "администратора.")
        else:
            QMessageBox.information(
                self, "Готово",
                f"Применено: {len(ok_list)} из {len(selected)}")

    def _reset_all(self):
        a = QMessageBox.question(
            self, "Сбросить?", "Отключить все Power твики?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        try:
            power_tweaks.revert_all()
        except Exception as e:
            print(f"[power reset] {e}")

        for row in self.rows.values():
            row.setChecked(False)

        settings = config.load_settings()
        settings["power_tweaks"] = {}
        config.save_settings(settings)

        QMessageBox.information(self, "Готово", "Power твики отключены.")

"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QMessageBox, QGridLayout, QFrame
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import (
    Card, LineButton, PrimaryButton, SectionTitle, TweakRow, build_tooltip
)
from core import game_booster, backup_manager, config


TWEAKS_BASE = [
    {"id": "startup_delay", "emoji": "🚀", "name": "Startup Delay OFF",
     "short": "Убирает задержку старта",
     "path": r"HKCU\Software\...\Explorer\Serialize",
     "default": "включено", "restart": False},
    {"id": "gamebar", "emoji": "🎬", "name": "Game Bar / DVR",
     "short": "Отключает запись Xbox",
     "path": r"HKCU\Software\Microsoft\GameBar",
     "default": "включено", "restart": False},
    {"id": "notifications", "emoji": "🔔", "name": "Уведомления",
     "short": "Убирает всплывашки",
     "path": r"HKCU\...\PushNotifications",
     "default": "включено", "restart": False},
    {"id": "animations", "emoji": "🎨", "name": "Анимации Windows",
     "short": "Меньше нагрузки",
     "path": r"HKCU\Control Panel\Desktop\WindowMetrics",
     "default": "включено", "restart": False},
    {"id": "power_plan", "emoji": "⚡", "name": "План питания: Макс",
     "short": "Не экономит CPU",
     "path": "powercfg /getactivescheme",
     "default": "Сбалансированный", "restart": False},
    {"id": "network_throttle", "emoji": "📶", "name": "Network Throttling OFF",
     "short": "Снижает задержку сети",
     "path": r"HKLM\...\Multimedia\SystemProfile",
     "default": "0x0a (10)", "restart": False},
    {"id": "gamemode", "emoji": "🎮", "name": "Game Mode ON",
     "short": "Windows отдаёт приоритет игре",
     "path": r"HKCU\Software\Microsoft\GameBar",
     "default": "отключено", "restart": False},
]


TWEAKS_ADV = [
    {"id": "win32_priority", "emoji": "⚙️", "name": "Win32PrioritySeparation",
     "short": "Приоритет активного окна",
     "path": r"HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl",
     "default": "0x02 (2)", "restart": False},
    {"id": "system_responsiveness", "emoji": "🧠", "name": "SystemResponsiveness",
     "short": "Больше ресурсов приложению",
     "path": r"HKLM\...\Multimedia\SystemProfile",
     "default": "0x14 (20)", "restart": False},
    {"id": "timer_resolution", "emoji": "⏱️", "name": "Timer Resolution + HPET",
     "short": "Снижает DPC latency",
     "path": "bcdedit /enum {current}",
     "default": "HPET включён", "restart": True},
    {"id": "msi_mode", "emoji": "🎮", "name": "MSI Mode для GPU",
      # ⚠ Раньше здесь стояло «Убирает микрофризы». На новых картах
      # (RTX 30/40/50) это НЕ так: там и так включён MSI, а
      # принудительная установка даёт нестабильность и чёрный
      # экран у части людей. Именно поэтому совместимость
      # помечает этот твик как вредный на современном железе.
      #
      # Формулировка честная: твик влияет на то, как обрабатываются
      # прерывания от видеокарты. На старых картах это убирало
      # микрофризы, на новых — риск без выигрыша.
      "short": "Старые прерывания вместо MSI",
      "path": r"HKLM\...\MessageSignaledInterruptProperties",
      "default": "MSISupported = 0", "restart": True},
    {"id": "iopagelock", "emoji": "💾", "name": "I/O Page Lock Limit",
     "short": "Снижает задержки диска",
     "path": r"HKLM\...\Memory Management",
     "default": "0", "restart": False},
    {"id": "pagingexec", "emoji": "🧠", "name": "Disable Paging Executive",
     "short": "Ядро держится в RAM",
     "path": r"HKLM\...\Memory Management",
     "default": "0", "restart": True},
    {"id": "largesyscache", "emoji": "💾", "name": "Large System Cache",
     "short": "Улучшает отзывчивость",
     "path": r"HKLM\...\Memory Management",
     "default": "0", "restart": True},
]


APPLY_FUNC = {
    "startup_delay": (game_booster.startupdelay_off, game_booster.startupdelay_on),
    "gamebar": (game_booster.gamebar_off, game_booster.gamebar_on),
    "notifications": (game_booster.notif_off, game_booster.notif_on),
    "animations": (game_booster.anim_off, game_booster.anim_on),
    "power_plan": (game_booster.power_max, game_booster.power_balanced),
    "network_throttle": (game_booster.netthrottle_off, game_booster.netthrottle_on),
    "gamemode": (game_booster.gamemode_on, game_booster.gamemode_off),
    "win32_priority": (game_booster.win32_on, game_booster.win32_off),
    "system_responsiveness": (game_booster.sysresp_on, game_booster.sysresp_off),
    "timer_resolution": (game_booster.timer_on, game_booster.timer_off),
    "msi_mode": (game_booster.msi_on, game_booster.msi_off),
    "iopagelock": (game_booster.iopagelock_on, game_booster.iopagelock_off),
    "pagingexec": (game_booster.pagingexec_on, game_booster.pagingexec_off),
    "largesyscache": (game_booster.largesyscache_on, game_booster.largesyscache_off),
}


class OptimizationTab(QWidget):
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

        scan_card = Card()
        scan_card.setFixedHeight(50)
        scan_lay = QHBoxLayout(scan_card)
        scan_lay.setContentsMargins(16, 8, 16, 8)
        self.scan_lbl = QLabel("💻 Windows 11")
        self.scan_lbl.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; background: transparent;")
        scan_lay.addWidget(self.scan_lbl, 1)
        self.win_lbl = QLabel("🟢 совместимо  •  🟡 осторожно  •  🔴 недоступно")
        self.win_lbl.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; background: transparent;")
        scan_lay.addWidget(self.win_lbl)
        root.addWidget(scan_card)

        top_btns = QHBoxLayout()
        top_btns.setSpacing(8)
        btn_all_on = PrimaryButton("✓  Включить всё")
        btn_all_on.clicked.connect(self._all_on)
        top_btns.addWidget(btn_all_on, 1)
        btn_all_off = LineButton("Выключить всё")
        btn_all_off.clicked.connect(self._all_off)
        top_btns.addWidget(btn_all_off)
        root.addLayout(top_btns)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self.main_lay = QVBoxLayout(container)
        self.main_lay.setContentsMargins(0, 0, 0, 0)
        self.main_lay.setSpacing(8)

        # БАЗОВАЯ
        self.main_lay.addWidget(SectionTitle("🟢 БАЗОВАЯ ОПТИМИЗАЦИЯ"))
        grid_base = QGridLayout()
        grid_base.setSpacing(8)
        for i, tweak in enumerate(TWEAKS_BASE):
            row = TweakRow(
                tweak_id=tweak["id"],
                emoji=tweak["emoji"],
                name=tweak["name"],
                short=tweak["short"],
                tooltip_text=build_tooltip(tweak),
                on_toggle=self._on_toggle,
            )
            self.rows[tweak["id"]] = row
            grid_base.addWidget(row, i // 2, i % 2)
        self.main_lay.addLayout(grid_base)

        # Разделитель
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background-color: {theme.BORDER}; margin: 12px 0;")
        self.main_lay.addWidget(sep)

        # ПРОДВИНУТАЯ
        adv_title = QLabel("🔴 Продвинутая оптимизация")
        adv_title.setStyleSheet(f"color: {theme.DANGER}; font-size: {theme.FONT_MAIN}px; font-weight: 700; padding: 4px; background: transparent;")
        self.main_lay.addWidget(adv_title)

        adv_sub = QLabel("⚠️ Для экспертов. Требует перезагрузки ПК.")
        adv_sub.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; padding: 0 4px 8px 4px; background: transparent;")
        self.main_lay.addWidget(adv_sub)

        grid_adv = QGridLayout()
        grid_adv.setSpacing(8)
        for i, tweak in enumerate(TWEAKS_ADV):
            row = TweakRow(
                tweak_id=tweak["id"],
                emoji=tweak["emoji"],
                name=tweak["name"],
                short=tweak["short"],
                tooltip_text=build_tooltip(tweak),
                on_toggle=self._on_toggle,
            )
            row.setStyleSheet(f"""
                TweakRow {{
                    background-color: rgba(229, 72, 77, 15);
                    border: 1px solid rgba(229, 72, 77, 60);
                    border-radius: {theme.RADIUS}px;
                }}
                TweakRow:hover {{
                    border-color: {theme.DANGER};
                }}
            """)
            self.rows[tweak["id"]] = row
            grid_adv.addWidget(row, i // 2, i % 2)
        self.main_lay.addLayout(grid_adv)

        self.main_lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        bottom_btns = QHBoxLayout()
        bottom_btns.setSpacing(8)
        btn_save = PrimaryButton("💾  Применить всё")
        btn_save.clicked.connect(self._apply_and_save)
        bottom_btns.addWidget(btn_save, 1)
        btn_reset = LineButton("Сбросить всё")
        btn_reset.clicked.connect(self._reset_all)
        bottom_btns.addWidget(btn_reset)
        root.addLayout(bottom_btns)

    def _load_status(self):
        try:
            status = game_booster.get_all_status()
            for tid, row in self.rows.items():
                if tid in status:
                    row.setChecked(status[tid])

            try:
                pp = game_booster.power_get()
                if "power_plan" in self.rows:
                    self.rows["power_plan"].setChecked(pp)
            except Exception:
                pass

            ver = game_booster.get_win_version()
            ver_text = {"win11": "Windows 11", "win10": "Windows 10"}.get(ver, "Windows")
            self.scan_lbl.setText(f"💻 {ver_text}")
        except Exception as e:
            print(f"[fps_opt] {e}")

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

        backup_manager.create_backup("Оптимизация: применить всё")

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
                print(f"[fps_opt] {tid}: {{e}}")
                fail_list.append(f"{{tid}} — {{e}}")
                continue
            if done is False:
                fail_list.append(tid)
            else:
                ok_list.append(tid)

        settings = config.load_settings()
        settings["fps_tweaks"] = selected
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
            self, "Сбросить?", "Отключить ВСЕ твики?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        try:
            game_booster.revert_all()
        except Exception as e:
            print(f"[reset] {e}")

        for row in self.rows.values():
            row.setChecked(False)

        settings = config.load_settings()
        settings["fps_tweaks"] = {}
        config.save_settings(settings)

        QMessageBox.information(self, "Готово", "Твики отключены.")

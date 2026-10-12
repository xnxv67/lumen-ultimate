"""
ui/tab_disk.py
Вкладка Диск / Prefetch на TweakRow.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QMessageBox
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import (
    Card, LineButton, PrimaryButton, SectionTitle, TweakRow, build_tooltip
)
from core import disk_tweaks, backup_manager, config


DISK_TWEAKS = [
    {"id": "prefetch", "emoji": "📃", "name": "Prefetch OFF",
     "short": "Отключает предзагрузку приложений в RAM",
     "path": r"HKLM\...\PrefetchParameters",
     "default": "3 (включено)", "restart": False},
    {"id": "superfetch", "emoji": "🔄", "name": "Superfetch (SysMain) OFF",
     "short": "Отключает фоновое кэширование в RAM",
     "path": r"HKLM\...\PrefetchParameters + служба SysMain",
     "default": "3 (включено)", "restart": True},
    {"id": "wsearch", "emoji": "🔍", "name": "Windows Search OFF",
     "short": "Отключает индексацию файлов",
     "path": r"HKLM\...\Services\WSearch",
     "default": "2 (авто)", "restart": True},
    {"id": "svchost", "emoji": "⚙️", "name": "SvcHost Split (по RAM)",
     "short": "Группирует svchost по объёму RAM",
     "path": r"HKLM\SYSTEM\CurrentControlSet\Control",
     "default": "не задано (авто)", "restart": True},
    {"id": "unload_dll", "emoji": "🗑️", "name": "AlwaysUnloadDll = 1",
     "short": "Выгружает DLL из памяти после использования",
     "path": r"HKLM\SOFTWARE\...\CurrentVersion\Explorer",
     "default": "не задано", "restart": False},
    {"id": "crash_dump", "emoji": "🐞", "name": "Crash Dump OFF",
     "short": "Отключает сохранение дампов при краше",
     "path": r"HKLM\...\Control\CrashControl",
     "default": "7 (авто)", "restart": True},
    {"id": "lanman", "emoji": "🌐", "name": "LanmanServer Size = 3",
     "short": "Увеличивает сетевой буфер",
     "path": r"HKLM\...\LanmanServer\Parameters",
     "default": "1 (маленький буфер)", "restart": True},
]


APPLY_FUNC = {
    "prefetch": (disk_tweaks.prefetch_off, disk_tweaks.prefetch_on),
    "superfetch": (disk_tweaks.superfetch_off, disk_tweaks.superfetch_on),
    "wsearch": (disk_tweaks.wsearch_off, disk_tweaks.wsearch_on),
    "svchost": (disk_tweaks.svchost_on, disk_tweaks.svchost_off),
    "unload_dll": (disk_tweaks.unload_dll_on, disk_tweaks.unload_dll_off),
    "crash_dump": (disk_tweaks.crash_dump_off, disk_tweaks.crash_dump_on),
    "lanman": (disk_tweaks.lanman_on, disk_tweaks.lanman_off),
}


class DiskTab(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = {}
        TweakRow.clear_instances()
        self._init_ui()
        self._load_status()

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
        t = QLabel("💾  Диск, память, Prefetch")
        t.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; font-weight: 600; background: transparent;")
        info_lay.addWidget(t)
        d = QLabel("🟢 совместимо  •  🟡 осторожно  •  🔴 недоступно")
        d.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; background: transparent;")
        info_lay.addWidget(d)
        root.addWidget(info)

        top = QHBoxLayout()
        top.setSpacing(8)
        btn_all_on = PrimaryButton("Включить всё")
        btn_all_on.clicked.connect(self._all_on)
        top.addWidget(btn_all_on, 1)
        btn_all_off = LineButton("Выключить всё")
        btn_all_off.clicked.connect(self._all_off)
        top.addWidget(btn_all_off)
        root.addLayout(top)

        root.addWidget(SectionTitle("Твики диска"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        for tweak in DISK_TWEAKS:
            row = TweakRow(
                tweak_id=tweak["id"],
                emoji=tweak["emoji"],
                name=tweak["name"],
                short=tweak["short"],
                tooltip_text=build_tooltip(tweak),
                on_toggle=self._on_toggle,
            )
            self.rows[tweak["id"]] = row
            lay.addWidget(row)

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        btn_save = PrimaryButton("Применить всё")
        btn_save.clicked.connect(self._apply_and_save)
        bottom.addWidget(btn_save, 1)
        btn_reset = LineButton("Сбросить")
        btn_reset.clicked.connect(self._reset_all)
        bottom.addWidget(btn_reset)
        root.addLayout(bottom)

    def _load_status(self):
        try:
            status = disk_tweaks.get_all_status()
            for tid, row in self.rows.items():
                if tid in status:
                    row.setChecked(status[tid])
        except Exception as e:
            print(f"[disk] {e}")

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

        backup_manager.create_backup("Диск: применить всё")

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
                print(f"[disk] {tid}: {{e}}")
                fail_list.append(f"{{tid}} — {{e}}")
                continue
            if done is False:
                fail_list.append(tid)
            else:
                ok_list.append(tid)

        settings = config.load_settings()
        settings["disk_tweaks"] = selected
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
            self, "Сбросить?", "Вернуть диск к стандарту?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        try:
            disk_tweaks.revert_all()
        except Exception as e:
            print(f"[disk reset] {e}")

        for row in self.rows.values():
            row.setChecked(False)

        settings = config.load_settings()
        settings["disk_tweaks"] = {}
        config.save_settings(settings)

        QMessageBox.information(self, "Готово", "Диск сброшен.")
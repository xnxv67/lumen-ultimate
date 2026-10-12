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
from core import directx_tweaks, backup_manager, config


DX_TWEAKS = [
    {"id": "d3d_mt", "emoji": "🎮", "name": "D3D11 / D3D12 Multithreaded",
     "short": "Многопоточность GPU, +2-8 FPS",
     "path": r"HKLM\SOFTWARE\Microsoft\DirectX",
     "default": "отключено", "restart": False},
    {"id": "dxgkrnl", "emoji": "🖥️", "name": "DXGKrnl (ядро графики)",
     "short": "Меньше фризов, стабильнее FPS",
     "path": r"HKLM\...\Services\DXGKrnl",
     "default": "отключено", "restart": False},
    {"id": "vsync_off", "emoji": "🔄", "name": "Отключить VSync",
     "short": "Меньше input lag",
     "path": r"HKLM\SOFTWARE\Microsoft\Direct3D",
     "default": "отключено", "restart": False},
    {"id": "hwaccel", "emoji": "⚡", "name": "Hardware Acceleration",
     "short": "Аппаратное ускорение",
     "path": r"HKLM\SOFTWARE\Microsoft\DirectDraw",
     "default": "включено", "restart": False},
]


APPLY_FUNC = {
    "d3d_mt": (directx_tweaks.d3d_mt_on, directx_tweaks.d3d_mt_off),
    "dxgkrnl": (directx_tweaks.dxgkrnl_on, directx_tweaks.dxgkrnl_off),
    "vsync_off": (directx_tweaks.vsync_off, directx_tweaks.vsync_on),
    "hwaccel": (directx_tweaks.hwaccel_on, directx_tweaks.hwaccel_off),
}


class DirectXTab(QWidget):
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
        t = QLabel("🎮  Твики DirectX")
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

        root.addWidget(SectionTitle("DirectX твики"))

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
        for i, tweak in enumerate(DX_TWEAKS):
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
            status = directx_tweaks.get_all_status()
            for tid, row in self.rows.items():
                if tid in status:
                    row.setChecked(status[tid])
        except Exception as e:
            print(f"[dx] {e}")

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

        backup_manager.create_backup("DirectX: применить всё")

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
                print(f"[dx] {tid}: {{e}}")
                fail_list.append(f"{{tid}} — {{e}}")
                continue
            if done is False:
                fail_list.append(tid)
            else:
                ok_list.append(tid)

        settings = config.load_settings()
        settings["directx_tweaks"] = selected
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
                f"{len(selected)} — DirectX твики применены.")

    def _reset_all(self):
        a = QMessageBox.question(
            self, "Сбросить?", "Отключить все DirectX твики?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        try:
            directx_tweaks.revert_all()
        except Exception as e:
            print(f"[dx reset] {e}")

        for row in self.rows.values():
            row.setChecked(False)

        settings = config.load_settings()
        settings["directx_tweaks"] = {}
        config.save_settings(settings)

        QMessageBox.information(self, "Готово", "DirectX твики отключены.")

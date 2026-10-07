"""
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
from core import service_tweaks, backup_manager, config


SVC_TWEAKS = [
    # ⚠ Hyper-V убран по просьбе пользователя. В оригинале тут стояло
    # «Отключает виртуализацию — даёт +5-15 FPS», но это враньё:
    # Hyper-V не даёт прироста FPS, а нужен для Docker, WSL,
    # Windows Sandbox и части античитов. Выигрыш бывает только
    # если Hyper-V включён по умолчанию, что бывает не у всех.
    {"id": "telemetry", "emoji": "📊", "name": "Телеметрия служб OFF",
     "short": "Отключает DiagTrack, dmwappushservice, WerSvc, PcaSvc",
     "path": r"sc config DiagTrack start= disabled",
     "default": "auto (включено)", "restart": True},
    {"id": "junk", "emoji": "🗑️", "name": "Мусорные службы OFF",
     "short": "40+ служб: Fax, Wallet, Maps, Xbox, RemoteRegistry",
     "path": r"sc config <служба> start= disabled",
     "default": "manual/auto", "restart": True},
]


APPLY_FUNC = {
    "telemetry": (service_tweaks.telemetry_off, service_tweaks.telemetry_on),
    "junk": (service_tweaks.junk_off, service_tweaks.junk_on),
}


class ServicesTab(QWidget):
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
        t = QLabel("⚙️  Отключение ненужных служб")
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

        root.addWidget(SectionTitle("Твики служб"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        for tweak in SVC_TWEAKS:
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
            status = service_tweaks.get_all_status()
            for tid, row in self.rows.items():
                if tid in status:
                    row.setChecked(status[tid])
        except Exception as e:
            print(f"[svc] {e}")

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

        backup_manager.create_backup("Службы: применить всё")

        for tid, is_on in selected.items():
            on_func, off_func = APPLY_FUNC[tid]
            try:
                if is_on:
                    on_func()
                else:
                    off_func()
            except Exception as e:
                print(f"[svc] {tid}: {e}")

        settings = config.load_settings()
        settings["service_tweaks"] = selected
        config.save_settings(settings)

        QMessageBox.information(
            self, "Готово",
            "Твики применены.\n\nТребуется ПЕРЕЗАГРУЗКА ПК."
        )

    def _reset_all(self):
        a = QMessageBox.question(
            self, "Сбросить?", "Вернуть службы к стандарту?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        try:
            service_tweaks.revert_all()
        except Exception as e:
            print(f"[svc reset] {e}")

        for row in self.rows.values():
            row.setChecked(False)

        settings = config.load_settings()
        settings["service_tweaks"] = {}
        config.save_settings(settings)

        QMessageBox.information(self, "Готово", "Службы сброшены.")

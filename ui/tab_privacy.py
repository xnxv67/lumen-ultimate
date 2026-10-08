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
from core import privacy_tweaks, backup_manager, config


PRIVACY_TWEAKS = [
    {"id": "diagtrack", "emoji": "📊", "name": "Телеметрия Windows",
     "short": "Отключает сбор данных Microsoft",
     "path": r"HKLM\SYSTEM\CurrentControlSet\Services\DiagTrack",
     "default": "2 (авто)", "restart": True},
    {"id": "copilot", "emoji": "🤖", "name": "Copilot AI OFF",
     "short": "Отключает Windows Copilot",
     "path": r"HKCU\SOFTWARE\Policies\Microsoft\Windows\WindowsCopilot",
     "default": "0 (включено)", "restart": False},
    {"id": "location", "emoji": "📍", "name": "Геолокация OFF",
     "short": "Запрещает доступ к местоположению",
     "path": r"HKLM\...\CapabilityAccessManager\ConsentStore\location",
     "default": "Allow", "restart": False},
    {"id": "ads", "emoji": "🎯", "name": "Реклама OFF",
     "short": "Отключает рекламный ID и рекомендации",
     "path": r"HKCU\...\AdvertisingInfo",
     "default": "1 (включено)", "restart": False},
    {"id": "content_delivery", "emoji": "📦", "name": "Content Delivery OFF",
     "short": "Убирает рекомендованный контент",
     "path": r"HKCU\...\ContentDeliveryManager",
     "default": "1 (включено)", "restart": False},
    {"id": "handwriting", "emoji": "✍️", "name": "Handwriting Data OFF",
     "short": "Не отправляет данные рукописного ввода",
     "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows\TabletPC",
     "default": "0 (отправляет)", "restart": False},
    {"id": "feedback", "emoji": "💬", "name": "Feedback OFF",
     "short": "Отключает запросы отзывов",
     "path": r"HKCU\Software\Microsoft\Siuf\Rules",
     "default": "1 (включено)", "restart": False},
    {"id": "activity", "emoji": "📜", "name": "Activity History OFF",
     "short": "Не сохраняет историю активности",
     "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows\System",
     "default": "1 (включено)", "restart": False},
    {"id": "wer", "emoji": "🐞", "name": "Windows Error Reporting OFF",
     "short": "Не отправляет отчёты об ошибках",
     "path": r"HKLM\SOFTWARE\Microsoft\Windows\Windows Error Reporting",
     "default": "0 (включено)", "restart": False},
]


APPLY_FUNC = {
    "diagtrack": (privacy_tweaks.diagtrack_off, privacy_tweaks.diagtrack_on),
    "copilot": (privacy_tweaks.copilot_off, privacy_tweaks.copilot_on),
    "location": (privacy_tweaks.location_off, privacy_tweaks.location_on),
    "ads": (privacy_tweaks.ads_off, privacy_tweaks.ads_on),
    "content_delivery": (privacy_tweaks.content_delivery_off, privacy_tweaks.content_delivery_on),
    "handwriting": (privacy_tweaks.handwriting_off, privacy_tweaks.handwriting_on),
    "feedback": (privacy_tweaks.feedback_off, privacy_tweaks.feedback_on),
    "activity": (privacy_tweaks.activity_off, privacy_tweaks.activity_on),
    "wer": (privacy_tweaks.wer_off, privacy_tweaks.wer_on),
}


class PrivacyTab(QWidget):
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
        t = QLabel("🔒  Приватность и телеметрия")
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

        root.addWidget(SectionTitle("Твики приватности"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        for tweak in PRIVACY_TWEAKS:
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
            status = privacy_tweaks.get_all_status()
            for tid, row in self.rows.items():
                if tid in status:
                    row.setChecked(status[tid])
        except Exception as e:
            print(f"[privacy] {e}")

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

        backup_manager.create_backup("Приватность: применить всё")

        for tid, is_on in selected.items():
            on_func, off_func = APPLY_FUNC[tid]
            try:
                if is_on:
                    on_func()
                else:
                    off_func()
            except Exception as e:
                print(f"[privacy] {tid}: {e}")

        settings = config.load_settings()
        settings["privacy_tweaks"] = selected
        config.save_settings(settings)

        QMessageBox.information(self, "Готово", "Приватность применена.")

    def _reset_all(self):
        a = QMessageBox.question(
            self, "Сбросить?", "Вернуть приватность к стандарту?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        try:
            privacy_tweaks.revert_all()
        except Exception as e:
            print(f"[privacy reset] {e}")

        for row in self.rows.values():
            row.setChecked(False)

        settings = config.load_settings()
        settings["privacy_tweaks"] = {}
        config.save_settings(settings)

        QMessageBox.information(self, "Готово", "Приватность сброшена.")

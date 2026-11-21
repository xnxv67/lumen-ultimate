"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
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
    {"id": "setting_sync", "emoji": "🔁", "name": "Синхронизация настроек OFF",
     "short": "Не переносит параметры между устройствами",
     "path": r"HKLM\...\Policies\Microsoft\Windows\SettingSync",
     "default": "0 (разрешено)", "restart": False},
    {"id": "steps_recorder", "emoji": "🖥", "name": "Запись действий OFF",
     "short": "Отключает мастер записи проблемы",
     "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows\AppCompat",
     "default": "0 (разрешено)", "restart": False},
    {"id": "mobility_center", "emoji": "📱", "name": "Центр мобильности OFF",
     "short": "Убирает панель для ноутбуков",
     "path": r"HKCU\...\Policies\MobilityCenter",
     "default": "0 (показан)", "restart": False},
    {"id": "wer", "emoji": "🐞", "name": "Windows Error Reporting OFF",
     "short": "Не отправляет отчёты об ошибках",
     "path": r"HKLM\SOFTWARE\Microsoft\Windows\Windows Error Reporting",
     "default": "0 (включено)", "restart": False},
]


# ============================================================
# СЛУЖБЫ — перенесено с отдельной вкладки
# ============================================================
# ⚠ Ни одна из этих настроек не влияет на FPS. Они убирают
# службы, которые работают в фоне: система перестаёт ими
# заниматься, но во время игры эти службы всё равно молчат.
#
# Отдельная вкладка для двух переключателей выглядела как
# отдельное направление работы. Теперь это раздел.
SERVICE_TWEAKS = [
    {"id": "telemetry", "emoji": "📊", "name": "Телеметрия служб OFF",
     "short": "Службы отправляют данные о системе",
     "restart": True},
    {"id": "junk", "emoji": "🗑️", "name": "Мусорные службы OFF",
     "short": "Службы для игр Xbox и телеметрии",
     "restart": True},
]


# ============================================================
# DEBLOAT — перенесено с отдельной вкладки
# ============================================================
DEBLOAT_CARDS = [
    ("🪟", "Windows",
     "Toast-уведомления, Spotlight, подсказки в Пуске, "
     "рекламные предложения, news feed.",
     "debloat"),
    ("🌐", "Microsoft Edge",
     "Боковая панель, Copilot, телеметрия, новости на "
     "новой вкладке, автовоспроизведение.",
     "edge"),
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
    "setting_sync": (privacy_tweaks.setting_sync_off, privacy_tweaks.setting_sync_on),
    "steps_recorder": (privacy_tweaks.steps_recorder_off, privacy_tweaks.steps_recorder_on),
    "mobility_center": (privacy_tweaks.mobility_center_off, privacy_tweaks.mobility_center_on),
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

        # ============================================================
        # СЛУЖБЫ
        # ============================================================
        # ⚠ Раньше это были две отдельные вкладки — «Службы» и
        # «Debloat». Ни одна из настроек в них не влияет на FPS:
        # они отключают то, что работает в фоне, а не то, что
        # занимает процессор во время игры.
        #
        # Три вкладки про одно и то же в меню выглядели как три
        # разных направления работы. Теперь это одна вкладка с
        # разделами, и честная подпись сверху: про скорость здесь
        # ничего нет.
        root.addWidget(SectionTitle("Отключаемые службы"))

        svc_scroll = QScrollArea()
        svc_scroll.setWidgetResizable(True)
        svc_scroll.setMaximumHeight(260)
        svc_scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; } "
            "QScrollArea > QWidget > QWidget { background: transparent; }")

        svc_box = QWidget()
        svc_box.setStyleSheet("background: transparent;")
        svc_lay = QVBoxLayout(svc_box)
        svc_lay.setContentsMargins(0, 0, 0, 0)
        svc_lay.setSpacing(4)

        self._svc_rows = {}
        for tweak in SERVICE_TWEAKS:
            row = TweakRow(
                tweak_id=tweak["id"],
                emoji=tweak["emoji"],
                name=tweak["name"],
                short=tweak["short"],
                tooltip_text=build_tooltip(tweak),
                on_toggle=self._on_svc_toggle,
            )
            self._svc_rows[tweak["id"]] = row
            svc_lay.addWidget(row)

        svc_lay.addStretch()
        svc_scroll.setWidget(svc_box)
        root.addWidget(svc_scroll)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        btn_save = PrimaryButton("Применить всё")
        btn_save.clicked.connect(self._apply_and_save)
        bottom.addWidget(btn_save, 1)
        btn_reset = LineButton("Сбросить")
        btn_reset.clicked.connect(self._reset_all)
        bottom.addWidget(btn_reset)
        root.addLayout(bottom)

        # ============================================================
        # DEBLOAT
        # ============================================================
        # Третья бывшая отдельная вкладка. Осталась здесь, потому
        # что логика та же: убрать то, что Microsoft ставит по
        # умолчанию и что никто не просил.
        root.addWidget(SectionTitle("Debloat — убрать лишнее от Microsoft"))

        deb = QHBoxLayout()
        deb.setSpacing(8)
        for emoji, title, desc, mod in DEBLOAT_CARDS:
            card = QFrame()
            card.setStyleSheet(f"""
                QFrame {{
                    background-color: rgba(99, 102, 241, 0.05);
                    border: 1px solid rgba(99, 102, 241, 0.16);
                    border-radius: {theme.RADIUS}px;
                }}
            """)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 10, 14, 10)
            cl.setSpacing(6)

            t = QLabel(f"{emoji}  {title}")
            t.setStyleSheet(
                f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; "
                f"font-weight: 600; background: transparent;")
            cl.addWidget(t)

            d = QLabel(desc)
            d.setWordWrap(True)
            d.setStyleSheet(
                f"color: {theme.TEXT_MUTED}; "
                f"font-size: {theme.FONT_SMALL}px; "
                f"background: transparent;")
            cl.addWidget(d)

            b = QHBoxLayout()
            b.setSpacing(6)
            b_on = PrimaryButton("Убрать")
            b_on.clicked.connect(lambda _=None, m=mod: self._deblo(m, True))
            b_off = LineButton("Вернуть")
            b_off.clicked.connect(lambda _=None, m=mod: self._deblo(m, False))
            b.addWidget(b_on)
            b.addWidget(b_off)
            b.addStretch()
            cl.addLayout(b)

            deb.addWidget(card, 1)

        root.addLayout(deb)

    def _load_status(self):
        try:
            status = privacy_tweaks.get_all_status()
            for tid, row in self.rows.items():
                if tid in status:
                    row.setChecked(status[tid])
        except Exception as e:
            print(f"[privacy] {e}")

        # ⚠ Статус служб читается отдельно: раньше за это
        # отвечала отдельная вкладка, теперь она внутри этой.
        try:
            from core import service_tweaks as _st
            svc_status = _st.get_all_status()
            for tid, row in getattr(self, "_svc_rows", {}).items():
                if tid in svc_status:
                    row.setChecked(svc_status[tid])
        except Exception as e:
            print(f"[privacy] службы: {e}")

    def _on_svc_toggle(self, tid, state):
        """Переключатель службы."""
        try:
            from core import service_tweaks as _st
            if state:
                _st.apply_all()
            else:
                _st.revert_all()
        except Exception as e:
            print(f"[privacy] службы {tid}: {e}")

    def _deblo(self, module: str, remove: bool):
        """
        Debloat. apply или revert модуля.

        ⚠ Раньше это были две кнопки на отдельной вкладке.
        Здесь то же самое, но в одном месте с остальными
        настройками приватности — потому что задача одна:
        убрать то, что Microsoft поставил без спроса.
        """
        try:
            import importlib
            if module == "debloat":
                mod = importlib.import_module("core.debloat")
            elif module == "edge":
                mod = importlib.import_module("core.edge_tweaks")
            else:
                return

            fn = getattr(mod, "apply_all" if remove else "revert_all", None)
            if fn is None:
                QMessageBox.warning(self, "Ошибка",
                                    f"В модуле {module} нет функции "
                                    f"для этого действия.")
                return

            fn()
            QMessageBox.information(
                self, "Готово",
                ("Убрано." if remove else "Возвращено как было.")
                + "\n\nЧасть изменений применяется после перезагрузки.")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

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

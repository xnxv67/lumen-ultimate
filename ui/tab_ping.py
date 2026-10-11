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
from core import network_tweaks, backup_manager, config
from .task_runner import run_task


NET_TWEAKS = [
    {"id": "nagle_off", "emoji": "🚀", "name": "Отключить алгоритм Нагла",
     "short": "TCPNoDelay=1, TcpAckFrequency=1 — быстрая отправка пакетов",
     "path": r"HKLM\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
     "default": "TCPNoDelay=0, TcpAckFrequency=2", "restart": True},
    {"id": "bufferbloat_off", "emoji": "📉", "name": "Anti-BufferBloat",
     "short": "autotuninglevel=disabled — меньше буферизации",
     "path": "netsh int tcp set global autotuninglevel=disabled",
     "default": "normal", "restart": False},
    {"id": "maxconn", "emoji": "🔗", "name": "Больше соединений",
     "short": "MaxConnectionsPerServer = 16 — быстрее загрузка",
     "path": r"HKCU\...\Internet Settings\MaxConnectionsPerServer",
     "default": "2", "restart": False},
]


APPLY_FUNC = {
    "nagle_off": (network_tweaks.nagle_off, network_tweaks.nagle_on),
    "bufferbloat_off": (network_tweaks.bufferbloat_off, network_tweaks.bufferbloat_on),
    "maxconn": (network_tweaks.maxconn_on, network_tweaks.maxconn_off),
}

# Подписи для прогресса — берём из списка твиков, чтобы не расходились
PING_LABELS = {t["id"]: t["name"] for t in NET_TWEAKS}


class PingTab(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = {}
        self._loaded = False
        TweakRow.clear_instances()
        self._init_ui()
        # ⚠ Раньше здесь стоял вызов self._load_status().
        #
        # Он запускает netsh — это процесс, 0,7 секунды. Вкладка
        # создаётся при первом переходе на неё, то есть уже
        # после появления окна, но переход всё равно подвисал
        # на секунду. При обходе всех вкладок это давало лишние
        # 0,7 секунды.
        #
        # Теперь состояние читается при первом показе, то есть
        # когда человек уже смотрит на вкладку.

    def showEvent(self, event):
        """Читает состояние только когда вкладку открыли."""
        super().showEvent(event)
        if not self._loaded:
            self._loaded = True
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
        t = QLabel("📡  Сетевые твики для низкого пинга")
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

        root.addWidget(SectionTitle("Сетевые твики"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        for tweak in NET_TWEAKS:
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
            status = network_tweaks.get_all_status()
            for tid, row in self.rows.items():
                if tid in status:
                    row.setChecked(status[tid])
        except Exception as e:
            print(f"[ping] {e}")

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

        def work(progress_cb):
            backup_manager.create_backup("PING: применить всё")

            items = list(selected.items())
            total = len(items)
            done = []

            for i, (tid, is_on) in enumerate(items):
                if progress_cb:
                    progress_cb(PING_LABELS.get(tid, tid), i, total)
                on_func, off_func = APPLY_FUNC[tid]
                try:
                    if is_on:
                        on_func()
                    else:
                        off_func()
                    done.append(tid)
                except Exception as e:
                    print(f"[ping] {tid}: {e}")

            settings = config.load_settings()
            settings["network_tweaks"] = selected
            config.save_settings(settings)
            return done

        def finished(applied):
            QMessageBox.information(
                self, "Готово",
                f"Применено твиков: {len(applied)}")

        # В потоке — иначе окно зависает на 15-30 секунд
        run_task(self, work, "Применяю настройки сети...",
                 progress_cb=True, on_done=finished)

    def _reset_all(self):
        a = QMessageBox.question(
            self, "Сбросить?", "Вернуть сеть к стандарту?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        try:
            network_tweaks.revert_all()
        except Exception as e:
            print(f"[ping reset] {e}")

        for row in self.rows.values():
            row.setChecked(False)

        settings = config.load_settings()
        settings["network_tweaks"] = {}
        config.save_settings(settings)

        QMessageBox.information(self, "Готово", "Сеть сброшена.")

"""
ui/tab_home.py  🌟 ULTIMATE
Домашний экран — то, что видит человек при запуске.

Всё самое важное на одном экране:
  • одна большая кнопка «Оптимизировать»
  • что именно она сделает (можно посмотреть заранее)
  • как откатить
  • текущее состояние системы

Для продвинутых — ссылка на детальные настройки.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QMessageBox, QProgressDialog, QApplication
)
from PyQt6.QtCore import Qt, QThread, QObject, pyqtSignal

from . import theme
from .widgets import Card, PrimaryButton, LineButton

from core import safe_master, reg, health


class _Worker(QObject):
    """Применение в фоне, чтобы окно не зависло."""

    progress = pyqtSignal(str, int, int)
    finished = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def run(self):
        try:
            def cb(name, i, total):
                self.progress.emit(name, i, total)
            self.finished.emit(safe_master.apply(progress_callback=cb))
        except Exception as e:
            self.failed.emit(str(e))


class HomeTab(QWidget):
    def __init__(self):
        super().__init__()
        self._busy = False
        self._init_ui()
        self._refresh_health()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        root.addWidget(self._build_title())
        root.addWidget(self._build_button())
        root.addWidget(self._build_legend())
        root.addWidget(self._build_health())
        root.addWidget(self._build_links())
        root.addStretch()

    # ---- заголовок ----
    def _build_title(self) -> QWidget:
        v = QVBoxLayout()
        v.setSpacing(2)

        t = QLabel("Lumen Ultimate")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 26px;
            font-weight: 800;
            background: transparent;
        """)
        v.addWidget(t)

        d = QLabel("Оптимизация Windows и видеокарты — одной кнопкой")
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 13px;
            background: transparent;
        """)
        v.addWidget(d)

        box = QWidget()
        box.setLayout(v)
        return box

    # ---- главная кнопка ----
    def _build_button(self) -> QWidget:
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(22, 20, 22, 20)
        v.setSpacing(12)

        t = QLabel("Готово к оптимизации")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 15px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(t)

        d = QLabel(
            "Нажми кнопку — Lumen применит только безопасные настройки. "
            "То, что может испортить сеть или систему, не трогается. "
            "Перед изменением создаётся точка отката."
        )
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 12px;
            background: transparent;
        """)
        v.addWidget(d)

        row = QHBoxLayout()
        row.setSpacing(10)

        self.btn_go = PrimaryButton("⚡  Оптимизировать")
        self.btn_go.setMinimumHeight(54)
        self.btn_go.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #8b5cf6, stop:1 #6366f1);
                color: white;
                border: none;
                border-radius: 12px;
                padding: 14px 32px;
                font-size: 17px;
                font-weight: 800;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #a78bfa, stop:1 #7c7ff5);
            }}
            QPushButton:disabled {{
                background: #3a3550;
                color: #7d75a0;
            }}
        """)
        self.btn_go.clicked.connect(self._apply)
        row.addWidget(self.btn_go)

        btn_what = LineButton("Что будет сделано?")
        btn_what.setMinimumHeight(54)
        btn_what.clicked.connect(self._show_plan)
        row.addWidget(btn_what)

        # Откат живёт здесь же — раньше он был спрятан в топбаре
        # рядом с двумя другими кнопками, и его легко было потерять.
        btn_revert = LineButton("⟲  Откатить всё", danger=True)
        btn_revert.setMinimumHeight(54)
        btn_revert.clicked.connect(self._revert)
        row.addWidget(btn_revert)

        row.addStretch()
        v.addLayout(row)

        # предупреждение про права
        if not safe_master.is_admin():
            warn = QLabel(
                "⚠ Запусти от имени администратора — иначе часть "
                "настроек не применится"
            )
            warn.setWordWrap(True)
            warn.setStyleSheet(f"""
                color: {theme.WARNING};
                font-size: 12px;
                font-weight: 600;
                background: transparent;
            """)
            v.addWidget(warn)

        return card

    # ---- легенда: что где меняется ----
    def _build_legend(self) -> QWidget:
        """
        Главный источник путаницы: человек не понимает, где твики,
        где настройки Windows, а где BIOS. Вот прямое объяснение.
        """
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(22, 16, 22, 16)
        v.setSpacing(10)

        t = QLabel("Что где меняется")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 14px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(t)

        items = [
            ("⚡", "Простые настройки",
             "Windows + видеокарта. Переключатели: включил — работает.",
             "#4ade80"),
            ("🎛", "Профили NVIDIA",
             "Только видеокарта. Ползунки и пресеты для драйвера.",
             "#4ade80"),
            ("⚙", "Твики Windows",
             "Реестр и службы Windows. Их применяет кнопка выше.",
             "#a78bfa"),
            ("🛠", "Система",
             "Утилиты: очистка, автозагрузка, диагностика. Настройки не меняют.",
             "#fbbf24"),
            ("🌟", "Ядро, BIOS, Игры",
             "Ядро 0 — настройка Windows. BIOS — инструкция, "
             "сам BIOS меняется при перезагрузке. Игры — профили.",
             "#a78bfa"),
            ("⚠", "Опасные твики",
             "Ломают VPN и обход блокировок. Не трогай без причины.",
             "#ef4444"),
        ]

        for icon, name, desc, color in items:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(10)

            ic = QLabel(icon)
            ic.setFixedWidth(24)
            ic.setStyleSheet("font-size: 15px; background: transparent;")
            h.addWidget(ic)

            nm = QLabel(name)
            nm.setFixedWidth(150)
            nm.setStyleSheet(f"""
                color: {color};
                font-size: 12px;
                font-weight: 700;
                background: transparent;
            """)
            h.addWidget(nm)

            ds = QLabel(desc)
            ds.setWordWrap(True)
            ds.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 11px;
                background: transparent;
            """)
            h.addWidget(ds, 1)

            v.addWidget(row)

        return card

    # ---- состояние системы ----
    def _build_health(self) -> QWidget:
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(22, 16, 22, 16)
        v.setSpacing(10)

        t = QLabel("Система")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 14px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(t)

        grid = QVBoxLayout()
        grid.setSpacing(6)
        self._health_rows = {}
        for zone_id, label in (
            ("bypass", "Обход блокировок"),
            ("network", "Сеть"),
            ("gpu", "Видеокарта"),
            ("privacy", "Приватность"),
            ("tweaks", "Твики"),
        ):
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(10)

            name = QLabel(label)
            name.setStyleSheet(f"""
                color: {theme.TEXT_DIM};
                font-size: 12px;
                background: transparent;
            """)
            h.addWidget(name)

            h.addStretch()

            val = QLabel("—")
            val.setStyleSheet(f"""
                color: {theme.TEXT};
                font-size: 12px;
                font-weight: 600;
                background: transparent;
            """)
            h.addWidget(val)
            self._health_rows[zone_id] = val

            grid.addWidget(row)

        v.addLayout(grid)
        return card

    # ---- ссылки на детальные разделы ----
    def _build_links(self) -> QWidget:
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(22, 16, 22, 16)
        v.setSpacing(10)

        t = QLabel("Если хочешь настроить вручную")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 14px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(t)

        d = QLabel(
            "Базовые настройки подобраны автоматически. "
            "Ручные разделы — для тех, кто знает что делает."
        )
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 12px;
            background: transparent;
        """)
        v.addWidget(d)

        row = QHBoxLayout()
        row.setSpacing(8)

        for text, tab_idx in (
            ("⚡ Простые настройки", 21),
            ("🎛 Профили NVIDIA", 20),
            ("⚙ Мастер (все твики)", 14),
        ):
            btn = LineButton(text)
            btn.setMinimumHeight(38)
            btn.clicked.connect(lambda _, i=tab_idx: self._go(i))
            row.addWidget(btn)

        row.addStretch()
        v.addLayout(row)

        return card

    def _go(self, index: int):
        try:
            from .main_window import MainWindow  # noqa
        except Exception:
            pass
        parent = self.window()
        if hasattr(parent, "_switch_tab"):
            parent._switch_tab(index)

    # ============================================================
    # ДЕЙСТВИЯ
    # ============================================================
    def _revert(self):
        """Полный откат — снимает всё, включая ручные твики."""
        reply = QMessageBox.question(
            self, "Откатить все настройки?",
            "Будут выключены ВСЕ твики Lumen — и автоматические, "
            "и те, что ты включал вручную.\n\n"
            "Windows вернётся в состояние до Lumen.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        from .master_dialog import MasterDialog
        d = MasterDialog(mode="revert", parent=self)
        d.exec()
        self._refresh_health()

    def _show_plan(self):
        p = safe_master.plan()
        lines = [safe_master.risk_summary(), ""]
        for s in p["steps"]:
            lines.append(f"  • {s['title']}")
        lines.append("")
        lines.append(f"Не трогаем: {p['blocked_count']} потенциально "
                     "опасных настроек (сеть, VPN, видеокарта).")

        QMessageBox.information(self, "Что будет сделано",
                                "\n".join(lines))

    def _apply(self):
        if self._busy:
            return

        reply = QMessageBox.question(
            self, "Оптимизировать систему?",
            safe_master.risk_summary() + "\n\n"
            "Создам точку отката перед изменениями.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._busy = True
        self.btn_go.setEnabled(False)
        self.btn_go.setText("Оптимизирую...")

        prog = QProgressDialog("Подготовка...", "Отмена", 0, 100, self)
        prog.setWindowTitle("Lumen Ultimate")
        prog.setWindowModality(Qt.WindowModality.ApplicationModal)
        prog.setMinimumDuration(0)
        prog.setAutoClose(False)
        prog.setAutoReset(False)
        prog.setMinimumWidth(380)

        worker = _Worker()
        thread = QThread(self)
        worker.moveToThread(thread)

        def on_progress(name, i, total):
            t = max(1, total)
            prog.setValue(int((i / t) * 100))
            prog.setLabelText(name)

        def on_done(result):
            prog.setValue(100)
            prog.close()
            thread.quit()
            self._busy = False
            self.btn_go.setEnabled(True)
            self.btn_go.setText("⚡  Оптимизировать")
            self._refresh_health()

            ok = len(result.get("ok", []))
            errs = result.get("errors", [])
            msg = f"Готово.\n\nВыполнено: {ok}"
            if errs:
                msg += f"\nОшибок: {len(errs)}"
            if not safe_master.is_admin():
                msg += "\n\nЧасть настроек не применилась — нет прав."
            msg += "\n\nВсё можно отменить кнопкой «Откатить всё»."
            QMessageBox.information(self, "Оптимизация завершена", msg)

        def on_failed(err):
            prog.close()
            thread.quit()
            self._busy = False
            self.btn_go.setEnabled(True)
            self.btn_go.setText("⚡  Оптимизировать")
            QMessageBox.warning(self, "Ошибка", err)

        worker.progress.connect(on_progress)
        worker.finished.connect(on_done)
        worker.failed.connect(on_failed)
        thread.started.connect(worker.run)
        thread.finished.connect(worker.deleteLater)

        self._thread = thread
        self._worker = worker
        thread.start()

    def _refresh_health(self):
        try:
            zones = health.get_all()
        except Exception as e:
            print(f"[home] health: {e}")
            return

        # get_all() возвращает список зон
        if isinstance(zones, list):
            zones = {z.get("id"): z for z in zones if isinstance(z, dict)}

        for zone_id, val in self._health_rows.items():
            z = zones.get(zone_id)
            if not z:
                continue
            icon = {"good": "✅", "warn": "⚠️", "bad": "❌",
                    "off": "○"}.get(z.get("status"), "•")
            val.setText(f"{icon} {z.get('detail', '')}")

    def refresh(self):
        self._refresh_health()
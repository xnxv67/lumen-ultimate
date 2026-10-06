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
import threading

from . import theme
from .widgets import Card, PrimaryButton, LineButton

from core import safe_master, reg, health


class _Worker(QObject):
    """Применение в фоне, чтобы окно не зависло."""

    progress = pyqtSignal(str, int, int)
    finished = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._cancel = False

    def cancel(self):
        """Просит остановиться. Проверяется между модулями."""
        self._cancel = True

    def run(self):
        try:
            def cb(name, i, total):
                self.progress.emit(name, i, total)
            result = safe_master.apply(progress_callback=cb,
                                       cancel_check=lambda: self._cancel)
            self.finished.emit(result)
        except Exception as e:
            self.failed.emit(str(e))


class HomeTab(QWidget):
    def __init__(self):
        super().__init__()
        self._busy = False
        self._win_card = None
        self._worker = None
        self._prog = None
        self._health_thread = None
        self._init_ui()
        self._refresh_health()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        root.addWidget(self._build_title())
        root.addWidget(self._build_three())
        root.addWidget(self._build_footer_bar())
        root.addWidget(self._build_legend())
        root.addWidget(self._build_health())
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
    def _build_footer_bar(self) -> QWidget:
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)

        btn_what = LineButton("ℹ  Что сделает кнопка Windows?")
        btn_what.setMinimumHeight(42)
        btn_what.clicked.connect(self._show_plan)
        h.addWidget(btn_what)

        btn_revert = LineButton("⟲  Откатить всё", danger=True)
        btn_revert.setMinimumHeight(42)
        btn_revert.setToolTip("Выключит все твики — и автоматические, "
                              "и включённые вручную")
        btn_revert.clicked.connect(self._revert)
        h.addWidget(btn_revert)

        h.addStretch()

        if not safe_master.is_admin():
            warn = QLabel("⚠ Нет прав администратора — настройки не применятся")
            warn.setStyleSheet(f"""
                color: {theme.WARNING};
                font-size: 12px;
                font-weight: 700;
                background: transparent;
            """)
            h.addWidget(warn)

        return box

    # ---- три кнопки: Windows / видеокарта / BIOS ----
    def _build_three(self) -> QWidget:
        """
        Три независимых действия вместо одной кнопки.

        Раньше была одна кнопка, которая делала только уборку Windows,
        а всё остальное пряталось в разделах — отсюда вопрос
        «а что она включает».
        """
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(12)

        self._win_card = None

        # --- 1. Windows (сразу применяется) ---
        w1 = self._action_card(
            "⚡", "Оптимизировать Windows",
            "Убирает лишнее: Game Bar, телеметрию, рекламу, "
            "фоновые службы",
            "#8b5cf6", self._apply, "Кнопка делает это сразу",
        )
        self._win_card = w1
        h.addWidget(w1, 1)

        # --- 2. Видеокарта (переход в раздел) ---
        w2 = self._action_card(
            "🎛", "Настроить видеокарту",
            "Low Latency, HAGS, сглаживание, потолок FPS. "
            "5 пресетов и ползунки",
            "#4ade80", lambda: self._go(20), "Открывает раздел",
        )
        h.addWidget(w2, 1)

        # --- 3. Разгон (BIOS) ---
        w3 = self._action_card(
            "🧬", "Разогнать (BIOS)",
            "Частота памяти EXPO/XMP. Даёт самый большой прирост FPS. "
            "Нужна перезагрузка",
            "#a78bfa", lambda: self._bios_help(), "Инструкция",
        )
        h.addWidget(w3, 1)

        return box

    def _action_card(self, icon, title, desc, color, action,
                     badge) -> QFrame:
        """Кликабельная карточка-действие."""
        card = Card()
        card.setCursor(Qt.CursorShape.PointingHandCursor)

        v = QVBoxLayout(card)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(8)

        ic = QLabel(icon)
        ic.setStyleSheet("font-size: 28px; background: transparent;")
        v.addWidget(ic)

        t = QLabel(title)
        t.setWordWrap(True)
        t.setStyleSheet(f"""
            color: {color};
            font-size: 15px;
            font-weight: 800;
            background: transparent;
        """)
        v.addWidget(t)

        d = QLabel(desc)
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(d)

        v.addStretch()

        b = QLabel(badge)
        b.setStyleSheet(f"""
            color: {color};
            font-size: 11px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(b)

        # вся карточка кликабельна
        for target in (card, ic, t, d, b):
            try:
                target.mousePressEvent = lambda e, fn=action: fn()
            except Exception:
                pass

        return card

    def _bios_help(self):
        """Открыть инструкцию по BIOS."""
        from core import bios_tweaks as bios
        from core import shell
        try:
            path = bios.save_guide()
            reply = QMessageBox.question(
                self, "Разгон через BIOS",
                "Это настройка BIOS, а не Windows.\n"
                "Такую настройку нельзя менять из программы — "
                "нужно перезагрузиться и зайти в BIOS.\n\n"
                f"Где искать: {bios._board_menu_hint()['how']}\n\n"
                f"Инструкция сохранена:\n{path}\n\n"
                "Открыть папку?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes
            )
            if reply == QMessageBox.StandardButton.Yes:
                shell.Popen(f'explorer /select,"{path}"')
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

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
        QMessageBox.information(self, "Что будет сделано",
                                safe_master.what_it_does())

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
        # раньше здесь дергалась self.btn_go — кнопки с таким именем
        # больше нет, вместо неё карточка-действие
        if self._win_card is not None:
            self._win_card.setEnabled(False)

        prog = QProgressDialog("Подготовка...", "Отмена", 0, 100, self)
        prog.setWindowTitle("Lumen Ultimate")
        prog.setWindowModality(Qt.WindowModality.ApplicationModal)
        prog.setMinimumDuration(0)
        prog.setAutoClose(False)
        prog.setAutoReset(False)
        prog.setMinimumWidth(380)

        # Раньше кнопка «Отмена» была нарисована, но ничего не делала:
        # её состояние никто не проверял. Теперь она реально останавливает.
        prog.canceled.connect(self._on_cancel_clicked)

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
            if self._win_card is not None:
                self._win_card.setEnabled(True)
            self._refresh_health()

            ok = len(result.get("ok", []))
            errs = result.get("errors", [])
            if result.get("cancelled"):
                msg = f"Остановлено.\n\nВыполнено до отмены: {ok}"
                msg += "\n\nЧто уже применено — осталось. "
                msg += "Отменить всё — кнопка «Откатить всё»."
            else:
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
            if self._win_card is not None:
                self._win_card.setEnabled(True)
            QMessageBox.warning(self, "Ошибка", err)

        worker.progress.connect(on_progress)
        worker.finished.connect(on_done)
        worker.failed.connect(on_failed)
        thread.started.connect(worker.run)
        thread.finished.connect(worker.deleteLater)

        self._thread = thread
        self._worker = worker
        self._prog = prog
        thread.start()

    def _on_cancel_clicked(self):
        """Пользователь нажал «Отмена» — просим воркер остановиться."""
        if self._worker is not None:
            self._worker.cancel()
        if self._prog is not None:
            self._prog.setLabelText("Останавливаю...")

    def _refresh_health(self):
        """
        Обновляет показатели здоровья системы.

        ⚠ health.get_all() при первом вызове занимает ~500 мс (читает
        bcdedit и netsh). Если делать это в GUI-потоке, окно зависает.
        Поэтому: первый раз — в фоне, повторные — мгновенно из кэша.
        """
        if self._health_thread and self._health_thread.is_alive():
            return

        def _worker():
            try:
                zones = health.get_all()
                if isinstance(zones, list):
                    zones = {z.get("id"): z for z in zones
                             if isinstance(z, dict)}
                # перерисовка обязана быть в главном потоке
                from PyQt6.QtCore import QTimer
                QTimer.singleShot(0, lambda: self._apply_health(zones))
            except Exception as e:
                print(f"[home] health: {e}")

        self._health_thread = threading.Thread(target=_worker, daemon=True)
        self._health_thread.start()

    def _apply_health(self, zones):
        """Вызывается в главном потоке — безопасно менять виджеты."""
        for zone_id, val in self._health_rows.items():
            z = zones.get(zone_id)
            if not z:
                continue
            icon = {"good": "✅", "warn": "⚠️", "bad": "❌",
                    "off": "○"}.get(z.get("status"), "•")
            val.setText(f"{icon} {z.get('detail', '')}")

    def refresh(self):
        self._refresh_health()
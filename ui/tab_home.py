"""
ui/tab_home.py

Главный экран: три плитки-перехода и большая кнопка оптимизации.

⚠ Кнопка «ОПТИМИЗИРОВАТЬ ПК» — это safe_master.apply(): та же
защита, что и «Применить ВСЁ» — совместимость, точка отката до
записи, blocked не обходится никак. Массовое применение без этих
защит уже уронило машину владельца (KMODE_EXCEPTION), поэтому
кнопка подтверждается диалогом и показывает честный отчёт.
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QGridLayout, QPushButton, QScrollArea, QMessageBox
)
from PyQt6.QtCore import Qt, QObject, pyqtSignal
from . import theme
from .widgets import LineButton

from core import safe_master, safety_net


# ============================================================
# Работник: применение в фоне, чтобы окно не зависло
# ============================================================
class _Worker(QObject):
    progress = pyqtSignal(str, int, int)
    finished = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        import threading
        def _do():
            try:
                def cb(name, i, total):
                    self.progress.emit(name, i, total)
                result = safe_master.apply(
                    progress_callback=cb,
                    cancel_check=lambda: self._cancel)
                self.finished.emit(result)
            except Exception as e:
                self.failed.emit(str(e))
        threading.Thread(target=_do, daemon=True).start()


class Card(QFrame):
    """Кликабельная плитка перехода."""

    def __init__(self, title: str, subtitle: str, icon_text: str, action,
                 parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(f"""
            Card {{
                background-color: {theme.BG_CARD};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
            }}
            Card:hover {{
                border: 1px solid {theme.BORDER_FOCUS};
                background-color: rgba(99, 102, 241, 0.09);
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(10)

        top = QHBoxLayout()
        icon = QLabel(icon_text)
        icon.setStyleSheet("font-size: 30px; background: transparent;")
        top.addWidget(icon)
        top.addStretch()
        layout.addLayout(top)

        t = QLabel(title)
        t.setWordWrap(True)
        t.setStyleSheet(
            f"color: {theme.TEXT}; font-size: 17px; font-weight: 800;"
            "background: transparent;")
        layout.addWidget(t)

        s = QLabel(subtitle)
        s.setWordWrap(True)
        s.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 12px;"
            "background: transparent;")
        layout.addWidget(s)
        layout.addStretch()

        for target in (self, icon, t, s):
            target.mousePressEvent = lambda e, fn=action: fn()


class HomeTab(QWidget):
    def __init__(self):
        super().__init__()
        self._busy = False
        self._worker = None
        self._init_ui()

    # ---- ссылки на детальные разделы ----
    def _go(self, index: int):
        parent = self.window()
        if hasattr(parent, "_switch_tab"):
            parent._switch_tab(index)

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            " QScrollArea > QWidget > QWidget { background: transparent; }")
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")

        root = QVBoxLayout(inner)
        root.setContentsMargins(30, 28, 30, 28)
        root.setSpacing(18)

        header = QLabel("Lumen Ultimate")
        header.setStyleSheet(
            f"color: {theme.TEXT}; font-size: 28px; font-weight: 900;"
            "background: transparent;")
        root.addWidget(header)

        sub = QLabel(
            "Оптимизация в один клик или вручную — по разделам")
        sub.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: 13px;"
            "background: transparent;")
        root.addWidget(sub)

        # ⚠ Подпись, а не «мониторинг»: только модель CPU, GPU,
        # объём RAM и версия Windows. Никаких температур и
        # «попугаев» здесь нет — их нечем честно измерить в этом
        # месте без WMI-запроса на секунду.
        self._hw_label = QLabel("")
        self._hw_label.setWordWrap(True)
        self._hw_label.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 12px;"
            "background: transparent;")
        root.addWidget(self._hw_label)

        grid_wrap = QWidget()
        grid_wrap.setStyleSheet("background: transparent;")
        grid = QGridLayout(grid_wrap)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)

        grid.addWidget(Card(
            "Оптимизация Windows", "Все твики: службы, питание, "
            "сеть — простыми переключателями", "🛠", lambda: self._go(3)), 0, 0)
        grid.addWidget(Card(
            "Твики GPU и CPU", "Панель NVIDIA, планирование, "
            "задержки", "🎛", lambda: self._go(14)), 0, 1)
        grid.addWidget(Card(
            "Задержка ввода", "Мышь, клавиатура, отклик игры", "⚡",
            lambda: self._go(15)), 0, 2)
        root.addWidget(grid_wrap)

        # ---- статус и прогресс применения ----
        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 12px;"
            "background: transparent;")
        self._status.hide()
        root.addWidget(self._status)

        btn = QPushButton("ОПТИМИЗИРОВАТЬ ПК")
        btn.setMinimumHeight(86)
        # ⚠ Кнопка раньше была величиной в пол-экрана и ни к чему
        # не подключена: клик ничего не делал. Теперь она вызывает
        # тот же защищённый путь, что и «Применить ВСЁ».
        btn.clicked.connect(self._optimize_everything)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {theme.ACCENT}, stop:1 #4f46e5);
                color: #000000;
                font-size: 21px;
                font-weight: 900;
                border: 2px solid {theme.BORDER_FOCUS};
                border-radius: {theme.RADIUS}px;
                letter-spacing: 5px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {theme.ACCENT_HOVER}, stop:1 #3399ff);
            }}
            QPushButton:pressed {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {theme.ACCENT_PRESS}, stop:1 #0055cc);
            }}
            QPushButton:disabled {{
                background: rgba(30, 30, 40, 0.7);
                color: {theme.TEXT_MUTED};
                border: 1px solid {theme.BORDER};
            }}
        """)
        self.btn_apply = btn
        root.addWidget(btn)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.btn_quick = LineButton("⚡ Простые настройки")
        self.btn_quick.setMinimumHeight(38)
        self.btn_quick.clicked.connect(lambda: self._go(16))
        row.addWidget(self.btn_quick)
        self.btn_undo = LineButton("↩️  Откатить всё")
        self.btn_undo.setMinimumHeight(38)
        # ⚠ Кнопка «Настроить всё» без «Откатить» — тупик: нажал
        # не то, стало хуже, вернуть нечем.
        self.btn_undo.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid rgba(255, 51, 102, 0.35);
                color: {theme.DANGER};
                border-radius: {theme.RADIUS}px;
                font-size: 12px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background: rgba(255, 51, 102, 0.12);
            }}
        """)
        self.btn_undo.clicked.connect(self._undo_everything)
        row.addWidget(self.btn_undo)
        root.addLayout(row)

        scroll.setWidget(inner)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self.apply_settings()

    # ============================================================
    # ЖЕЛЕЗО НА ГЛАВНОМ
    # ============================================================
    def apply_settings(self):
        """Показать или скрыть строку с железом по настройке."""
        from core import config
        show = bool(config.get_setting("show_hardware_home", True))
        self._hw_label.setVisible(show)
        if not show:
            return

        if not self._hw_label.text():
            self._hw_label.setText(self._hardware_text())

    @staticmethod
    def _hardware_text() -> str:
        parts = []
        try:
            from core import reg
            cpu = reg.get_value(
                r"HKLM\HARDWARE\DESCRIPTION\System\CentralProcessor\0",
                "ProcessorNameString", "") or ""
            if cpu:
                parts.append(str(cpu).strip())
        except Exception:
            pass
        try:
            from core import sysinfo
            gpu = (sysinfo.get_gpu_fast() or {}).get("name", "")
            if gpu:
                parts.append(str(gpu))
            ram = (sysinfo.get_ram_fast() or {}).get("total", "")
            if ram:
                parts.append(f"{ram} RAM")
            win = sysinfo.get_windows_fast() or {}
            name = win.get("name", "")
            build = win.get("build", "")
            if name:
                parts.append(f"{name} {build}".strip())
        except Exception:
            pass
        return "  ·  ".join(parts)


    # ============================================================
    # ОПТИМИЗИРОВАТЬ ПК
    # ============================================================
    def _optimize_everything(self):
        """Подтверждение, фон, честный отчёт."""
        if self._busy:
            return

        if not safe_master.is_admin():
            QMessageBox.warning(
                self, "Нужны права администратора",
                "Без них большинство настроек не применится.")
            return

        reply = QMessageBox.question(
            self, "Оптимизировать ПК?",
            "Будут применены безопасные настройки: службы, питание, "
            "сеть, планирование.\n\n"
            "Что нужно знать о границах:\n"
            "  · Lumen никому не обещает FPS: прирост зависит от "
            "железа и игры, замера до применения у меня нет.\n"
            "  · Настройки, опасные для твоего железа, будут "
            "пропущены автоматически.\n"
            "  · Перед записью создаётся точка отката — всё можно "
            "вернуть кнопкой «Откатить всё» внизу.\n\n"
            f"Что делает мастер:\n{safe_master.what_it_does()}\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._busy = True
        self.btn_apply.setEnabled(False)
        self.btn_apply.setText("ПРИМЕНЯЮ...")
        self.btn_undo.setEnabled(False)
        self._status.show()
        self._status.setText("Готовлю применение...")

        self._worker = _Worker()
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_done)
        self._worker.failed.connect(self._on_failed)
        self._worker.run()

    def _on_progress(self, name: str, i: int, total: int):
        self._status.setText(f"Модуль: {name}  ({i}/{total})")

    def _on_failed(self, err: str):
        self._busy = False
        self._worker = None
        self.btn_apply.setEnabled(True)
        self.btn_apply.setText("ОПТИМИЗИРОВАТЬ ПК")
        self.btn_undo.setEnabled(True)
        self._status.hide()
        QMessageBox.warning(self, "Ошибка применения", str(err))

    def _on_done(self, result: dict):
        self._busy = False
        self._worker = None
        self.btn_apply.setEnabled(True)
        self.btn_apply.setText("ОПТИМИЗИРОВАТЬ ПК")
        self.btn_undo.setEnabled(True)
        self._status.hide()

        # ⚠ safe_master.apply() возвращает ключи ok/errors/skipped —
        # считаем честно из них, а не из выдуманных "applied"/"failed".
        applied = (result or {}).get("ok", [])
        skipped = (result or {}).get("skipped", [])
        failed = (result or {}).get("errors", [])
        cancelled = (result or {}).get("cancelled", False)

        parts = [f"Применено: {len(applied)}"]
        if skipped:
            parts.append(f"Пропущено (не для этого железа): {len(skipped)}")
        if failed:
            parts.append(f"Не удалось: {len(failed)}")
        if cancelled:
            parts.append("Применение было прервано.")
        if not applied:
            QMessageBox.warning(self, "Применение не выполнено",
                                "\n".join(parts))
            return
        QMessageBox.information(self, "Применение завершено",
                                "\n".join(parts))

    def _fill_dashboard(self):
        # Плитки и статус обновляются сами; отдельный дашборд на
        # главном экране больше не нужен. Оставлено как точка
        # расширения — smoke-прогон вызывает её после отката.
        try:
            self.btn_apply.setEnabled(not self._busy)
        except Exception:
            pass

    # ============================================================
    # ОТКАТ ВСЕГО
    # ============================================================
    def _undo_everything(self):
        """
        Откат всех настроек Lumen.

        Показывает, что именно будет отменено и от какой даты —
        откатываться вслепую нельзя.
        """
        if self._busy:
            return

        if not safe_master.is_admin():
            QMessageBox.warning(
                self, "Нужны права администратора",
                "Без них Windows не даст вернуть настройки обратно.")
            return

        try:
            from core import backup_manager as bm
            backups = bm.list_backups()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        if not backups:
            QMessageBox.information(
                self, "Откатывать нечего",
                "Lumen ещё ничего не применял на твоём компьютере — "
                "откатывать нечего.")
            return

        # берём самый свежий: список может быть отсортирован иначе
        newest = max(backups, key=lambda b: b.get("timestamp", ""))

        reply = QMessageBox.question(
            self, "Откатить все настройки?",
            f"Верну настройки к состоянию от {newest.get('date', '?')}.\n\n"
            f"Источник: {newest.get('name', 'без названия')}\n\n"
            f"Всего сохранено точек: {len(backups)}\n\n"
            f"⚠️ Настройки, которые ты ставил сам, не затрагиваются.\n"
            f"   Вернётся только то, что применял Lumen.\n\n"
            f"Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._busy = True
        btn = self.btn_undo
        btn.setEnabled(False)
        btn.setText("↩️  Откатываю...")

        try:
            from core import backup_manager as bm
            from core import safety_net

            def do_revert():
                safe_master.revert()
                # ⚠ Возвращаем результат restore() наружу.
                # Голый `bm.restore(file)` терял кортеж (успех,
                # сообщение), и откат показывал «Готово», даже когда
                # файл точки был повреждён.
                return bm.restore(newest.get("file", ""))

            res = safety_net.apply_with_guard(
                do_revert, label="откат", enabled=False)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            res = None
        finally:
            self._busy = False
            btn.setEnabled(True)
            btn.setText("↩️  Откатить всё")

        self._fill_dashboard()

        # ⚠ Что откат отменить не может — должно быть сказано, иначе
        # человек считает систему чистой, хотя часть изменений
        # оставалась.
        _irr = (res or {}).get("irreversible") or []

        # Результат восстановления файла. do_revert возвращает
        # его через apply_with_guard, но тот про свою задачу
        # ничего не знает, поэтому берём из res, а если там
        # ничего нет — считаем файл не восстановленным.
        _fr = (res or {}).get("restore")
        if _fr is None and isinstance(_restore_box := (res or {}).get(
                "result"), tuple):
            _fr = _restore_box
        _f_ok, _f_msg = (_fr if isinstance(_fr, tuple) and len(_fr) == 2
                         else (False, "результат не получен"))

        _mods_ok = bool(res and res.get("ok"))

        if _mods_ok and _f_ok:
            msg = ("Настройки Lumen отменены.\n\n"
                   f"Восстановлено по точке: {_f_msg}")
            if _irr:
                msg += ("\n\nЧто отменить нельзя было и раньше:\n"
                        "  · " + "\n  · ".join(_irr))
            QMessageBox.information(self, "Готово", msg)
        elif _mods_ok and not _f_ok:
            # Модули откатились, а файл — нет. Этот случай раньше
            # не отличался от успеха.
            QMessageBox.warning(
                self, "Откат неполный",
                "Настройки модулей отменены, но восстановление из "
                f"точки не удалось.\n\n{_f_msg}\n\n"
                "Часть настроек могла остаться. Открой «Резервные "
                "копии» и попробуй другую точку.")
        elif res is None:
            # На пути отказа — «откат вообще не начался» — было
            # сообщение об успехе. Теперь предупреждение.
            QMessageBox.warning(
                self, "Откат не выполнен",
                "Откат не начался: до применения дело не дошло. "
                "Ничего не изменено.\n\nПопробуй ещё раз.")
        else:
            QMessageBox.warning(
                self, "Откат не выполнен",
                f"Причина: {(res or {}).get('reason', 'неизвестно')}")

    def refresh(self):
        pass

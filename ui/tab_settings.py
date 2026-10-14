"""
ui/tab_settings.py
Настройки + Telegram + Обход блокировок + Экспорт отчёта.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox, QApplication, QFileDialog
)
from PyQt6.QtCore import Qt, pyqtSignal, QUrl
from PyQt6.QtGui import QDesktopServices

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle, ToggleSwitch
from core import config, logger
from core import report as _report


TELEGRAM_URL = "https://t.me/lumen_tgk"


class SettingRow(QFrame):
    def __init__(self, emoji: str, name: str, description: str = "", parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            SettingRow {{
                background-color: rgba(139, 92, 246, 0.05);
                border: 1px solid rgba(139, 92, 246, 0.16);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        self.setMinimumHeight(60)

        h = QHBoxLayout(self)
        h.setContentsMargins(16, 10, 16, 10)
        h.setSpacing(12)

        txt = QVBoxLayout()
        txt.setSpacing(2)

        n = QLabel(f"{emoji}  {name}")
        n.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        txt.addWidget(n)

        if description:
            d = QLabel(description)
            d.setWordWrap(True)
            d.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 11px;
                background: transparent;
            """)
            txt.addWidget(d)

        h.addLayout(txt, 1)

        self._control_layout = QHBoxLayout()
        self._control_layout.setSpacing(6)
        h.addLayout(self._control_layout)

    def add_control(self, widget: QWidget):
        self._control_layout.addWidget(widget)


class SettingsTab(QWidget):
    compact_changed = pyqtSignal(bool)
    tray_changed = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self._init_ui()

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
        t = QLabel("⚙️  Настройки Lumen")
        t.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; font-weight: 600; background: transparent;")
        info_lay.addWidget(t)
        d = QLabel("Внешний вид, поведение, экспорт, поддержка")
        d.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; background: transparent;")
        info_lay.addWidget(d)
        root.addWidget(info)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        # ============================================================
        # ОБХОД БЛОКИРОВОК
        # ============================================================
        lay.addWidget(SectionTitle("🛡️ Сеть и обход блокировок"))

        bypass_card = QFrame()
        bypass_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        bypass_card.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(139, 92, 246, 0.05);
                border: 1px solid rgba(139, 92, 246, 0.16);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        bc_lay = QVBoxLayout(bypass_card)
        bc_lay.setContentsMargins(18, 14, 18, 14)
        bc_lay.setSpacing(10)

        bc_title = QLabel("🛡️  Обход блокировок")
        bc_title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 1}px;
            font-weight: 700;
            background: transparent;
        """)
        bc_lay.addWidget(bc_title)

        bc_desc = QLabel(
            "Если после оптимизации YouTube грузится медленно, Discord "
            "коннектится долго, а VPN работает нестабильно — значит "
            "какой-то твик конфликтует с Goodbye DPI / Zapret."
        )
        bc_desc.setWordWrap(True)
        bc_desc.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        bc_lay.addWidget(bc_desc)

        self.bypass_status = QLabel("Проверка...")
        self.bypass_status.setWordWrap(True)
        self.bypass_status.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
            padding: 6px 0;
        """)
        bc_lay.addWidget(self.bypass_status)

        self.btn_bypass_fix = PrimaryButton("🔧  Проверить и починить")
        self.btn_bypass_fix.setMinimumHeight(38)
        self.btn_bypass_fix.clicked.connect(self._fix_bypass)
        bc_lay.addWidget(self.btn_bypass_fix)

        lay.addWidget(bypass_card)

        # ============================================================
        # ЭКСПОРТ ОТЧЁТА
        # ============================================================
        lay.addWidget(SectionTitle("📄 Экспорт отчёта"))

        export_card = QFrame()
        export_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        export_card.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(139, 92, 246, 0.05);
                border: 1px solid rgba(139, 92, 246, 0.16);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        ec_lay = QVBoxLayout(export_card)
        ec_lay.setContentsMargins(18, 14, 18, 14)
        ec_lay.setSpacing(10)

        ec_title = QLabel("📄  Поделиться своим сетапом")
        ec_title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 1}px;
            font-weight: 700;
            background: transparent;
        """)
        ec_lay.addWidget(ec_title)

        ec_desc = QLabel(
            "Сохрани Markdown-файл со всеми применёнными твиками, "
            "профилем и системой. Удобно скинуть другу в Discord, "
            "выложить на форум или сравнить свои настройки."
        )
        ec_desc.setWordWrap(True)
        ec_desc.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        ec_lay.addWidget(ec_desc)

        btns = QHBoxLayout()
        btns.setSpacing(8)

        btn_save = PrimaryButton("💾  Сохранить .md")
        btn_save.setMinimumHeight(38)
        btn_save.clicked.connect(self._export_report)
        btns.addWidget(btn_save, 1)

        btn_copy = LineButton("📋  Скопировать")
        btn_copy.setMinimumHeight(38)
        btn_copy.clicked.connect(self._copy_report)
        btns.addWidget(btn_copy, 1)

        ec_lay.addLayout(btns)

        lay.addWidget(export_card)

        # ============================================================
        # TELEGRAM
        # ============================================================
        lay.addWidget(SectionTitle("📢 Наш Telegram"))

        tg_card = QFrame()
        tg_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        tg_card.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(34, 158, 217, 0.10);
                border: 1px solid rgba(34, 158, 217, 0.40);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        tg_lay = QVBoxLayout(tg_card)
        tg_lay.setContentsMargins(18, 14, 18, 14)
        tg_lay.setSpacing(8)

        tg_title = QLabel("🚀  Lumen — Telegram-канал")
        tg_title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 1}px;
            font-weight: 700;
            background: transparent;
        """)
        tg_lay.addWidget(tg_title)

        tg_desc = QLabel(
            "Обновления Lumen, новые твики, релизы Ultimate,\n"
            "гайды по оптимизации и поддержка от автора.\n\n"
            "Подпишись — там первым узнаёшь о новых версиях."
        )
        tg_desc.setWordWrap(True)
        tg_desc.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        tg_lay.addWidget(tg_desc)

        btn_tg = PrimaryButton("📲  Открыть канал в Telegram")
        btn_tg.setMinimumHeight(40)
        btn_tg.clicked.connect(self._open_telegram)
        tg_lay.addWidget(btn_tg)

        lay.addWidget(tg_card)

        # ============================================================
        # ВНЕШНИЙ ВИД
        # ============================================================
        lay.addWidget(SectionTitle("🎨 Внешний вид"))

        row_compact = SettingRow("📐", "Компактный режим", "Скрыть описания твиков")
        self.sw_compact = ToggleSwitch(checked=True)
        self.sw_compact.toggled.connect(self._on_compact_toggle)
        row_compact.add_control(self.sw_compact)
        lay.addWidget(row_compact)

        # ============================================================
        # ПОВЕДЕНИЕ
        # ============================================================
        lay.addWidget(SectionTitle("⚡ Поведение"))

        row_tray = SettingRow("🔔", "Сворачивать в трей",
                               "Окно прячется в трей при закрытии")
        self.sw_tray = ToggleSwitch(checked=True)
        self.sw_tray.toggled.connect(self._on_tray_toggle)
        row_tray.add_control(self.sw_tray)
        lay.addWidget(row_tray)

        row_autostart = SettingRow("🚀", "Автозапуск с Windows",
                                    "Lumen стартует при загрузке")
        self.sw_autostart = ToggleSwitch(checked=False)
        self.sw_autostart.toggled.connect(self._on_autostart_toggle)
        row_autostart.add_control(self.sw_autostart)
        lay.addWidget(row_autostart)

        # ⚠ Добавлено. core_isolation.on_game_started() existed с
        # самого начала, но тумблера не было нигде, и ключ
        # game_core_isolation читался только как False по умолчанию.
        # То есть изоляция не могла включиться ни через что —
        # ровно то, о чём сообщил пользователь («ядро 0 не
        # работает»). Модуль при этом отлаженный, с откатом и
        # проверкой доступа: он просто был недостижим.
        row_isolation = SettingRow(
            "🎯", "Изоляция ядер для игры",
            "Пока игра запущена, фоновые задачи (браузер, Discord, "
            "индексер) уводятся на другие ядра. Влияет на 1% Low. "
            "По умолчанию выключено")
        self.sw_isolation = ToggleSwitch(checked=False)
        self.sw_isolation.toggled.connect(self._on_isolation_toggle)
        row_isolation.add_control(self.sw_isolation)
        lay.addWidget(row_isolation)

        self.lbl_isolation = QLabel("")
        self.lbl_isolation.setWordWrap(True)
        self.lbl_isolation.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
            padding: 2px 0 6px 28px;
        """)
        lay.addWidget(self.lbl_isolation)

        # ============================================================
        # БЕЗОПАСНОСТЬ
        # ============================================================
        lay.addWidget(SectionTitle("🛟 Безопасность"))

        row_guard = SettingRow(
            "🛡", "Откат если стало хуже",
            "Замеряет нагрузку до и после. Если система стала тяжелее — "
            "откатывает всё сам и пишет почему")
        self.sw_guard = ToggleSwitch(checked=True)
        self.sw_guard.toggled.connect(self._on_guard_toggle)
        row_guard.add_control(self.sw_guard)
        lay.addWidget(row_guard)

        # ============================================================
        # ЛОГИ
        # ============================================================
        lay.addWidget(SectionTitle("📂 Логи и поддержка"))

        row_open = SettingRow("📂", "Открыть папку с логами",
                               "Здесь все записи о работе Lumen")
        btn_open = PrimaryButton("Открыть")
        btn_open.setMinimumHeight(32)
        btn_open.clicked.connect(self._open_logs)
        row_open.add_control(btn_open)
        lay.addWidget(row_open)

        row_copy = SettingRow("📋", "Скопировать путь к логу",
                               "Отправь файл разработчику")
        btn_copy_log = LineButton("Скопировать")
        btn_copy_log.clicked.connect(self._copy_log_path)
        row_copy.add_control(btn_copy_log)
        lay.addWidget(row_copy)

        # ============================================================
        # СБРОС
        # ============================================================
        lay.addSpacing(12)
        lay.addWidget(SectionTitle("🔄 Сброс"))

        btn_reset = LineButton("Сбросить все настройки")
        btn_reset.clicked.connect(self._reset_settings)
        lay.addWidget(btn_reset)

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        self._load_settings()

    def _load_settings(self):
        settings = config.load_settings()

        self.sw_compact.blockSignals(True)
        self.sw_compact.setChecked(settings.get("compact_mode", True))
        self.sw_compact.blockSignals(False)

        self.sw_tray.blockSignals(True)
        self.sw_tray.setChecked(settings.get("close_to_tray", True))
        self.sw_tray.blockSignals(False)

        self.sw_autostart.blockSignals(True)
        self.sw_autostart.setChecked(settings.get("autostart", False))
        self.sw_autostart.blockSignals(False)

        if hasattr(self, "sw_guard"):
            self.sw_guard.blockSignals(True)
            self.sw_guard.setChecked(settings.get("auto_rollback", True))
            self.sw_guard.blockSignals(False)

        if hasattr(self, "sw_isolation"):
            try:
                from core import game_profiles as _gp
                enabled = _gp.game_isolation_enabled()
            except Exception:
                enabled = False
            self.sw_isolation.blockSignals(True)
            self.sw_isolation.setChecked(enabled)
            self.sw_isolation.blockSignals(False)
            self._refresh_isolation_info()

        self._refresh_bypass_status()

    def _refresh_isolation_info(self):
        """
        Что изоляция сделает на этой машине.

        ⚠ Зачем: включение тумблера на двухъядерном ноутбуке
        уводило бы фоновые процессы на одно ядро и замедляло
        систему сильнее, чем до изоляции. Теперь такая машина
        сообщает об этом до включения, а тумблер блокируется.
        """
        try:
            from core import core_isolation as iso
        except Exception as e:
            self.lbl_isolation.setText(f"Модуль изоляции недоступен: {e}")
            return

        can, why = iso.can_isolate()
        plan = iso.describe_plan()
        n = plan["logical"]

        if not can:
            self.lbl_isolation.setText(f"⛔  На этом компьютере недоступно: {why}")
            self.lbl_isolation.setStyleSheet(f"""
                color: {theme.DANGER};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
                padding: 2px 0 6px 28px;
            """)
            self.sw_isolation.setEnabled(False)
            return

        self.sw_isolation.setEnabled(True)
        reserved = plan["reserved_core"]
        smt = ", SMT" if plan["has_smt"] else ""
        bg_cores = bin(plan["background_mask"]).count("1")

        # ⚠ Добавлено: показываем, СКОЛЬКО процессов будет
        # затронуто. Человек включает тумблер и должен понимать,
        # что сейчас у его браузера и Discord поменяется маска
        # ядер — это ощутимая вещь, а не галочка в списке.
        try:
            from core import core_isolation as iso
            bg = iso.find_background_processes(limit=12)
            names = []
            for pr in bg[:5]:
                names.append(pr["label"])
            who = (", ".join(names) + " и ещё"
                   if len(bg) > 5 else ", ".join(names)) or "никого"
            self.lbl_isolation.setText(
                f"На этом компьютере: {n} ядер{smt}. "
                f"Под игру заберутся ядра {reserved}, "
                f"фоновым останется {bg_cores}.\n"
                f"Пока идёт игра, уводятся: {who} ({len(bg)} процессов). "
                f"Вне игры изоляция выключена.")
        except Exception as e:
            self.lbl_isolation.setText(
                f"На этом компьютере: {n} ядер{smt}. "
                f"Под игру заберутся ядра {reserved}, "
                f"фоновым останется {bg_cores}.")
        self.lbl_isolation.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
            padding: 2px 0 6px 28px;
        """)

    # ============================================================
    # ОБХОД БЛОКИРОВОК
    # ============================================================
    def _refresh_bypass_status(self):
        try:
            from core import bypass_guard
            broken = [i for i in bypass_guard.get_all_status() if i["broken"]]

            if not broken:
                self.bypass_status.setText("✅  Конфликтов нет — обход блокировок работает корректно")
                self.bypass_status.setStyleSheet(f"""
                    color: #4caf50;
                    font-size: {theme.FONT_SMALL}px;
                    background: transparent;
                    padding: 6px 0;
                """)
                self.btn_bypass_fix.setText("🔍  Проверить ещё раз")
            else:
                lines = [f"⚠  Найдено конфликтов: {len(broken)}"]
                for b in broken[:5]:
                    lines.append(f"     • {b['label']}")
                if len(broken) > 5:
                    lines.append(f"     • ... и ещё {len(broken) - 5}")
                self.bypass_status.setText("\n".join(lines))
                self.bypass_status.setStyleSheet(f"""
                    color: #ff6b6b;
                    font-size: {theme.FONT_SMALL}px;
                    background: transparent;
                    padding: 6px 0;
                """)
                self.btn_bypass_fix.setText("🔧  Починить сейчас")
        except Exception as e:
            self.bypass_status.setText(f"Ошибка проверки: {e}")
            self.bypass_status.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            """)

    def _fix_bypass(self):
        try:
            from core import bypass_guard

            if not bypass_guard.has_conflicts():
                QMessageBox.information(
                    self, "Всё ок",
                    "Конфликтов с обходом блокировок не найдено.\n\n"
                    "Если YouTube/Discord всё ещё работают плохо — "
                    "проблема не в твиках Lumen."
                )
                return

            fixed = bypass_guard.restore_all()
            self._refresh_bypass_status()

            if fixed:
                QMessageBox.information(
                    self, "Готово",
                    f"Починено пунктов: {len(fixed)}\n\n"
                    "Перезапусти браузер и Discord — обход заработает корректно."
                )
            else:
                QMessageBox.information(self, "Готово", "Всё и так в порядке.")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    # ============================================================
    # ЭКСПОРТ ОТЧЁТА
    # ============================================================
    def _export_report(self):
        try:
            default_name = _report.default_filename()
            path, _ = QFileDialog.getSaveFileName(
                self,
                "Сохранить отчёт",
                default_name,
                "Markdown (*.md);;Текстовый файл (*.txt)"
            )
            if not path:
                return

            _report.save_to_file(path)
            QMessageBox.information(
                self, "Отчёт сохранён",
                f"Файл:\n\n{path}\n\n"
                "Можешь скинуть в Discord или на форум."
            )
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _copy_report(self):
        try:
            text = _report.get_text()
            QApplication.clipboard().setText(text)
            QMessageBox.information(
                self, "Скопировано",
                f"Отчёт скопирован в буфер обмена.\n\n"
                f"Размер: {len(text)} символов."
            )
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    # ============================================================
    # TELEGRAM
    # ============================================================
    def _open_telegram(self):
        try:
            tg_app_url = QUrl("tg://resolve?domain=lumen_tgk")
            if QDesktopServices.openUrl(tg_app_url):
                return
            QDesktopServices.openUrl(QUrl(TELEGRAM_URL))
        except Exception:
            try:
                QDesktopServices.openUrl(QUrl(TELEGRAM_URL))
            except Exception as e:
                QMessageBox.warning(self, "Ошибка", str(e))

    def _open_logs(self):
        try:
            logger.open_logs_folder()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _copy_log_path(self):
        try:
            path = str(logger.get_current_log_path())
            QApplication.clipboard().setText(path)
            QMessageBox.information(
                self, "Скопировано",
                f"Путь к логу:\n\n{path}\n\n"
                "Отправь файл разработчику в Telegram."
            )
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _on_compact_toggle(self, state: bool):
        settings = config.load_settings()
        settings["compact_mode"] = state
        config.save_settings(settings)
        self.compact_changed.emit(state)

    def _on_tray_toggle(self, state: bool):
        settings = config.load_settings()
        settings["close_to_tray"] = state
        config.save_settings(settings)

    def _on_guard_toggle(self, state: bool):
        settings = config.load_settings()
        settings["auto_rollback"] = state
        config.save_settings(settings)
        self.tray_changed.emit(state)

    def _on_isolation_toggle(self, state: bool):
        """
        Включение/выключение изоляции ядер.

        ⚠ Раньше обработчика не было вообще: ключ
        game_core_isolation читался только по умолчанию как False.
        Теперь состояние сохраняется, и монитор игровых профилей
        начинает его видеть.

        Если изоляция уже активна (пользователь выключил тумблер
        во время игры) — сразу снимаем её, иначе ядра останутся
        уведёнными до перезагрузки.
        """
        from core import game_profiles as _gp
        from core import core_isolation as iso

        _gp.set_game_isolation(bool(state))

        if not state:
            try:
                if iso.is_isolated():
                    res = iso.release()
                    print(f"[settings] {res['msg']}")
            except Exception as e:
                print(f"[settings] снятие изоляции: {e}")

        self._refresh_isolation_info()

        if state:
            can, why = iso.can_isolate()
            if not can:
                self.sw_isolation.blockSignals(True)
                self.sw_isolation.setChecked(False)
                self.sw_isolation.blockSignals(False)
                _gp.set_game_isolation(False)
                QMessageBox.warning(self, "Недоступно", why)

    def _on_autostart_toggle(self, state: bool):
        settings = config.load_settings()
        settings["autostart"] = state
        config.save_settings(settings)
        try:
            from core import autostart
            if state:
                autostart.enable()
            else:
                autostart.disable()
        except Exception as e:
            logger.log_error(f"autostart: {e}", e)

    def _reset_settings(self):
        a = QMessageBox.question(
            self, "Сбросить настройки?",
            "Все настройки вернутся к стандартным.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        settings = config.load_settings()
        keep = {k: v for k, v in settings.items() if k == "hotkey"}
        config.save_settings(keep)

        self._load_settings()
        QMessageBox.information(self, "Готово", "Настройки сброшены.")
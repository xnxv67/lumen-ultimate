"""
ui/tab_settings.py
Настройки + Telegram + Обход блокировок + Экспорт отчёта.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox, QApplication, QFileDialog,
    QInputDialog, QLineEdit
)
from PyQt6.QtCore import Qt, pyqtSignal, QUrl
from PyQt6.QtGui import QDesktopServices

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle, ToggleSwitch
from core import config, logger, licensing
from core import report as _report


TELEGRAM_URL = "https://t.me/lumen_tgk"


class SettingRow(QFrame):
    def __init__(self, emoji: str, name: str, description: str = "", parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"""
            SettingRow {{
                background-color: rgba(99, 102, 241, 0.05);
                border: 1px solid rgba(99, 102, 241, 0.16);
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
    # ⚠ Сигналы, а не прямая правка главного окна: вкладка не знает
    # о MainWindow и не должна импортировать его. Окно само решает,
    # что перечитать из настроек.
    appearance_changed = pyqtSignal()
    advanced_changed = pyqtSignal(bool)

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
        # ⚠ Вся карточка удалена по просьбе: заголовок «Сеть и
        # обход блокировок», плашка статуса и кнопка
        # «Проверить и починить».
        #
        # Она висела в настройках постоянно и говорила
        # «⚠ Найдено конфликтов: N» со списком (ECN, IPv6,
        # TCP Timestamps…). Но «конфликт» тут означал лишь
        # «значение недефолтное», а эти твики человек включает
        # сам, в «Опасных настройках», и осознанно. Со стороны
        # это читалось как «программа ругается на меня за мою же
        # настройку».
        #
        # Твики остались. Обход блокировок (Goodbye DPI, Zapret)
        # не тронут — он работает сам по себе.

        # ============================================================
        # ЭКСПОРТ ОТЧЁТА
        # ============================================================
        lay.addWidget(SectionTitle("📄 Экспорт отчёта"))

        export_card = QFrame()
        export_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        export_card.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(99, 102, 241, 0.05);
                border: 1px solid rgba(99, 102, 241, 0.16);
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

        # ⚠ «Слабый ПК» — не косметика. Здесь выключаются анимации
        # переходов вкладок и фона: на встроенной графике именно они
        # дают заметные подвисания при переключении разделов.
        row_low = SettingRow(
            "🪶", "Режим слабого ПК",
            "Выключает анимации переходов. Полезно на встроенной "
            "графике и старых ноутбуках")
        self.sw_low_end = ToggleSwitch(checked=False)
        self.sw_low_end.toggled.connect(self._on_low_end_toggle)
        row_low.add_control(self.sw_low_end)
        lay.addWidget(row_low)

        # ⚠ Честно: это подпись на главном экране, а не «мониторинг».
        # Никаких температур и загрузки здесь не читается — только
        # то, что уже известно из реестра и psutil.
        row_home_hw = SettingRow(
            "🖥", "Железо на главном экране",
            "Строка с процессором, видеокартой и объёмом памяти")
        self.sw_home_hw = ToggleSwitch(checked=True)
        self.sw_home_hw.toggled.connect(self._on_home_hw_toggle)
        row_home_hw.add_control(self.sw_home_hw)
        lay.addWidget(row_home_hw)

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

        # ⚠ Визард первого запуска остаётся, пока его не прошли.
        # «Пропускать» относится к уже пройденному: иначе человек
        # выключит подсказки и потеряет выбор профиля на новой машине.
        row_skip = SettingRow(
            "⏭", "Пропускать приветствие",
            "Не показывать окно первого запуска. Точка "
            "восстановления создаётся всё равно")
        self.sw_skip_intro = ToggleSwitch(checked=False)
        self.sw_skip_intro.toggled.connect(self._on_skip_intro_toggle)
        row_skip.add_control(self.sw_skip_intro)
        lay.addWidget(row_skip)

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
        # ПРОДВИНУТЫЙ РЕЖИМ
        # ============================================================
        lay.addWidget(SectionTitle("🧩 Продвинутый режим"))

        # ⚠ Это не «сменить тему». Выключение убирает из боковой
        # панели группу «Инструменты» (Ping, прерывания, сводка о
        # системе, твики запуска). Вкладки при этом остаются в стеке:
        # включение возвращает кнопки на место, ничего не строится
        # заново и индексы не съезжают.
        row_adv = SettingRow(
            "🧩", "Показывать инструменты",
            "Группа «Инструменты» в боковой панели: Ping, "
            "прерывания, информация о системе, твики запуска")
        self.sw_advanced = ToggleSwitch(checked=True)
        self.sw_advanced.toggled.connect(self._on_advanced_toggle)
        row_adv.add_control(self.sw_advanced)
        lay.addWidget(row_adv)

        self.lbl_advanced = QLabel("")
        self.lbl_advanced.setWordWrap(True)
        self.lbl_advanced.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
            padding: 2px 0 6px 28px;
        """)
        lay.addWidget(self.lbl_advanced)

        # ============================================================
        # LUMEN В СЕТИ
        # ============================================================
        lay.addWidget(SectionTitle("🌐 Lumen в сети"))

        row_rpc = SettingRow(
            "💬", "Discord Rich Presence",
            "Показывает в профиле Discord, что открыт Lumen, и "
            "сколько твиков включено")
        self.sw_rpc = ToggleSwitch(checked=True)
        self.sw_rpc.toggled.connect(self._on_rpc_toggle)
        row_rpc.add_control(self.sw_rpc)
        lay.addWidget(row_rpc)

        row_update = SettingRow(
            "🔄", "Проверять обновления",
            "При запуске спрашивает у GitHub последнюю версию. "
            "Ничего не скачивает без подтверждения")
        self.sw_auto_update = ToggleSwitch(checked=True)
        self.sw_auto_update.toggled.connect(self._on_auto_update_toggle)
        row_update.add_control(self.sw_auto_update)
        lay.addWidget(row_update)

        row_check_update = SettingRow(
            "📦", "Проверить сейчас",
            "Разовый запрос к GitHub. Если релиз новее — предложит "
            "запустить update.ps1")
        btn_check_update = LineButton("Проверить")
        btn_check_update.setMinimumHeight(32)
        btn_check_update.clicked.connect(self._check_updates)
        row_check_update.add_control(btn_check_update)
        lay.addWidget(row_check_update)

        # ⚠ Честная подпись. Автоматической отправки нет: чтобы
        # отправить отчёт, человек сам прикладывает файл. Называть
        # это «телеметрией» значило бы обещать то, чего не написано.
        row_errors = SettingRow(
            "🐞", "Подробные отчёты об ошибках",
            "При сбое сохраняет отдельный файл с трассировкой в "
            "logs/errors. Автоматически никуда не отправляется")
        self.sw_errors = ToggleSwitch(checked=False)
        self.sw_errors.toggled.connect(self._on_errors_toggle)
        row_errors.add_control(self.sw_errors)
        lay.addWidget(row_errors)

        # ============================================================
        # PIN
        # ============================================================
        lay.addWidget(SectionTitle("🔒 PIN при запуске"))

        row_pin = SettingRow(
            "🔒", "Запрашивать PIN",
            "Код спрашивается до открытия окна. Хранится только "
            "хеш; забытый PIN убирается правкой settings.json")
        self.lbl_pin_state = QLabel("")
        self.lbl_pin_state.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        row_pin.add_control(self.lbl_pin_state)

        btn_pin_set = LineButton("Задать")
        btn_pin_set.setMinimumHeight(30)
        btn_pin_set.clicked.connect(self._set_pin)
        row_pin.add_control(btn_pin_set)

        btn_pin_clear = LineButton("Убрать", danger=True)
        btn_pin_clear.setMinimumHeight(30)
        btn_pin_clear.clicked.connect(self._clear_pin)
        row_pin.add_control(btn_pin_clear)
        lay.addWidget(row_pin)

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

        # ⚠ blockSignals обязателен: setChecked без него не эмитит,
        # но привычка важнее — при будущей правке ToggleSwitch
        # загрузка настроек не должна запускать обработчики записи.
        for name, key, default in (
            ("sw_low_end", "low_end_ui", False),
            ("sw_home_hw", "show_hardware_home", True),
            ("sw_skip_intro", "skip_intro", False),
            ("sw_advanced", "advanced_mode", True),
            ("sw_rpc", "discord_rpc", True),
            ("sw_auto_update", "auto_update", True),
            ("sw_errors", "send_errors", False),
        ):
            switch = getattr(self, name, None)
            if switch is None:
                continue
            switch.blockSignals(True)
            switch.setChecked(bool(settings.get(key, default)))
            switch.blockSignals(False)

        self._refresh_advanced_info()
        self._refresh_pin_state()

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

        # ⚠ Убрано: self._refresh_bypass_status(). Карточки
        # проверки обхода больше нет, звать нечего.

    def _refresh_isolation_info(self):
        """
        Что изоляция сделает на этой машине.

        ⚠ Зачем: включение тумблера на двухъядерном ноутбуке
        уводило бы фоновые процессы на одно ядро и замедляло
        систему сильнее, чем до изоляции. Теперь такая машина
        сообщает об этом до включения, а тумблер блокируется.
        """
        # Изоляция ядер — премиум-функция. Без ключа тумблер не
        # должен даже выглядеть рабочим.
        if not licensing.is_activated():
            self.sw_isolation.blockSignals(True)
            self.sw_isolation.setChecked(False)
            self.sw_isolation.blockSignals(False)
            self.sw_isolation.setEnabled(False)
            self.lbl_isolation.setText(
                "🔒  Изоляция ядер доступна после активации Ultimate. "
                "Положите license.key рядом с LumenUltimate.exe и "
                "перезапустите программу.")
            self.lbl_isolation.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
                padding: 2px 0 6px 28px;
            """)
            return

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
    # ⚠ Блок с плашкой статуса и кнопкой «Починить» удалён —
    # приложение больше не сообщает, что человек сам включил
    # недефолтный ECN/IPv6/timestamps. Подробности ниже, в
    # месте, где раньше лежали _refresh_bypass_status() и
    # _fix_bypass().

    # ============================================================
    # ПРОВЕРКА ОБХОДА БЛОКИРОВОК — УБРАНА
    # ============================================================
    # ⚠ Удалено: _refresh_bypass_status(), _fix_bypass(), плашка
    # bypass_status и кнопка btn_bypass_fix.
    #
    # Здесь постоянно висело «⚠ Найдено конфликтов: 3» со
    # списком (ECN, IPv6, TCP Timestamps…) и кнопкой
    # «Починить сейчас». Конфликтом тут называлось любое
    # недефолтное значение, а эти твики человек включает сам и
    # осознанно. То есть приложение постоянно сообщало, что
    # человеку включено то, что он сам и включил.
    #
    # Кнопка «Починить» вдобавок возвращала DNS всех адаптеров
    # на автоматический и меняла 6 глобальных параметров TCP.
    #
    # Твики остались в «Опасных настройках» — см.
    # MANUAL_TWEAKS в core/manual_tweaks.py. Обход блокировок
    # (Goodbye DPI, Zapret) не тронут.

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
        if not licensing.is_activated():
            self.sw_isolation.blockSignals(True)
            self.sw_isolation.setChecked(False)
            self.sw_isolation.blockSignals(False)
            QMessageBox.information(
                self, "Lumen Ultimate",
                "Изоляция ядер доступна после активации Ultimate.\n\n"
                "Положите файл license.key рядом с LumenUltimate.exe "
                "и перезапустите программу.")
            return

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

    # ============================================================
    # ЭТАП 3: интерфейс, Lumen, PIN
    # ============================================================
    def _on_low_end_toggle(self, state: bool):
        config.set_setting("low_end_ui", bool(state))
        self.appearance_changed.emit()

    def _on_home_hw_toggle(self, state: bool):
        config.set_setting("show_hardware_home", bool(state))
        self.appearance_changed.emit()

    def _on_skip_intro_toggle(self, state: bool):
        config.set_setting("skip_intro", bool(state))

    def _on_advanced_toggle(self, state: bool):
        config.set_setting("advanced_mode", bool(state))
        self._refresh_advanced_info()
        self.advanced_changed.emit(bool(state))

    def _refresh_advanced_info(self):
        if not hasattr(self, "lbl_advanced"):
            return
        if self.sw_advanced.isChecked():
            self.lbl_advanced.setText(
                "Инструменты видны в боковой панели. Выключи, если "
                "не пользуешься ими — остальные разделы не меняются.")
        else:
            self.lbl_advanced.setText(
                "Группа «Инструменты» скрыта из боковой панели. "
                "Вкладки остались в программе: включи обратно, и "
                "кнопки вернутся на те же места.")

    def _on_rpc_toggle(self, state: bool):
        config.set_setting("discord_rpc", bool(state))
        try:
            from core import discord_rpc
            discord_rpc.set_enabled(bool(state))
        except Exception as e:
            logger.log_error(f"discord_rpc: {e}", e)

    def _on_auto_update_toggle(self, state: bool):
        config.set_setting("auto_update", bool(state))

    def _on_errors_toggle(self, state: bool):
        config.set_setting("send_errors", bool(state))

    def _check_updates(self):
        try:
            from core import updater
        except Exception as e:
            QMessageBox.warning(self, "Обновления", str(e))
            return

        try:
            result = updater.check()
        except Exception as e:
            QMessageBox.warning(
                self, "Обновления",
                f"Не удалось проверить: {type(e).__name__}: {e}")
            return

        if not result.get("ok"):
            QMessageBox.warning(
                self, "Обновления",
                result.get("reason") or "GitHub не ответил")
            return

        if not result.get("update"):
            QMessageBox.information(
                self, "Обновления",
                f"Установлена последняя версия: "
                f"{result.get('current', '?')}")
            return

        answer = QMessageBox.question(
            self, "Доступно обновление",
            f"Установлена {result.get('current')}, "
            f"на GitHub — {result.get('latest')}.\n\n"
            f"Запустить update.ps1? Он закроет Lumen, скачает "
            f"новую версию и запустит её.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return

        started = updater.run_update()
        if started.get("ok"):
            QMessageBox.information(
                self, "Обновление",
                "update.ps1 запущен. Lumen закроется и откроется "
                "заново после загрузки.")
            QApplication.quit()
        else:
            QMessageBox.warning(
                self, "Обновление",
                started.get("reason") or "Не удалось запустить update.ps1")

    def _refresh_pin_state(self):
        if not hasattr(self, "lbl_pin_state"):
            return
        try:
            from core import pin
            if pin.has_pin():
                self.lbl_pin_state.setText("задан")
                self.lbl_pin_state.setStyleSheet(
                    f"color: {theme.SUCCESS}; background: transparent; "
                    f"font-size: {theme.FONT_SMALL}px;")
            else:
                self.lbl_pin_state.setText("не задан")
                self.lbl_pin_state.setStyleSheet(
                    f"color: {theme.TEXT_MUTED}; background: transparent; "
                    f"font-size: {theme.FONT_SMALL}px;")
        except Exception as e:
            self.lbl_pin_state.setText("ошибка чтения")

    def _set_pin(self):
        first, ok = QInputDialog.getText(
            self, "PIN при запуске",
            "Новый PIN (4–12 цифр):",
            QLineEdit.EchoMode.Password)
        if not ok:
            return
        if not (first.isdigit() and 4 <= len(first) <= 12):
            QMessageBox.warning(
                self, "PIN", "PIN — только цифры, от 4 до 12 знаков.")
            return

        second, ok = QInputDialog.getText(
            self, "PIN при запуске",
            "Повтори PIN:",
            QLineEdit.EchoMode.Password)
        if not ok:
            return
        if second != first:
            QMessageBox.warning(self, "PIN", "PIN не совпал.")
            return

        try:
            from core import pin
            pin.set_pin(first)
        except Exception as e:
            QMessageBox.warning(self, "PIN", f"Не сохранено: {e}")
            return
        self._refresh_pin_state()
        QMessageBox.information(
            self, "PIN",
            "PIN задан. Он будет запрошен при следующем запуске.")

    def _clear_pin(self):
        if QMessageBox.question(
                self, "Убрать PIN",
                "Запрашивать PIN при запуске больше не будем?",
                QMessageBox.StandardButton.Yes |
                QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            from core import pin
            pin.clear_pin()
        except Exception as e:
            QMessageBox.warning(self, "PIN", f"Не удалено: {e}")
            return
        self._refresh_pin_state()


    def _rollback_factory(self):
        a = QMessageBox.question(
            self, "Сбросить к заводским настройкам",
            "Вы уверены? Это откатит все твики Lumen к оригинальному состоянию.\n\n"
            "Будет использован оригинальный бэкап/снапшот системы.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return
        try:
            from core import backup_manager
            try:
                if backup_manager.restore_from_snapshot():
                    QMessageBox.information(self, "Готово", "Откат выполнен из снапшота состояния.")
                    return
            except Exception:
                pass
            if backup_manager.restore():
                QMessageBox.information(self, "Готово", "Откат выполнен из бэкапа.")
                return
            QMessageBox.warning(self, "Ошибка", "Не удалось выполнить откат. Проверьте логи.")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _reset_settings(self):
        a = QMessageBox.question(
            self, "Сбросить настройки приложения?",
            "Будут сброшены только настройки Lumen, системные твики не затрагиваются.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        settings = config.load_settings()
        keep = {k: v for k, v in settings.items() if k == "hotkey"}
        config.save_settings(keep)

        self._load_settings()
        # ⚠ Сброс — это тоже изменение настроек. Без этих сигналов
        # окно осталось бы с прежними анимациями и прежней видимой
        # группой «Инструменты» до перезапуска, хотя в settings.json
        # уже дефолты. Интерфейс и файл разошлись бы.
        self.appearance_changed.emit()
        self.advanced_changed.emit(
            bool(config.get_setting("advanced_mode", True)))
        try:
            from core import discord_rpc
            discord_rpc.set_enabled(
                bool(config.get_setting("discord_rpc", True)))
        except Exception as e:
            logger.log_error(f"discord_rpc reset: {e}", e)
        QMessageBox.information(self, "Готово", "Настройки приложения сброшены.")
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
    QMessageBox, QProgressDialog, QApplication, QGridLayout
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
        root.addWidget(self._build_dashboard())
        root.addWidget(self._build_three())
        root.addWidget(self._build_footer_bar())
        root.addWidget(self._build_legend())
        root.addWidget(self._build_health())
        root.addStretch()

    # ---- дашборд: состояние в цифрах ----
    def _build_dashboard(self) -> QWidget:
        """
        Сводка: что с машиной, что настроено, что можно улучшить.

        ⚠ Зачем: раньше главный экран показывал две кнопки и текст.
        Чтобы понять состояние, надо было открывать несколько вкладок
        и считать в уме. Здесь всё сразу и без усилий:

          • характеристики железа
          • частота монитора — если занижена, FPS теряется кадром
          • сколько настроек реально работает
          • играет ли сейчас что-то известное
        """
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(20, 16, 20, 16)
        v.setSpacing(12)

        head = QHBoxLayout()
        t = QLabel("📊  Состояние системы")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 2}px;
            font-weight: 800;
            background: transparent;
        """)
        head.addWidget(t)
        head.addStretch()

        self._dash_status = QLabel("")
        self._dash_status.setStyleSheet(f"""
            font-size: {theme.FONT_MAIN}px;
            font-weight: 800;
            background: transparent;
        """)
        head.addWidget(self._dash_status)
        v.addLayout(head)

        # ---- плитки с цифрами ----
        self._dash_tiles = {}
        grid = QGridLayout()
        grid.setSpacing(10)

        tiles = [
            ("gpu", "Видеокарта", "…"),
            ("monitor", "Монитор", "…"),
            ("settings", "Настройки", "…"),
            ("temp", "Температура", "…"),
        ]

        for i, (key, title, _) in enumerate(tiles):
            box = QFrame()
            box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            box.setStyleSheet(f"""
                QFrame {{
                    background-color: rgba(139, 92, 246, 0.08);
                    border: 1px solid rgba(139, 92, 246, 0.18);
                    border-radius: {theme.RADIUS}px;
                }}
            """)
            bv = QVBoxLayout(box)
            bv.setContentsMargins(14, 10, 14, 10)
            bv.setSpacing(3)

            cap = QLabel(title)
            cap.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 11px;
                background: transparent;
            """)
            bv.addWidget(cap)

            val = QLabel("…")
            val.setWordWrap(True)
            val.setStyleSheet(f"""
                color: {theme.TEXT};
                font-size: {theme.FONT_MAIN + 1}px;
                font-weight: 800;
                background: transparent;
            """)
            bv.addWidget(val)

            sub = QLabel("")
            sub.setWordWrap(True)
            sub.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 11px;
                background: transparent;
            """)
            bv.addWidget(sub)

            grid.addWidget(box, 0, i)
            self._dash_tiles[key] = (val, sub)

        v.addLayout(grid)

        # ---- игра, если запущена ----
        self._dash_game = QLabel("")
        self._dash_game.setWordWrap(True)
        self._dash_game.setStyleSheet(f"""
            color: {theme.ACCENT_HOVER};
            font-size: 12px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(self._dash_game)

        # ⚠ Добавлено: кнопка применения набора под игру и строка
        # предупреждения (например, «нужно 16 ГБ видеопамяти, у тебя 8»).
        # Раньше модуль с 39 играми существовал, но был доступен только
        # из кода — в интерфейсе не было ни кнопки, ни предупреждения.
        self._dash_warn = QLabel("")
        self._dash_warn.setWordWrap(True)
        self._dash_warn.setStyleSheet(f"""
            color: {theme.WARNING};
            font-size: 12px;
            background: transparent;
        """)
        self._dash_warn.setVisible(False)
        v.addWidget(self._dash_warn)

        self._dash_game_sig = None

        # ⚠ Раньше кнопка появлялась ТОЛЬКО если игра уже запущена.
        # Пользователь спросил «а где эта автонастройка» — потому
        # что её не было видно. Теперь есть две кнопки: эта видна
        # всегда и открывает список из 39 игр на выбор.
        h = QHBoxLayout()
        h.setSpacing(10)

        self._game_btn = PrimaryButton("⚙️  Настроить под игру")
        self._game_btn.setVisible(False)
        self._game_btn.clicked.connect(self._tune_running_game)
        h.addWidget(self._game_btn)

        self._game_pick_btn = LineButton("🎮  Выбрать игру из списка")
        self._game_pick_btn.setMinimumHeight(38)
        self._game_pick_btn.clicked.connect(self._pick_game)
        h.addWidget(self._game_pick_btn)

        v.addLayout(h)

        # ---- блок вредных настроек с кнопкой отключения ----
        # ⚠ Раньше дашборд писал «найдена вредная настройка» и
        # больше ничего: ни что именно, ни как это исправить.
        # Пользователь не мог ни понять проблему, ни убрать её.
        self._harm_box = QFrame()
        self._harm_box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._harm_box.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(239, 68, 68, 0.10);
                border: 1px solid rgba(239, 68, 68, 0.4);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        hv = QVBoxLayout(self._harm_box)
        hv.setContentsMargins(14, 12, 14, 12)
        hv.setSpacing(8)

        self._harm_title = QLabel("")
        self._harm_title.setWordWrap(True)
        self._harm_title.setStyleSheet(f"""
            color: #f87171;
            font-size: 13px;
            font-weight: 800;
            background: transparent;
        """)
        hv.addWidget(self._harm_title)

        self._harm_why = QLabel("")
        self._harm_why.setWordWrap(True)
        self._harm_why.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: 12px;
            background: transparent;
        """)
        hv.addWidget(self._harm_why)

        self._harm_btn = PrimaryButton("🔧  Отключить вредное")
        self._harm_btn.setMinimumHeight(38)
        self._harm_btn.clicked.connect(self._fix_harmful)
        hv.addWidget(self._harm_btn)

        v.addWidget(self._harm_box)

        self._fill_dashboard()
        return card

    def _pick_game(self):
        """Показывает список из 39 игр и применяет набор по выбору."""
        from core import game_tuner as gt

        games = gt.list_known()
        if not games:
            QMessageBox.information(self, "Игры", "Список пуст.")
            return

        # группируем по жанру — так проще искать
        by_kind = {}
        for g in games:
            by_kind.setdefault(g.get("kind", "generic"), []).append(g)

        # ⚠ Список формируем один раз: в QInputDialog показываем
        # «Имя — Жанр», чтобы одинаковые названия не путались.
        from PyQt6.QtWidgets import QInputDialog

        KIND_RU = {
            "shooter": "🔫 Шутер",
            "strategy": "⚔ Стратегия",
            "openworld": "🌃 Открытый мир",
            "sandbox": "🧱 Песочница",
            "rhythm": "🎵 Ритм",
            "generic": "🎯 Прочее",
        }

        order = ["shooter", "strategy", "openworld", "sandbox", "rhythm",
                 "generic"]

        flat = []
        items = []
        for kind in order:
            for g in by_kind.get(kind, []):
                label = g["label"]
                clean = label.split(" ", 1)[-1] if " " in label else label
                flat.append(g)
                items.append(f"{clean}  — {KIND_RU.get(kind, kind)}")

        name, ok = QInputDialog.getItem(
            self, "Выбери игру", "Настройки под твою игру:",
            items, 0, False)
        if not ok or not name:
            return

        chosen = name.split("  — ")[0].strip()

        for g in flat:
            label = g["label"]
            clean = label.split(" ", 1)[-1] if " " in label else label
            if clean == chosen:
                self._apply_game_settings(g)
                return

    def _apply_game_settings(self, sig):
        """Показывает подтверждение и применяет набор под игру."""
        from core import game_tuner as gt
        from core import safe_master

        plan = gt.tune(sig)
        warn = plan.get("warnings") or []

        text = f"Настроить систему под {sig.get('label','')}?\n\n"
        text += f"Набор: {plan['preset']}\n"
        text += f"Будет применено настроек: {len(plan['settings'])}\n"
        text += "📊 Замерю до и после — если станет хуже, откачу сам.\n"
        if warn:
            text += f"\n⚠️ {warn[0]}\n"

        reply = QMessageBox.question(
            self, "Настроить под игру?", text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        if not safe_master.is_admin():
            QMessageBox.warning(
                self, "Нужны права администратора",
                "Настройки пишутся в реестр Windows (HKLM), а прав "
                "на запись нет.\n\n"
                "Без них ничего не изменится.\n\n"
                "Закрой Lumen и запусти от имени администратора.")
            return

        try:
            res = gt.apply_tuning(sig)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        self._fill_dashboard()
        title = "Готово" if not res.get("rolled_back") else "Применил и откатил"
        QMessageBox.information(
            self, title,
            f"{res['text']}\n\n"
            f"Применено: {res['applied']}, "
            f"не получилось: {res['failed']}")

    def _tune_running_game(self):
        """
        Применяет набор под запущенную игру под страховкой.

        ⚠ Проверяет права админа до начала: без них запись в HKLM
        невозможна, и пользователь получит «применено», хотя ничего
        не изменилось — ровно то, за что ругают другие оптимизаторы.
        """
        sig = getattr(self, "_dash_game_sig", None)
        if not sig:
            return

        from core import game_tuner as gt
        from core import safe_master

        plan = gt.tune(sig)
        warn = plan.get("warnings") or []

        text = f"Настроить систему под {sig.get('label','')}?\n\n"
        text += f"Набор: {plan['preset']}\n"
        text += f"Почему: {plan['why']}\n\n"
        text += f"Будет применено настроек: {len(plan['settings'])}\n"
        text += "📊 Замерю нагрузку до и после — если станет хуже, "
        text += "откачу сам.\n"
        if warn:
            text += f"\n⚠️ {warn[0]}\n"

        reply = QMessageBox.question(
            self, "Настроить под игру?", text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        if not safe_master.is_admin():
            QMessageBox.warning(
                self, "Нужны права администратора",
                "Настройки пишутся в реестр Windows (HKLM), а прав "
                "на запись нет.\n\n"
                "Без них ничего не изменится.\n\n"
                "Закрой Lumen и запусти от имени администратора:\n"
                "правый клик по LumenUltimate.exe → "
                "«Запуск от имени администратора».")
            return

        self._game_btn.setEnabled(False)
        self._game_btn.setText("⏳ Настраиваю...")

        try:
            res = gt.apply_tuning(sig)
        except Exception as e:
            self._game_btn.setEnabled(True)
            self._game_btn.setText("⚙️  Настроить под игру")
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        self._game_btn.setEnabled(True)
        self._fill_dashboard()

        title = "Готово" if not res.get("rolled_back") else "Применил и откатил"
        QMessageBox.information(
            self, title,
            f"{res['text']}\n\n"
            f"Применено: {res['applied']}, "
            f"не получилось: {res['failed']}")

    def _fix_harmful(self):
        """
        Выключает найденные вредные настройки.

        Только то, что реально вредит FPS: DPC-твик и заниженный
        SystemResponsiveness. Остальное не трогаем — пользователь
        мог поставить это осознанно.
        """
        from core import settings_audit as sa

        reply = QMessageBox.question(
            self, "Отключить вредные настройки?",
            "Будут отключены настройки, которые снижают FPS:\n\n"
            "• Очередь прерываний (DPC) — урезает обработку до одного "
            "слота, на Ryzen от этого минус FPS\n"
            "• Заниженный SystemResponsiveness — отнимает ресурсы "
            "у игры\n\n"
            "Остальные настройки не трогаю. Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # ⚠ Без прав администратора запись в HKLM невозможна.
        # Раньше код пытался, молча получал отказ и показывал
        # «Готово. Отключено: очередь прерываний». На самом деле
        # ничего не изменилось — пользователь жал кнопку и снова.
        if not safe_master.is_admin():
            QMessageBox.warning(
                self, "Нужны права администратора",
                "Эти настройки живут в реестре Windows (HKLM), "
                "а права на запись нет.\n\n"
                "Поэтому отключить их из этого окна не получится — "
                "Windows просто не даст.\n\n"
                "Закрой Lumen и запусти от имени администратора:\n"
                "правый клик по LumenUltimate.exe → "
                "«Запуск от имени администратора».")
            return

        fixed = []
        failed = []
        try:
            from core import power_tweaks as pt

            if pt.dpc_get():
                if pt.dpc_on():
                    # перечитываем: убеждаемся, что ключи реально ушли
                    if not pt.dpc_get():
                        fixed.append("очередь прерываний")
                    else:
                        failed.append("очередь прерываний")
                else:
                    failed.append("очередь прерываний")

            if pt.mmcss_get():
                if pt.mmcss_on():
                    if not pt.mmcss_get():
                        fixed.append("приоритет потоков")
                    else:
                        failed.append("приоритет потоков")
                else:
                    failed.append("приоритет потоков")

            # SystemResponsiveness = 0 — второй известный вредитель
            from core import game_booster as gbf
            if gbf.sysresp_get():
                if gbf.sysresp_on():
                    if not gbf.sysresp_get():
                        fixed.append("системный приоритет")
                    else:
                        failed.append("системный приоритет")
                else:
                    failed.append("системный приоритет")

        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        self._fill_dashboard()

        if fixed and not failed:
            QMessageBox.information(
                self, "Готово",
                "Отключено: " + ", ".join(fixed) + "\n\n"
                "Нужна перезагрузка компьютера, чтобы Windows "
                "перечитала настройки.")
        elif fixed and failed:
            QMessageBox.warning(
                self, "Частично",
                "Отключено: " + ", ".join(fixed) + "\n"
                "Не удалось: " + ", ".join(failed) + "\n\n"
                "Панель останется, пока эти настройки включены.")
        elif failed:
            QMessageBox.warning(
                self, "Не получилось",
                "Windows не дала изменить:\n"
                + "\n".join(f"• {f}" for f in failed)
                + "\n\nПопробуй запустить Lumen от имени "
                  "администратора.")
        else:
            QMessageBox.information(
                self, "Готово", "Вредных настроек не найдено.")

    def _fill_dashboard(self):
        """Заполняет плитки актуальными данными."""
        # --- видеокарта ---
        try:
            from core import hardware as hw
            d = hw.fast()
            g = d.get("gpu", {})
            vram = g.get("vram_mb", 0)
            self._dash_tiles["gpu"][0].setText(g.get("name", "не найдена")[:26])
            self._dash_tiles["gpu"][1].setText(
                f"{vram // 1024} ГБ" if vram else "")
        except Exception:
            pass

        # --- монитор ---
        try:
            from core import display
            info = display.check()
            if info and info.get("current"):
                val, sub = self._dash_tiles["monitor"]
                val.setText(f"{info['current']} Гц")
                if info["status"] == "ok":
                    sub.setText(f"{info['resolution']} · максимум")
                    val.setStyleSheet(f"""
                        color: {theme.SUCCESS};
                        font-size: {theme.FONT_MAIN + 1}px;
                        font-weight: 800;
                        background: transparent;
                    """)
                else:
                    sub.setText(f"{info['resolution']} · можно "
                                f"{info['max']} Гц")
                    val.setStyleSheet(f"""
                        color: {theme.DANGER};
                        font-size: {theme.FONT_MAIN + 1}px;
                        font-weight: 800;
                        background: transparent;
                    """)
        except Exception:
            pass

        # --- настройки ---
        try:
            from core import settings_audit as sa
            res = sa.run_audit()
            status, text = sa.verdict(res)
            val, sub = self._dash_tiles["settings"]
            val.setText(f"{res['applied']} из {res['total']}")
            sub.setText(text[:60])
            color = {"ok": theme.SUCCESS,
                     "harmful": theme.DANGER,
                     "partial": theme.WARNING,
                     "lost": theme.DANGER}.get(status, theme.TEXT_DIM)
            val.setStyleSheet(f"""
                color: {color};
                font-size: {theme.FONT_MAIN + 1}px;
                font-weight: 800;
                background: transparent;
            """)

            # ⚠ Раньше здесь стояло `lbl, _ = self._dash_status` —
            # это QLabel, а не кортеж, так что статус всегда
            # оставался пустым.
            self._dash_status.setText(
                {"ok": "✅ всё работает",
                 "harmful": "⚠️ есть вредное",
                 "partial": "⚠️ часть слетела",
                 "lost": "❌ слетело всё",
                 "unknown": "—"}.get(status, "—"))
            self._dash_status.setStyleSheet(f"""
                color: {color};
                font-size: {theme.FONT_MAIN}px;
                font-weight: 800;
                background: transparent;
            """)
        except Exception:
            pass

        # --- температура ---
        try:
            from core import gpu_health
            g = gpu_health.read()
            if g and g.get("temp") is not None:
                val, sub = self._dash_tiles["temp"]
                val.setText(f"{g['temp']:.0f}°C")
                bad = g["temp"] >= 85
                val.setStyleSheet(f"""
                    color: {theme.DANGER if bad else theme.SUCCESS};
                    font-size: {theme.FONT_MAIN + 1}px;
                    font-weight: 800;
                    background: transparent;
                """)
                sub.setText("горячо" if bad else "норма")
        except Exception:
            pass

        # --- что конкретно вредно ---
        try:
            from core import settings_audit as sa
            res2 = sa.run_audit()
            harmful = res2.get("harmful", [])

            if harmful:
                self._harm_box.setVisible(True)
                self._harm_title.setText(
                    f"⚠️  Найдено вредных настроек: {len(harmful)}")

                why = []
                for name in harmful:
                    why.append(f"• {name} — {sa.NEEDS_FIX.get(name, 'мешает FPS')}")

                extra = []
                if res2["lost"]:
                    extra.append(
                        f"Ещё {res2['lost']} настроек не работает — "
                        f"их ещё не выставляли или слетели.")
                if extra:
                    why.append("")
                    why.extend(extra)

                self._harm_why.setText("\n".join(why))
            else:
                self._harm_box.setVisible(False)
        except Exception as e:
            print(f"[home] harmful: {e}")
            self._harm_box.setVisible(False)

        # --- запущенная игра ---
        try:
            from core import game_tuner as gt
            running = gt.detect_running()
            if running:
                sig = running[0]
                t = gt.tune(sig)
                self._dash_game_sig = sig
                self._dash_game.setText(
                    f"🎮 Запущена {sig.get('label','')} — "
                    f"подходит набор: {t['preset']}")

                # ⚠ Раньше здесь был только текст. Пользователь видел
                # «подходит набор» и не мог ничего сделать — ни кнопки,
                # ни автонастройки. Теперь есть кнопка, которая
                # применяет набор под страховкой.
                self._game_btn.setText(
                    f"⚙️  Настроить под {sig.get('label','').split(' ', 1)[-1]}")
                self._game_btn.setVisible(True)

                w = t.get("warnings") or []
                if w:
                    self._dash_warn.setText("⚠️  " + w[0])
                    self._dash_warn.setVisible(True)
                else:
                    self._dash_warn.setVisible(False)
            else:
                self._dash_game_sig = None
                self._dash_game.hide()
                self._game_btn.setVisible(False)
                self._dash_warn.setVisible(False)
        except Exception:
            pass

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

        # Карточка «Разогнать (BIOS)» удалена намеренно.
        # BIOS из Windows не меняется — это физическое ограничение.
        # Кнопка, которая не может ничего сделать, только вводит
        # в заблуждение.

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
            ("🌟", "Ядро и Игры",
             "Изоляция ядра 0 и профили под игры. Только настройки "
             "Windows — BIOS приложение не трогает.",
             "#a78bfa"),
            ("🌐", "Сеть и VPN",
             "Ускоряют сеть, но ломают Zapret, Goodbye DPI и часть VPN. "
             "Не включай, если пользуешься обходом.",
             "#a78bfa"),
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
        # Дашборд показывает то, что меняется во времени: частоту
        # монитора, температуру, работающие настройки. Без
        # обновления он показывал бы данные на момент запуска.
        try:
            self._fill_dashboard()
        except Exception as e:
            print(f"[home] dashboard: {e}")
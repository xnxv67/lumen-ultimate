"""
ui/tab_ultimate.py  🌟 ULTIMATE
Вкладка «Ultimate» — всё что есть только в платной редакции.

Секции:
  🎮 NVIDIA   — глубокая настройка драйвера
  🏠 BIOS     — инструкция под твою плату
  🚀 Бустер   — включил, через час само откатилось
  🎯 Игры     — авто-профили под CS2 / Valorant / Dota и др.
  📅 План     — фоновые задачи (RAM / температура / DNS)
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox, QSpinBox, QCheckBox, QComboBox
)
from PyQt6.QtCore import Qt, QTimer

from . import theme
from .widgets import (
    Card, PrimaryButton, LineButton, SectionTitle, ToggleSwitch
)

from core import nvidia_tweaks as nv
from core import bios_tweaks as bios
from core import game_booster_ultimate as booster
from core import game_profiles as gprof
from core import scheduler as sched
from core import core_isolation as isolation
from core import shell


# ============================================================
# Строка-переключатель для секций Ultimate
# ============================================================
class URow(QFrame):
    def __init__(self, label: str, desc: str, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            URow {{
                background-color: rgba(139, 92, 246, 0.05);
                border: 1px solid rgba(139, 92, 246, 0.16);
                border-radius: {theme.RADIUS}px;
            }}
        """)

        h = QHBoxLayout(self)
        h.setContentsMargins(14, 10, 14, 10)
        h.setSpacing(12)

        txt = QVBoxLayout()
        txt.setSpacing(2)

        t = QLabel(label)
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        txt.addWidget(t)

        d = QLabel(desc)
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        txt.addWidget(d)

        h.addLayout(txt, 1)

        self.toggle = ToggleSwitch()
        h.addWidget(self.toggle)

    def set_checked(self, state: bool):
        self.toggle.blockSignals(True)
        self.toggle.setChecked(state)
        self.toggle.blockSignals(False)


# ============================================================
# ВКЛАДКА
# ============================================================
class UltimateTab(QWidget):
    def __init__(self):
        super().__init__()
        self._rows = {}
        self._init_ui()
        self._startup_recovery()

        # лёгкий автообновляемый таймер (бустер/планировщик меняются сами)
        self._tick = QTimer(self)
        self._tick.timeout.connect(self._refresh_dynamic)
        self._tick.start(2000)

    # ------------------------------------------------------------
    # UI
    # ------------------------------------------------------------
    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        root.addWidget(self._build_banner())
        root.addWidget(self._build_booster_card())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        self._section_nvidia(lay)
        self._section_bios(lay)
        self._section_core(lay)
        self._section_games(lay)
        self._section_scheduler(lay)

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

    def _build_banner(self) -> QWidget:
        """Фиолетовый баннер Ultimate."""
        box = QFrame()
        box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        box.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(139,92,246,0.18), stop:1 rgba(59,130,246,0.10));
                border: 1px solid rgba(139,92,246,0.45);
                border-radius: 10px;
            }
        """)

        l = QVBoxLayout(box)
        l.setContentsMargins(18, 12, 18, 12)
        l.setSpacing(3)

        t = QLabel("🌟  Lumen ULTIMATE")
        t.setStyleSheet(f"""
            color: #c4b5fd;
            font-size: {theme.FONT_MAIN + 3}px;
            font-weight: 800;
            background: transparent;
        """)
        l.addWidget(t)

        d = QLabel(
            "Отдельное приложение. Настройки, бэкапы и точки восстановления — "
            "свои, не общие с Free.\n"
            "BIOS-твики Ultimate не лезет в железо — он даёт точную инструкцию "
            "под твою плату, потому что Windows не умеет менять BIOS без риска."
        )
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        l.addWidget(d)

        return box

    # ---- карточка бустера ----
    def _build_booster_card(self) -> QWidget:
        card = Card()

        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)

        head = QHBoxLayout()
        title = QLabel("🚀  Игровой бустер")
        title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 1}px;
            font-weight: 700;
            background: transparent;
        """)
        head.addWidget(title)
        head.addStretch()

        self.lbl_timer = QLabel("")
        self.lbl_timer.setStyleSheet(f"""
            color: {theme.WARNING};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        head.addWidget(self.lbl_timer)
        v.addLayout(head)

        desc = QLabel(
            "Максимум производительности перед игрой. Через указанное время "
            "всё возвращается само — не надо вручную откатывать."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(desc)

        row = QHBoxLayout()
        row.setSpacing(8)

        self.btn_booster = PrimaryButton("⚡  Включить бустер")
        self.btn_booster.clicked.connect(self._toggle_booster)
        row.addWidget(self.btn_booster)

        lbl = QLabel("Авто-откат через")
        lbl.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        row.addWidget(lbl)

        self.spin_booster = QSpinBox()
        self.spin_booster.setRange(5, 600)
        self.spin_booster.setValue(booster.get_default_duration())
        self.spin_booster.setSuffix(" мин")
        self.spin_booster.setFixedWidth(96)
        self.spin_booster.valueChanged.connect(
            lambda v: booster.set_default_duration(v)
        )
        row.addWidget(self.spin_booster)

        row.addStretch()
        v.addLayout(row)

        return card

    # ---- секция NVIDIA ----
    def _section_nvidia(self, lay):
        lay.addWidget(SectionTitle("🎮  Видеокарта NVIDIA"))

        if not nv.has_nvidia():
            info = QLabel(
                f"Обнаружена видеокарта: {nv.get_gpu_name() or 'неизвестна'}\n"
                "Глубокая настройка драйвера доступна только для NVIDIA."
            )
            info.setWordWrap(True)
            info.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_SMALL}px;
                padding: 10px;
                background: transparent;
            """)
            lay.addWidget(info)
            return

        gpu = QLabel(f"Карта: {nv.get_gpu_name()}")
        gpu.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            padding-bottom: 4px;
            background: transparent;
        """)
        lay.addWidget(gpu)

        specs = [
            ("perf_mode", "🎮 GPU в P0 — максимум частот",
             "Карта не сбрасывает частоты в простое. Основной прирост FPS.",
             nv.perf_mode_get, nv.perf_mode_on, nv.perf_mode_off),
            ("low_latency", "⚡ Low Latency Ultra",
             "Уменьшает задержку ввода. Работает на RTX и GTX 10+.",
             nv.low_latency_get, nv.low_latency_on, nv.low_latency_off),
            ("tdr", "⏱ TDR 10 секунд вместо 2",
             "Не вылетает из игры на тяжёлых сценах и стримах.",
             nv.tdr_get, nv.tdr_on, nv.tdr_off),
            ("telemetry", "📡 Отключить телеметрию NVIDIA",
             "Карта перестаёт отправлять данные о твоём железе.",
             nv.telemetry_get, nv.telemetry_on, nv.telemetry_off),
            ("shim", "⚙ Убрать NVIDIA ShimPreload",
             "Чуть быстрее запуск игр.",
             nv.shim_get, nv.shim_on, nv.shim_off),
        ]

        for tid, label, desc, getter, on, off in specs:
            row = URow(label, desc)
            row.set_checked(getter())
            row.toggle.toggled.connect(
                lambda state, t=tid, g=getter, o=on, f=off, l=label:
                    self._apply_tweak(l, state, o, f, g)
            )
            lay.addWidget(row)
            self._rows[tid] = row

        # выбор режима питания GPU
        lay.addWidget(self._build_powermode())

    def _build_powermode(self) -> QWidget:
        card = Card()
        h = QHBoxLayout(card)
        h.setContentsMargins(14, 10, 14, 10)
        h.setSpacing(10)

        lbl = QLabel("⚡ Режим питания видеокарты")
        lbl.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        h.addWidget(lbl)
        h.addStretch()

        self.cmb_powermode = QComboBox()
        for key, spec in nv.POWERMODES.items():
            self.cmb_powermode.addItem(spec["label"], key)
        self.cmb_powermode.setFixedWidth(190)
        self.cmb_powermode.currentIndexChanged.connect(self._on_powermode)
        h.addWidget(self.cmb_powermode)

        return card

    def _on_powermode(self):
        mode = self.cmb_powermode.currentData()
        if not mode:
            return
        nv.powermode_set(mode)
        spec = nv.POWERMODES[mode]
        self._toast(f"Видеокарта: {spec['label']}")

    # ---- секция изоляции ядра 0 ----
    def _section_core(self, lay):
        lay.addWidget(SectionTitle("⚡  Ядро 0 — изоляция"))

        plan = isolation.describe_plan()

        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(8)

        top = QHBoxLayout()
        t = QLabel(f"Ядро {plan['reserved_core']} → игра, "
                   f"фон → ядра {plan['background_cores']}")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        top.addWidget(t)
        top.addStretch()

        self.lbl_core_state = QLabel("")
        self.lbl_core_state.setStyleSheet(f"""
            color: {theme.WARNING};
            font-size: {theme.FONT_SMALL}px;
            font-weight: 700;
            background: transparent;
        """)
        top.addWidget(self.lbl_core_state)
        v.addLayout(top)

        d = QLabel(
            "Windows раскидывает фоновые задачи по всем ядрам, включая "
            "ядро 0. Игра тоже работает на всех ядрах — и ядро 0 постоянно "
            "прерывается.\n\n"
            "Этот режим уводит фоновые процессы на ядра "
            f"{plan['background_cores']}, а ядро {plan['reserved_core']} "
            "оставляет игре. Работает ТОЛЬКО пока запущена игра из списка "
            "ниже — после её закрытия всё возвращается само.\n\n"
            "Честно: это не «+30% FPS». Эффект виден в 1% Low на процессорах "
            "с SMT, когда фоновых процессов много."
        )
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(d)

        # что будет уведено
        pv = isolation.preview()
        if pv["processes"]:
            names = ", ".join(p["label"] for p in pv["processes"][:6])
            more = len(pv["processes"]) - 6
            info = QLabel(f"Сейчас фоновых: {len(pv['processes'])} — "
                          f"{names}" + (f" и ещё {more}" if more > 0 else ""))
            info.setWordWrap(True)
            info.setStyleSheet(f"""
                color: {theme.TEXT_DIM};
                font-size: 11px;
                background: transparent;
            """)
            v.addWidget(info)

        row = QHBoxLayout()
        row.setSpacing(8)

        self.btn_core = PrimaryButton("⚡  Изолировать ядро 0")
        self.btn_core.clicked.connect(self._toggle_core)
        row.addWidget(self.btn_core)

        self.chk_auto = QCheckBox("Делать это автоматически при запуске игры")
        self.chk_auto.setChecked(gprof.game_isolation_enabled())
        self.chk_auto.setStyleSheet(f"""
            QCheckBox {{
                color: {theme.TEXT_DIM};
                font-size: 11px;
                background: transparent;
            }}
        """)
        self.chk_auto.toggled.connect(gprof.set_game_isolation)
        row.addWidget(self.chk_auto, 1)

        v.addLayout(row)

        lay.addWidget(card)

    def _toggle_core(self):
        if isolation.is_isolated():
            res = isolation.release()
            self.btn_core.setText("⚡  Изолировать ядро 0")
            self.lbl_core_state.setText("")
            self._toast(res["msg"])
        else:
            res = isolation.isolate(apply_to_background=True)
            if res.get("ok"):
                self.btn_core.setText("⟲  Вернуть ядро 0")
                self.lbl_core_state.setText("изолировано")
                self._toast(res["msg"])
            else:
                QMessageBox.information(self, "Недоступно", res.get("msg", ""))

    # ---- секция BIOS ----
    def _section_bios(self, lay):
        lay.addWidget(SectionTitle("🏠  BIOS и материнка"))

        st = bios.status()
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(8)

        t = QLabel(f"{st['board']}  ·  BIOS {st['bios_version']}")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        v.addWidget(t)

        d = QLabel(st["cpu"])
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(d)

        warn = QLabel(
            "Windows не может безопасно менять BIOS. Вместо рискованных "
            "правок Ultimate готовит точную инструкцию с названиями пунктов "
            "для твоей платы — открывай BIOS и включай по одному."
        )
        warn.setWordWrap(True)
        warn.setStyleSheet(f"""
            color: {theme.WARNING};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(warn)

        row = QHBoxLayout()
        row.setSpacing(8)

        btn_safe = PrimaryButton("📋  Инструкция (безопасные)")
        btn_safe.clicked.connect(lambda: self._save_guide(True))
        row.addWidget(btn_safe)

        btn_all = LineButton("📋  Все настройки")
        btn_all.clicked.connect(lambda: self._save_guide(False))
        row.addWidget(btn_all)

        row.addStretch()
        v.addLayout(row)

        lay.addWidget(card)

    def _save_guide(self, safe_only: bool):
        try:
            path = bios.save_guide(
                "bios_guide.md" if safe_only else "bios_guide_all.md"
            )
            reply = QMessageBox.information(
                self, "Инструкция готова",
                f"Сохранено:\n{path}\n\n"
                f"В BIOS ищи: {bios._board_menu_hint()['how']}\n\n"
                "Открыть папку?"
            )
            if reply == QMessageBox.StandardButton.Yes:
                shell.Popen(f'explorer /select,"{path}"')
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    # ---- секция игр ----
    def _section_games(self, lay):
        lay.addWidget(SectionTitle("🎯  Авто-профили по играм"))

        d = QLabel(
            "Отметь игру — Lumen сам применит профиль, когда она запустится, "
            "и снимет его после закрытия."
        )
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        lay.addWidget(d)

        for gid, game in gprof.list_games().items():
            row = URow(game["label"], game["desc"])
            watched = gid in gprof.watched_games()
            row.set_checked(watched)
            row.toggle.toggled.connect(
                lambda state, g=gid, l=game["label"]:
                    self._watch_game(g, state, l)
            )
            self._rows[f"game_{gid}"] = row

    def _watch_game(self, game_id: str, enabled: bool, label: str):
        gprof.watch(game_id, enabled)
        if enabled:
            gprof.start_monitor()
            self._toast(f"Слежу за: {label}")
        else:
            self._toast(f"Больше не слежу за: {label}")

    # ---- секция планировщика ----
    def _section_scheduler(self, lay):
        lay.addWidget(SectionTitle("📅  Планировщик фоновых задач"))

        for tid, spec in sched.get_state().items():
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(14, 10, 14, 10)
            h.setSpacing(12)

            box = Card()
            bv = QVBoxLayout(box)
            bv.setContentsMargins(14, 10, 14, 10)
            bv.setSpacing(4)

            t = QLabel(spec["label"])
            t.setStyleSheet(f"""
                color: {theme.TEXT};
                font-size: {theme.FONT_MAIN}px;
                font-weight: 600;
                background: transparent;
            """)
            bv.addWidget(t)

            d = QLabel(spec["desc"])
            d.setWordWrap(True)
            d.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 11px;
                background: transparent;
            """)
            bv.addWidget(d)

            thr = QLabel(f"Порог: {spec['threshold']} {spec['unit']}"
                         f"   ·   проверка раз в {spec['interval']} с")
            thr.setStyleSheet(f"""
                color: {theme.WARNING};
                font-size: 11px;
                background: transparent;
            """)
            bv.addWidget(thr)

            h.addWidget(box, 1)

            btn_now = LineButton("▶")
            btn_now.setFixedWidth(44)
            btn_now.setToolTip("Выполнить сейчас")
            btn_now.clicked.connect(lambda _, t=tid, l=spec["label"]:
                                    self._run_task(t, l))
            h.addWidget(btn_now)

            tg = ToggleSwitch()
            tg.setChecked(spec["enabled"])
            tg.toggled.connect(
                lambda state, t=tid, l=spec["label"]:
                    self._toggle_task(t, state, l)
            )
            h.addWidget(tg)
            self._rows[f"task_{tid}"] = tg

            lay.addWidget(row)

        self.lbl_events = QLabel("")
        self.lbl_events.setWordWrap(True)
        self.lbl_events.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        lay.addWidget(self.lbl_events)

    # ------------------------------------------------------------
    # ДЕЙСТВИЯ
    # ------------------------------------------------------------
    def _apply_tweak(self, label, state, on, off, getter):
        fn = on if state else off
        try:
            fn()
            self._toast(f"{label}: {'включено' if state else 'выключено'}")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            for row in self._rows.values():
                if isinstance(row, URow):
                    row.set_checked(getter())

    def _toggle_booster(self):
        if booster.is_active():
            booster.stop(manual=True)
            self.btn_booster.setText("⚡  Включить бустер")
            self.lbl_timer.setText("")
            self._toast("Бустер выключен, всё возвращено")
        else:
            res = booster.start()
            if res.get("ok"):
                self.btn_booster.setText("⟲  Выключить сейчас")
                self._toast(res["msg"])

    def _toggle_task(self, task_id: str, enabled: bool, label: str):
        sched.set_task(task_id, enabled=enabled)
        if enabled:
            sched.start()
        self._toast(f"{label}: {'включено' if enabled else 'выключено'}")
        self._refresh_dynamic()

    def _run_task(self, task_id: str, label: str):
        res = sched.run_task_now(task_id)
        icon = "✅" if res.get("ok") else "⚠️"
        self._toast(f"{icon} {label}: {res.get('msg', '')}")
        self._refresh_dynamic()

    def _toast(self, msg: str):
        self.lbl_events.setText(f"▸ {msg}")

    # ------------------------------------------------------------
    # ВОССТАНОВЛЕНИЕ ПРИ ЗАПУСКЕ
    # ------------------------------------------------------------
    def _startup_recovery(self):
        """
        Если бустер был включён, а приложение убили — откатываем.
        Плюс поднимаем монитор игр и планировщик.
        """
        try:
            res = booster.check_stale_on_startup()
            if res.get("ok"):
                self.btn_booster.setText("⟲  Выключить сейчас")
                self.lbl_timer.setText("восстановлен")
                self._toast(res["msg"])
        except Exception as e:
            print(f"[ultimate] recovery: {e}")

        try:
            gprof.restart_monitor_on_startup()
        except Exception as e:
            print(f"[ultimate] profiles monitor: {e}")

        try:
            sched.start_on_boot()
        except Exception as e:
            print(f"[ultimate] scheduler: {e}")

    def _refresh_dynamic(self):
        """Обновляет таймер бустера и последние события планировщика."""
        try:
            if booster.is_active():
                left = booster.time_left()
                self.lbl_timer.setText(f"осталось {left} мин")
            else:
                self.lbl_timer.setText("")
                self.btn_booster.setText("⚡  Включить бустер")
        except Exception:
            pass

        try:
            events = sched.recent_events(3)
            if events:
                parts = []
                for e in events:
                    icon = "✅" if e["ok"] else "⚠️"
                    parts.append(f"{icon} {e['label']}: {e['msg']}")
                self.lbl_events.setText("   |   ".join(parts))
        except Exception:
            pass

    def refresh(self):
        self._refresh_dynamic()
        for tid, getter, row in (
            ("perf_mode", nv.perf_mode_get, None),
            ("low_latency", nv.low_latency_get, None),
            ("tdr", nv.tdr_get, None),
            ("telemetry", nv.telemetry_get, None),
            ("shim", nv.shim_get, None),
        ):
            r = self._rows.get(tid)
            if isinstance(r, URow):
                try:
                    r.set_checked(getter())
                except Exception:
                    pass

        try:
            cur = nv.powermode_get()
            idx = self.cmb_powermode.findData(cur)
            if idx >= 0:
                self.cmb_powermode.blockSignals(True)
                self.cmb_powermode.setCurrentIndex(idx)
                self.cmb_powermode.blockSignals(False)
        except Exception:
            pass
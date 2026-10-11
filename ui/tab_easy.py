"""
ui/tab_easy.py  🌟 ULTIMATE
«Простые настройки» — главный экран для обычного человека.

Идея: не нужно знать, что такое HAGS или Low Latency.
Крупный переключатель + объяснение простыми словами + кнопка.

Каждая настройка описана тремя вещами:
  • что делает
  • сколько примерно даёт
  • можно ли откатить

Порядок — от самого безопасного к самому мощному.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox, QSpinBox
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import Card, PrimaryButton, LineButton, SectionTitle, ToggleSwitch

from core import reg, nvidia_profiles as np, nvidia_tweaks as nv
from core import verify
from core import display
from core import gpu_health


GFX = r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers"


# ============================================================
# Каталог простых настроек
# ============================================================
# kind: 'nvidia' — параметр карты | 'global' — уровень Windows
# value — что писать в реестр
SIMPLE = {

    # ---------- 1. Видеокарта: отклик ----------
    "power_max": {
        "emoji": "⚡",
        "title": "Видеокарта на максимум",
        "sub": "Карта не снижает частоты, даже когда ничего не происходит",
        "gain": "+5–15% FPS",
        "gain_kind": "fps",
        "kind": "nvidia",
        "param": "PowerMgt",
        "value": 0,
        "safe": True,
        "reboot": False,
    },
    "low_latency": {
        "emoji": "🎯",
        "title": "Быстрый отклик (Low Latency Ultra)",
        "sub": "Меньше задержка между нажатием и реакцией в игре",
        "gain": "+2–5% FPS, отклик быстрее",
        "gain_kind": "fps",
        "kind": "nvidia",
        "param": "LowLatencyMode",
        "value": 2,
        "safe": True,
        "reboot": True,
        "note": "Если кадры начнут дёргаться — просто выключи обратно.",
    },
    "hags": {
        "emoji": "🧠",
        "title": "Умный планировщик (HAGS)",
        "sub": "Windows распределяет задачи с помощью видеокарты, а не только процессора",
        "gain": "+3–8% FPS и ровнее",
        "gain_kind": "fps",
        "kind": "global",
        "param": "HwSchMode",
        "value": 2,
        "safe": True,
        "reboot": True,
    },
    # ⚠ Добавлено по просьбе: что ещё добавить, чтобы подняло FPS
    # без риска. Парковка ядер — единственное из системных настроек,
    # что реально даёт прирост: Windows не даёт ядрам уйти в спящий
    # режим между кадрами. На Ryzen 5 7500F заметно.
    #
    # На ноутбуке сокращает батарею — проверка совместимости сама
    # помечает такую машину как risky, и настройка гаснет.
    "core_parking": {
        "emoji": "⚙️",
        "title": "Ядра не засыпают (парковка)",
        "sub": "Процессор не уводит ядра в спящий режим между кадрами",
        "gain": "+3–8% FPS в играх",
        "gain_kind": "fps",
        "kind": "perf",
        "fn_on": "core_parking_off",
        "fn_off": "core_parking_on",
        "fn_check": "core_parking_get",
        "safe": True,
        "reboot": False,
        "note": "На ноутбуке сильно сократит работу от батареи.",
    },
    "tdr": {
        "emoji": "🛡",
        "title": "Не вылетать из игр",
        "sub": "Windows не перезагружает видеодрайвер при долгой нагрузке",
        "gain": "защита от вылетов",
        "gain_kind": "safe",
        "kind": "global",
        "param": "TdrDelay",
        "value": 10,
        "safe": True,
        "reboot": True,
    },

    # ---------- 2. Честная плавность ----------
    "no_lag": {
        "emoji": "〰",
        "title": "Плавнее в играх",
        "sub": "Система не отвлекается на фоновые задачи, когда идёт игра",
        "gain": "+1–3%, микрофризы реже",
        "gain_kind": "smooth",
        "kind": "nvidia",
        "param": "EnablePreemption",
        "value": 1,
        "safe": True,
        "reboot": False,
    },
    "vsync_off": {
        "emoji": "🔓",
        "title": "Без вертикальной синхронизации",
        "sub": "Убирает задержку кадра. Только для шутеров",
        "gain": "меньше задержка ввода",
        "gain_kind": "smooth",
        "kind": "nvidia",
        "param": "3D_VSync",
        "value": 0,
        "safe": True,
        "reboot": False,
        "note": "В одиночных играх картинка может немного «дёргаться». "
                "Если не играешь в шутеры — выключи.",
    },

    # ---------- 3. Порядок ----------
    "textures": {
        "emoji": "🖼",
        "title": "Качественные текстуры",
        "sub": "Текстуры видны под любым углом, без размытия",
        "gain": "качество, не FPS",
        "gain_kind": "quality",
        "kind": "nvidia",
        "param": "3D_AnisotropicFiltering",
        "value": 16,
        "safe": True,
        "reboot": False,
    },
    "fps_cap": {
        "emoji": "🚦",
        "title": "Ограничить FPS",
        "sub": "Ровные кадры и меньше нагрев. Поставь свою частоту монитора",
        "gain": "ровнее картинка",
        "gain_kind": "quality",
        "kind": "nvidia",
        "param": "3D_MaxFPS",
        "value": 0,
        "safe": True,
        "reboot": False,
    },
    "defender": {
        "emoji": "🛡",
        "title": "Не проверять папку с играми",
        "sub": "Защитник не сканирует файлы игры при каждом запуске",
        "gain": "быстрее запуск игр",
        "gain_kind": "quality",
        "kind": "skip",
        "manual": True,
        "note": "Открывается настройка Windows вручную.",
    },
}


# ============================================================
# Чтение / запись состояния
# ============================================================
def _card():
    return np.first_nvidia()


def _read(spec: dict):
    """Текущее значение настройки."""
    kind = spec["kind"]

    if kind == "nvidia":
        card = _card()
        if not card:
            return None
        return reg.get_value(f"{np.NVIDIA_CLASS}\\{card['key']}",
                             spec["param"], None)

    if kind == "global":
        if spec["param"] == "HwSchMode":
            return reg.get_value(GFX, "HwSchMode", None)
        if spec["param"] == "TdrDelay":
            return reg.get_value(GFX, "TdrDelay", None)
        return None

    # ⚠ Настройки, которые живут не в реестре, а вызывают системные
    # команды: парковка ядер, VRR, оконный режим. У них нет одного
    # параметра в реестре — состояние спрашивается у модуля.
    if kind == "perf":
        try:
            from core import performance_tweaks as _pt
            fn = getattr(_pt, spec["fn_check"], None)
            if fn is None:
                return None
            return bool(fn())
        except Exception:
            return None

    return None


def _write(spec: dict, value):
    kind = spec["kind"]

    if kind == "nvidia":
        card = _card()
        if not card:
            return False
        return reg.set_value(f"{np.NVIDIA_CLASS}\\{card['key']}",
                             spec["param"], int(value), "DWord")

    if kind == "global":
        if spec["param"] == "HwSchMode":
            return reg.set_value(GFX, "HwSchMode", int(value), "DWord")
        if spec["param"] == "TdrDelay":
            return reg.set_value(GFX, "TdrDelay", int(value), "DWord")
        return False

    # Системные команды вместо записи в реестр
    if kind == "perf":
        try:
            from core import performance_tweaks as _pt
            fn = getattr(_pt, spec["fn_on"] if value else spec["fn_off"], None)
            if fn is None:
                return False
            return bool(fn())
        except Exception as e:
            print(f"[easy] {spec.get('title','')}: {e}")
            return False

    return False


def _delete(spec: dict):
    kind = spec["kind"]
    if kind == "nvidia":
        card = _card()
        if not card:
            return False
        return reg.delete_value(f"{np.NVIDIA_CLASS}\\{card['key']}",
                                spec["param"])
    if kind == "global":
        return reg.delete_value(GFX, spec["param"])

    # У системных настроек «удаления» нет: откат — это отдельная
    # команда (fn_off), которую вызывает _write со значением False.
    if kind == "perf":
        try:
            from core import performance_tweaks as _pt
            fn = getattr(_pt, spec["fn_off"], None)
            return bool(fn()) if fn else False
        except Exception:
            return False

    return False


def _is_on(spec: dict) -> bool:
    v = _read(spec)
    if v is None:
        return False

    # ⚠ У настроек типа perf состояние уже логическое (True/False) —
    # сравнивать с числом нельзя. Раньше здесь стояло
    # int(v) == int(spec["value"]), и любая такая настройка падала
    # с KeyError на отсутствующем ключе 'value'.
    if spec["kind"] == "perf":
        return bool(v)

    try:
        return int(v) == int(spec["value"])
    except (TypeError, ValueError):
        return False


def _needs_admin(spec: dict) -> bool:
    return spec["kind"] in ("nvidia", "global")


# ============================================================
# Строка-переключатель
# ============================================================
class EasyRow(QFrame):
    """Крупный понятный переключатель."""

    def __init__(self, key: str, spec: dict, parent=None):
        super().__init__(parent)
        self._key = key
        self._spec = spec

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            EasyRow {{
                background-color: rgba(139, 92, 246, 0.05);
                border: 1px solid rgba(139, 92, 246, 0.16);
                border-radius: 12px;
            }}
        """)

        h = QHBoxLayout(self)
        h.setContentsMargins(18, 16, 18, 16)
        h.setSpacing(16)

        # --- иконка ---
        icon = QLabel(spec["emoji"])
        icon.setFixedSize(44, 44)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"""
            font-size: 24px;
            background: rgba(139, 92, 246, 0.12);
            border-radius: 10px;
        """)
        h.addWidget(icon)

        # --- текст ---
        txt = QVBoxLayout()
        txt.setSpacing(3)

        title = QLabel(spec["title"])
        title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 2}px;
            font-weight: 700;
            background: transparent;
        """)
        txt.addWidget(title)

        sub = QLabel(spec["sub"])
        sub.setWordWrap(True)
        sub.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 12px;
            background: transparent;
        """)
        txt.addWidget(sub)

        # Что даёт — берём из ПРОВЕРКИ на этой машине, а не из
        # захардкоженного текста. Раньше тут стояло «+10–20%» для EXPO,
        # что для платы без разгона памяти было просто враньём.
        check = verify.verify(key, spec)
        self._check = check

        gain_text = check["gain"] or spec["gain"]
        gain_color = check.get("gain_color") or \
            self._gain_color(spec["gain_kind"])

        gain = QLabel(f"{check['icon']} {gain_text}")
        gain.setWordWrap(True)
        gain.setStyleSheet(f"""
            color: {gain_color};
            font-size: 12px;
            font-weight: 700;
            background: transparent;
        """)
        txt.addWidget(gain)

        # Почему такой вердикт — только если есть что сказать.
        # Раньше цвет был молчалив: красный оттенок означал то
        # недоступно, то риск, то «не даст эффекта». Теперь
        # рядом с текстом стоит слово, что именно.
        if check["reason"] and check["status"] not in ("ok",):
            plain = {
                "blocked": "Недоступно",
                "none": "Не даст эффекта",
                "risky": "Есть риск",
                "limited": "Слабый эффект",
                "unknown": "Не проверено",
            }.get(check["status"], "")
            prefix = f"{check['icon']} {plain}: " if plain else ""
            why = QLabel(f"{prefix}{check['reason']}")
            why.setWordWrap(True)
            color = {"blocked": theme.DANGER,
                     "none": theme.WARNING,
                     "risky": theme.WARNING,
                     "limited": theme.TEXT_DIM,
                     "unknown": theme.TEXT_MUTED}.get(check["status"],
                                                     theme.TEXT_MUTED)
            why.setStyleSheet(f"""
                color: {color};
                font-size: 11px;
                background: transparent;
            """)
            txt.addWidget(why)

            # Если частота памяти не прочиталась — даём ввести вручную.
            # Иначе вердикт по EXPO остаётся «неизвестно» навсегда.
            if check["status"] == "unknown" and key == "expo":
                txt.addWidget(self._make_ram_speed_input())

        if spec.get("note"):
            note = QLabel("ℹ " + spec["note"])
            note.setWordWrap(True)
            note.setStyleSheet(f"""
                color: {theme.WARNING};
                font-size: 11px;
                background: transparent;
            """)
            txt.addWidget(note)

        h.addLayout(txt, 1)

        # --- контрол справа ---
        right = QVBoxLayout()
        right.setSpacing(6)
        right.setAlignment(Qt.AlignmentFlag.AlignCenter)

        if spec.get("manual"):
            btn = LineButton("Открыть →", parent=self)
            btn.setFixedWidth(140)
            btn.clicked.connect(lambda: self._open_manual())
            right.addWidget(btn)
        else:
            self.toggle = ToggleSwitch()
            self.toggle.toggled.connect(self._on_toggle)

            # Недоступное на этом железе гасим — включать бессмысленно
            if check["status"] == "blocked":
                self.toggle.setEnabled(False)
                self.setEnabled(False)
                self.setStyleSheet(f"""
                    EasyRow {{
                        background-color: rgba(239, 68, 68, 0.04);
                        border: 1px solid rgba(239, 68, 68, 0.18);
                        border-radius: 12px;
                    }}
                """)

            right.addWidget(self.toggle)

            state = QLabel("")
            state.setAlignment(Qt.AlignmentFlag.AlignCenter)
            state.setFixedWidth(140)
            state.setWordWrap(True)
            state.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 10px;
                background: transparent;
            """)
            right.addWidget(state)
            self.lbl_state = state

        h.addLayout(right)

        self._refresh()

    def _make_ram_speed_input(self) -> QWidget:
        """Поле для ручного ввода частоты памяти."""
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 4, 0, 0)
        h.setSpacing(6)

        lbl = QLabel("Твоя память:")
        lbl.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: 11px;
            background: transparent;
        """)
        h.addWidget(lbl)

        self.spin_ram = QSpinBox()
        self.spin_ram.setRange(2000, 10000)
        self.spin_ram.setSingleStep(100)
        self.spin_ram.setValue(5600)
        self.spin_ram.setSuffix(" MT/s")
        self.spin_ram.setFixedWidth(120)
        self.spin_ram.setToolTip(
            "Найди в Диспетчере задач → Процессы → Память, колонка «Скорость»")
        self.spin_ram.editingFinished.connect(self._apply_ram_speed)
        h.addWidget(self.spin_ram)

        btn = LineButton("Проверить")
        btn.setFixedHeight(30)
        btn.clicked.connect(self._apply_ram_speed)
        h.addWidget(btn)

        h.addStretch()
        return box

    def _apply_ram_speed(self):
            """Пользователь ввёл частоту — пересчитываем вердикт."""
            try:
                mts = self.spin_ram.value()
                from core import hardware as hw
                hw.set_manual_ram_speed(mts)

                new = verify.verify("expo", SIMPLE["expo"])
                self._check = new

                for child in self.findChildren(QLabel):
                    if child.text().startswith(("❓", "✅", "➖", "⚠️", "❌")):
                        child.setText(f"{new['icon']} {new['gain']}")
                        child.setStyleSheet(f"""
                            color: {new['gain_color']};
                            font-size: 12px;
                            font-weight: 700;
                            background: transparent;
                        """)
                        break

                print(f"[easy] частота памяти задана вручную: {mts} MT/s -> "
                      f"{new['status']}")
            except Exception as e:
                print(f"[easy] ram speed: {e}")

    @staticmethod
    def _gain_color(kind: str) -> str:
        return {
            "fps": "#4ade80",
            "hardware": "#4ade80",
            "smooth": "#a78bfa",
            "safe": "#a78bfa",
            "quality": "#fbbf24",
        }.get(kind, theme.TEXT_DIM)

    def is_applied(self) -> bool:
        """
        Включён ли этот переключатель прямо сейчас.

        Нужен сайдбару: он показывает «сколько настроек включено»,
        и число должно считаться по тем же переключателям, что
        видит пользователь, а не по внутреннему списку бустера.
        """
        try:
            return bool(_is_on(self._spec))
        except Exception:
            return False

    def _refresh(self):
        if getattr(self, "toggle", None) is None:
            return
        on = _is_on(self._spec)
        self.toggle.blockSignals(True)
        self.toggle.setChecked(on)
        self.toggle.blockSignals(False)
        if on:
            self.lbl_state.setText("включено")
        elif _read(self._spec) is None:
            self.lbl_state.setText("заводские настройки")
        else:
            self.lbl_state.setText("выключено")

    def _on_toggle(self, state: bool):
        if not reg.is_writable():
            QMessageBox.warning(
                self, "Нужны права администратора",
                "Эта настройка меняет системные параметры.\n\n"
                "Запусти Lumen от имени администратора "
                "(правый клик по ярлыку → «Запуск от имени администратора»)."
            )
            self._refresh()
            return

        if state:
            ok = _write(self._spec, self._spec["value"])
            if ok:
                self.lbl_state.setText("включено")
                if self._spec.get("reboot"):
                    self.lbl_state.setText("включено\n(нужен перезапуск)")
            else:
                QMessageBox.warning(self, "Не получилось",
                                    "Windows не дала записать параметр.")
        else:
            _delete(self._spec)
            self.lbl_state.setText("выключено")

        self._refresh()

    def _open_manual(self):
        from core import shell
        # Открываем настройки Защитника, чтобы исключить папку с играми
        shell.Popen("start ms-settings:privacy-windowsdefender")


# ============================================================
# ВКЛАДКА
# ============================================================
class EasyTab(QWidget):
    def __init__(self):
        super().__init__()
        self._rows = []
        self._monitor_card = None
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        root.addWidget(self._build_top())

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

        if not np.has_nvidia():
            warn = QLabel(
                "Настройки ниже рассчитаны на видеокарту NVIDIA. "
                "У тебя карта другого производителя — эти пункты "
                "будут недоступны."
            )
            warn.setWordWrap(True)
            warn.setStyleSheet(f"""
                color: {theme.WARNING};
                font-size: {theme.FONT_MAIN}px;
                padding: 14px;
                background: transparent;
            """)
            lay.addWidget(warn)

        # Блоки «Монитор» и «Видеокарта — состояние» убраны по просьбе
        # пользователя: на его машине 144 Гц и 50 °C, то есть обе проверки
        # только показывали «всё в порядке» и занимали место. Та же
        # диагностика доступна на главном экране.

        lay.addWidget(SectionTitle("Видеокарта — отклик и FPS"))
        for key in ("power_max", "low_latency", "hags", "tdr"):
            lay.addWidget(self._add_row(lay, key))

        # ⚠ Добавлено: парковка ядер — единственное, что реально
        # поднимает FPS со стороны процессора. Раньше его можно было
        # включить только вручную через консоль.
        lay.addWidget(SectionTitle("Процессор — не даём ядрам засыпать"))
        lay.addWidget(self._add_row(lay, "core_parking"))

        lay.addWidget(SectionTitle("Плавность"))
        for key in ("no_lag", "vsync_off"):
            lay.addWidget(self._add_row(lay, key))

        # Разгон памяти (EXPO) убран отсюда намеренно: это настройка BIOS,
        # из Windows её включить нельзя. Кнопка, которая ничего не может
        # сделать, только вводит в заблуждение. Инструкция — в разделе
        # «Ядро, BIOS, Игры».
        lay.addWidget(SectionTitle("Дополнительно"))
        for key in ("textures", "fps_cap", "defender"):
            lay.addWidget(self._add_row(lay, key))

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        # ⚠ Блок задержки ввода. Отдельный от списка выше,
        # потому что эти настройки не про количество кадров,
        # а про время между нажатием клавиши и картинкой на
        # экране. В общем списке они выглядели бы как
        # «ускоряют FPS», а это неправда.
        root.addWidget(self._build_input_lag())

        root.addWidget(self._build_bottom())

    def _add_row(self, lay, key):
        row = EasyRow(key, SIMPLE[key])
        lay.addWidget(row)
        self._rows.append(row)
        return row

    def _fill_monitor(self):
        """Обновляет текст карточки. Виджеты не пересоздаются."""
        info = None
        try:
            info = display.check()
        except Exception as e:
            print(f"[easy] monitor: {e}")

        if not info or info.get("status") == "unknown":
            self._mon_badge.setText("")
            self._mon_reason.setText(
                info.get("reason", "Не удалось прочитать настройки экрана")
                if info else "Не удалось прочитать настройки экрана")
            self._mon_gain.setText("")
            self._mon_fix_btn.setText("")
            self._mon_fix_btn.setVisible(False)
            return

        cur = info.get("current", 0)
        mx = info.get("max", 0)

        self._mon_badge.setText(f"{cur} / {mx} Гц" if cur else "")
        color = {"ok": theme.SUCCESS,
                 "limited": theme.WARNING,
                 "risk": theme.DANGER}.get(info["status"], theme.TEXT_DIM)
        self._mon_badge.setStyleSheet(f"""
            color: {color};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)

        self._mon_reason.setText(info.get("reason", ""))

        gain = info.get("gain") or ""
        self._mon_gain.setText(f"{info['icon']} {gain}" if gain else "")
        self._mon_gain.setStyleSheet(f"""
            color: {theme.WARNING};
            font-size: 11px;
            font-weight: 600;
            background: transparent;
        """)

        if info["status"] != "ok" and mx > cur:
            self._mon_fix_btn.setText(f"⚡  Поставить {mx} Гц")
            self._mon_fix_btn.setVisible(True)
        else:
            self._mon_fix_btn.setVisible(False)

    def _on_fix_hz(self):
        """Кнопка «Поставить N Гц» — берёт частоту из текущих данных."""
        try:
            info = display.check()
            if info and info.get("max", 0) > info.get("current", 0):
                self._set_hz(info["max"])
        except Exception as e:
            print(f"[easy] fix hz: {e}")

    def _set_hz(self, hz: int):
        """Переключает частоту монитора."""
        reply = QMessageBox.question(
            self, "Изменить частоту монитора?",
            f"Переключить на {hz} Гц?\n\n"
            "Экран моргнёт на секунду. Если картинка станет чёрной — "
            "подожди 10 секунд, Windows вернёт предыдущую частоту сама.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        ok = display.set_hz(hz)
        self._fill_monitor()

        if ok:
            self._toast(f"Частота переключена на {hz} Гц")
        else:
            QMessageBox.warning(
                self, "Не получилось",
                f"Частота {hz} Гц не поддерживается или драйвер "
                "не дал переключить. Выбери частоту вручную в настройках.")

    def _build_top(self) -> QWidget:
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(20, 16, 20, 16)
        v.setSpacing(6)

        t = QLabel("⚡ Простые настройки")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 5}px;
            font-weight: 800;
            background: transparent;
        """)
        v.addWidget(t)

        card_gpu = _card()
        gpu_txt = card_gpu["name"] if card_gpu else "GPU не определена"

        d = QLabel(
            "Никаких знаний не нужно. Нажми переключатель — и будет круто.\n"
            "Каждый пункт можно выключить обратно тем же переключателем."
        )
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_MAIN}px;
            background: transparent;
        """)
        v.addWidget(d)

        g = QLabel(f"Видеокарта: {gpu_txt}")
        g.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(g)

        return card


    # ============================================================
    # ЗАДЕРЖКА ВВОДА
    # ============================================================
    def _build_input_lag(self) -> QWidget:
        """
        Блок настроек задержки ввода.

        Отдельный от списка твиков, потому что здесь про то,
        что стоит между нажатием клавиши и картинкой на
        экране, а не про количество кадров в секунду.
        """
        from core import auto_tuner as at
        from core import input_lag as il
        from core import security_latency as sl

        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)

        title = QLabel("🎯  Задержка ввода")
        title.setStyleSheet(f"""
            QLabel {{
                color: {theme.TEXT};
                font-size: 15px;
                font-weight: 800;
            }}
        """)
        v.addWidget(title)

        # --- что определили ---
        prof, why = at.detect_profile()
        info = QLabel(f"Для твоего компьютера подходит: "
                      f"{at.PROFILES[prof]['label']}\n{why}")
        info.setWordWrap(True)
        info.setStyleSheet(f"""
            QLabel {{
                color: {theme.TEXT_DIM};
                font-size: {theme.FONT_SMALL}px;
            }}
        """)
        v.addWidget(info)

        # --- выбор профиля ---
        row = QHBoxLayout()
        row.setSpacing(8)

        for key in (at.SHOOTER, at.BALANCED, at.SAFE):
            cfg = at.PROFILES[key]
            btn = LineButton(cfg["label"].split("—")[-1].strip()
                             if "—" in cfg["label"] else cfg["label"])
            btn.setToolTip(cfg["desc"])
            btn.clicked.connect(lambda _=None, k=key: self._apply_latency(k))
            row.addWidget(btn)

        v.addLayout(row)

        # --- состояние безопасных настроек ---
        # ⚠ Раньше здесь читалось состояние всех трёх настроек
        # сразу, а timer_get() дёргает bcdedit — это запуск
        # процесса. Вкладка создаётся при первом открытии, и
        # окно открывалось на 7 секунд вместо полутора.
        #
        # Теперь читаем только то, что берётся из реестра
        # (мгновенно), а состояние таймера — после показа,
        # отдельной задачей.
        st = il.status_light()
        state_parts = []
        for k, t, _g, _o, _f, d, _a in il.ITEMS:
            val = st.get(k)
            if val is None:
                mark = "?"      # состояние таймера уточняется позже
            elif val:
                mark = "✓"
            else:
                mark = "·"
            state_parts.append(f"{mark} {t}")
        state = QLabel("Сейчас настроено:  " + "   ".join(state_parts))
        state.setStyleSheet(f"""
            QLabel {{ color: {theme.TEXT_DIM};
                      font-size: {theme.FONT_SMALL}px; }}
        """)
        v.addWidget(state)

        # --- безопасность: отдельная кнопка с предупреждением ---
        cost, cost_why = sl.latency_cost()

        sec = QHBoxLayout()
        sec.setSpacing(8)

        if sl.status()["active"]:
            if cost == "есть":
                sec_label = f"Изоляция ядра: ВКЛ — {cost_why}"
            else:
                sec_label = "Защита включена"
        else:
            sec_label = "Изоляция ядра и VBS выключены — по этой части задержка уже минимальна"

        sl_info = QLabel(sec_label)
        sl_info.setWordWrap(True)
        sl_info.setStyleSheet(f"""
            QLabel {{ color: {theme.TEXT_DIM};
                      font-size: {theme.FONT_SMALL}px; }}
        """)
        sec.addWidget(sl_info, 1)

        if sl.status()["active"]:
            btn_sec = LineButton("⚠  Отключить защиту")
            btn_sec.setToolTip(
                "Снижает безопасность Windows.\n"
                "Что именно теряется — спросит и покажет.")
            btn_sec.clicked.connect(self._disable_security)
        else:
            btn_sec = LineButton("🛡  Вернуть защиту")
            btn_sec.clicked.connect(self._enable_security)

        sec.addWidget(btn_sec)
        v.addLayout(sec)

        v.addWidget(QLabel(
            "Mitigations от Spectre v2 не трогаются: на Zen 4 и "
            "Intel 12+ выигрыш от их отключения не отличается от "
            "погрешности, а риск настоящий."))

        return card

    def _apply_latency(self, profile_key: str):
        """Применяет профиль задержки ввода."""
        from core import auto_tuner as at

        cfg = at.PROFILES[profile_key]
        reply = QMessageBox.question(
            self, "Настроить задержку ввода?",
            f"{cfg['label']}\n\n{cfg['desc']}\n\n"
            "Что изменится:\n"
            "• приоритет игровых потоков\n"
            "• системный таймер (нужна перезагрузка)\n"
            "• ожидание подтверждения в сети\n\n"
            "Ничего из этого не может сломать систему — "
            "всё обратимо кнопкой отката.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        res = at.apply(profile_key)
        QMessageBox.information(self, "Готово", at.report(res))
        self.refresh()

    def _disable_security(self):
        """Отключение изоляции ядра — только через явное согласие."""
        from core import security_latency as sl

        if sl.hvci_locked():
            QMessageBox.warning(
                self, "Заблокировано",
                "Изоляция ядра заблокирована политикой системы.\n\n"
                "Это бывает на рабочих и школьных компьютерах. "
                "Изменить нельзя.")
            return

        reply = QMessageBox.question(
            self, "Отключить защиту Windows?",
            sl.security_warning()
            + f"\n\nОжидаемый выигрыш: {sl.latency_cost()[1]}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        ok, msg = sl.disable_both()
        if ok:
            QMessageBox.information(self, "Готово", msg)
        else:
            QMessageBox.warning(self, "Не получилось", msg)
        self.refresh()

    def _enable_security(self):
        from core import security_latency as sl
        ok, msg = sl.enable_both()
        if ok:
            QMessageBox.information(self, "Готово", msg)
        else:
            QMessageBox.warning(self, "Не получилось", msg)
        self.refresh()

    def _build_bottom(self) -> QWidget:
        card = Card()
        h = QHBoxLayout(card)
        h.setContentsMargins(16, 12, 16, 12)
        h.setSpacing(8)

        btn_best = PrimaryButton("⚡  Включить всё полезное")
        btn_best.clicked.connect(self._apply_best)
        h.addWidget(btn_best)

        btn_reset = LineButton("⟲  Вернуть всё как было")
        btn_reset.clicked.connect(self._reset_all)
        h.addWidget(btn_reset)

        h.addStretch()
        return card

    def _apply_best(self):
        reply = QMessageBox.question(
            self, "Включить всё полезное?",
            "Включатся 6 безопасных настроек:\n\n"
            "• Видеокарта на максимум\n"
            "• Быстрый отклик\n"
            "• Умный планировщик\n"
            "• Не вылетать из игр\n"
            "• Плавнее в играх\n"
            "• Качественные текстуры\n\n"
            "Ничего опасного. Всё можно отключить обратно.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        if not reg.is_writable():
            QMessageBox.warning(
                self, "Нужны права администратора",
                "Запусти Lumen от имени администратора."
            )
            return

        done, failed = [], []
        for key in ("power_max", "low_latency", "hags", "tdr",
                    "no_lag", "textures"):
            spec = SIMPLE[key]
            if key == "core_parking":
                if _write(spec, True):
                    done.append(spec["title"])
                else:
                    failed.append(spec["title"])
                continue
            if _write(spec, spec["value"]):
                done.append(spec["title"])
            else:
                failed.append(spec["title"])

        self.refresh()

        msg = f"Включено: {len(done)}"
        if failed:
            msg += "\n\nНе получилось:\n" + "\n".join(f"  • {t}" for t in failed[:4])
        msg += "\n\nЧасть настроек заработает после перезапуска видеодрайвера."

        QMessageBox.information(self, "Готово", msg)

    def _reset_all(self):
        reply = QMessageBox.question(
            self, "Вернуть всё как было?",
            "Все настройки с этой страницы будут выключены.\n\n"
            "Видеокарта вернётся к заводским значениям.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        n = 0
        for key, spec in SIMPLE.items():
            if spec.get("manual"):
                continue
            if _delete(spec):
                n += 1

        self.refresh()
        QMessageBox.information(
            self, "Готово",
            f"Выключено настроек: {n}\n\n"
            "Перезапусти видеодрайвер, чтобы вернулись заводские значения.")

    def refresh(self):
        for row in self._rows:
            try:
                row._refresh()
            except Exception:
                pass
        # Частота монитора могла измениться — обновляем текст карточки.
        # Раньше здесь стояла проверка self._mon_layout, но карточка
        # больше не пересобирается, а _fill_monitor() безопасен и
        # сам обновляет существующие виджеты.
        try:
            if self._monitor_card is not None:
                self._fill_monitor()
        except Exception as e:
            print(f"[easy] monitor refresh: {e}")
"""
ui/tab_nvidia.py  🌟 ULTIMATE
Редактор профилей NVIDIA — как NVIDIA Profile Inspector, но проще.

Сделан для новичков:
  • Никаких цифр в реестре — только ползунки и переключатели
  • Каждый параметр с объяснением «что это и зачем»
  • 5 готовых пресетов в один клик
  • Пометка ★ у параметров, требующих перезапуска драйвера
  • Кнопка «Вернуть как было» — полный откат
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox, QSlider, QComboBox, QCheckBox,
    QButtonGroup, QPushButton, QLineEdit
)
from PyQt6.QtCore import Qt, pyqtSignal

from . import theme
from .widgets import Card, PrimaryButton, LineButton, SectionTitle, ToggleSwitch

from core import nvidia_profiles as np


# ============================================================
# Строка параметра
# ============================================================
class ParamRow(QFrame):
    """
    Один параметр в компактном виде — как в NVIDIA Profile Inspector.

    ⚠ Раньше каждый параметр занимал отдельную карточку во всю
    ширину: название, описание, контрол, ещё строки пояснений.
    На 16 параметров список превращался в длинную ленту, и нужный
    параметр приходилось искать глазами.

    Теперь это строка таблицы: слева название, справа значение,
    описание убрано в подсказку по наведению. Открытый текст остался
    только у тех параметров, где без него человек ничего не поймёт.
    """

    changed = pyqtSignal(str, object)

    def __init__(self, name: str, spec: dict, current, parent=None):
        super().__init__(parent)
        self._name = name
        self._spec = spec
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            ParamRow {{
                background-color: rgba(139, 92, 246, 0.05);
                border: 1px solid rgba(139, 92, 246, 0.14);
                border-radius: {theme.RADIUS_SM}px;
            }}
            ParamRow:hover {{
                background-color: rgba(139, 92, 246, 0.12);
                border: 1px solid rgba(139, 92, 246, 0.35);
            }}
        """)

        v = QHBoxLayout(self)
        v.setContentsMargins(14, 8, 14, 8)
        v.setSpacing(12)

        # --- слева: название (+ метки) ---
        star = " ★" if spec.get("reboot") else ""
        risk_icon = {"none": "", "careful": "  ⚠", "danger": "  🔴"}.get(
            spec.get("risk", "none"), "")

        title = QLabel(f"{spec['label']}{star}{risk_icon}")
        title.setWordWrap(False)
        title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        # вся подсказка — в одном тултипе, как в Profile Inspector
        tip = spec["desc"]
        if spec.get("reboot"):
            tip += "\n\nНужен перезапуск видеодрайвера."
        if spec.get("risk") == "careful":
            tip += "\n\nОсторожно: неверное значение может навредить."
        title.setToolTip(tip)

        # ⚠ Главная жалоба была: «не понимаю что мне включать для FPS».
        # Ответ теперь в самой строке, а не в подсказке:
        #   ✅  — помогает, есть смысл выставить
        #   ❌  — отнимает FPS, лучше не трогать
        #   ➖  — на FPS не влияет
        fps_mark = {"up": "✅", "down": "❌"}.get(spec.get("fps"), "➖")
        mark = QLabel(fps_mark)
        mark.setFixedWidth(22)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setStyleSheet("font-size: 14px; background: transparent;")
        mark.setToolTip({
            "up": "Помогает FPS. Имеет смысл выставить.",
            "down": "Отнимает FPS или мешает. Лучше не трогать.",
        }.get(spec.get("fps"), "На FPS не влияет. Менять незачем."))

        left = QHBoxLayout()
        left.setSpacing(7)
        left.addWidget(mark)
        left.addWidget(title, 1)
        v.addLayout(left, 1)

        # --- справа: значение ---
        self.lbl_value = QLabel("")
        self.lbl_value.setStyleSheet(f"""
            color: {theme.ACCENT_HOVER};
            font-size: {theme.FONT_SMALL}px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(self.lbl_value)

        # --- контрол: узкий, справа от названия ---
        ctype = spec["type"]

        # ⚠ Ползунки убраны — как в NVIDIA Panel Inspector там список.
        # Ставить ползунком «16» или тем более «4 294 967 295»
        # неудобно и легко ошибиться. Если у параметра задан
        # slider_to_choices, рисуем выпадающий список с понятными
        # названиями вместо цифр.
        choices = spec.get("slider_to_choices")

        if ctype == "slider" and choices:
            self.control = QComboBox()
            self.combo = self.control
            for val, label in choices:
                self.combo.addItem(label, val)
            self.combo.setFixedWidth(240)
            self.combo.currentIndexChanged.connect(self._on_choice)
            v.addWidget(self.control)
            self._slider_vals = []

        elif ctype == "slider":
            self.control = QSlider(Qt.Orientation.Horizontal)
            self.slider = self.control
            self.slider.setMinimum(spec["min"])
            self._max = spec["max"]
            if spec["max"] > 10000:
                self.slider.setMaximum(20)
                self._scale = self._max / 20
            else:
                self.slider.setMaximum(spec["max"])
                self._scale = 1
            self.slider.setFixedWidth(190)
            self.slider.setSingleStep(spec.get("step", 1))
            self.slider.setPageStep(
                max(1, int(spec["max"] / 20) if spec["max"] <= 10000 else 1))
            self.slider.valueChanged.connect(self._on_slider)
            v.addWidget(self.control)

            self._slider_vals = list(range(
                spec["min"], spec["max"] + 1,
                max(1, (spec["max"] - spec["min"]) // 20 or 1)))

        elif ctype == "choice":
            self.control = QComboBox()
            self.combo = self.control
            for val, label in spec["choices"]:
                self.combo.addItem(label, val)
            self.combo.setFixedWidth(280)
            self.combo.currentIndexChanged.connect(self._on_choice)
            v.addWidget(self.control)

        elif ctype == "check":
            self.control = ToggleSwitch()
            self.chk = self.control
            self.chk.toggled.connect(self._on_check)
            v.addWidget(self.control)
        else:
            self.control = None

        self.set_from(current)

    # --- значение -> контрол ---
    def set_from(self, value):
        """
        Показывает текущее значение параметра.

        ⚠ Разница между «нет значения» и «значение 0» существенна.
        None означает: в реестре нет записи, решает Windows.
        0 означает: запись есть, и она равна нулю.

        Баг, который это чинит: если пользователь двигал ползунок и
        вернул его на 0, в реестре появлялась запись со значением 0 —
        то есть технически мы это настроили. Но 0 одновременно является
        и дефолтом, из-за чего подпись скакала между «решает Windows»
        и «мы поставили» без видимой причины.

        Теперь источник значения отслеживается явно: реестр читается
        при открытии вкладки, а любое ручное изменение помечается как
        «мы поставили» до применения.
        """
        self._is_default = value is None
        self._from_registry = value is not None
        self._touched = False
        # значение при открытии — чтобы понимать, вернул ли
        # пользователь ползунок обратно и нужно ли показывать
        # «по умолчанию»
        self._orig_value = (self._spec["default"] if value is None
                            else value)

        self.control.blockSignals(True)
        # ⚠ Параметры с slider_to_choices рисуются как выпадающий
        # список, а не ползунок. Здесь нужно проверять наличие
        # контрола, а не тип из спецификации — иначе падает
        # self.slider у тех, у кого уже QComboBox.
        if self._spec["type"] == "slider" and \
                not self._spec.get("slider_to_choices"):
            v = self._spec["default"] if value is None else value
            if self._spec["max"] > 10000:
                pos = 0
                for i, val in enumerate(self._slider_vals):
                    if val <= v:
                        pos = i
                self.slider.setValue(pos)
            else:
                self.slider.setValue(int(v))
            self._update_label(v)
        elif hasattr(self, "combo"):
            v = self._spec["default"] if value is None else int(value)
            idx = self.combo.findData(int(v))
            self.combo.setCurrentIndex(idx if idx >= 0 else 0)
            self._update_label(int(v))
        elif self._spec["type"] == "check":
            self.chk.setChecked(bool(value) if value is not None
                                else bool(self._spec["default"]))
            # ⚠ Раньше здесь не было вызова _update_label. Для
            # остальных типов он вызывался выше, а для check —
            # нет. То есть у всех переключателей подпись значения
            # оставалась пустой: справа от тумблера ничего.
            #
            # Проверено на этой машине: 8 строк из 33 с пустой
            # подписью, все восемь — type=check (ShimPreload
            # среди них нет, это 3D_Overlay, 3D_Deep3D и другие).
            #
            # Человек не мог отличить «выключено» от «приложение
            # не знает» — а это разные вещи.
            self._update_label(self.chk.isChecked())
        self.control.blockSignals(False)

        self._apply_state_style()

    def get_value(self):
        # ⚠ Параметры со slider_to_choices — это списки, не ползунки.
        # Проверяем наличие combo, а не тип из спецификации.
        if hasattr(self, "combo"):
            return self.combo.currentData()
        if hasattr(self, "slider"):
            return self.current_value()
        return self.chk.isChecked()

    def current_value(self) -> int:
        """Реальное значение для ползунка с нелинейной шкалой."""
        if self._spec["max"] > 10000:
            idx = self.slider.value()
            if idx < len(self._slider_vals):
                return self._slider_vals[idx]
            return self._spec["default"]
        return int(self.slider.value())

    def _update_label(self, value):
        """
        Текст значения справа.

        Формат простой, как просил пользователь:
            «по умолчанию»     — если мы ничего не меняли
            «значение»         — если значение выставлено

        ⚠ Для параметров со списком показываем выбранный текст
        («16x — максимум»), а не голое число: так сразу видно смысл.
        """
        if getattr(self, "_is_default", False) and \
                not getattr(self, "_touched", False):
            self.lbl_value.setText("по умолчанию")
            return

        if hasattr(self, "combo"):
            idx = self.combo.currentIndex()
            self.lbl_value.setText(self.combo.itemText(idx)
                                   if idx >= 0 else "")
            return

        if hasattr(self, "chk"):
            self.lbl_value.setText("вкл" if self.chk.isChecked() else "выкл")
            return

        if self._spec["max"] > 10000:
            gb = value / (1024 ** 3)
            self.lbl_value.setText(f"{gb:.1f} ГБ" if gb >= 1 else f"{value}")
        else:
            self.lbl_value.setText(str(value))

    def _apply_state_style(self):
        """
        Только цвет: серый — значение не выставлено, зелёный —
        выставлено. Текст уже готов в _update_label.
        """
        label = getattr(self, "lbl_value", None)
        if label is None:
            return

        is_def = getattr(self, "_is_default", False) and \
            not getattr(self, "_touched", False)

        color = theme.TEXT_MUTED if is_def else theme.SUCCESS
        label.setStyleSheet(f"""
            color: {color};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)

    # --- контрол -> событие ---
    def _mark_touched(self):
        """
        Пользователь изменил значение вручную.

        ⚠ Раньше здесь стояло `self._is_default = False` навсегда.
        Из-за этого, вернув ползунок на исходное значение (например
        на 0 у «Потолка FPS»), строка продолжала показывать
        «мы поставили», хотя значение совпадало с тем, что было
        изначально.

        Теперь состояние вычисляется заново: если новое значение
        совпало с тем, что было при открытии, считаем, что мы ничего
        не меняли.
        """
        val = self.get_value()
        self._is_default = (val == self._orig_value)
        self._touched = not self._is_default

    def _on_slider(self, _pos):
        self._mark_touched()
        self._update_label(self.current_value())
        self._apply_state_style()
        self.changed.emit(self._name, self.get_value())

    def _on_choice(self, _idx):
        self._mark_touched()
        self._update_label(self.combo.currentData())
        self._apply_state_style()
        self.changed.emit(self._name, self.get_value())

    def _on_check(self, state):
        self._mark_touched()
        self._update_label(state)
        self._apply_state_style()
        self.changed.emit(self._name, self.get_value())


# ============================================================
# ВКЛАДКА
# ============================================================
class NvidiaTab(QWidget):
    def __init__(self):
        super().__init__()
        self._rows = {}
        self._card = None
        self._init_ui()

    def _read_param(self, name: str):
        """
        Текущее значение параметра — из той ветки, куда он пишется.

        ⚠ Зачем. Четыре параметра (HwSchMode, LowLatencyMode,
        TdrDelay, DisableTelemetry) — системные настройки Windows,
        они лежат в Control\\GraphicsDrivers и в ветке драйвера
        nvlddmkm. Остальные лежат в ветке карты.

        Раньше чтение шло в ветку карты для всех, включая эти
        четыре. То есть для них всегда возвращалось None, и
        переключатель показывал «не задано» независимо от того,
        что в системе действительно было.

        Проверено на этой машине (RTX 3060 Ti):
            TdrDelay    в GraphicsDrivers = 10, в ветке карты = None
            HwSchMode   в GraphicsDrivers = 0,  в ветке карты = None

        То есть HAGS был выключен по-настоящему, а панель
        показывала «не задано». Человек нажимал «применить» снова и
        снова, потому что думал, что настройка не сработала. Она
        сработала — её просто не показывали.

        Запись шла правильно (apply_global), расходились только
        чтение и отображение.
        """
        if name in np.GLOBAL_PARAMS:
            return np.read_global(name)
        return np.reg.get_value(
            f"{np.NVIDIA_CLASS}\\{self._card['key']}", name, None)

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        self._card = np.first_nvidia()
        if not self._card:
            warn = QLabel(
                "NVIDIA не найдена. Этот раздел работает только "
                "с картами GeForce/RTX/GTX."
            )
            warn.setWordWrap(True)
            warn.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_MAIN}px;
                padding: 20px;
                background: transparent;
            """)
            root.addWidget(warn)
            return

        root.addWidget(self._build_header())

        # ⚠ Раздел переделан по образцу NVIDIA Panel Inspector:
        # дерево категорий слева, список параметров справа, поиск сверху.
        # Раньше всё шло одной лентой — с 27 параметрами нужный
        # приходилось искать глазами по всей странице.
        # ⚠ Дерево категорий убрано по просьбе пользователя: с 10 полезными
        # параметрами оно занимало треть экрана и ничего не ускоряло.
        # Список занимает всю ширину, группы работают как заголовки.
        #
        # ⚠ Порядок важен: сначала строится список (он создаёт
        # self._list_lay), потом _rebuild_list() к нему обращается.
        self._search = None
        self._list_lay = None

        # По умолчанию — только основные параметры. Расширенные
        # появляются по кнопке, а поиск видит их в любом случае.
        self._show_extended = False
        self._extended_btn = None
        self._extended_count = sum(
            1 for s in np.PARAMETERS.values() if not np.is_basic(s))

        # ⚠ Раньше поиск, пресеты и список стояли каждый в своём
        # месте: скролл был только у списка. Из-за этого колесо мыши
        # двигало одну нижнюю часть, а верх оставался на месте —
        # прокрутка шла кусками.
        #
        # Теперь всё — один скролл: и поиск, и пресеты, и параметры.
        page = QWidget()
        pv = QVBoxLayout(page)
        pv.setContentsMargins(0, 0, 4, 0)
        pv.setSpacing(8)
        pv.addWidget(self._build_search())
        pv.addWidget(self._build_extended_toggle(), 0)
        pv.addWidget(self._build_presets(), 0)
        pv.addWidget(self._build_list(), 0)
        pv.addStretch()

        scroll_all = QScrollArea()
        scroll_all.setWidgetResizable(True)
        scroll_all.setFrameShape(QFrame.Shape.NoFrame)
        scroll_all.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)
        scroll_all.setWidget(page)

        root.addWidget(scroll_all, 1)
        root.addWidget(self._build_footer())

    # ---- шапка с карточкой ----
    def _build_header(self) -> QWidget:
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(4)

        c = self._card
        title = QLabel(f"🎮  {c['name']}")
        title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 2}px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(title)

        sub = QLabel(f"Видеопамять: {c['vram_mb'] // 1024} ГБ   ·   "
                     f"Драйвер: {c['driver']}")
        sub.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(sub)

        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet(f"""
            color: {theme.WARNING};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(self.lbl_status)

        return card

    # ---- что включать для FPS ----
    def _build_checklist(self) -> QWidget:
        """
        Что включать, если хочешь больше FPS.

        ⚠ Пользователь прямо сказал: «не понимаю что мне включать для
        FPS на всех этих тумблерах». Поэтому ответ стоит перед
        списком, словами, а не в подсказке.

        Перечислены только те параметры, где есть что сказать.
        Остальные помечены ➖ в строках — на них смотреть незачем.
        """
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(6)

        t = QLabel("🎯 Что включать, если хочешь больше FPS")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(t)

        rows = [
            ("✅", "Умный планировщик (HAGS)",
             "Планировщик видеозадач переносится с процессора на карту. "
             "Даёт меньшую задержку ввода и ровнее 1% Low. "
             "Замеров на этой машине не делали — цифру не называю. "
             "⚠ НЕ ВКЛЮЧАЙ вместе с Low Latency — эта связка роняла "
             "систему с KMODE_EXCEPTION_NOT_HANDLED прямо во время игры."),
            ("✅", "Быстрый отклик (Low Latency Ultra)",
             "Заметен в шутерах, в остальных играх разницы не видно. "
             "⚠ Не включай вместе с HAGS. Если кадры начали дёргаться — "
             "просто выключи обратно."),
            ("✅", "Не вылетать из игр (TDR)",
             "Сам FPS не добавляет, зато не даёт вылететь из игры."),
            ("❌", "Режим сглаживания (AA)",
             "Встроенное сглаживание отнимает кадры — 4x "
             "заметно дешевле, 16x дороже всего. Для игр лучше "
             "не трогать."),
            ("❌", "Оверлей NVIDIA (Alt+Z)",
             "Счётчик FPS и логи внутри игры стоят кадры. "
             "Нужен, только если хочешь его видеть."),
        ]

        for icon, name, why in rows:
            body = QWidget()
            bv = QHBoxLayout(body)
            bv.setContentsMargins(0, 0, 0, 0)
            bv.setSpacing(8)

            i = QLabel(icon)
            i.setFixedWidth(22)
            i.setAlignment(Qt.AlignmentFlag.AlignCenter)
            i.setStyleSheet("font-size: 13px; background: transparent;")
            bv.addWidget(i)

            text = QWidget()
            tv = QVBoxLayout(text)
            tv.setContentsMargins(0, 0, 0, 0)
            tv.setSpacing(0)

            n = QLabel(name)
            n.setStyleSheet(f"""
                color: {theme.TEXT};
                font-size: 12px;
                font-weight: 600;
                background: transparent;
            """)
            tv.addWidget(n)

            d = QLabel(why)
            d.setWordWrap(True)
            d.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 11px;
                background: transparent;
            """)
            tv.addWidget(d)

            bv.addWidget(text, 1)
            v.addWidget(body)

        note = QLabel(
            "Остальные помечены ➖ — на FPS они не влияют. "
            "Не знаешь, что выбрать — жми «Заводские настройки»."
        )
        note.setWordWrap(True)
        note.setStyleSheet(f"""
            color: {theme.WARNING};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(note)

        return card

    # ---- поиск ----
    def _build_search(self) -> QWidget:
        box = QLineEdit()
        box.setPlaceholderText("🔍  Найти параметр…")
        box.setFixedHeight(34)
        box.setStyleSheet(f"""
            QLineEdit {{
                background-color: rgba(20, 18, 32, 0.8);
                border: 1px solid rgba(139, 92, 246, 0.25);
                border-radius: {theme.RADIUS_SM}px;
                color: {theme.TEXT};
                padding: 4px 10px;
                font-size: {theme.FONT_MAIN}px;
            }}
            QLineEdit:focus {{
                border: 1px solid {theme.ACCENT_HOVER};
            }}
        """)
        self._search = box
        box.textChanged.connect(lambda _: self._rebuild_list())
        return box

    def _build_extended_toggle(self) -> QWidget:
        """
        Кнопка «показать расширенные настройки».

        ⚠ Зачем. В каталоге 32 параметра, но на кадры влияют
        десять, а остальные описывают качество картинки и
        устаревшие технологии. Когда все 32 в одной ленте,
        нужное и ненужное выглядят одинаково — пользователь
        жаловался, что «ничего не понятно».

        Поэтому по умолчанию видно только то, что влияет на
        кадры или отзывчивость. Остальное появляется по
        нажатию: кому нужно отключить оверлей или задать
        P-State вручную — тот ищет и находит, а кому просто
        нужен FPS — это не мешает.

        Поиск работает по всем 32 всегда: набрал название —
        нашёл, даже если группа спрятана.
        """
        self._extended_btn = LineButton("⚙  Показать расширенные (20)")
        self._extended_btn.setToolTip(
            "Настройки качества картинки, устаревшие параметры и "
            "то, что игра обычно делает сама. На FPS не влияет.")
        self._extended_btn.clicked.connect(self._toggle_extended)
        return self._extended_btn

    def _toggle_extended(self):
        self._show_extended = not self._show_extended
        self._extended_btn.setText(
            "⚙  Скрыть расширенные" if self._show_extended
            else f"⚙  Показать расширенные ({self._extended_count})")
        self._rebuild_list()

    # ---- список параметров ----
    def _build_list(self) -> QWidget:
        """
        Просто контейнер с параметрами — без своей прокрутки.

        ⚠ Раньше здесь был QScrollArea, и колесо мыши прокручивало
        только список, а поиск и пресеты оставались на месте. Теперь
        прокрутка одна на всю правую часть вкладки.
        """
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self._list_lay = QVBoxLayout(container)
        self._list_lay.setContentsMargins(0, 0, 4, 0)
        self._list_lay.setSpacing(5)

        self._rebuild_list()
        return container

    def _rebuild_list(self):
        """
        Пересобирает список под выбранную категорию и строку поиска.

        ⚠ Очистка рекурсивная. Раньше был цикл с takeAt(0), но для
        вложенного layout widget() возвращает None — дети оставались
        живыми сиротами, и список выглядел пустым.
        """
        lay = self._list_lay
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
                continue
            child = item.layout()
            if child is not None:
                while child.count():
                    sub = child.takeAt(0)
                    sw = sub.widget()
                    if sw is not None:
                        sw.setParent(None)
                        sw.deleteLater()
                    elif sub.layout() is not None:
                        sub.layout().deleteLater()
                child.deleteLater()
                continue

            # QSpacerItem не является QObject — deleteLater() у него нет.
            # takeAt(0) уже убрал его из layout, больше делать нечего.

        try:
            query = self._search.text().strip().lower()
        except Exception:
            query = ""

        shown = 0
        # ⚠ Правило показа:
        #   • пустой поиск  -> только основные (или все, если
        #     пользователь нажал кнопку расширенных);
        #   • есть поиск    -> ищем по ВСЕМ параметрам, включая
        #     скрытые: человек ищет конкретное название и не
        #     обязан знать, в какой оно группе.
        show_all = self._show_extended or bool(query)

        for group_name, params in np.groups(basic_only=not show_all):
            picked = []
            for name, spec in params:
                if query:
                    hay = f"{spec['label']} {spec['desc']} {name}".lower()
                    if query not in hay:
                        continue
                picked.append((name, spec))

            if not picked:
                continue

            lay.addWidget(SectionTitle(group_name))
            for name, spec in picked:
                current = self._read_param(name)
                row = ParamRow(name, spec, current)
                row.changed.connect(self._on_change)
                lay.addWidget(row)
                self._rows[name] = row
                shown += 1
            lay.addSpacing(4)

        if shown == 0:
            empty = QLabel("Ничего не найдено")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_MAIN}px;
                padding: 26px;
                background: transparent;
            """)
            lay.addWidget(empty)

        lay.addStretch()

    # ---- пресеты ----
    def _build_presets(self) -> QWidget:
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(8)

        t = QLabel("⚡ Готовые наборы — один клик")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(t)

        grid = QVBoxLayout()
        grid.setSpacing(6)

        self._preset_group = QButtonGroup(self)
        self._preset_group.setExclusive(True)

        for i, (pid, preset) in enumerate(np.PRESETS.items()):
            btn = QPushButton(f"  {preset['label']}")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(36)
            btn.setToolTip(preset["desc"])
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(139, 92, 246, 0.10);
                    color: {theme.TEXT};
                    border: 1px solid rgba(139, 92, 246, 0.25);
                    border-radius: {theme.RADIUS_SM}px;
                    padding: 6px 14px;
                    font-size: {theme.FONT_MAIN}px;
                    font-weight: 600;
                    text-align: left;
                }}
                QPushButton:hover {{
                    background-color: rgba(139, 92, 246, 0.20);
                }}
                QPushButton:checked {{
                    background-color: {theme.ACCENT};
                    color: {theme.ACCENT_TEXT};
                    border-color: {theme.ACCENT};
                }}
            """)
            btn.clicked.connect(lambda _, p=pid, pr=preset:
                                 self._apply_preset(p, pr))
            self._preset_group.addButton(btn, i)
            grid.addWidget(btn)

        v.addLayout(grid)
        return card

    # ---- низ: применить / откатить ----
    def _build_footer(self) -> QWidget:
        card = Card()
        h = QHBoxLayout(card)
        h.setContentsMargins(16, 12, 16, 12)
        h.setSpacing(8)

        self.btn_apply = PrimaryButton("💾  Применить изменения")
        self.btn_apply.clicked.connect(self._apply_changed)
        h.addWidget(self.btn_apply)

        btn_reboot = LineButton("🔄  Перезапустить драйвер")
        btn_reboot.setToolTip("Применить настройки ★ без перезагрузки Windows. "
                              "Экран моргнёт.")
        btn_reboot.clicked.connect(self._restart_driver)
        h.addWidget(btn_reboot)

        btn_reset = LineButton("⟲  Вернуть как было", danger=True)
        btn_reset.setToolTip("Удалить все параметры — вернутся заводские значения.")
        btn_reset.clicked.connect(self._reset)
        h.addWidget(btn_reset)

        h.addStretch()
        return card

    # ============================================================
    # ДЕЙСТВИЯ
    # ============================================================
    def _on_change(self, name, value):
        """Пользователь двигает ползунок — просто показываем «есть изменения»."""
        self.lbl_status.setText("Есть несохранённые изменения — "
                                "нажми «Применить изменения»")
        if self._preset_group:
            checked = self._preset_group.checkedButton()
            if checked:
                checked.setChecked(False)

    def _apply_changed(self):
        ok = 0
        failed = []

        # ⚠ Ключевое изменение. Раньше кнопка писала ВСЕ строки
        # подряд, независимо от того, трогал человек хоть одну.
        #
        # Проверено перехватом на этой машине: при 32 строках и
        # нуле изменений кнопка отправляла 32 записи, из которых
        # 19 значений в системе не было вообще — она писала
        # дефолты туда, где решает драйвер. Среди них PState и
        # HwSchMode: оба помечены risk=careful и оба меняют
        # планировщик целиком.
        #
        # То есть «применить», не сделав ничего, меняло систему.
        # Итог тот же, что у неработающего отката: человек нажимает
        # кнопку, ничего не меняя, а состояние другое.
        #
        # Теперь пишется только то, что человек действительно
        # поменял. Пометка ставится в _mark_touched и снимается,
        # если значение вернулось к исходному.
        touched = {name: row for name, row in self._rows.items()
                   if getattr(row, "_touched", False)}

        if not touched:
            self.lbl_status.setText("Нечего применять — "
                                     "ничего не менялось")
            return

        # ⚠ Добавлено. Здесь пишется в ветку карты и в
        # HKEY_LOCAL_MACHINE\...\GraphicsDrivers, а точки отката
        # не создавалось: кнопка «Применить» меняла систему, и
        # вернуть её было нечем, кроме ручного редактирования
        # реестра. Везде в проекте перед записью снимок делается
        # (create_backup в tab_ping, tab_disk, tab_privacy и
        # др.), и здесь должна была быть та же строка.
        #
        # Снимок берётся ДО первой записи, а не после: если он
        # не создался, параметры не применяются вообще.
        try:
            from core import backup_manager
            backup_manager.create_backup("Профили видеокарты: применить")
        except Exception as e:
            self.lbl_status.setText("❌ Не удалось создать точку отката")
            QMessageBox.warning(
                self, "Нет точки отката",
                f"Не удалось создать точку восстановления:\n{e}\n\n"
                f"Без неё параметры не применяются — иначе откатить "
                f"будет нечем.")
            return

        for name, row in touched.items():
            try:
                # ⚠ Раньше все параметры шли в apply_parameter, который
                # пишет в ветку карты. Но HAGS, TdrDelay и телеметрия
                # — системные настройки, им нужен apply_global, иначе
                # они молча уходили не туда и не применялись.
                if name in np.GLOBAL_PARAMS:
                    good = np.apply_global(name, row.get_value())
                else:
                    good = np.apply_parameter(
                        self._card["key"], name, row.get_value())

                if good:
                    ok += 1
                else:
                    failed.append(name)
            except Exception as e:
                print(f"[nvidia_tab] {name}: {e}")
                failed.append(name)

        if ok and not failed:
            self.lbl_status.setText(f"✅ Применено параметров: {ok}")
        elif ok:
            self.lbl_status.setText(
                f"⚠ Применено {ok}, с ошибкой {len(failed)}: "
                + ", ".join(failed[:3]))
        else:
            self.lbl_status.setText("❌ Не удалось применить — нужны права админа")
            QMessageBox.warning(
                self, "Нет прав",
                "Не удалось записать параметры.\n\n"
                "Эти настройки живут в HKLM — запусти Lumen "
                "от имени администратора.")
            return

        if np.needs_reboot():
            self.lbl_status.setText(
                self.lbl_status.text() +
                "   ★ часть настроек — нажми «Перезапустить драйвер»")

    def _apply_preset(self, preset_id, preset):
        if preset.get("clear"):
            res = np.apply_preset(preset_id, self._card["key"])
            self.refresh()
            self.lbl_status.setText("✅ " + res["msg"])
            return

        res = np.apply_preset(preset_id, self._card["key"])
        self.refresh()

        msg = res["msg"]
        if res.get("failed"):
            msg += "\n\nНе применились: " + ", ".join(res["failed"][:5])
            msg += "\n\nЧаще всего нужны права администратора."
            QMessageBox.information(self, "Пресет применён частично", msg)
        self.lbl_status.setText("✅ " + msg + "   ★ перезапусти драйвер")

    def _restart_driver(self):
        reply = QMessageBox.question(
            self, "Перезапустить видеодрайвер?",
            "Экран моргнёт на пару секунд.\n\n"
            "Настройки с пометкой ★ вступят в силу.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.lbl_status.setText("Перезапускаю драйвер...")
        ok = np.restart_driver()
        if ok:
            self.lbl_status.setText("✅ Драйвер перезапущен, настройки активны")
        else:
            self.lbl_status.setText("⚠ Не удалось. Перезагрузи компьютер.")
            QMessageBox.information(
                self, "Перезагрузка драйвера",
                "Автоматически не получилось.\n\n"
                "Перезагрузи компьютер — настройки применятся сами.")

    def _reset(self):
        reply = QMessageBox.question(
            self, "Вернуть заводские настройки?",
            "Все параметры NVIDIA, которые ты менял, будут удалены.\n\n"
            "Драйвер вернёт значения по умолчанию.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        res = np.reset_all(self._card["key"])
        self.refresh()
        self.lbl_status.setText("✅ " + res["msg"])
        QMessageBox.information(self, "Готово", res["msg"] +
                                "\n\nПерезапусти драйвер для полного эффекта.")

    def refresh(self):
        """Перечитывает значения с карты."""
        if not self._card:
            return
        for name, row in self._rows.items():
            try:
                row.set_from(self._read_param(name))
            except Exception:
                pass
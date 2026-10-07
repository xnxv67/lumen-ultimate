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

        if ctype == "slider":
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
            self.combo.setFixedWidth(280)
            row = QHBoxLayout()
            row.addWidget(self.combo)
            row.addStretch()
            v.addLayout(row)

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
        if self._spec["type"] == "slider":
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
        elif self._spec["type"] == "choice":
            v = self._spec["default"] if value is None else int(value)
            idx = self.combo.findData(int(v))
            self.combo.setCurrentIndex(idx if idx >= 0 else 0)
            self._update_label(int(v))
        elif self._spec["type"] == "check":
            self.chk.setChecked(bool(value) if value is not None
                                else bool(self._spec["default"]))
        self.control.blockSignals(False)

        self._apply_state_style()

    def get_value(self):
        if self._spec["type"] == "slider":
            return self.current_value()
        if self._spec["type"] == "choice":
            return self.combo.currentData()
        return self.chk.isChecked()

    def current_value(self) -> int:
        """Реальное значение для слайдера с нелинейной шкалой."""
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

        Без слов «карта сама», «мы поставили» и прочих — они только
        путали. Человеку нужно знать одно: стоит ли тут значение или
        нет, и какое именно.
        """
        if getattr(self, "_is_default", False) and \
                not getattr(self, "_touched", False):
            self.lbl_value.setText("по умолчанию")
            return

        t = self._spec["type"]
        if t == "slider":
            if self._spec["max"] > 10000:
                gb = value / (1024 ** 3)
                self.lbl_value.setText(f"{gb:.1f} ГБ" if gb >= 1 else f"{value}")
            else:
                self.lbl_value.setText(str(value))
        elif t == "choice":
            idx = self.combo.findData(int(value))
            self.lbl_value.setText(self.combo.itemText(idx) if idx >= 0 else "")
        elif t == "check":
            self.lbl_value.setText("вкл" if self.chk.isChecked() else "выкл")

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
        # ⚠ Порядок важен: сначала строится список (он создаёт
        # self._list_lay), потом дерево вызывает _pick(), который
        # уже обращается к этому списку. Раньше дерево строилось
        # первым — и падало с AttributeError.
        self._search = None
        self._list_lay = None
        self._filter = "all"
        self._tree_buttons = {}

        body = QHBoxLayout()
        body.setSpacing(12)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(8)
        # ⚠ Раньше поиск, пресеты и список стояли каждый в своём
        # месте: скролл был только у списка. Из-за этого колесо мыши
        # двигало одну нижнюю часть, а верх оставался на месте —
        # прокрутка шла кусками.
        #
        # Теперь всё правое поле — один скролл. Прокручивается
        # вся вкладка целиком: и поиск, и пресеты, и параметры.
        page = QWidget()
        pv = QVBoxLayout(page)
        pv.setContentsMargins(0, 0, 4, 0)
        pv.setSpacing(8)
        pv.addWidget(self._build_search())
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

        rv.addWidget(scroll_all)

        body.addWidget(self._build_tree(), 1)
        body.addWidget(right, 3)

        root.addLayout(body, 1)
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
             "+3–8% FPS и ровнее 1% Low. Это главное, что стоит включить."),
            ("✅", "Быстрый отклик (Low Latency Ultra)",
             "+2–5% в шутерах. Если кадры начнут дёргаться — выключи."),
            ("✅", "Не вылетать из игр (TDR)",
             "Сам FPS не добавляет, зато не даёт вылететь из игры."),
            ("❌", "Режим сглаживания (AA)",
             "4x отнимает 5% FPS, 8x — 12%. Для игр лучше не трогать."),
            ("❌", "Оверлей NVIDIA (Alt+Z)",
             "Счётчик FPS прямо в игре съедает 1–2%. Нужен, только "
             "если хочешь его видеть."),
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

    # ---- дерево категорий ----
    def _build_tree(self) -> QWidget:
        """
        Категории параметров слева — как в NVIDIA Panel Inspector.

        Клик по категории оставляет только её параметры. Есть пункты
        «Все параметры» и «Только полезные» (те, что помечены ✅),
        чтобы не листать то, что на FPS не влияет.
        """
        box = QFrame()
        box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        box.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(20, 18, 32, 0.6);
                border: 1px solid rgba(139, 92, 246, 0.18);
                border-radius: {theme.RADIUS}px;
            }}
        """)

        v = QVBoxLayout(box)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(1)

        self._tree_buttons = {}
        self._filter = "use"

        # ⚠ Пункт «Все параметры» убран: в списке остались только
        # полезные для FPS, поэтому он показывал бы ровно то же самое.
        # Бесполезные параметры (сглаживание, оверлей, ограничитель
        # кадров, TDR) по просьбе пользователя из списка выкинуты.
        # Они остаются в nvidia_profiles.py — их используют пресеты,
        # и их можно найти поиском по названию.
        # ⚠ Пункт «Полезные для FPS» убран — он был единственным фильтром
        # и просто занимал место. Список и так содержит только
        # полезные параметры, поэтому заголовок вводил в заблуждение.
        groups = list(np.groups())

        for g, params in groups:
            n_up = sum(1 for _, s in params if s.get("fps") == "up")
            # ⚠ Категории, где нет ни одного полезного параметра,
            # убраны из дерева. Пользователь прямо попросил убрать
            # бесполезные настройки: «Редко нужно», «Качество текстур»
            # и прочие только занимали место и мешали найти нужное.
            if n_up == 0:
                continue
            b = self._tree_button(f"{g}  ·  {n_up}")
            b.clicked.connect(lambda _, k=g: self._pick(k))
            self._tree_buttons[g] = b
            v.addWidget(b)

        v.addStretch()
        # По умолчанию открыт список полезных, а не все 28 параметров.
        self._pick("use")
        return box

    def _tree_button(self, text: str) -> "LineButton":
        b = LineButton(text)
        b.setFixedHeight(28)
        self._tree_style(b, active=False)
        return b

    def _tree_style(self, b, active: bool):
        bg = "rgba(139, 92, 246, 0.24)" if active else "transparent"
        edge = theme.ACCENT_HOVER if active else "transparent"
        color = theme.TEXT if active else theme.TEXT_DIM
        weight = "700" if active else "400"
        b.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                border: none;
                border-left: 2px solid {edge};
                color: {color};
                text-align: left;
                padding: 3px 8px;
                font-size: 12px;
                font-weight: {weight};
            }}
            QPushButton:hover {{
                background-color: rgba(139, 92, 246, 0.14);
                color: {theme.TEXT};
            }}
        """)

    def _pick(self, key: str):
        for k, b in self._tree_buttons.items():
            self._tree_style(b, active=(k == key))
        self._filter = key
        self._rebuild_list()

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
        for group_name, params in np.groups():
            if self._filter not in ("all", "use") and \
                    self._filter != group_name:
                continue

            picked = []
            for name, spec in params:
                # ⚠ Пользователь: «ОСТАВЬ ТОЛЬКО ПОЛЕЗНЫЕ ДЛЯ ФПС НАХУЯ
                # ТАМ КАК САМ ТЫ ПОМЕТИЛ БЕСПОЛЕЗНЫЕ ШТУКИ».
                # Раз помечено как не влияющее на FPS — не показываем
                # в общем списке. Данные остаются в nvidia_profiles.py
                # (пресеты их используют), и найти их можно поиском.
                useful = spec.get("fps") == "up"

                if self._filter in ("all", "use") and not useful:
                    if not query:      # поиск всё равно покажет
                        continue

                if query:
                    hay = f"{spec['label']} {spec['desc']} {name}".lower()
                    if query not in hay:
                        continue
                picked.append((name, spec))

            if not picked:
                continue

            lay.addWidget(SectionTitle(group_name))
            for name, spec in picked:
                current = np.reg.get_value(
                    f"{np.NVIDIA_CLASS}\\{self._card['key']}", name, None)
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
        for name, row in self._rows.items():
            try:
                if np.apply_parameter(self._card["key"], name, row.get_value()):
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
                cur = np.reg.get_value(
                    f"{np.NVIDIA_CLASS}\\{self._card['key']}", name, None)
                row.set_from(cur)
            except Exception:
                pass
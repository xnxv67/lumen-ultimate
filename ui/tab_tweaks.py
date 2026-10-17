"""
Новая вкладка «Твики» вместо простыни.

Проблема, которую это решает: в старой вкладке 96 переключателей
в один список. Человек не понимает, что где, и выключает всё подряд.

Здесь твики разложены по 5 группам, и у каждой группы честный
ответ в заголовке:

  Поднимает FPS     что реально ускоряет
  Слабый эффект      помогает, но почти незаметно
  Приватность и чистка   не про FPS, по желанию
  Осторожно          может навредить в конкретных случаях
  Недоступно         на этом железе не сработает

Вредные твики убраны из приложения полностью — их тут нет.
"""

import time

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QApplication, QMessageBox,
)

from . import theme
from .widgets import Card, PrimaryButton, LineButton

from core import master, verify as vf, safe_master, compat


# ============================================================
# ГРУППЫ
# ============================================================
GROUPS = [
    # ⚠ Ключ — это статус вердикта из core.verify, а не
    # произвольное имя. Раньше здесь стоял ключ "up", которого
    # среди статусов нет, поэтому группа выходила пустой, а
    # 50 настроек со статусом ok терялись.
    ("ok", "⚡", "Поднимает FPS",
     "Эти настройки реально ускоряют игры. Включай смело.",
     theme.SUCCESS),

    ("limited", "👍", "Слабый эффект",
     "Помогают, но почти незаметно. Безвредны.",
     theme.TEXT_DIM),

    ("clean", "🧹", "Приватность и чистка",
     "Не ускоряет игры. Убирает рекламу, телеметрию и "
     "лишние службы. Полезно для тишины и приватности, "
     "но кадров не добавит.",
     theme.ACCENT_HOVER),

    ("risky", "⚠️", "Осторожно",
     "Может навредить в конкретных случаях. "
     "Прочитай, почему, перед включением.",
     theme.WARNING),

    ("blocked", "🚫", "Недоступно",
     "На твоём железе это не сработает. "
     "Зачем тратить время.",
     theme.DANGER),
]

# Что относится к «чистке», а не к производительности
CLEAN_HINTS = (
    "telemetry", "ads", "cortana", "widgets", "bing", "suggest",
    "content", "activity", "junk", "print", "xbox", "camera",
    "mic", "sensors", "privacy", "tracking", "diagtrack",
    "background", "spotify", "consumer", "tailored", "advertis",
    # ⚠ Добавлено: автозагрузка — это тоже чистка.
    #
    # Раньше autorun попадал в плацебо и скрывался, хотя
    # отключение программ при старте — обычная работа по
    # приведению системы в порядок, как и отключение рекламы.
    # Человек, который хочет убрать лишнее из автозагрузки,
    # не должен искать это по другим вкладкам.
    "autorun",
)


def _is_clean(tid: str) -> bool:
    return any(h in tid.lower() for h in CLEAN_HINTS)


# Настройки, которые ускоряют игру напрямую, даже если в их
# названии есть слово из CLEAN_HINTS. Например, gamebar отключает
# фоновую запись Xbox — это ускорение, а не «чистка».
_FPS_DIRECT = {
    "gamebar", "gamebar_tips", "gamemode", "power_plan",
    "power_throttling", "ultimate", "core_parking", "msi_mode",
    "msi_priority", "win32_priority", "vrr", "d3d_mt", "dxgkrnl",
    "vsync_off", "hwaccel", "shader_cache", "nagle_off",
    "network_throttle", "bufferbloat_off", "high_perf_gpu",
    "windowed_games", "mouse_accel", "mouse_1to1", "animations",
    "startup_delay", "notifications", "maxconn",
}


# ============================================================
# РАБОЧИЙ ПОТОК
# ============================================================
class TweakWorker(QThread):
    """Применяет и читает твики в фоне."""

    progress = pyqtSignal(str, int, int)   # id, готово, всего

    # ⚠ Сигнал разбит на четыре числа вместо трёх.
    #   applied  — записано и должно работать
    #   noeffect — записано, но эффекта на этой системе нет
    #   failed   — не изменилось, вот это настоящая ошибка
    #   skipped  — не для этой версии Windows
    done = pyqtSignal(int, int, list, int, list)  # applied, failed, failed_ids, noeffect

    def __init__(self, ids, mode, parent=None):
        super().__init__(parent)
        self.ids = ids
        self.mode = mode          # "on" / "off"

    def run(self):
        from ui.tab_fps import APPLY_FUNC
        from core import state_snapshot as ss
        from core import tweak_effect as te
        from core import winver

        is_w11 = winver.is_win11()

        applied = 0
        noeffect = 0
        failed = []
        # Заблокированные для этой машины: показываем отдельно,
        # потому что «применено 12» при пропущенных четырёх —
        # это разные вещи, и молчать об этом нельзя.
        skipped_blocked = []
        total = len(self.ids)

        for i, tid in enumerate(self.ids):
            try:
                # ⚠ Главное. Здесь проверялась только версия
                # Windows, а совместимость с железом — нет.
                #
                # То есть на процессоре с 3D V-Cache кнопка
                # «Применить» в группе ставила core_parking в обход
                # _X3D_BLOCKED: проверка стояла только в
                # master.apply_all и в тумблере одиночной настройки.
                #
                # Ровно этим путём человек получил 90 градусов.
                # Кнопка «Оптимизировать» была защищена, а эта — нет.
                status, why = compat.check_tweak(tid)
                if status == "blocked":
                    # Абсолютно. Флаг «разрешить предупреждения»
                    # его не снимает: запрет — не предупреждение.
                    skipped_blocked.append((tid, why))
                    self.progress.emit(tid, i + 1, total)
                    continue

                # Твик, который не работает на этой версии
                # Windows, не применяем вовсе. Раньше он писался
                # в реестр и попадал в «применено», хотя на
                # Windows 11 старые ключи просто не читаются.
                ok_here, _why = te.applies(tid, is_w11)
                if not ok_here:
                    self.progress.emit(tid, i + 1, total)
                    continue

                # Снимок ДО. Раньше успех определялся как
                # bool(fn()), а 82 функции из 85 ничего не
                # возвращают: None становился False, и
                # применённая настройка считалась провалом.
                # Пользователь видел «Готово: 4, не удалось: 47».
                before = ss.get_current_state(tid)

                funcs = APPLY_FUNC.get(tid)
                if not funcs:
                    failed.append(tid)
                    self.progress.emit(tid, i + 1, total)
                    continue

                fn = funcs[0] if self.mode == "on" else funcs[1]
                fn()

                after = ss.get_current_state(tid)
                changed = self._check(before, after)

                if changed:
                    # ⚠ Записалось. Но работает ли это на
                    # этой системе — отдельный вопрос.
                    #
                    # Твик из категории «освобождает систему»
                    # или «плацебо» по определению не ускорит
                    # игру. Считать его успехом нельзя: человек
                    # нажмёт кнопку, увидит число и будет ждать
                    # FPS, которого не будет.
                    if te.get(tid)["effect"] in (te.REAL, te.LAB):
                        applied += 1
                    else:
                        noeffect += 1
                else:
                    failed.append(tid)

            except Exception as e:
                print(f"[tweaks] {tid}: {e}")
                failed.append(tid)

            self.progress.emit(tid, i + 1, total)
            time.sleep(0.02)

        self.done.emit(applied, len(failed), failed, noeffect,
                          skipped_blocked)

    # что значит «настройка включена» в значении
    _ON = ("включено", "1", "on", "да", "работает", "true",
           "максимальная", "высок", "приоритет", "high")
    _OFF = ("отключено", "выключено", "0", "off", "нет", "false",
            "не задан", "hpet")

    def _check(self, before, after) -> bool:
        """
        Считает настройку применённой, если значение оказалось
        в нужном состоянии.

        ⚠ Сравнение идёт с тем, что было ДО. По одним словам
        угадывать нельзя: значения разные — «включено»,
        «42 (0x2a)», «Максимальная производительность»,
        «MSISupported=0».

        Если настройка уже была в нужном состоянии — это тоже
        успех: она применена, просто ничего не изменилось.
        """
        b = str(before).strip().lower()
        a = str(after).strip().lower()

        if a in ("", "—", "none"):
            return False

        if self.mode == "on":
            if any(w in a for w in self._ON):
                return True
        else:
            if any(w in a for w in self._OFF):
                return True

        # значение изменилось — запись прошла
        return b != a


# ============================================================
# ВКЛАДКА
# ============================================================
class _StateReader(QThread):
    """
    Читает состояние всех настроек вне главного потока.

    ⚠ Зачем. Состояний 138, а часть get_all_status() отвечает
    не через реестр, а запуском процесса. Прямой вызов держал
    вкладку «Все твики» занятой 3.3 секунды при первом
    открытии, и окно на это время не отвечало.

    Пока данных нет, переключатели стоят как есть, а состояние
    «не прочитано» отмечено отдельно — молча показывать их
    выключенными было бы враньём.
    """

    done = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def run(self):
        try:
            from core import master
            data = master.get_all_tweak_states()
        except Exception as e:
            self.failed.emit(str(e))
            return
        self.done.emit(data)


class TweaksTab(QWidget):
    """Твики, разложенные по группам с честным ответом."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._group_boxes = {}
        self._worker = None
        # Строки по tweak_id — чтобы фоновое чтение состояний
        # нашло их, когда придёт ответ.
        self._rows = {}
        # Читатель состояний идёт в потоке, иначе вкладка
        # замирала на 3.3 секунды.
        self._state_thread = None
        self._build_ui()
        QTimer.singleShot(0, self._load_status)

    # ---------------- интерфейс ----------------
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(14)

        root.addWidget(self._build_header())
        root.addWidget(self._build_legend(), 0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setStyleSheet(
            f"QScrollArea {{ background: transparent; }}"
            f"QScrollArea > QWidget > QWidget {{ background: transparent; }}"
        )

        self._page = QWidget()
        self._lay = QVBoxLayout(self._page)
        self._lay.setContentsMargins(0, 0, 8, 0)
        self._lay.setSpacing(12)

        for key, emoji, title, hint, color in GROUPS:
            self._lay.addWidget(self._build_group(key, emoji, title, hint, color))

        self._lay.addStretch()
        self._scroll.setWidget(self._page)
        root.addWidget(self._scroll, 1)

    def _build_header(self):
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(20, 16, 20, 16)
        v.setSpacing(6)

        t = QLabel("🛠  Твики")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 3}px;
            font-weight: 800;
            background: transparent;
        """)
        v.addWidget(t)

        sub = QLabel(
            f"{len(master.TWEAK_MODULE_MAP)} настроек. Каждая проверена "
            f"на твоём железе — включай то, что подходит."
        )
        sub.setWordWrap(True)
        sub.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 12px;
            background: transparent;
        """)
        v.addWidget(sub)
        return card

    def _build_legend(self):
        """Сводка: сколько твиков в каждой группе."""
        box = QFrame()
        box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        box.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.06);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        h = QHBoxLayout(box)
        h.setContentsMargins(16, 10, 16, 10)
        h.setSpacing(6)

        self._legend_labels = {}
        for key, emoji, title, _, color in GROUPS:
            lbl = QLabel(f"{emoji} {title}")
            lbl.setStyleSheet(f"""
                color: {color};
                font-size: 12px;
                font-weight: 700;
                background: transparent;
            """)
            h.addWidget(lbl)
            h.addSpacing(14)

        h.addStretch()
        self._lbl_total = QLabel("")
        self._lbl_total.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 12px;
            background: transparent;
        """)
        h.addWidget(self._lbl_total)
        return box

    def _build_group(self, key, emoji, title, hint, color):
        card = Card()
        card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        card.setStyleSheet(f"""
            Card {{
                background-color: rgba(255, 255, 255, 0.02);
                border: 1px solid rgba(255, 255, 255, 0.05);
                border-radius: {theme.RADIUS}px;
            }}
        """)

        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)

        # --- заголовок группы: кликабельный ---
        head = QHBoxLayout()
        head.setSpacing(8)

        # ⚠ Своего сворачивания больше нет: список группы всегда
        # виден целиком. Заголовок — обычный текст, клик по нему
        # ничего не делает, поэтому ловить его незачем.
        #
        # Раньше здесь была стрелка и словарь self.arrow, который
        # ещё и обнулялся в цикле построения групп, из-за чего
        # сворачивание остальных падало с KeyError. Всё это
        # удалено вместе с механизмом.
        title_lbl = QLabel(f"{emoji}  {title}")
        title_lbl.setStyleSheet(f"""
            color: {color};
            font-size: {theme.FONT_MAIN + 1}px;
            font-weight: 800;
            background: transparent;
        """)
        title_lbl.setMinimumHeight(24)
        head.addWidget(title_lbl, 1)

        title_lbl = QLabel(f"{emoji}  {title}")
        title_lbl.setStyleSheet(f"""
            color: {color};
            font-size: {theme.FONT_MAIN + 1}px;
            font-weight: 800;
            background: transparent;
        """)

        cnt = QLabel("…")
        cnt.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 12px;
            background: transparent;
        """)
        head.addWidget(cnt)

        btn_on = LineButton("✅ Включить все")
        btn_on.setFixedHeight(30)
        btn_on.clicked.connect(lambda _, k=key: self._apply_group(k, "on"))
        head.addWidget(btn_on)

        btn_off = LineButton("↩️  Выключить все")
        btn_off.setFixedHeight(30)
        btn_off.clicked.connect(lambda _, k=key: self._apply_group(k, "off"))
        head.addWidget(btn_off)

        v.addLayout(head)

        # --- объяснение группы ---
        #
        # ⚠ Раньше здесь стояла видимая строка под заголовком
        # группы: «Повышает FPS. Работает всегда, безопасно»,
        # «Чистка и приватность. Не про FPS…» и так далее.
        #
        # Пользователь попросил их убрать: пять групп, у каждой
        # абзац текста, и между заголовком и первым тумблером
        # было три строки мелкого шрифта. Список из 84 переключателей
        # начинался с текста, а выглядело это так, будто
        # разработчик оправдывается.
        #
        # Текст не выкинут — он в подсказке на заголовке группы и
        # на самой карточке. Наводишь — читаешь; не нав��дишь —
        # видишь чистый список.
        #
        # Заголовок берёт подсказку с собой, иначе текст был бы
        # недоступен вовсе.
        for target in (card, title_lbl):
            try:
                target.setToolTip(hint or "")
            except Exception:
                pass

        self._counts = getattr(self, "_counts", {})
        self._counts[key] = cnt

        # --- контейнер твиков ---
        box = QWidget()
        box.setLayout(QVBoxLayout())
        box.layout().setContentsMargins(0, 0, 0, 0)
        box.layout().setSpacing(6)
        v.addWidget(box)

        self._group_boxes[key] = box
        self._group_counts_lbl = self._counts
        self._group_boxes[f"{key}__tweaks"] = box

        # ⚠ Кликабельной шапки больше нет: сворачивание убрано,
        # кликать по заголовку незачем. Раньше здесь висел
        # mousePressEvent на click_bar, title_lbl и стрелке, и
        # нажатие на «Включить все» попадало в заголовок, потому
        # что всё лежало в одном ряду.

        return card

    # ---------------- логика ----------------
    def _toggle_group(self, key):
        """
        Больше ничего не делает.

        ⚠ Раньше здесь было сворачивание и раскрытие группы.
        Три попытки починить не сработали, и каждый раз выглядело
        одинаково: заголовок на месте, полоса с настройками пустая.
        Причины менялись — скрытый виджет терял геометрию, потом
        инвертировалось условие, потом Qt не пересчитывал высоту, —
        то есть ломалось что-то разное, а пользователь видел одно
        и то же.

        Решено убрать механизм целиком. Список всегда виден, и
        сломаться ему не на чем: нет скрытия, нет анимации, нет
        состояния, которое надо где-то хранить и восстанавливать.

        Вместо этого вверху есть фильтры — найти нужную настройку
        среди девяноста шести проще по поиску, чем по раскрытию
        шести списков.
        """
        return

    def _debug(self, msg):
        """Пишет состояние групп в лог.

        ⚠ По скриншоту нельзя понять, в чём дело: стрелка
        повёрнута, а строк нет. Значит либо высота нулевая, либо
        виджеты скрыты, либо группа вне области прокрутки. В лог
        пишутся все числа сразу, чтобы не гадать.
        """
        try:
            from core import logger as log
            log.info(f"[tweaks] {msg}")
        except Exception:
            pass

    def _tweaks_of(self, key):
        """
        Какие твики попадают в группу.

        ⚠ Первая версия сравнивала статус напрямую, из-за чего твик
        со статусом limited попадал сразу и в «Поднимает FPS», и в
        «Слабый эффект» — 11 дублей, а статус none не попадал
        никуда и 3 настройки терялись.

        Теперь распределение взаимно исключающее: каждая настройка
        ровно в одной группе, сумма равна числу твиков.
        """
        out = []

        for tid in master.TWEAK_MODULE_MAP:
            st = vf.verify(tid)['status']
            is_clean = _is_clean(tid) and tid not in _FPS_DIRECT

            # Приватность и чистка: не про FPS, по желанию.
            # Сюда уходят и те, что проверка назвала ok, но про
            # них честнее сказать «реклама и телеметрия» — иначе
            # они попадают в «Поднимает FPS», что неправда.
            if key == 'clean':
                if is_clean:
                    out.append(tid)
                continue
            if is_clean:
                continue

            # остальные группы — строго по статусу
            if st == key:
                out.append(tid)

        return out

    def _start_state_reader(self):
        """
        Запустить фоновое чтение состояний.

        Повторный запуск, пока предыдущий ещё идёт, игнорируется:
        refresh() зовётся при каждом переходе на вкладку, иначе
        плодились бы потоки.
        """
        th = getattr(self, "_state_thread", None)
        if th is not None and th.isRunning():
            return

        thread = _StateReader()
        thread.done.connect(self._apply_states, Qt.ConnectionType.QueuedConnection)
        thread.failed.connect(
            lambda msg: print(f"[tweaks] состояния: {msg}"))
        self._state_thread = thread
        self._rows = getattr(self, "_rows", {})
        thread.start()

    def _apply_states(self, states: dict):
        """
        Проставить состояния по данным из потока.

        ⚠ None — значит «прочитать не удалось», а не «выключено».
        Такое нельзя показывать как выключенный переключатель:
        человек увидит «выкл», решит, что настройка не применена,
        и нажмёт ещё раз.
        """
        for tid, row in getattr(self, "_rows", {}).items():
            try:
                if tid not in states:
                    continue
                value = states[tid]
                if value is None:
                    row.setTooltip_state_unknown()
                else:
                    row.setChecked(value)
            except Exception as e:
                print(f"[tweaks] {tid}: {e}")

    def _load_status(self):
        """Заполняет группы твиками и их текущим состоянием."""
        from ui.tab_fps import TweakRow, SECTIONS
        from core import tweak_effect as te
        from core import winver
        from core import master

        # ⚠ Состояния читаем В ФОНЕ.
        #
        # Сначала здесь был прямой вызов get_all_tweak_states(), и
        # вкладка замирала на 3.3 секунды при первом открытии.
        # Меряется так: первый круг по всем вкладкам 4.99 с, из
        # них 3.27 с — эта одна. Окно при этом не отвечает.
        #
        # 138 настроек, часть get_all_status() отвечает запуском
        # процесса, поэтому быстро не выйдет. Строки строятся сразу
        # (0.25 с), состояния приезжают позже и расставляются по
        # переключателям.
        #
        # Это цена починки: раньше вкладка открывалась мгновенно
        # и показывала «всё выключено» независимо от системы.
        try:
            self._start_state_reader()
        except Exception as e:
            print(f"[tweaks] фоновое чтение: {e}")

        # ⚠ Твики, которые не работают на этой версии Windows,
        # не показываем вообще.
        #
        # Например, bootmenu и rsc работают только на Windows 10.
        # На Windows 11 эти ключи в реестре просто не читаются:
        # настройка применяется, выглядит как работающая, а
        # толку ноль. Человек ставит галочку, ждёт эффекта и не
        # получает его — и обоснованно жалуется, что твики
        # не работают.
        #
        # Скрытые твики не пропадают из программы: они просто не
        # показываются на той системе, где бесполезны.
        is_w11 = winver.is_win11()

        # ⚠ Скрываем две категории.
        #
        # Первая — не для этой версии Windows: на Windows 11
        # старые ключи просто не читаются.
        #
        # Вторая (новая) — плацебо: пишется в реестр, но на эту
        # систему не влияет. Раньше такие показывались с
        # подписью «не даст эффекта». Пользователь спросил, зачем
        # показывать то, что не работает, и прав: хуже, чем
        # не показать совсем.
        #
        # Чистка и приватность — исключение: они не про FPS, но
        # про них честно написано в заголовке группы, и человек
        # выбирает сам.
        self._hidden_for_win = set()
        for sec in SECTIONS:
            for t in sec.get("tweaks", []):
                tid = t["id"]
                if not te.is_useful(tid, is_w11):
                    self._hidden_for_win.add(tid)
                    continue
                eff = te.get(tid)["effect"]
                # ⚠ _is_clean — функция модуля, а не метод класса.
                # Обращение через self давало AttributeError, и
                # вкладка падала целиком при первой загрузке.
                if eff == te.PLACEBO and not _is_clean(tid):
                    self._hidden_for_win.add(tid)

        # ⚠ Раньше каждая перезагрузка пересоздавала виджеты и
        # показывала все группы заново. Поскольку refresh() вызывается
        # при каждом переключении на вкладку, свёрнутая группа
        # разворачивалась сама — переключился туда-обратно и всё
        # распалось.
        # Состояние сворачивания теперь живёт отдельно от виджетов.
        collapsed = getattr(self, "_collapsed", None)
        if collapsed is None:
            collapsed = self._collapsed = set()

        # Метаданные берём оттуда же, откуда их брала старая вкладка:
        # там уже расписаны эмодзи, названия и короткие описания.
        meta = {}
        for sec in SECTIONS:
            for t in sec.get("tweaks", []):
                meta[t["id"]] = t

        for key, *_ in [(g[0],) for g in GROUPS]:
            ids = [i for i in self._tweaks_of(key)
                   if i not in self._hidden_for_win]
            box = self._group_boxes[key]
            lay = box.layout()

            # ⚠ Раньше виджеты удалялись через deleteLater(). Это
            # отложенное удаление: на момент, когда мы добавляем
            # новые строки, старые ещё живы и держат прежнюю
            # геометрию. Qt не пересчитывает высоту, и группа
            # схлопывалась — на экране оставалась полоска в 22 px
            # вместо списка, при этом виджеты внутри были на месте.
            #
            # Воспроизведено: три вызова refresh() подряд — на
            # третьем высота box падала с 2494 до 22.
            #
            # Поэтому: сначала убираем из layout, потом удаляем
            # сразу, и только потом наполняем заново.
            old = []
            while lay.count():
                it = lay.takeAt(0)
                w = it.widget()
                if w:
                    old.append(w)
            for w in old:
                w.setParent(None)
                w.deleteLater()

            if not ids:
                lbl = QLabel("Нет настроек в этой группе")
                lbl.setStyleSheet(f"""
                    color: {theme.TEXT_MUTED};
                    font-size: 12px;
                    font-style: italic;
                    background: transparent;
                """)
                lay.addWidget(lbl)
                self._counts[key].setText("")
                continue

            self._counts[key].setText(f"{len(ids)}")

            for tid in ids:
                m = meta.get(tid, {})
                row = TweakRow(
                    tid,
                    m.get("emoji", "•"),
                    m.get("name", tid),
                    m.get("short", ""),
                    vf.verify(tid).get("reason", ""),
                )
                # Состояние проставит _apply_states(), когда
                # придёт из фонового потока.
                self._rows[tid] = row
                lay.addWidget(row)

            # ⚠ Принудительно пересчитываем геометрию: после
            # нескольких перезагрузок группа оставалась высотой
            # 22 px — виджеты внутри были, но список не
            # показывался.
            lay.invalidate()
            box.adjustSize()
            box.updateGeometry()

            # ⚠ Свернуть/развернуть здесь больше нечего: список
            # группы всегда показан целиком. Раньше здесь стояло
            # восстановление свёрнутого состояния и обновление
            # стрелки — обе вещи удалены вместе с механизмом.

            # ⚠ Пишем в лог, что получилось. По скриншоту не
            # видно, в чём дело: стрелка повёрнута, а строк нет.
            # В логе видно все три числа сразу — сколько строк,
            # какая высота и первая ли строка видима.
            first_row = lay.itemAt(0).widget()
            self._debug(
                f"загрузка «{key}»: строк={lay.count()}, "
                f"высота={box.height()}, "
                f"видна={box.isVisible()}, "
                f"первая строка h={first_row.height() if first_row else 0}"
            )

        # итог
        up = len(self._tweaks_of("ok"))
        total = len(master.TWEAK_MODULE_MAP)
        self._lbl_total.setText(f"ускоряют: {up} из {total}")

    def _apply_group(self, key, mode):
        # ⚠ Фильтруем скрытые: твики не для этой версии Windows
        # не применяем, даже если они попали в группу.
        hidden = getattr(self, "_hidden_for_win", set())
        ids = [i for i in self._tweaks_of(key) if i not in hidden]
        if not ids:
            return

        verb = "включаются" if mode == "on" else "выключаются"

        if not safe_master.is_admin():
            QMessageBox.warning(
                self, "Нужны права администратора",
                f"Сейчас {verb} {len(ids)} настроек, но у программы "
                f"нет прав на запись.\n\n"
                f"Без прав ничего не изменится — Windows не даст.\n\n"
                f"Закрой Lumen и запусти от имени администратора:\n"
                f"правый клик по ярлыку → «Запуск от имени "
                f"администратора».")
            return

        self._worker = TweakWorker(ids, mode, self)
        self._worker.done.connect(
            lambda ok, bad, failed, noeffect, blocked:
                self._on_done(ok, bad, failed, noeffect, blocked))
        self._worker.start()

    def _on_done(self, ok, bad, failed, noeffect=0,
                  blocked=()):
        """
        Показывает честный результат.

        ⚠ Раньше здесь было два числа: «Готово: N» и «Не удалось: M».
        Оба числа врали. Первое не включало настройки, которые
        применяются, но не ускоряют игру. Второе — считало
        провалом всё, что не вернуло истину из функции, а
        функции почти ничего не возвращают.

        Теперь четыре числа, и каждое означает что-то конкретное:
          ok       — записано и на этой системе работает
          noeffect — записано, но FPS не изменится (плацебо или
                     чистка системы, а не ускорение)
          bad      — не изменилось, вот это настоящие ошибки
          skipped  — не для этой версии Windows, не применялось
        """
        from core import winver

        verb = "Включено" if not failed else "Готово"
        msg = f"{verb}: {ok}"

        if noeffect:
            msg += (f"\nЗаписано без эффекта на FPS: {noeffect}\n"
                    f"   (отключение телеметрии, чистка, "
                    f"безопасность — полезно, но кадры не поднимет)")

        if blocked:
            msg += ("\n\nПропущено как неподходящее этому железу: "
                    + str(len(blocked)))
            for tid, why in list(blocked)[:6]:
                msg += f"\n  \u00b7 {tid} \u2014 {why[:64]}"

        if bad:
            msg += f"\n\nНе удалось: {bad}"

        # что именно не получилось — по-человечески, а не id
        if failed:
            from core import tweak_effect as te
            names = []
            for tid in failed[:6]:
                label = tid.replace("_", " ")
                names.append(f"   • {label}")
            if len(failed) > 6:
                names.append(f"   • и ещё {len(failed) - 6}")
            msg += "\n\n" + "\n".join(names)

        msg += (f"\n\n{winver.short()}. "
                "Часть настроек применяется после перезагрузки.")

        QMessageBox.information(self, "Готово", msg)
        self._load_status()

    def refresh(self):
        self._load_status()


# Таймер импортируется здесь, чтобы не тянуть его в начало файла
from PyQt6.QtCore import QTimer  # noqa: E402
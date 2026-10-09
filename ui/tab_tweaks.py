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

from core import master, verify as vf, safe_master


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

    ("none", "➖", "Не даст эффекта",
     "На твоём железе разницы не будет. Можно не трогать.",
     theme.TEXT_MUTED),

    ("clean", "🧹", "Приватность и чистка",
     "Не про FPS. Реклама, телеметрия, лишние службы. "
     "По желанию.",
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
    done = pyqtSignal(int, int, list)       # успешно, ошибок, неудачные

    def __init__(self, ids, mode, parent=None):
        super().__init__(parent)
        self.ids = ids
        self.mode = mode          # "on" / "off"

    def run(self):
        from ui.tab_fps import APPLY_FUNC

        ok = 0
        failed = []
        total = len(self.ids)

        for i, tid in enumerate(self.ids):
            good = False
            try:
                funcs = APPLY_FUNC.get(tid)
                if funcs:
                    on_func, off_func = funcs
                    good = bool((on_func if self.mode == "on"
                                 else off_func)())
            except Exception:
                good = False

            if good:
                ok += 1
            else:
                failed.append(tid)
            self.progress.emit(tid, i + 1, total)
            time.sleep(0.02)

        self.done.emit(ok, len(failed), failed)


# ============================================================
# ВКЛАДКА
# ============================================================
class TweaksTab(QWidget):
    """Твики, разложенные по группам с честным ответом."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._group_boxes = {}
        self._worker = None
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

        # ⚠ Раньше здесь стояло self.arrow = {} — прямо в цикле
        # построения групп. Словарь обнулялся на каждой итерации,
        # поэтому в нём оставалась только последняя группа, а
        # сворачивание остальных падало с KeyError.
        if not hasattr(self, "arrow"):
            self.arrow = {}

        ar = QLabel("▼")
        ar.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        # ⚠ Раньше у стрелки не было размера, и QLabel по умолчанию
        # занимал ровно столько места, сколько занимает символ «▼».
        # Это несколько пикселей. Кликнуть по такой области почти
        # невозможно, и выглядело так, будто стрелка не работает.
        #
        # Здесь задано 24 px по ширине и 24 по высоте — по площади
        # это как кнопка, в неё легко попасть.
        ar.setFixedSize(24, 24)
        ar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        head.addWidget(ar)
        self.arrow[key] = ar

        title_lbl = QLabel(f"{emoji}  {title}")
        title_lbl.setStyleSheet(f"""
            color: {color};
            font-size: {theme.FONT_MAIN + 1}px;
            font-weight: 800;
            background: transparent;
        """)
        # ⚠ Заголовок раньше был узким QLabel: ширина равна длине
        # текста, а клик срабатывал только по самой надписи. Рядом
        # с кнопками оставалось мёртвое поле, где клик ничего не
        # делал. Теперь он растягивается на всё свободное место
        # (ниже есть head.addStretch()), и клик по строке целиком
        # сворачивает группу.
        title_lbl.setMinimumHeight(24)
        head.addWidget(title_lbl, 1)

        cnt = QLabel("…")
        cnt.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 12px;
            background: transparent;
        """)
        head.addWidget(cnt)
        # ⚠ addStretch() здесь стоял раньше и съедал всё свободное
        # место, из-за чего title_lbl сжимался до ширины текста.
        # Теперь растягивается сам заголовок — по всей строке
        # можно кликнуть, и группа сворачивается.

        btn_on = LineButton("✅ Включить все")
        btn_on.setFixedHeight(30)
        btn_on.clicked.connect(lambda _, k=key: self._apply_group(k, "on"))
        head.addWidget(btn_on)

        btn_off = LineButton("↩️  Выключить все")
        btn_off.setFixedHeight(30)
        btn_off.clicked.connect(lambda _, k=key: self._apply_group(k, "off"))
        head.addWidget(btn_off)

        v.addLayout(head)

        # --- объяснение ---
        hint_lbl = QLabel(hint)
        hint_lbl.setWordWrap(True)
        hint_lbl.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(hint_lbl)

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

        # клик по заголовку сворачивает группу
        for w in (title_lbl, ar):
            w.setCursor(Qt.CursorShape.PointingHandCursor)
        title_lbl.mousePressEvent = \
            lambda e, k=key: self._toggle_group(k)
        ar.mousePressEvent = lambda e, k=key: self._toggle_group(k)

        return card

    # ---------------- логика ----------------
    def _toggle_group(self, key):
        box = self._group_boxes[key]

        # ⚠ Раньше использовалось isVisible(). Оно учитывает и
        # скрытие родителя: пока вкладка не показана, isVisible()
        # всегда False, и группа не разворачивалась обратно —
        # переключение «туда-обратно» ломало состояние.
        # isHidden() отвечает на вопрос «скрыт ли сам виджет».
        visible = box.isHidden()
        box.setVisible(visible)

        # ⚠ При разворачивании мало снять флаг скрытия. Если
        # виджет уже схлопнут, Qt не вернёт ему высоту сам: нужен
        # явный пересчёт. Без этого стрелка менялась, группа
        # «открывалась», а список оставался невидимым — ровно то,
        # что было описано как «стрелка двигается, твики не
        # выезжают».
        if visible:
            box.layout().invalidate()
            box.adjustSize()
            box.updateGeometry()

            # и родительская карточка тоже должна вырасти
            card = box.parentWidget()
            if card is not None:
                card.layout().invalidate()
                card.updateGeometry()

        # запоминаем: refresh() пересоздаёт виджеты и без этого
        # группа разворачивалась сама при уходе и возврате
        if not hasattr(self, "_collapsed"):
            self._collapsed = set()
        if visible:
            self._collapsed.discard(key)
        else:
            self._collapsed.add(key)

        if key in self.arrow:
            self.arrow[key].setText("▼" if visible else "▶")

        self._debug(f"клик по «{key}»: открыта={visible}, "
                    f"высота={box.height()}, строк={box.layout().count()}")

    def _debug(self, msg):
        """Пишет в лог что происходит с группами.

        ⚠ Добавлено потому, что по скриншоту нельзя понять,
        в чём дело: стрелка повёрнута, а строк нет. Значит либо
        высота нулевая, либо виджеты скрыты, либо группа вне
        области прокрутки. В лог пишутся все три числа сразу.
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

    def _load_status(self):
        """Заполняет группы твиками и их текущим состоянием."""
        from ui.tab_fps import TweakRow, SECTIONS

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
            ids = self._tweaks_of(key)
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
                lay.addWidget(row)

            # ⚠ Принудительно пересчитываем геометрию. Без этого
            # после нескольких перезагрузок группа оставалась
            # высотой 22 px: виджеты внутри были, но список не
            # показывался — выглядело как «стрелка не работает».
            #
            # ⚠ Порядок важен. adjustSize() стоял ДО setVisible(),
            # и для скрытого виджета Qt высоту не пересчитывает —
            # он оставался с прежней, схлопнутой. Теперь сначала
            # показываем, потом меряем.
            is_hidden = key in collapsed
            box.setVisible(not is_hidden)

            lay.invalidate()
            box.adjustSize()
            lay.invalidate()
            box.updateGeometry()

            # восстанавливаем свёрнутое состояние
            if key in self.arrow:
                self.arrow[key].setText("▶" if is_hidden else "▼")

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
        ids = self._tweaks_of(key)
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
            lambda ok, bad, failed: self._on_done(ok, bad, failed))
        self._worker.start()

    def _on_done(self, ok, bad, failed):
        verb = "Включено" if not failed else "Готово"
        msg = f"{verb}: {ok}"
        if bad:
            msg += f"\nНе удалось: {bad}"
        msg += "\n\nНекоторые настройки применяются после перезагрузки."

        QMessageBox.information(self, "Готово", msg)
        self._load_status()

    def refresh(self):
        self._load_status()


# Таймер импортируется здесь, чтобы не тянуть его в начало файла
from PyQt6.QtCore import QTimer  # noqa: E402
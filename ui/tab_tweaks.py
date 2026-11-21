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
    QScrollArea, QApplication, QMessageBox, QSpinBox,
)

from . import theme
from .widgets import Card, PrimaryButton, LineButton

from core import master, verify as vf, safe_master, compat
from core import manual_tweaks as _mt


# ============================================================
# ГРУППЫ
# ============================================================
# ============================================================
# ТЕМЫ, а не вердикты
# ============================================================
# ⚠ Раньше ключ группы был статусом проверки: «Поднимает FPS» =
# ok, «Слабый эффект» = limited, «Приватность» = clean.
#
# То есть 84 переключателя были разложены не по назначению, а по
# тому, насколько мы уверены в результате. Таймер, сетевой буфер
# и шейдерный кэш оказывались рядом с отключением рекламы —
# просто потому, что все они получили статус ok.
#
# Человек приходит с вопросом «что нажать, чтобы не лагало» и
# получает список, отсортированный по уверенности. Это и есть
# причина, почему список не складывался в голове.
#
# Теперь группа отвечает на вопрос «про что это». Вердикт при
# этом не потерян — он уезжает в значок и подсказку у самой
# настройки, то есть туда, где человек смотрит на тумблер.
#
# ⚠ ПОРЯДОК СЛОВАРЕЙ ВАЖЕН: проверка идёт сверху вниз, первое
# совпадение забирает твик. Иначе «nagle» попал бы и в «Сеть»
# (он сетевой), и в «Задержка ввода» — а человек ищет его именно
# там, потому что в игре это отклик.
TOPIC_KEYWORDS = {
    # --- задержка ввода: то, что человек чувствует рукой ---
    "input": (
        "mouse", "keyboard", "nagle", "timer_resolution", "input",
        "accel", "polling", "hid", "pointer", "menu_delay",
        "drag_full", "keyqueue", "hwaccel", "dpc", "mmcss",
        "feedback",
    ),
    # --- сеть ---
    "network": (
        "network", "tcp", "udp", "dns", "net", "wifi", "ipv6",
        "teredo", "rss", "ecn", "chimney", "maxconn", "throttle",
        "bufferbloat", "queue", "lstm", "autotuning", "npcap",
        "concurrency", "llmnr", "doq", "smb1", "netbios", "wpad",
    ),
    # --- видеокарта и игра ---
    "graphics": (
        "shader", "vrr", "lowlat", "hags", "mpo", "fullscreen",
        "gamemode", "gamebar", "dvr", "msi", "d3d", "dxgkrnl",
        "gpu", "graphics", "hwsch", "flip", "anisotrop", "lod",
        "texture", "resample", "sharp", "overlay", "capture",
        "windowed_games", "vsync_off", "scaling_off",
    ),
    # --- частота кадров: то, что реально поднимает счётчик ---
    "fps": (
        "power_plan", "power_throttling", "power_latency",
        "thread_priority", "win32_priority", "ultimate", "timing",
        "core_parking", "sysmain", "csrss", "boost", "pstate",
    ),
    # --- система, память, диск ---
    "system": (
        "memory", "ram", "pagefile", "paging", "sleep", "hibernate",
        "boot", "defrag", "prefetch", "search", "index", "service",
        "uac", "security_latency", "ioplay", "largesyscache",
        "disk", "ssd", "trim", "timeout", "sys", "animations",
        "hdcp", "biometric", "numlock", "reboot", "superfetch",
    ),
    # --- приватность и лишнее ---
    "privacy": (
        "telemetry", "ads", "bing", "cortana", "widget", "content",
        "activity", "junk", "print", "xbox", "camera", "mic",
        "sensor", "privacy", "tracking", "diagtrack", "spotify",
        "consumer", "tailored", "advertis", "autorun", "autostart",
        "handwriting", "onedrive", "accessibility", "clipboard",
        "nearby", "location", "copilot", "suggest", "startup",
        "notification", "lanman", "svchost", "recall",
        "delivery_opt", "uwp_background", "sync", "steps",
        "mobility", "recorder",
    ),
}

GROUPS = [
    # ⚠ Ключ — тема, а не вердикт. Почему: см. TOPIC_KEYWORDS.
    # Формат прежний — 5 полей, чтобы циклы отрисовки и легенды
    # (строки 316 и 367) не пришлось трогать.
    ("fps", "\u26a1", "\u0427\u0430\u0441\u0442\u043e\u0442\u0430 \u043a\u0430\u0434\u0440\u043e\u0432",
     "\u0422\u043e, \u0447\u0442\u043e \u043f\u043e\u0434\u043d\u0438\u043c\u0430\u0435\u0442 FPS \u0438 \u0443\u0431\u0438\u0440\u0430\u0435\u0442 \u043c\u0438\u043a\u0440\u043e\u0444\u0440\u0438\u0437\u044b.",
     theme.SUCCESS),

    ("input", "\U0001F3AF", "\u0417\u0430\u0434\u0435\u0440\u0436\u043a\u0430 \u0432\u0432\u043e\u0434\u0430",
     "\u041e\u0442\u043a\u043b\u0438\u043a \u043c\u044b\u0448\u0438 \u0438 \u043a\u043b\u0430\u0432\u0438\u0430\u0442\u0443\u0440\u044b, \u0440\u043e\u0432\u043d\u043e\u0441\u0442\u044c \u043a\u0430\u0434\u0440\u0430.",
     theme.TEXT_DIM),

    ("graphics", "\U0001F5A5", "\u0412\u0438\u0434\u0435\u043e\u043a\u0430\u0440\u0442\u0430 \u0438 \u0438\u0433\u0440\u0430",
     "\u0414\u0440\u0430\u0439\u0432\u0435\u0440, \u0438\u0433\u0440\u043e\u0432\u043e\u0439 \u0440\u0435\u0436\u0438\u043c, \u0447\u0442\u043e \u043c\u0435\u0448\u0430\u0435\u0442 \u043a\u0430\u0434\u0440\u0430\u043c.",
     theme.TEXT_DIM),

    ("network", "\U0001F310", "\u0421\u0435\u0442\u044c",
     "\u041f\u0438\u043d\u0433, \u043e\u0436\u0438\u0434\u0430\u043d\u0438\u0435 \u0432 \u0441\u0435\u0442\u0438, \u043b\u0438\u0448\u043d\u0438\u0435 \u043e\u0436\u0438\u0434\u0430\u043d\u0438\u044f.",
     theme.TEXT_DIM),

    ("system", "\u2699", "\u0421\u0438\u0441\u0442\u0435\u043c\u0430, \u043f\u0430\u043c\u044f\u0442\u044c, \u0434\u0438\u0441\u043a",
     "\u0411\u044b\u0441\u0442\u044b\u0439 \u0441\u0442\u0430\u0440\u0442, \u0444\u0430\u0439\u043b \u043f\u043e\u0434\u043a\u0430\u0447\u043a\u0438, \u043e\u0431\u0441\u043b\u0443\u0436\u0438\u0432\u0430\u043d\u0438\u0435.",
     theme.WARNING),

    ("privacy", "\U0001F512", "\u041f\u0440\u0438\u0432\u0430\u0442\u043d\u043e\u0441\u0442\u044c \u0438 \u043b\u0438\u0448\u043d\u0435\u0435",
     "\u0420\u0435\u043a\u043b\u0430\u043c\u0430, \u0442\u0435\u043b\u0435\u043c\u0435\u0442\u0440\u0438\u044f, \u0444\u043e\u043d\u043e\u0432\u044b\u0435 \u0441\u043b\u0443\u0436\u0431\u044b. \u041a\u0430\u0434\u0440\u043e\u0432 \u043d\u0435 \u0434\u043e\u0431\u0430\u0432\u043b\u044f\u0435\u0442.",
     theme.DANGER),
]

# Что относится к «чистке», а не к производительности
CLEAN_HINTS = (
    "telemetry", "ads", "cortana", "widgets", "bing", "suggest",
    "content", "activity", "junk", "print", "xbox", "camera",
    "mic", "sensors", "privacy", "tracking", "diagtrack",
    "background", "spotify", "consumer", "tailored", "advertis",
    "sync", "steps", "mobility", "recorder",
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
# ПОЛЕ ВВОДА ЗНАЧЕНИЯ
# ============================================================

# ⚠ Что здесь и зачем. У большинства настроек включение и
# выключение — это две разные команды (netsh, bcdedit, powercfg),
# и промежуточного числа между ними нет: у hibernate «выключено»
# либо «включено», у ecn то же самое. Поле со стрелками у такой
# настройки выглядело бы как точность, которой нет.
#
# Поэтому поле рисуется только там, где у твика объявлен
# настоящий диапазон (core.manual_tweaks.VALUE_RANGES), а сам
# список берётся оттуда же. Добавишь твик с диапазоном — поле
# появится само, без правок здесь.
def _make_value_spin(tid: str, parent=None):
    rng = _mt.get_range(tid)
    if not rng:
        return None

    box = QWidget(parent)
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(6)

    spin = QSpinBox()
    spin.setRange(rng["min"], rng["max"])
    spin.setSingleStep(rng.get("step", 1))
    spin.setValue(rng.get("default", rng["min"]))
    spin.setMinimumHeight(34)
    spin.setMinimumWidth(78)
    spin.setSuffix(rng.get("suffix", ""))
    spin.setAlignment(Qt.AlignmentFlag.AlignRight)
    spin.setStyleSheet(f"""
        QSpinBox {{
            background-color: rgba(99, 102, 241, 0.1);
            color: {theme.TEXT};
            border: 1px solid rgba(99, 102, 241, 0.28);
            border-radius: {theme.RADIUS_SM}px;
            padding: 4px 10px;
            font-size: {theme.FONT_MAIN}px;
        }}
    """)
    spin.setToolTip(
        f"Значение применяется кнопкой «Применить значение». "
        f"Диапазон: от {rng['min']} до {rng['max']}."
    )

    btn = LineButton("Применить", parent=box)
    btn.setFixedHeight(34)
    btn.clicked.connect(lambda: self._apply_value(tid, spin.value()))

    row.addWidget(spin)
    row.addWidget(btn)
    box._spin = spin          # чтобы _load_status мог прочитать
    return box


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
    done = pyqtSignal(int, int, list, int, list, dict)  # applied, failed, failed_ids, noeffect, blocked, reasons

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
        # ⚠ Добавлено: настоящая причина каждого провала.
        # Раньше она терялась, и интерфейс писал человеку одно и
        # то же на любой случай: «Проверь, что Lumen запущен от
        # имени администратора». Но права к этому моменту уже
        # проверены (см. is_admin() выше по коду) — если прав нет,
        # приложение выходит раньше. То есть совет про админа
        # был гарантированно неверным и уводил человека искать
        # не ту проблему.
        reasons = {}
        # Заблокированные для этой машины: показываем отдельно,
        # потому что «применено 12» при пропущенных четырёх —
        # это разные вещи, и молчать об этом нельзя.
        skipped_blocked = []
        total = len(self.ids)

        # ⚠ Добавлено. Здесь пишется в реестр (HKLM), а точки
        # отката не создавалось ни для группового применения, ни
        # для одиночного переключателя. Везде в проекте перед
        # записью снимок делается (tab_ping, tab_disk,
        # tab_privacy, панель NVIDIA), и здесь должна была быть
        # та же строка.
        #
        # Одна точка на весь заход, а не на каждый твик: снимок
        # снимает состояние целиком, и 20 точек подряд только
        # занимают место. Откат от неё вернёт всё.
        #
        # Если снимок не создался — не пишем вовсе. Иначе человек
        # настроит систему, а откатывать будет нечем.
        try:
            from core import backup_manager
            backup_manager.create_backup(
                f"Все твики: {self.mode}")
        except Exception as e:
            self.done.emit(0, total, list(self.ids), 0, [], {})
            QMessageBox.warning(
                None, "Нет точки отката",
                f"Не удалось создать точку восстановления:\n{e}\n\n"
                f"Настройки не применяются — без точки отката "
                f"вернуть их будет нечем.")
            return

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
                    reasons[tid] = "для этой настройки нет функции применения"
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
                    reasons[tid] = (
                        f"значение в реестре не изменилось "
                        f"(было «{before}», осталось «{after}»)")

            except Exception as e:
                print(f"[tweaks] {tid}: {e}")
                failed.append(tid)
                reasons[tid] = f"{type(e).__name__}: {e}"

            self.progress.emit(tid, i + 1, total)
            time.sleep(0.02)

        self.done.emit(applied, len(failed), failed, noeffect,
                       skipped_blocked, reasons)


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
        # Ручные твики, у которых нет места в тематических группах
        self._manual_rows = {}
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

        # ⚪ Карточка ручных настроек строит строки со своей
        # обработкой, поэтому её наполнение происходит здесь, а не
        # в _load_status: те строки не проходят через разбор по
        # темам, их туда класть нельзя.
        _manual = self._build_manual_card()
        if _manual is not None:
            self._lay.addWidget(_manual)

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

        # ⚠ Без этой строки карточка группы не доходила до
        # self._lay: функция возвращала None, addWidget(None)
        # молча ничего не делал, и на вкладке оставалась только
        # карточка ручных настроек. Нашлось прогоном: _lay
        # содержал 1 элемент вместо 8, а все шесть _group_boxes
        # были удалены как осиротевшие.
        return card

    def _build_manual_card(self):
        """
        Карточка «Ручные настройки» — тех, у кого нет своего места.

        ⚠ Зачем. Проверено на этой машине: 17 ручных твиков есть в
        master.TWEAK_MODULE_MAP и рисуются в тематических группах.
        Пять — ipv6, ecn, rss, qos, mpo — в карте модулей не
        значились, то есть в интерфейсе их не существовало.

        Причина правильная: эта карта описывает, что применяется
        кнопкой «Применить ВСЁ», а ручные твики по определению в
        неё не должны попадать. Класть их туда нельзя — это
        означало бы включить их в массовое применение, а
        ipv6 и mpo помечены красным.

        Поэтому у них отдельная карточка и отдельный путь
        применения: manual_tweaks.apply(), где проверка
        совместимости, подтверждение и точка отката уже есть.

        Кнопок «включить все» здесь нет намеренно: ручная
        настройка включается человеком и по одной, с причиной
        рядом.
        """
        orphans = [t for t in _mt.list_all()
                   if t["id"] not in master.TWEAK_MODULE_MAP]
        if not orphans:
            return None

        # TweakRow в этом файле импортируется локально (см.
        # _load_status), поэтому и здесь — локально, чтобы не
        # менять порядок импортов ради одной строки.
        from ui.tab_fps import TweakRow

        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(8)

        title = QLabel("🖐  Ручные настройки")
        title.setStyleSheet(f"""
            color: {theme.WARNING};
            font-size: {theme.FONT_MAIN + 1}px;
            font-weight: 800;
            background: transparent;
        """)
        v.addWidget(title)

        hint = QLabel(
            "Эти настройки не применяются вместе с остальными: "
            "у каждой своя причина, и она написана рядом. "
            "Включай по одной.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(hint)

        box = QWidget()
        box.setLayout(QVBoxLayout())
        box.layout().setContentsMargins(0, 0, 0, 0)
        box.layout().setSpacing(6)

        for t in orphans:
            tid = t["id"]
            row = TweakRow(
                tid,
                t.get("emoji", "•"),
                t.get("label", tid),
                t.get("reason", ""),
                # ⚠ Подсказка здесь — это причина быть ручной,
                # а не описание эффекта. Одно другому не мешает.
                "",
                on_toggle=self._on_manual_toggle,
            )
            # карта совместимости про этот твик ничего не знает,
            # поэтому точка статуса не рисуется вовсе
            try:
                row._toggle_widget.setVisible(False)
            except Exception:
                pass
            self._manual_rows[tid] = row
            box.layout().addWidget(row)

        v.addWidget(box)
        return card

    def _on_manual_toggle(self, tid: str, state: bool):
        """
        Ручной твик из нижней карточки.

        Ведёт в core.manual_tweaks.apply() — там уже есть
        проверка совместимости, точка отката до записи и
        запрет обходить blocked.
        """
        t = _mt.get_by_id(tid)
        label = t.get("label", tid)
        mode = "on" if state else "off"

        if not safe_master.is_admin():
            self._revert_manual(tid)
            QMessageBox.information(
                self, "Нужны права администратора",
                f"«{label}» пишется в системный реестр, а у "
                f"программы нет на это прав.\n\n"
                f"Без прав ничего не изменится — Windows не даст.")
            return

        try:
            status, reason = compat.check_tweak(tid)
        except Exception:
            status, reason = "ok", ""

        allow = False
        if status == "blocked":
            self._revert_manual(tid)
            QMessageBox.warning(
                self, "Недоступно на этом железе",
                f"«{label}» здесь применять нельзя.\n\n{reason}")
            return
        if status == "warning":
            ans = QMessageBox.question(
                self, "Требует подтверждения",
                f"«{label}»\n\n{reason}\n\n"
                f"{'Включить' if state else 'Выключить'} всё равно?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if ans != QMessageBox.StandardButton.Yes:
                self._revert_manual(tid)
                return
            allow = True

        # ⚠ Второй рубеж: метка риска. compat молчит о bufferbloat_off
        # («ломает autotuning, YouTube грузится медленно»), а
        # настройка помечена красным.
        try:
            from core import safe_guard as _sg
            need, why = _sg.confirm_required(tid)
        except Exception:
            need, why = False, ""
        if need:
            ans = QMessageBox.question(
                self, "Требует подтверждения",
                f"«{label}»\n\n{why or t.get('reason', '')}\n\n"
                f"{'Включить' if state else 'Выключить'} всё равно?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if ans != QMessageBox.StandardButton.Yes:
                self._revert_manual(tid)
                return

        try:
            res = _mt.apply(tid, allow_warnings=allow)
        except Exception as e:
            self._revert_manual(tid)
            QMessageBox.warning(
                self, "Не получилось",
                f"«{label}»: {type(e).__name__}: {e}")
            return

        if res.get("ok"):
            QMessageBox.information(
                self, "Готово",
                f"«{label}»: применено.\n\n"
                f"Откатить: «Настройки» → «Точки восстановления».")
        else:
            self._revert_manual(tid)
            QMessageBox.warning(
                self, "Не получилось",
                f"«{label}»: {res.get('reason') or 'запись не удалась'}")

        self._load_status()

    def _revert_manual(self, tid: str):
        row = self._manual_rows.get(tid)
        if row is None:
            return
        try:
            t = _mt.get_by_id(tid)
            import importlib
            mod = importlib.import_module(f"core.{t['module']}")
            fn = getattr(mod, t["get"], None)
            cur = fn() if fn else False
            row.setChecked(bool(cur))
        except Exception:
            try:
                row.setChecked(not row.isChecked())
            except Exception:
                pass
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

        ⚠ Раньше группа была статусом проверки — ok, limited,
        clean, risky, blocked. То есть список разложен по
        уверенности в результате, а не по назначению: таймер и
        шейдерный кэш стояли рядом с отключением рекламы,
        потому что все три получили статус ok.

        Теперь группа — тема: fps, input, graphics, network,
        system, privacy.

        ⚠ Распределение взаимно исключающее. Ключи проверяются
        по порядку, первое совпадение забирает твик, поэтому
        «nagle» попадает в «Задержка ввода» (человек ищет его
        именно там), а не дублируется в «Сеть».

        ⚠ Всё, что не совпало ни с одной темой, идёт в «Система».
        Положить настройку не туда — мелкая беда. Потерять её —
        человек включил «всё», а настройки нет, и потом ищет её
        в баге.
        """
        out = []

        for tid in master.TWEAK_MODULE_MAP:
            low = tid.lower()
            topic = "system"              # запасная тема, не потеря
            for name, words in TOPIC_KEYWORDS.items():
                if any(w in low for w in words):
                    topic = name
                    break
            if topic == key:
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
                    # ⚠ Обработчик передаётся. Раньше его тут не
                    # было, и переключатель у всех 82 строк был
                    # мёртвым: _handle_toggle начинается с проверки
                    # «есть ли обработчик», и без него просто
                    # выходил. Вид был рабочий, действия не было.
                    on_toggle=self._on_row_toggle,
                    # ⚠ Поле ввода есть только у твиков с
                    # объявленным диапазоном. У остальных числа
                    # нет, и показывать его было бы враньём.
                    value_widget=_make_value_spin(tid, self),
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

        # ⚠ Раньше здесь стояло len(self._tweaks_of("ok")). Группы
        # теперь темы, и такой группы просто нет — метод вернул бы
        # пустой список и надпись стала бы «ускоряют: 0 из 84».
        #
        # Смысл надписи прежний: сколько настроек проверка
        # назвала реально полезными. Считаем по вердикту, а не по
        # теме — вердикт про скорость, тема про содержание.
        # Совпадений с темой быть не может: в privacy попадает
        # только чистка, а у неё вердикт никогда не ok.
        up = 0
        for tid in master.TWEAK_MODULE_MAP:
            if tid in self._hidden_for_win:
                continue
            if vf.verify(tid)["status"] == "ok":
                up += 1
        total = len(master.TWEAK_MODULE_MAP)
        self._lbl_total.setText(f"ускоряют: {up} из {total}")

    def _on_row_toggle(self, tid: str, state: bool):
        """
        Один переключатель на этой вкладке.

        ⚠ Почему эта функция. TweakRow принимает on_toggle, и если
        его не передать — переключатель просто щёлкает и ничего
        не делает: в widgets._handle_toggle первый же шаг это
        проверка «есть ли обработчик».

        Проверено на этой машине до правки: из 82 строк ни у одной
        не было обработчика. То есть все 82 переключателя выглядели
        рабочими и не делали ничего. Работали только кнопки групп.

        Теперь одиночный переключатель идёт тем же путём, что и
        группа: TweakWorker, где совместимость проверяется до
        записи, blocked не обходится, состояние сравнивается до и
        после.

        ⚠ Отказ возвращает тумблер назад. Иначе человек видит
        «включено», а настройка не применена — то же, что было с
        откатом, который отчитывался об успехе.
        """
        mode = "on" if state else "off"
        label = tid.replace("_", " ")

        if not safe_master.is_admin():
            self._revert_row(tid)
            QMessageBox.information(
                self, "Нужны права администратора",
                f"«{label}» пишется в системный реестр, а у "
                f"программы нет на это прав.\n\n"
                f"Без прав ничего не изменится — Windows не даст."
                f"\n\nЗакрой Lumen и запусти от имени "
                f"администратора.")
            return

        # Совместимость — до записи и до вопроса пользователю.
        try:
            status, reason = compat.check_tweak(tid)
        except Exception:
            status, reason = "ok", ""

        if status == "blocked":
            self._revert_row(tid)
            QMessageBox.warning(
                self, "Недоступно на этом железе",
                f"«{label}» здесь применять нельзя.\n\n{reason}")
            return

        if status == "warning":
            ans = QMessageBox.question(
                self, "Требует подтверждения",
                f"«{label}»\n\n{reason}\n\n"
                f"{'Включить' if state else 'Выключить'} всё равно?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if ans != QMessageBox.StandardButton.Yes:
                self._revert_row(tid)
                return

        # ⚠ Повторная проверка через safe_guard: compat отвечает
        # «подходит ли по железу», а метка риска — «навредит ли».
        # Раньше спрашивал только compat, и настройка с risk
        # careful получала «ок» и включалась молча.
        try:
            from core import safe_guard as _sg
            need, why = _sg.confirm_required(tid)
        except Exception:
            need, why = False, ""
        if need:
            ans = QMessageBox.question(
                self, "Требует подтверждения",
                f"«{label}» — настройка помечена как опасная.\n\n"
                f"{why}\n\n"
                f"{'Включить' if state else 'Выключить'} всё равно?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if ans != QMessageBox.StandardButton.Yes:
                self._revert_row(tid)
                return

        if tid in getattr(self, "_hidden_for_win", set()):
            self._revert_row(tid)
            QMessageBox.information(
                self, "Не для этой версии Windows",
                f"«{label}» на этой версии Windows не работает, "
                f"поэтому она не применяется.")
            return

        self._worker = TweakWorker([tid], mode, self)
        self._worker.done.connect(
            lambda ok, bad, failed, noeffect, blocked, reasons:
            self._on_done(ok, bad, failed, noeffect, blocked,
                          single=label, reasons=reasons))
        self._worker.start()

    def _revert_row(self, tid: str):
        """Возвращает тумблер к реальному состоянию настройки."""
        row = self._rows.get(tid)
        if row is None:
            return
        try:
            from core import state_snapshot as ss
            st = ss.get_current_state(tid)
            row.setChecked(bool(st))
        except Exception:
            try:
                row.setChecked(not row.isChecked())
            except Exception:
                pass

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
            lambda ok, bad, failed, noeffect, blocked, reasons:
            self._on_done(ok, bad, failed, noeffect, blocked,
                          reasons=reasons))

        self._worker.start()

    def _on_done(self, ok, bad, failed, noeffect=0,
                  blocked=(), single=None, reasons=None):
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

        # ⚠ Одиночный переключатель. Фразы «Готово: 1» после
        # нажатия одного тумблера звучат как отчёт о массовой
        # операции, поэтому для одного твика текст другой и без
        # подсчёта: человек и так знает, что нажал.
        if single:
            if blocked:
                QMessageBox.information(
                    self, "Не применено",
                    f"«{single}» на этом железе не работает.")
            elif ok:
                msg = (f"«{single}»: настройка применена.")
            elif noeffect:
                msg = (f"«{single}»: записано. На FPS это не "
                       f"повлияет — настройка не про "
                       f"производительность.")
            else:
                # ⚠ Раньше здесь был один текст на любой провал:
                # «Проверь, что Lumen запущен от имени
                # администратора». Он неверен: права к этому
                # моменту уже проверены, и без них код выходит
                # раньше по is_admin(). Человек запускал от админа,
                # видел совет проверить админа — и терялся время,
                # потому что дело было в другом.
                why = (reasons or {}).get(failed[0] if failed else "", "")
                msg = f"«{single}»: не удалось применить."
                if why:
                    msg += f"\n\nПричина: {why}"
                msg += ("\n\nЕсли значение в реестре не изменилось, "
                        "Windows не дала его записать — ключ может "
                        "быть защищён политикой или защитником.")
            if ok or noeffect:
                msg += (f"\n\nОткатить: «Настройки» → "
                        f"«Точки восстановления».")
            QMessageBox.information(
                self, "Готово" if (ok or noeffect) else "Не получилось",
                msg)
            self._load_status()
            return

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

    # ============================================================
    # ПРИМЕНЕНИЕ ЗНАЧЕНИЯ
    # ============================================================
    def _apply_value(self, tid: str, value):
        """
        Применяет одно число к одной настройке.

        ⚠ Правила здесь не украшение, а следствие двух вещей.

        Первое: точка отката. Запись идёт в HKLM, и без снимка
        человек потом не вернёт систему. Точку создаёт сама
        manual_tweaks.apply — здесь только проверка прав, чтобы
        не спрашивать пользователя о том, что и так не выйдет.

        Второе: предупреждение опасности. Раньше защита стояла
        на кнопке «Оптимизировать», но не на групповом
        применении — человек нажал вторую кнопку и получил
        перегрев. Поэтому здесь та же проверка, что и везде, и
        она спрашивает до записи, а не после.

        ⚠ Обратная связь — по факту. Если модуль не смог записать
        (нет прав, ключ защищён), сообщение об этом, а не
        «применено».
        """
        tweak = _mt.get_by_id(tid)
        if not tweak:
            return
        label = tweak.get("label", tid)

        if not safe_master.is_admin():
            QMessageBox.information(
                self, "Нужны права администратора",
                f"Значение для «{label}» пишется в системный реестр, "
                f"а у программы нет на это прав.\n\n"
                f"Без прав ничего не изменится.\n\n"
                f"Закрой Lumen и запусти от имени администратора."
            )
            return

        # предупреждение совместимости — до записи
        try:
            status, reason = compat.check_tweak(tid)
        except Exception:
            status, reason = "ok", ""

        allow = False
        if status == "blocked":
            QMessageBox.warning(
                self, "Недоступно на этом железе",
                f"«{label}» здесь применять нельзя.\n\n{reason}"
            )
            return
        if status == "warning":
            ans = QMessageBox.question(
                self, "Требует подтверждения",
                f"«{label}»\n\n{reason}\n\nПрименить всё равно?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if ans != QMessageBox.StandardButton.Yes:
                return
            allow = True

        try:
            res = _mt.apply(tid, value=value, allow_warnings=allow)
        except Exception as e:
            QMessageBox.warning(
                self, "Не получилось",
                f"«{label}»: {type(e).__name__}: {e}")
            return

        if res.get("ok"):
            # ⚠ Без обещаний. Написано, что команда отработала, и
            # больше ничего: сколько это дало FPS, приложение не
            # измеряло.
            QMessageBox.information(
                self, "Готово",
                f"«{label}»: значение применено.\n\n"
                f"Откатить: «Настройки» → «Точки восстановления»."
            )
        else:
            QMessageBox.warning(
                self, "Не получилось",
                f"«{label}»: {res.get('reason') or 'запись не удалась'}")

        self._load_status()


# Таймер импортируется здесь, чтобы не тянуть его в начало файла
from PyQt6.QtCore import QTimer  # noqa: E402
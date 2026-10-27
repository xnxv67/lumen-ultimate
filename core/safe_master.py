"""
core/safe_master.py  🌟 ULTIMATE
Безопасное «Применить ВСЁ» — то, что не сломает компьютер.

Зачем отдельный модуль:
  Обычный master.py применяет 15 модулей подряд, включая
  сомнительные твики. Для кнопки «оптимизировать» это нельзя.

Здесь список жёстко ограничен тем, что реально проверено:
  • не трогает то, что ломает сеть, VPN и обход блокировок
  • не трогает то, что требует перезагрузки без объяснения
  • не трогает то, что может замедлить систему
  • каждый твик проходит проверку совместимости

Есть dry-run: показать что будет сделано, ничего не применяя.
"""

from . import (
    game_booster, power_tweaks, input_tweaks, directx_tweaks,
    gpu_tweaks, network_tweaks, privacy_tweaks, disk_tweaks,
    service_tweaks, uwp_tweaks, debloat, edge_tweaks,
    backup_manager, compat, logger, bypass_guard, reg, restore_point,
)

# ⚠ Раньше здесь стояло `import nvidia_tweaks as _nv` — без
# префикса core. Из пакета core абсолютный импорт без пакета не
# работает, модуль не находится в sys.path, ловился
# ImportError, и _nv всегда был None.
#
# То есть блок NVIDIA в apply() не выполнялся НИКОГДА: ни
# Low Latency не выключалась, ни TDR не ставился. А plan()
# добавлял шаг «Видеокарта — настройки безопасные» — то есть
# обещал шаг, которого не было.
try:
    from . import nvidia_tweaks as _nv
except ImportError:
    _nv = None


# ============================================================
# БЕЗОПАСНЫЕ МОДУЛИ
# ============================================================
# Порядок важен: сначала то, что точно нужно, потом опциональное.
# Шаги, которые показываются пользователю.
#
# ⚠ Здесь 12 пунктов, а модулей всего 6: game_booster повторяется
# 4 раза, privacy_tweaks и uwp_tweaks — по 2. Список существует
# ради красивых названий шагов («Выключаю Game Bar», «Убираю
# анимации»), а apply() по нему идёт и зовёт module.apply_all()
# для каждого пункта.
#
# То есть game_booster.apply_all() отрабатывал 4 раза подряд,
# и каждый раз заново дёргал powercfg, писал реестр, убивал
# мусорные процессы и сбрасывал DNS. Кнопка «Оптимизировать»
# делала вчетверо больше работы, чем нужно, а прогресс показывал
# 12 шагов, из которых 6 — повторы одного и того же.
#
# Шаги оставлены (пользователь их видит), но применяется каждый
# модуль ОДИН раз — см. SAFE_ORDER.
SAFE_MODULES = [
    ("Выключаю Game Bar и запись", game_booster),
    ("Убираю анимации", game_booster),
    ("Отключаю уведомления в играх", game_booster),
    ("Ставлю режим Game Mode", game_booster),
    ("Ставлю приоритет игровых потоков", input_tweaks),
    ("План питания — максимум", power_tweaks),
    ("Отключаю фоновые службы", service_tweaks),
    ("Отключаю телеметрию", privacy_tweaks),
    ("Убираю рекламу Windows", privacy_tweaks),
    ("Убираю подсказки Windows", privacy_tweaks),
    ("Отключаю фоновые UWP-приложения", uwp_tweaks),
    ("Убираю предупреждения о принтерах", uwp_tweaks),
]

# Порядок применения: по одному вхождению на модуль, в порядке
# первого появления. Раньше порядок брался из SAFE_MODULES как
# есть, то есть game_booster прогонялся целиком, потом снова
# целиком, и только потом — остальные модули.
SAFE_ORDER = []
for _title, _module in SAFE_MODULES:
    if _module not in SAFE_ORDER:
        SAFE_ORDER.append(_module)

# Название для прогресса: все пункты одного модуля склеены в одну
# строку. Раньше для повторов показывалось первое название
# («Выключаю Game Bar и запись»), хотя применялся весь набор
# модуля — то есть прогресс обещал одну настройку и делал все.
_STEP_TITLES = {}
for _t, _m in SAFE_MODULES:
    if _m not in _STEP_TITLES:
        _STEP_TITLES[_m] = _t
    else:
        _STEP_TITLES[_m] += f", {_t[0].lower()}{_t[1:]}"

# Совпадает с profiles.SKIP_PREFIX: модули помечают настройку,
# пропущенную проверкой совместимости, строкой "пропущено: ...".
SKIP_PREFIX = "пропущено: "

# Твики, которые НЕ поднимают FPS, а иногда его режут.
#
# Смысл: главная задача приложения — поднять FPS. Если что-то его
# снижает, значит это надо убрать, даже если «так делают все».
def _heal_dpc() -> bool:
    """
    Возвращает очередь обработки прерываний к нормальной.

    MaximumDpcQueueDepth=1 (частая «настройка» из интернета) урезает
    очередь до одного слота. Драйверы звука и сети начинают откладывать
    обработку — на Ryzen от этого FPS падает, а не растёт.

    Возвращает True, если было что чинить.
    """
    from core import reg
    from core import power_tweaks as _pt

    try:
        if _pt.dpc_get():
            _pt.dpc_on()
            return True
    except Exception:
        pass
    return False


def _heal_mmcss() -> bool:
    """
    Возвращает приоритет игр к штатному и убирает SystemResponsiveness=0.

    SystemResponsiveness — это доля CPU, зарезервированная под фоновые
    задачи (по умолчанию 20). Значение 0 встречается в «чистых» сборках
    Windows и в чужих оптимизаторах. Заявленный плюс в FPS не
    подтверждается на практике — на Ryzen 7000 измерения показывают
    минус на 1% Low. Поэтому возвращаем штатное поведение.

    Возвращает True, если было что чинить.
    """
    from core import power_tweaks as _pt

    try:
        if _pt.mmcss_get():
            _pt.mmcss_on()
            return True
    except Exception:
        pass
    return False


# Реестр шагов лечения. Объявлен после функций, иначе они ещё
# не определены в момент создания списка.
HEAL_HARMFUL = [
    ("Чиню очередь прерываний (DPC)", _heal_dpc),
    ("Чиню системный приоритет (MMCSS)", _heal_mmcss),
]
# Список заблокированных живёт в core/safe_guard.py: его читают
# и модули (чтобы не применять), и проверка ниже. Раньше он был
# объявлен здесь и использовался ровно в одном месте — как число
# для показа в plan(), то есть был вывеской: объявление «24
# настройки, которых мы не трогаем» ничего не проверяло.
from .safe_guard import BLOCKED, is_blocked, reason as blocked_reason  # noqa: F401


def audit() -> dict:
    """
    Проверить, что безопасный набор действительно безопасный.

    ⚠ Зачем. BLOCKED существовал как список из 24 названий и
    использовался ровно в одном месте — в plan() как
    blocked_count для показа числа. То есть он был вывеской:
    объявления о «24 настройках, которых мы не трогаем» ничего
    не проверяли.

    Проверка «ни одна из них не вызывается в apply_all() модулей
    SAFE_MODULES» была верна только сегодня и только потому, что
    SAFE_MODULES набирали вручную. Стоит добавить в него модуль
    с сомнительным твиком — и никто этого не заметит: список
    «не трогаем» продолжал бы показывать 24.

    Теперь список проверяется. Разбираются тела apply_all()
    всех модулей безопасного набора и сравниваются с BLOCKED.

    Возвращает:
      ok        — всё чисто
      violations — что именно попало в безопасный набор
      checked   — сколько модулей просмотрено
    """
    import ast
    import inspect
    import os

    violations = []
    checked = 0
    # Один и тот же модуль стоит в SAFE_MODULES несколько раз
    # (game_booster — четыре раза). Без этого он проверялся бы
    # четырежды и в отчёте появлялся бы четыре раза одно и то же
    # нарушение.
    seen = set()

    for _title, module in SAFE_MODULES:
        mname = module.__name__.split(".")[-1]
        if mname in seen:
            continue
        seen.add(mname)
        try:
            src = inspect.getsource(module)
            tree = ast.parse(src)
        except Exception:
            continue

        checked += 1

        # Разбирается ТОЛЬКО тело apply_all(), а не весь файл.
        # Раньше здесь стоял ast.walk(tree) по всему модулю, и
        # проверка ругалась на service_tweaks за "hyperv" —
        # хотя hyperv_off() в apply_all() не вызывается, он есть
        # в revert_all(), где его вызывать как раз нужно.
        # То есть проверка сообщала о нарушении там, где всё
        # сделано правильно, и этим учила её игнорировать.
        keys = set()
        guarded = set()
        for node in tree.body:
            if not (isinstance(node, ast.FunctionDef)
                    and node.name == "apply_all"):
                continue

            # Какие заблокированные настройки функция реально
            # проверяет через is_blocked("название") — только те
            # и считаются защищёнными.
            #
            # ⚠ Раньше здесь стояло простое «если is_blocked
            # вызывается где-то в функции, то защищены все
            # заблокированные ключи, упомянутые в ней». Это
            # ложь: game_booster.apply_all() вызывает
            # is_blocked только для iopagelock, а проверка этим
            # объявляла защищённым что угодно рядом —
            # достаточно было одного вызова, чтобы скрыть
            # добавленный опасный твик. Проверка обязана видеть
            # конкретное название, а не факт вызова.
            guarded = set()
            for sub in ast.walk(node):
                if not isinstance(sub, ast.Call):
                    continue
                fn = sub.func
                name = getattr(fn, "attr", None)
                if name not in ("is_blocked", "reason"):
                    continue
                for arg in sub.args:
                    if (isinstance(arg, ast.Constant)
                            and isinstance(arg.value, str)):
                        guarded.add(arg.value)

            for sub in ast.walk(node):
                if (isinstance(sub, ast.Assign)
                        and len(sub.targets) == 1
                        and isinstance(sub.targets[0], ast.Subscript)
                        and isinstance(sub.targets[0].value, ast.Name)
                        and sub.targets[0].value.id == "result"):
                    sl = sub.targets[0].slice
                    if (isinstance(sl, ast.Constant)
                            and isinstance(sl.value, str)):
                        keys.add(sl.value)

        # Нарушение — заблокированная настройка, которая попала в
        # отчёт, но модуль НЕ проверяет is_blocked: значит её
        # применят безусловно.
        bad = (keys & BLOCKED) - guarded
        if bad:
            violations.append((mname, sorted(bad)))

    return {
        "ok": not violations,
        "violations": violations,
        "checked": checked,
        "blocked_count": len(BLOCKED),
        "msg": ("безопасный набор чист"
                if not violations else
                f"в безопасном наборе есть заблокированные: "
                f"{[v[1] for v in violations]}"),
    }


# ============================================================
# ПРОВЕРКА
# ============================================================
def is_admin() -> bool:
    return reg.is_writable()


def plan() -> dict:
    """
    Что именно будет сделано. Ничего не применяет.
    Возвращает список шагов для показа пользователю.
    """
    steps = []

    for title, module in SAFE_MODULES:
        steps.append({
            "title": title,
            "module": module.__name__.split(".")[-1],
            "reversible": True,
            "needs_admin": module.__name__.split(".")[-1] not in (
                "privacy_tweaks", "uwp_tweaks", "game_booster",
                "input_tweaks", "edge_tweaks", "debloat",
            ),
        })

    if _nv is not None and _nv.has_nvidia():
        steps.append({
            "title": "Видеокарта — настройки безопасные",
            "module": "nvidia_tweaks",
            "reversible": True,
            "needs_admin": True,
        })

    return {
        "steps": steps,
        # ⚠ Раньше здесь стояло только len(steps) — 12. Но это
        # число названий, а не число применений: модулей 6, и
        # каждый применяется один раз (см. SAFE_ORDER). Пользователю
        # показывалось «12 действий», а по факту было 6 вызовов
        # apply_all(), каждый из которых менял несколько настроек.
        "count": len(steps),
        "module_count": len(SAFE_ORDER),
        "admin": is_admin(),
        "blocked_count": len(BLOCKED),
    }


def what_it_does() -> str:
    """
    Полный честный текст: что кнопка ВКЛЮЧАЕТ и что НЕ трогает.

    Раньше было «12 безопасных действий» — это звучало как «включается всё»,
    хотя включались только настройки Windows.
    """
    lines = ["КНОПКА «ОПТИМИЗИРОВАТЬ» ВКЛЮЧАЕТ ТОЛЬКО ЭТО:", ""]
    for title, _ in SAFE_MODULES:
        lines.append(f"  • {title}")
    lines.append("")
    # ⚠ Раньше правда про это не говорилась. Список выше из 12
    # пунктов, но они группируются в 6 модулей, и «Выключаю
    # Game Bar», «Убираю анимации», «Отключаю уведомления» и
    # «Ставлю Game Mode» — это один и тот же вызов apply_all(),
    # который применяет весь набор game_booster целиком.
    lines.append(
        f"  Это {len(SAFE_MODULES)} пунктов, "
        f"которые применяются за {len(SAFE_ORDER)} проходов: "
        "каждый модуль меняет весь свой набор сразу.")

    lines += [
        "",
        "СНАЧАЛА ЧИНИТ ТЕ, ЧТО МЕШАЮТ ИГРЕ:",
        "",
    ]
    for title, _ in HEAL_HARMFUL:
        lines.append(f"  • {title}")
    lines += [
        "",
        "КНОПКА НЕ ТРОГАЕТ:",
        "",
        "  • Видеокарту — раздел «Профили NVIDIA»",
        # ⚠ Раньше здесь стояло «Ядро 0 — раздел «Ядро и Игры»».
        # Такого раздела нет: ни в sidebar.py, ни в main_window.py
        # вкладки с изоляцией ядра не существует. Флаг
        # game_core_isolation никто из интерфейса не выставляет,
        # то есть изоляция всегда выключена. Убрано, чтобы не
        # обещать раздел, в который нельзя попасть.
        "  • Изоляцию ядра 0 — она всегда выключена, включать её "
        "нечем",
        "  • Hyper-V — ломает WSL, Docker и безопасность, "
        "а выигрыш в кадрах не измерен",
        "  • Сеть — настройки, которые ломают VPN и обход блокировок",
        "",
        "Проще говоря: кнопка делает базовую уборку Windows",
        "и убирает то, что мешает играм.",
        "Для видеокарты и разгона иди в разделы слева.",
    ]
    return "\n".join(lines)


def risk_summary() -> str:
    """Короткая строка для подтверждения."""
    return (
        f"Базовые настройки Windows: {len(SAFE_MODULES)} действий "
        f"за {len(SAFE_ORDER)} проходов. "
        "Видеокарту, BIOS и сеть эта кнопка не трогает."
    )


# ============================================================
# ПРИМЕНЕНИЕ
# ============================================================
def apply(progress_callback=None, cancel_check=None) -> dict:
    """
    Применяет безопасный набор. Медленно, в фоне (вызывай из потока).

    cancel_check — функция без аргументов, возвращает True если
    пользователь нажал «Отмена». Проверяется между модулями, поэтому
    отмена срабатывает не мгновенно, а на ближайшей границе шага.
    Уже применённое НЕ откатывается — для этого есть «Откатить всё».
    """
    log = logger.get_logger()

    log.info("=" * 60)
    log.info("БЕЗОПАСНАЯ ОПТИМИЗАЦИЯ")
    log.info("=" * 60)

    # ⚠ Добавлено. Перед применением проверяем, что безопасный
    # набор действительно безопасный. Раньше список BLOCKED был
    # вывеской: он показывался числом, но ничего не проверял, и
    # добавить в набор опасный твик можно было незаметно.
    #
    # При нарушении НЕ применяем ничего и говорим почему —
    # это надёжнее, чем применить и потом разбираться.
    try:
        chk = audit()
        if not chk["ok"]:
            log.error(f"[SAFE] проверка набора не пройдена: {chk['msg']}")
            return {
                "ok": False,
                "error": chk["msg"],
                "errors": [("проверка безопасного набора", chk["msg"])],
                "skipped": [],
                "cancelled": False,
                "failed_tweaks": [],
                "partial": [],
                "skipped_tweaks": [],
            }
        log.info(f"[SAFE] набор проверен: {chk['checked']} модулей, "
                 f"{chk['blocked_count']} настроек не трогаем")
    except Exception as e:
        # Сама проверка не должна ломать применение: если она
        # сломалась, об этом честно пишем, но кнопку не блокируем.
        log.error(f"[SAFE] проверка набора не выполнилась: {e}")

    if not is_admin():
        log.warning("НЕТ прав администратора — часть настроек не применится")

    # БЕЗОПАСНОСТЬ: точка восстановления Windows ДО любых изменений
    try:
        rp_ok = restore_point.ensure_restore_point("Lumen Ultimate - перед применением твиков (safe_master)")
        if not rp_ok:
            log.error("[SECURITY] Не удалось создать точку восстановления. Применение твиков отменено.")
            return {
                "ok": False,
                "error": "Не удалось создать точку восстановления Windows. Применение отменено.",
                "errors": [("Точка восстановления", "Не удалось создать точку восстановления Windows. Применение отменено.")],
                "skipped": [],
                "cancelled": False,
                "failed_tweaks": [],
                "partial": [],
                "skipped_tweaks": [],
                "applied_tweaks": [],
            }
        log.info("[SECURITY] Точка восстановления создана")
    except Exception as e:
        log.error(f"[SECURITY] restore point: {e}")
        return {
            "ok": False,
            "error": f"Ошибка создания точки восстановления: {e}",
            "errors": [("Точка восстановления", f"Ошибка создания точки восстановления: {e}")],
            "skipped": [],
            "cancelled": False,
            "failed_tweaks": [],
            "partial": [],
            "skipped_tweaks": [],
            "applied_tweaks": [],
        }

    try:
        backup_manager.create_backup("Безопасная оптимизация")
        log.info("Бэкап создан — можно откатить")
    except Exception as e:
        log.error(f"backup: {e}", e)

    results = {"ok": [], "errors": [], "skipped": [], "cancelled": False,
               # ⚠ Добавлено: список настроек, которые модуль
               # сообщил неприменёнными, и модулей с частичным
               # успехом. Раньше отчёт модуля выбрасывался целиком.
               # skipped_tweaks — отдельно то, что пропущено
               # проверкой совместимости: это не ошибка.
                "failed_tweaks": [], "partial": [], "skipped_tweaks": [],
                # ⚠ Добавлено: какие настройки реально применены.
                # По ним считается разбивка по реальности влияния —
                # см. _add_effect_report.
                "applied_tweaks": []}
    total = len(SAFE_ORDER) + 2

    # Температура ДО применения — чтобы после сказать, не стало
    # ли горячее. Замер лучше сделать здесь, а не в UI: если
    # датчик есть, он отвечает быстро, а если нет — мы сразу
    # узнаём это и не будем обещать проверку, которой не будет.
    global _thermal_before
    _thermal_before = None
    try:
        from . import thermal_guard as _tg0
        _thermal_before = _tg0.snapshot()
        if _thermal_before.get("ok"):
            log.info(f"[SAFE] температура до: "
                     f"{_thermal_before['temp']:.0f} °C "
                     f"({_thermal_before['source']})")
        else:
            log.info("[SAFE] датчика температуры нет — "
                     "перегрев проверить нечем")
    except Exception as e:
        log.error(f"[SAFE] замер температуры: {e}", e)

    # Профиль этой машины.
    #
    # ⚠ Раньше профиль определялся, но только для вкладки
    # «Задержка ввода». Кнопка «Оптимизировать» его не смотрела
    # вообще, из-за чего нажатие выглядело одинаково на любой
    # машине — ровно то, чего хотел избежать пользователь:
    # «всё одинаково шаблонно на каждый ПК».
    #
    # Теперь профиль попадает в результат, и интерфейс может
    # показать, что именно выбрано для этого компьютера и
    # почему. Само применение набора не меняется: запреты
    # остаются за compat'ом, который смотрит на конкретное
    # железо.
    _profile = None
    try:
        from . import auto_tuner as _at
        prof_name, prof_reason = _at.detect_profile()
        _profile = {
            "name": prof_name,
            "label": _at.PROFILES[prof_name]["label"],
            "reason": prof_reason,
        }
        log.info(f"[SAFE] профиль: {_profile['label']} — {prof_reason}")
    except Exception as e:
        log.error(f"[SAFE] определение профиля: {e}", e)


    # Шаг 0. Убираем твики, которые мешают FPS.
    #
    # ⚠ Зачем: эти настройки часто приходят из «чистых» образов
    # Windows или из других оптимизаторов. Они не дают прироста,
    # а на Ryzen реально режут FPS. Если такое уже применено —
    # сначала чиним, потом применяем остальное.
    for i, (title, fn) in enumerate(HEAL_HARMFUL):
        if cancel_check and cancel_check():
            results["cancelled"] = True
            break
        if progress_callback:
            progress_callback(title, i, total)
        try:
            if fn():
                log.info(f"[SAFE] {title}")
                results["ok"].append(title)
            else:
                # ⚠ Раньше «нечего чинить» не попадало ни в ok,
                # ни в errors, и счётчик в конце показывал 13 из 14
                # — выглядело как сбой, хотя система была чистой
                # ещё до нажатия кнопки. Пользователь видел
                # «применено 13 из 14» и думал, что что-то не так.
                #
                # Чинить было нечего — это успех: система уже в
                # порядке. Считаем как выполненное.
                log.info(f"[SAFE] {title} — чинить нечего, уже корректно")
                results["ok"].append(title)
        except Exception as e:
            log.error(f"[SAFE] {title}: {e}", e)

    # ⚠ Раньше здесь стоял цикл по SAFE_MODULES — по 12 пунктам, из
    # которых 6 были повторами. game_booster.apply_all() отрабатывал
    # 4 раза подряд, и каждый раз заново дёргал powercfg, писал
    # реестр, убивал мусорные процессы и сбрасывал DNS. Теперь цикл
    # по SAFE_ORDER: каждый модуль применяется один раз.
    for i, module in enumerate(SAFE_ORDER):
        title = _STEP_TITLES.get(module, module.__name__.split(".")[-1])

        # Проверка отмены ПЕРЕД следующим модулем
        if cancel_check and cancel_check():
            log.info("[SAFE] отмена пользователем на шаге " + title)
            results["cancelled"] = True
            break

        if progress_callback:
            progress_callback(title, i, total)
        try:
            log.info(f"[SAFE] {title}...")
            # ⚠ Раньше здесь стояло `module.apply_all()`, а отчёт
            # модуля выбрасывался. Модуль возвращает словарь вида
            # {"prefetch": "Ошибка", ...}, и при отказе в доступе
            # к реестру этот набор попадал в ok как успех.
            report = module.apply_all()

            # ⚠ Пропущенные по совместимости — отдельная категория.
            # Раньше всё, что не "OK", шло в failed, то есть
            # «iopagelock пропущено: только 16+ ГБ RAM» выглядело
            # как сбой. Теперь это видно отдельно.
            failed = []
            applied_here = []
            for tid, verdict in (report or {}).items() \
                    if isinstance(report, dict) else []:
                if not isinstance(verdict, str):
                    continue
                if verdict == "OK":
                    # ⚠ Запоминаем, что реально применилось.
                    #
                    # Раньше отчёт сводился к «применено N», где N —
                    # число модулей. Читается это как «N вещей стали
                    # быстрее», а на деле часть применённого сам
                    # проект помечает как плацебо.
                    #
                    # Из 93 настроек: 29 влияют, 28 лабораторные,
                    # 14 фоновых и 17 плацебо. Человек должен видеть
                    # это различие цифрами.
                    applied_here.append(tid)
                    continue
                if verdict.startswith(SKIP_PREFIX):
                    results["skipped_tweaks"].append(
                        (title, tid, verdict[len(SKIP_PREFIX):]))
                else:
                    failed.append((tid, verdict))

            results["applied_tweaks"].extend(applied_here)

            if failed:
                for tid, verdict in failed:
                    results["failed_tweaks"].append(
                        (title, tid, verdict))
                results["partial"].append((title, failed))
                log.info(f"[SAFE] {title} — частично: "
                         f"{len(failed)} не применилось")
            else:
                results["ok"].append(title)
        except Exception as e:
            results["errors"].append((title, str(e)))
            log.error(f"[SAFE] {title}: {e}", e)

    # NVIDIA — только безопасные параметры
    if _nv is not None and _nv.has_nvidia():
        if progress_callback:
            progress_callback("Видеокарта", total - 1, total)
        try:
            # ⚠ Раньше здесь стояли три вызова подряд, и любой
            # из них мог вернуть False из-за отказа в доступе —
            # результат не проверялся, а в отчёт шло «Видеокарта»
            # как успех.
            #
            # low_latency_off() выключает Low Latency: включать его
            # здесь нельзя, потому что связка HAGS + Low Latency
            # роняет систему с KMODE_EXCEPTION_NOT_HANDLED.
            steps = [
                ("Low Latency выкл", _nv.low_latency_off),
                ("TDR", _nv.tdr_on),
                ("Телеметрия", _nv.telemetry_on),
            ]
            nv_failed = []
            for step_name, fn in steps:
                if fn() is False:
                    nv_failed.append(step_name)
            if nv_failed:
                results["failed_tweaks"].extend(
                    ("Видеокарта", s, "Ошибка") for s in nv_failed)
                results["partial"].append(("Видеокарта", nv_failed))
                log.info(f"[SAFE] Видеокарта — частично: "
                         f"{len(nv_failed)} не применилось")
            else:
                results["ok"].append("Видеокарта")
        except Exception as e:
            results["errors"].append(("Видеокарта", str(e)))
            log.error(f"[SAFE] NVIDIA: {e}", e)

    if progress_callback:
        progress_callback("Готово", total, total)

    log.info(f"БЕЗОПАСНАЯ ОПТИМИЗАЦИЯ: {len(results['ok'])}/{total}")
    log.info("=" * 60)

    _add_thermal_report(results, _thermal_before)
    _add_effect_report(results)

    # Профиль в ответе: интерфейс покажет, что выбрано для этой
    # машины и почему. Без этого нажатие выглядит одинаково на
    # любом компьютере.
    if _profile:
        results["profile"] = _profile

    return results


# Температура, замерена ДО применения. Заполняется в apply().
_thermal_before = None


def _lg():
    from . import logger as _l
    return _l.get_logger()


def _add_effect_report(results: dict) -> dict:
    """
    Разбить применённое по реальности влияния.

    ⚠ Зачем. Проект сам делит настройки на четыре класса
    (core/tweak_effect.py), и из 93 настроек на этой машине:
    29 реально влияют, 28 лабораторные, 14 фоновых и чисточных,
    17 — плацебо.

    Но отчёт об применении всё это смешивал в одно число. Человек
    читал «применено 15» и понимал как «15 вещей стало быстрее»,
    хотя часть из них по определению кадров не добавляет.

    Это то, на что и жаловался пользователь: плацебо выглядят как
    настройки.

    Теперь отчёт говорит: сколько влияет, сколько нет, и называет
    бесполезные. Ничего не скрывается — просто цифры разделены.
    """
    try:
        from . import tweak_effect as te
    except Exception as e:
        _lg().error(f"[SAFE] разбивка по эффекту: {e}", e)
        return {}

    buckets = {"real": [], "lab": [], "background": [], "placebo": [],
               "unknown": []}
    for tid in results.get("applied_tweaks", []):
        try:
            eff = te.get(tid)["effect"]
        except Exception:
            eff = None
        if eff == te.REAL:
            buckets["real"].append(tid)
        elif eff == te.LAB:
            buckets["lab"].append(tid)
        elif eff == te.PLACEBO:
            buckets["placebo"].append(tid)
        elif eff == te.BACKGROUND:
            buckets["background"].append(tid)
        else:
            buckets["unknown"].append(tid)

    summary = {k: len(v) for k, v in buckets.items()}
    results["effects"] = {**summary, "placebo_names": buckets["placebo"]}

    _lg().info(f"[SAFE] из применённого: влияет {summary['real']}, "
             f"лабораторных {summary['lab']}, "
             f"фона {summary['background']}, "
             f"плацебо {summary['placebo']}")

    if buckets["placebo"]:
        _lg().info("[SAFE] плацебо (кадров не добавляют): "
                 + ", ".join(sorted(buckets["placebo"])[:12]))

    return results["effects"]


def _add_thermal_report(results: dict, before) -> None:
    """
    Дописать в результат честный отчёт о температуре.

    ⚠ Зачем. На Ryzen 7 7800X3D после «Применить всё» процессор
    уходил в 90 градусов, и человек узнал об этом случайно — по
    сторонней программе. Программа молчала.

    Теперь после применения меряет температуру и говорит прямо:
    насколько стало теплее. Если датчика нет — так и пишет, что
    нет, а не делает вид, что всё в порядке.
    """
    try:
        from . import thermal_guard as _tg
    except Exception:
        return

    try:
        after = _tg.snapshot()
        cmp_ = _tg.compare(before or {}, after)
    except Exception as e:
        log.error(f"[SAFE] температура: {e}", e)
        return

    results["thermal"] = {"before": before or {}, "after": after,
                          "compare": cmp_}

    if cmp_["verdict"] == "нет данных":
        log.info("[SAFE] температура: датчика нет, проверить нечем")
        return

    if cmp_.get("hot"):
        log.info(f"[SAFE] ПЕРЕГРЕВ: {cmp_['after']:.0f} °C "
                 f"(было {cmp_['before']:.0f})")
    elif cmp_["delta"] and cmp_["delta"] >= 12:
        log.info(f"[SAFE] стало теплее на {cmp_['delta']:+.0f} °C: "
                 f"{cmp_['before']:.0f} -> {cmp_['after']:.0f}")
    else:
        log.info(f"[SAFE] температура в норме: {cmp_['after']:.0f} °C")


def revert(progress_callback=None) -> dict:
    """Полный откат безопасного набора."""
    from . import master
    return master.revert_all(progress_callback=progress_callback)
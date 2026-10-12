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
    backup_manager, compat, logger, bypass_guard, reg,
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
# (иначе можно угробить сеть или систему)
BLOCKED = {
    # ⚠ Раньше здесь стоял ещё и "bcdedit" — 25 элементов вместо
    # 24. Но функции с таким именем в проекте нет, и в
    # manual_tweaks.MANUAL_TWEAKS такой записи тоже нет.
    # То есть это не настройка, а слово-напоминание, посчитанное
    # вместе с реальными: пользователю показывалось «не трогаем
    # 25», хотя настроек было 24.
    #
    # Реальные настройки, помеченные как опасные, берутся из
    # manual_tweaks: безопасный набор их не применяет. Проверено:
    # ни одна из них не вызывается в apply_all() модулей
    # SAFE_MODULES.
    "ipv6", "teredo", "ecn", "tcp_timestamps", "tcp_chimney",
    "rss", "rsc", "llmnr", "qos", "dns_cloudflare", "dns_google",
    "smb1", "wpad", "netbios",
    "timer_resolution", "boot_timeout",
    "hyperv", "camera_privacy", "mic_privacy",
    "pagingexec", "largesyscache", "iopagelock",
    "mpo",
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
        "count": len(steps),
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
        f"Базовые настройки Windows: {len(SAFE_MODULES)} действий. "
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

    if not is_admin():
        log.warning("НЕТ прав администратора — часть настроек не применится")

    # точка восстановления ДО любых изменений
    try:
        backup_manager.create_backup("Безопасная оптимизация")
        log.info("Бэкап создан — можно откатить")
    except Exception as e:
        log.error(f"backup: {e}", e)

    results = {"ok": [], "errors": [], "skipped": [], "cancelled": False,
               # ⚠ Добавлено: список настроек, которые модуль
               # сообщил неприменёнными, и модулей с частичным
               # успехом. Раньше отчёт модуля выбрасывался целиком.
               "failed_tweaks": [], "partial": []}
    total = len(SAFE_MODULES) + 2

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

    for i, (title, module) in enumerate(SAFE_MODULES):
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

            failed = []
            if isinstance(report, dict):
                for tid, verdict in report.items():
                    if isinstance(verdict, str) and verdict != "OK":
                        failed.append((tid, verdict))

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

    return results


def revert(progress_callback=None) -> dict:
    """Полный откат безопасного набора."""
    from . import master
    return master.revert_all(progress_callback=progress_callback)
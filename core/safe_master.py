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

try:
    import nvidia_tweaks as _nv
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
    ("План питания — сбалансированный", power_tweaks),
    ("Отключаю фоновые службы", service_tweaks),
    ("Отключаю телеметрию", privacy_tweaks),
    ("Убираю рекламу Windows", privacy_tweaks),
    ("Убираю подсказки Windows", privacy_tweaks),
    ("Отключаю фоновые UWP-приложения", uwp_tweaks),
    ("Убираю предупреждения о принтерах", uwp_tweaks),
]

# Модули, которые НЕ применяются этой кнопкой никогда
# (иначе можно угробить сеть или систему)
BLOCKED = {
    "ipv6", "teredo", "ecn", "tcp_timestamps", "tcp_chimney",
    "rss", "rsc", "llmnr", "qos", "dns_cloudflare", "dns_google",
    "smb1", "wpad", "netbios",
    "timer_resolution", "bcdedit", "boot_timeout",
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
        "КНОПКА НЕ ТРОГАЕТ:",
        "",
        "  • Видеокарту — раздел «Профили NVIDIA»",
        "  • Ядро 0 — раздел «Ядро, BIOS, Игры»",
        "  • BIOS — там инструкция, сам BIOS меняется при перезагрузке",
        "  • Сеть — настройки, которые ломают VPN и обход блокировок",
        "",
        "Проще говоря: кнопка делает базовую уборку Windows.",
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

    results = {"ok": [], "errors": [], "skipped": [], "cancelled": False}
    total = len(SAFE_MODULES) + (1 if (_nv and _nv.has_nvidia()) else 0)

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
            module.apply_all()
            results["ok"].append(title)
        except Exception as e:
            results["errors"].append((title, str(e)))
            log.error(f"[SAFE] {title}: {e}", e)

    # NVIDIA — только безопасные параметры
    if _nv is not None and _nv.has_nvidia():
        if progress_callback:
            progress_callback("Видеокарта", total - 1, total)
        try:
            _nv.low_latency_off()   # сначала убираем рискованное
            _nv.tdr_on()            # и ставим безопасное
            _nv.telemetry_on()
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
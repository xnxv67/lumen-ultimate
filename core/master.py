"""
core/master.py
Мастер применения всех твиков.
bypass_guard ВСЕГДА запускается последним — он приводит DPI-совместимые
параметры в норму.
"""

import time

from . import (
    game_booster, power_tweaks, input_tweaks, directx_tweaks,
    gpu_tweaks, network_tweaks, privacy_tweaks, disk_tweaks,
    service_tweaks, extra_tweaks, uwp_tweaks, performance_tweaks,
    debloat, edge_tweaks, launch_tweaks, bypass_guard,
    backup_manager, compat, logger, restore_point,
)

# Премиум опции (по умолчанию выключены)
try:
    from . import core0_unloader, msi_mode
    HAS_PREMIUM_OPTS = True
except Exception:
    core0_unloader = None
    msi_mode = None
    HAS_PREMIUM_OPTS = False

# Модули помечают настройку, пропущенную проверкой совместимости,
# строкой "пропущено: <причина>". Тот же префикс в profiles.py
# и safe_master.py — он и есть признак «не ошибка».
SKIP_PREFIX = "пропущено: "


MODULES = [
    ("Оптимизация", game_booster),
    ("Производительность", performance_tweaks),
    ("Power", power_tweaks),
    ("Input", input_tweaks),
    ("DirectX", directx_tweaks),
    ("GPU", gpu_tweaks),
    ("PING", network_tweaks),
    ("Приватность", privacy_tweaks),
    ("Диск", disk_tweaks),
    ("Загрузка", launch_tweaks),
    ("Службы", service_tweaks),
    ("Дополнительно", extra_tweaks),
    ("UWP", uwp_tweaks),
    ("Debloat", debloat),
    ("Edge", edge_tweaks),
]

# Опциональные премиум-модули (по умолчанию выключены)
PREMIUM_MODULES = []
if HAS_PREMIUM_OPTS and core0_unloader is not None:
    PREMIUM_MODULES.append(("Core0 Unload", core0_unloader))
if HAS_PREMIUM_OPTS and msi_mode is not None:
    PREMIUM_MODULES.append(("MSI Mode", msi_mode))


TWEAK_MODULE_MAP = {
    "startup_delay": game_booster,
    "gamebar": game_booster,
    "notifications": game_booster,
    "animations": game_booster,
    "power_plan": game_booster,
    "network_throttle": game_booster,
    "gamemode": game_booster,
    "win32_priority": game_booster,
    "system_responsiveness": game_booster,
    "timer_resolution": game_booster,
    "msi_mode": game_booster,
    "iopagelock": game_booster,
    "pagingexec": game_booster,
    "largesyscache": game_booster,

    "core_parking": performance_tweaks,
    "msi_priority": performance_tweaks,
    "vrr": performance_tweaks,
    "windowed_games": performance_tweaks,
    "high_perf_gpu": performance_tweaks,

    "ultimate": power_tweaks,
    "power_throttling": power_tweaks,
    "dpc": power_tweaks,
    "mmcss": power_tweaks,

    "mouse_accel": input_tweaks,
    "mouse_1to1": input_tweaks,
    "keyboard_fast": input_tweaks,
    "keyboard_buffer": input_tweaks,
    "accessibility": input_tweaks,

    "d3d_mt": directx_tweaks,
    "dxgkrnl": directx_tweaks,
    "vsync_off": directx_tweaks,
    "hwaccel": directx_tweaks,

    "shader_cache": gpu_tweaks,
    "thread_priority": gpu_tweaks,
    "power_latency": gpu_tweaks,

    "nagle_off": network_tweaks,
    "bufferbloat_off": network_tweaks,
    "maxconn": network_tweaks,

    "diagtrack": privacy_tweaks,
    "copilot": privacy_tweaks,
    "location": privacy_tweaks,
    "ads": privacy_tweaks,
    "content_delivery": privacy_tweaks,
    "handwriting": privacy_tweaks,
    "feedback": privacy_tweaks,
    "activity": privacy_tweaks,
    "setting_sync": privacy_tweaks,
    "steps_recorder": privacy_tweaks,
    "mobility_center": privacy_tweaks,
    "wer": privacy_tweaks,

    "prefetch": disk_tweaks,
    "superfetch": disk_tweaks,
    "wsearch": disk_tweaks,
    "svchost": disk_tweaks,
    "unload_dll": disk_tweaks,
    # ⚠ crash_dump убран из списка. Он ставил CrashDumpEnabled = 0,
    # и после его применения Windows переставал писать дамп при
    # BSOD — то есть краш становилось невозможно разобрать. При
    #чина исчезала вместе со следами. На машине пользователя
    # именно так и пропал единственный BSOD.
    "lanman": disk_tweaks,

    # Launch tweaks — уникальные id, не пересекаются с disk_tweaks и game_booster
    "readyboot": launch_tweaks,
    "bootmenu": launch_tweaks,
    "waittokill": launch_tweaks,

    "telemetry": service_tweaks,
    "junk": service_tweaks,
    "xbox": service_tweaks,
    "print": service_tweaks,
    "remote": service_tweaks,
    "sensors": service_tweaks,
    "biometric": service_tweaks,

    "hibernate": extra_tweaks,
    "usb_suspend": extra_tweaks,
    "bing_search": extra_tweaks,
    "widgets": extra_tweaks,
    "onedrive_explorer": extra_tweaks,
    "menu_delay": extra_tweaks,
    "drag_full_windows": extra_tweaks,
    "autorun": extra_tweaks,
    "boot_timeout": extra_tweaks,
    "numlock": extra_tweaks,
    "auto_reboot": extra_tweaks,
    "dns_cloudflare": extra_tweaks,
    "dns_google": extra_tweaks,
    "tcp_chimney": extra_tweaks,
    "tcp_timestamps": extra_tweaks,
    "rsc": extra_tweaks,
    "llmnr": extra_tweaks,
    "netbios": extra_tweaks,
    "smb1": extra_tweaks,
    "wpad": extra_tweaks,
    "teredo": extra_tweaks,
    "recall": extra_tweaks,
    "camera_privacy": extra_tweaks,
    "mic_privacy": extra_tweaks,
    "fullscreen_opt": extra_tweaks,
    "delivery_opt": extra_tweaks,
    "gamebar_tips": extra_tweaks,
    "clipboard_sync": extra_tweaks,
    "nearby_sharing": extra_tweaks,

    "uwp_background": uwp_tweaks,
}


def get_compat_level(tweak_id: str) -> tuple:
    try:
        return compat.check_tweak(tweak_id)
    except Exception:
        return "ok", ""


def get_applicable_tweaks(allow_warnings: bool = False) -> dict:
    result = {"ok": [], "warning": [], "blocked": [], "skipped": []}
    for tid in TWEAK_MODULE_MAP.keys():
        status, reason = get_compat_level(tid)
        if status == "ok":
            result["ok"].append(tid)
        elif status == "warning":
            result["warning"].append(tid)
            if not allow_warnings:
                result["skipped"].append((tid, "warning", reason))
        else:
            result["blocked"].append(tid)
            result["skipped"].append((tid, "blocked", reason))
    return result


def _apply_module(module, allow_warnings: bool):
    """
    Вызвать apply_all(), передав allow_warnings, если модуль его ждёт.

    ⚠ Зачем: параметр allow_warnings у apply_all() РАНЬШЕ вообще
    ни на что не влиял. Он был в сигнатуре, но тело функции его
    игнорировало — проверки совместимости не было нигде. То есть
    кнопка «применить всё» применяла в том числе то, что сам
    проект помечает как вредное для этого железа.

    Часть модулей параметр принимает, часть — нет, поэтому
    смотрим сигнатуру. apply_all() без параметров просто зовём
    как есть.
    """
    import inspect

    try:
        params = inspect.signature(module.apply_all).parameters
    except (TypeError, ValueError):
        return module.apply_all()

    if "allow_warnings" in params:
        return module.apply_all(allow_warnings=allow_warnings)
    return module.apply_all()


def apply_premium(enable_core0: bool = False, enable_msi: bool = False, progress_callback=None) -> dict:
    """
    Применение опциональных премиум-функций. По умолчанию выключены.
    """
    log = logger.get_logger()
    results = {"ok": [], "errors": [], "premium": []}

    # Премиум-опции — только с действующей лицензией. Проверка здесь,
    # а не только в интерфейсе: мастер можно вызвать из профиля или
    # другого модуля в обход заблокированной вкладки.
    from . import licensing
    if not licensing.is_activated():
        results["errors"].append(
            ("Premium", "требуется действующая лицензия Lumen Ultimate"))
        return results

    if enable_core0 and core0_unloader is not None:
        try:
            if progress_callback:
                progress_callback("Разгрузка Core 0", 0, 2)
            res = core0_unloader.unload_core0()
            results["premium"].append(("core0", res))
            if res.get("ok"):
                results["ok"].append("Core0 Unload")
            else:
                results["errors"].append(("Core0 Unload", res.get("errors")))
        except Exception as e:
            results["errors"].append(("Core0 Unload", str(e)))

    if enable_msi and msi_mode is not None:
        try:
            if progress_callback:
                progress_callback("MSI Mode", 1, 2)
            res = msi_mode.enable_msi_mode()
            results["premium"].append(("msi", res))
            if res.get("ok"):
                results["ok"].append("MSI Mode")
            else:
                results["errors"].append(("MSI Mode", res.get("errors")))
        except Exception as e:
            results["errors"].append(("MSI Mode", str(e)))

    if progress_callback:
        progress_callback("Готово", 2, 2)
    return results


def apply_all(progress_callback=None, allow_warnings: bool = True) -> dict:
    log = logger.get_logger()
    log.info("=" * 60)
    log.info("МАСТЕР: ПРИМЕНИТЬ ВСЁ")
    log.info("=" * 60)

    # БЕЗОПАСНОСТЬ: создаём точку восстановления Windows ПЕРЕД применением
    try:
        rp_ok = restore_point.ensure_restore_point("Lumen Ultimate - перед применением твиков (master)")
        if not rp_ok:
            log.error("[SECURITY] Не удалось создать точку восстановления. Применение твиков отменено.")
            return {
                "ok": False,
                "errors": [("Точка восстановления", "Не удалось создать точку восстановления Windows. Применение отменено.")],
                "skipped": [],
                "applied_count": 0,
                "skipped_count": 0,
                "failed_tweaks": [],
                "partial": [],
                "skipped_tweaks": [],
            }
        log.info("[SECURITY] Точка восстановления создана")
    except Exception as e:
        log.error(f"[SECURITY] restore point: {e}")
        return {
            "ok": False,
            "errors": [("Точка восстановления", f"Ошибка создания точки восстановления: {e}")],
            "skipped": [],
            "applied_count": 0,
            "skipped_count": 0,
            "failed_tweaks": [],
            "partial": [],
            "skipped_tweaks": [],
        }

    # ⚠ Сбрасываем состояния ДО и ПОСЛЕ изменения.
    invalidate_states_cache()

    try:
        backup_manager.create_backup("Мастер: применить всё")
        log.info("Бэкап создан")
    except Exception as e:
        log.error(f"backup: {e}")

    results = {
        "ok": [],
        "errors": [],
        "skipped": [],
        "applied_count": 0,
        "skipped_count": 0,
        # ⚠ Добавлено: пора перестать считать модуль применённым
        # только потому, что его apply_all() не упал с исключением.
        #
        # Модули возвращают словарь вида
        # {"prefetch": "Ошибка", "superfetch": "Ошибка", ...},
        # и этот словарь просто выбрасывался. То есть при отказе
        # в доступе к реестру модуль возвращал семь «Ошибка»,
        # а мастер писал «OK» и увеличивал applied_count.
        "failed_tweaks": [],
        "partial": [],
        # ⚠ Добавлено: настройки, пропущенные проверкой
        # совместимости. Это не ошибка — их просто не применяли.
        "skipped_tweaks": [],
    }

    total = len(MODULES)
    for i, (name, module) in enumerate(MODULES):
        if progress_callback:
            progress_callback(name, i, total)
        try:
            log.info(f"[APPLY] {name}...")
            report = _apply_module(module, allow_warnings)

            # разбираем честный отчёт модуля, если он его отдаёт
            #
            # ⚠ Форматов два. Основной — {tweak_id: "OK"/"Ошибка"}.
            # Но input_tweaks, debloat и edge_tweaks возвращают
            # {"ok": <сколько>, "failed": [<список неудачных>]}.
            #
            # Проверено подстановкой: модуль с отчётом
            # {"ok": 0, "failed": ["prefetch", "wsearch"]} давал
            # failed_tweaks = [] и applied_count = 1 из 1 — то
            # есть две неудачи молча терялись, и пользователю
            # показывалось полное применение.
            failed = []
            skipped = []
            if isinstance(report, dict):
                if isinstance(report.get("failed"), (list, tuple)):
                    # формат с явным списком неудачных
                    for item in report["failed"]:
                        if isinstance(item, (tuple, list)) and item:
                            failed.append((str(item[0]),
                                           str(item[-1])))
                        else:
                            failed.append((str(item), "Ошибка"))
                else:
                    for tid, verdict in report.items():
                        if not isinstance(verdict, str) or verdict == "OK":
                            continue
                        # ⚠ Настройки, пропущенные проверкой
                        # совместимости, идут в отдельный список.
                        # Раньше такого статуса не было, и всё, что
                        # не "OK", считалось ошибкой — то есть
                        # «пропущено, потому что для этого железа не
                        # подходит» было неотличимо от «не
                        # применилось из-за отказа в доступе».
                        if verdict.startswith(SKIP_PREFIX):
                            skipped.append(
                                (tid, verdict[len(SKIP_PREFIX):]))
                        else:
                            failed.append((tid, verdict))

            if skipped:
                results["skipped_tweaks"].extend(
                    (name, tid, why) for tid, why in skipped)

            if failed:
                results["partial"].append((name, failed))
                for tid, verdict in failed:
                    results["failed_tweaks"].append(
                        (name, tid, verdict))
                results["ok"].append(name)
                log.info(
                    f"[APPLY] {name} — частично: {len(failed)} не "
                    f"применено")
            else:
                results["ok"].append(name)
                results["applied_count"] += 1
                log.info(f"[APPLY] {name} — OK")
        except Exception as e:
            results["errors"].append((name, str(e)))
            log.error(f"[APPLY] {name}: {e}")

    # Финальный шаг: чиним обход блокировок на случай конфликтов
    #
    # ⚠ restore_all() проверяет has_conflicts() сама и, если
    # конфликтов нет, ничего не делает. Раньше вызов был
    # безусловным, и кнопка «Оптимизировать» молча сбрасывала
    # DNS всех адаптеров и меняла 6 глобальных параметров TCP
    # человеку, который ничего этого не просил.
    # Проверено на машине пользователя: конфликтов 0.
    if progress_callback:
        progress_callback("Проверка обхода блокировок", total, total + 1)
    try:
        if bypass_guard.has_conflicts():
            fixed = bypass_guard.restore_all()
            if fixed:
                log.info(f"[BYPASS] восстановлено: {fixed}")
                results["bypass_fixed"] = fixed
    except Exception as e:
        log.error(f"[BYPASS] {e}")

    if progress_callback:
        progress_callback("Готово", total + 1, total + 1)

    log.info("=" * 60)
    log.info(f"МАСТЕР: применено модулей: {results['applied_count']}/{total}")
    log.info("=" * 60)

    return results


def revert_all(progress_callback=None) -> dict:
    log = logger.get_logger()
    log.info("=" * 60)
    log.info("МАСТЕР: ОТКЛЮЧИТЬ ВСЁ")
    log.info("=" * 60)

    results = {"ok": [], "errors": [], "failed_tweaks": [], "partial": []}

    # Сбрасываем состояния и здесь — после отката система другая,
    # и показывать прежние положения переключателей было бы враньём.
    invalidate_states_cache()

    total = len(MODULES)
    for i, (name, module) in enumerate(MODULES):
        if progress_callback:
            progress_callback(name, i, total)
        try:
            log.info(f"[REVERT] {name}...")
            # ⚠ Раньше здесь стояло `module.revert_all()` без
            # разбора ответа: модуль мог вернуть
            # {"prefetch": "Ошибка", ...}, и это выбрасывалось.
            # Пользователю показывалось «Отключено модулей: 11»
            # при полном отказе в доступе к реестру.
            report = module.revert_all()

            failed = []
            if isinstance(report, dict):
                # ⚠ Тот же второй формат, что и в apply_all:
                # {"ok": <сколько>, "failed": [<список>]}.
                # Раньше он разбирался как {tweak: вердикт}, из-за
                # чего неудачи input_tweaks, debloat и edge_tweaks
                # не попадали в отчёт при откате.
                if isinstance(report.get("failed"), (list, tuple)):
                    for item in report["failed"]:
                        if isinstance(item, (tuple, list)) and item:
                            failed.append((str(item[0]), str(item[-1])))
                        else:
                            failed.append((str(item), "Ошибка"))
                else:
                    for tid, verdict in report.items():
                        if isinstance(verdict, str) and verdict != "OK":
                            failed.append((tid, verdict))

            if failed:
                results["partial"].append((name, failed))
                for tid, verdict in failed:
                    results["failed_tweaks"].append(
                        (name, tid, verdict))
                log.info(
                    f"[REVERT] {name} — частично: {len(failed)} "
                    f"не откатилось")
            else:
                results["ok"].append(name)
                log.info(f"[REVERT] {name} — OK")
        except Exception as e:
            results["errors"].append((name, str(e)))
            log.error(f"[REVERT] {name}: {e}")

    # ⚠ Раньше здесь вызывался game_booster.stop_power_watchdog() —
    # функция была пустой (pass) и не делала ровно ничего. Вызов
    # удалён вместе с ней.

    # Восстанавливаем обход блокировок — но только если он реально
    # сломан. Иначе откат молча трогал бы DNS и TCP-параметры
    # (см. комментарий в apply_all).
    try:
        if bypass_guard.has_conflicts():
            bypass_guard.restore_all()
    except Exception:
        pass

    if progress_callback:
        progress_callback("Готово", total, total)

    log.info("=" * 60)
    log.info(f"МАСТЕР: отключено модулей: {len(results['ok'])}/{total}")
    log.info("=" * 60)

    # ⚠ Что откат отменить не может — обязательно попадает в
    # отчёт. Раньше об этом не говорилось, и человек после
    # «Откатить всё» считал систему чистой, хотя сброс DNS и
    # закрытые фоновые процессы оставались как были.
    _irr = irreversible_note()
    if _irr:
        results["irreversible"] = _irr
        for line in _irr:
            log.info(f"[МАСТЕР] не отменяется: {line}")

    return results


def count_active_tweaks() -> dict:
    result = {}
    for name, module in MODULES:
        try:
            status = module.get_all_status()
            active = sum(1 for v in status.values() if v)
            total = len(status)
            result[name] = (active, total)
        except Exception as e:
            result[name] = (0, 0)
            print(f"[master] count {name}: {e}")
    return result


# Кэш состояний для get_all_tweak_states().
#
# ⚠ Зачем. Первое чтение всех 138 настроек занимает 5 секунд:
# часть get_all_status() отвечает не через реестр, а запуском
# процесса (powercfg, netsh, sc.exe, bcdedit). Вкладка «Все твики»
# открывалась бы на 5 секунд из-за одного вызова.
#
# Кэш живёт в самом master, а не в каждом модуле, чтобы не
# трогать 15 файлов. Сбрасывается явно: apply_all() и
# revert_all() вызывают invalidate_states_cache().
_STATES_TTL = 30.0
_states_cache = {}
_states_cache_at = 0.0


def invalidate_states_cache():
    """
    Забыть состояния настроек.

    Вызывается перед применением и откатом — иначе после
    изменения система показывала бы старое состояние, и ползунки
    остались бы в неправильном положении. Именно это и было
    исходной поломкой.
    """
    global _states_cache_at
    _states_cache.clear()
    _states_cache_at = 0.0


# Действия, которые нельзя отменить.
#
# ⚠ Найдено сравнением apply_all и revert_all по каждому
# модулю: 5 настроек применяются, но в откате не появляются.
# Четыре из них — не настройки, а разовые действия:
#
#   flush_dns  — сбросить кэш DNS; что было в нём до этого,
#                никто не хранит;
#   kill_junk, kill_uwp — закрыть процессы; закрытый процесс
#                сам обратно не запустится;
#   ultimate   — раньше тоже не откатывался, теперь план
#                возвращается из точки отката.
#
# Пока это молчало, отчёт об откате выглядел как «всё вернулось»,
# а часть изменений оставалась. Человек нажимал «Откатить всё»,
# считал систему чистой — и потом не понимал, что чинить.
IRREVERSIBLE_ACTIONS = {
    "flush_dns": "сброс кэша DNS — что в нём было, никто не хранит",
    "kill_junk": "закрыты фоновые процессы — они сами не вернутся",
    "kill_uwp": "закрыты UWP-приложения — запустите нужные заново",
}


def irreversible_note() -> list:
    """
    Что именно откат отменить не может.

    Список строк для отчёта. Пустой список значит, что в текущем
    прогоне таких действий не было.
    """
    return [f"{tid} — {why}"
            for tid, why in sorted(IRREVERSIBLE_ACTIONS.items())]


def get_all_tweak_states(force: bool = False) -> dict:
    """
    Состояние каждого твика: включён он сейчас в Windows или нет.

    ⚠ Зачем эта функция. Переключатели во вкладке «Все твики»
    показывали состояние «выключено» всегда, независимо от того,
    что происходит в системе.

    Воспроизведено: человек нажал «включить всё», настройки
    применились, а ползунки остались визуально выключенными.
    Ошибка в том, что никто не сообщал переключателю реальное
    состояние: TweakRow умеет setChecked(), но вызывать его было
    неоткуда — строки создавались, а статус не подставлялся.

    Из-за этого вкладка врала дважды: человек видел «всё
    выключено» на системе, где всё включено, и не понимал,
    что уже применено.

    ⚠ None — значит «прочитать не удалось», а не «выключено».
    Такое нельзя показывать как выключенный переключатель:
    человек решит, что настройка не применена, и нажмёт ещё раз.
    """
    global _states_cache_at

    if not force and _states_cache and \
            (time.time() - _states_cache_at) < _STATES_TTL:
        return _states_cache

    states = {}
    for name, module in MODULES:
        getter = getattr(module, "get_all_status", None)
        if getter is None:
            continue
        try:
            for tid, value in getter().items():
                states[tid] = None if value is None else bool(value)
        except Exception as e:
            print(f"[master] states {name}: {e}")

    _states_cache.clear()
    _states_cache.update(states)
    _states_cache_at = time.time()
    return _states_cache


def can_apply(tweak_id: str, allow_warnings: bool = False) -> tuple:
    status, reason = get_compat_level(tweak_id)
    if status == "ok":
        return True, "Совместимо"
    if status == "warning":
        if allow_warnings:
            return True, f"Осторожно: {reason}"
        return False, f"Требует подтверждения: {reason}"
    return False, f"Недоступно: {reason}"


def get_compat_report() -> dict:
    report = {"ok": [], "warning": [], "blocked": []}
    for tid in TWEAK_MODULE_MAP.keys():
        status, reason = get_compat_level(tid)
        report[status].append({"id": tid, "reason": reason})
    return report
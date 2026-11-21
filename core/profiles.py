"""
core/profiles.py
Профили оптимизации — одна кнопка вместо 15 вкладок.

Профили:
  safe        — только безопасное (нет конфликтов с обходом, нет риска)
  balanced    — по умолчанию (безопасное + стандартные твики)
  aggressive  — всё что не blocked, включая рискованные
  network     — только сеть и пинг
  gpu         — только GPU + DirectX + игровые
  privacy     — приватность + debloat + Edge
"""

from . import (
    game_booster, power_tweaks, input_tweaks, directx_tweaks,
    gpu_tweaks, network_tweaks, privacy_tweaks, disk_tweaks,
    service_tweaks, extra_tweaks, uwp_tweaks, performance_tweaks,
    debloat, edge_tweaks, bypass_guard,
    backup_manager, logger,
)


PROFILES = {
    "safe": {
        "label": "📋  По умолчанию",
        "description": "Только проверенное. Не сломает обход блокировок, "
                       "сеть, скриншоты и вход в систему.",
        "modules": [
            game_booster, network_tweaks, privacy_tweaks,
            debloat, edge_tweaks, input_tweaks,
        ],
        "safe_after": True,
        "allow_warnings": False,
    },
    "balanced": {
        "label": "⚖  Баланс",
        "description": "Золотая середина. Основные твики FPS + сеть + "
                       "приватность + службы. Рекомендуется.",
        "modules": [
            game_booster, power_tweaks, input_tweaks,
            network_tweaks, privacy_tweaks, disk_tweaks,
            service_tweaks, uwp_tweaks, debloat, edge_tweaks,
        ],
        "safe_after": True,
        "allow_warnings": False,
    },
    "aggressive": {
        "label": "⚡  Максимум",
        "description": "Максимум. Включает рискованные твики. "
                       "Запускай от админа, если готов к возможным "
                       "побочкам (MPO, HPET, FSO).",
        "modules": [
            game_booster, performance_tweaks, power_tweaks,
            input_tweaks, directx_tweaks, gpu_tweaks,
            network_tweaks, privacy_tweaks, disk_tweaks,
            service_tweaks, extra_tweaks, uwp_tweaks,
            debloat, edge_tweaks,
        ],
        "safe_after": False,
        "allow_warnings": True,
    },
}


def list_profiles() -> list:
    """
    Три профиля: по умолчанию, баланс и максимум.

    Раньше их было семь, но четыре из них отличались от «баланса»
    почти ничем после того, как вредные твики вырезали из модулей.
    """
    return ["safe", "balanced", "aggressive"]


def get_profile(name: str) -> dict:
    return PROFILES.get(name)


def get_active_profile() -> str:
    try:
        from . import config
        s = config.load_settings()
        return s.get("active_profile", "")
    except Exception:
        return ""


# Префикс, которым модули помечают настройку, пропущенную
# проверкой совместимости. В apply_all() пишется
# f"пропущено: {причина}".
SKIP_PREFIX = "пропущено: "


def _apply_module(module, allow_warnings: bool):
    """
    Вызвать apply_all(), передав ему allow_warnings, если он это умеет.

    ⚠ Зачем проверка через inspect: сигнатуры разные. Часть
    модулей приняла параметр allow_warnings (те, где есть
    рискованные настройки), часть — нет. Раньше вызов шёл как
    module.apply_all(), и «Максимум» не мог ничего разрешить.

    Профиль «Максимум» по описанию «включает рискованные твики» —
    значит он обязан до них доходить. Профили «По умолчанию» и
    «Баланс» объявляют allow_warnings = False, и рискованное
    для них не применяется.
    """
    import inspect

    try:
        params = inspect.signature(module.apply_all).parameters
    except (TypeError, ValueError):
        return module.apply_all()

    if "allow_warnings" in params:
        return module.apply_all(allow_warnings=allow_warnings)
    return module.apply_all()


def _split_report(report) -> tuple:
    """
    Разобрать отчёт модуля на (не применилось, пропущено).

    Форматов два, как и в master.apply_all():
      • {tweak_id: "Ошибка"} — основной;
      • {"ok": N, "failed": [...]} — у input_tweaks, debloat,
        edge_tweaks.

    ⚠ Раньше здесь стоял выброс отчёта целиком. Модуль возвращает
    семь «Ошибка» при отказе в доступе к реестру — и это молча
    превращалось в «профиль применён».

    Третья форма — новая: "пропущено: <причина>". Это не ошибка:
    настройку не трогали, потому что проверка совместимости
    запретила. Её надо показывать отдельно, иначе пользователь
    решит, что у него что-то сломалось.
    """
    failed = []
    skipped = []

    if not isinstance(report, dict):
        return failed, skipped

    if isinstance(report.get("failed"), (list, tuple)):
        for item in report["failed"]:
            if isinstance(item, (tuple, list)) and item:
                failed.append((str(item[0]), str(item[-1])))
            else:
                failed.append((str(item), "Ошибка"))
        return failed, skipped

    for tid, verdict in report.items():
        if not isinstance(verdict, str) or verdict == "OK":
            continue
        if verdict.startswith(SKIP_PREFIX):
            skipped.append((tid, verdict[len(SKIP_PREFIX):]))
        else:
            failed.append((tid, verdict))

    return failed, skipped


def set_active_profile(name: str):
    try:
        from . import config
        s = config.load_settings()
        s["active_profile"] = name
        config.save_settings(s)
    except Exception:
        pass


def apply_profile(name: str, progress_callback=None) -> dict:
    log = logger.get_logger()
    profile = PROFILES.get(name)
    if not profile:
        return {"profile": name, "ok": [], "errors": [("profile", "не найден")]}

    log.info("=" * 60)
    log.info(f"ПРОФИЛЬ: {profile['label']} ({name})")
    log.info("=" * 60)

    try:
        backup_manager.create_backup(f"Профиль: {profile['label']}")
        log.info("Бэкап создан")
    except Exception as e:
        log.error(f"backup: {e}")

    result = {"profile": name, "ok": [], "errors": [], "bypass_fixed": [],
              # ⚠ Добавлено. Настройки, которые не применились без
              # исключения, и те, что профилю запрещены проверкой
              # совместимости. Раньше отчёт модуля выбрасывался, и
              # профиль рапортовал «применено модулей: 6» независимо
              # от того, применилось ли хоть что-то.
              "failed_tweaks": [], "skipped_tweaks": []}
    results_skipped = result["skipped_tweaks"]
    modules = list(profile["modules"])

    # Профиль ULTIMATE дополнительно подключает модули редакции Ultimate.
    # Без действующего ключа они не запускаются — иначе профиль обходил
    # бы заблокированные вкладки и включал платные службы.
    from . import licensing
    if profile.get("ultimate_modules") and licensing.is_activated():
        try:
            from . import nvidia_tweaks as _nv
            if _nv.has_nvidia():
                modules.append(_nv)
                log.info("[PROFILE] добавлен nvidia_tweaks")
        except Exception as e:
            log.error(f"[PROFILE] nvidia import: {e}")

        try:
            from . import scheduler as _sched
            modules.append(_sched)
            log.info("[PROFILE] добавлен scheduler")
        except Exception as e:
            log.error(f"[PROFILE] scheduler import: {e}")

    total = len(modules)
    allow_warnings = profile.get("allow_warnings", False)

    for i, module in enumerate(modules):
        mname = module.__name__.split(".")[-1]
        if progress_callback:
            progress_callback(mname, i, total)
        try:
            log.info(f"[PROFILE] {mname}...")
            report = _apply_module(module, allow_warnings)

            # ⚠ Раньше отчёт модуля выбрасывался целиком, а в ok
            # попадало имя модуля. То есть «применено модулей: 6»
            # означало «ни один модуль не упал с исключением», а не
            # «все настройки применились». Модуль возвращает
            # {"prefetch": "Ошибка", ...} — и этот словарь просто
            # терялся.
            #
            # Теперь разбираем оба формата: {tid: "Ошибка"} и
            # {"ok": N, "failed": [...]}.
            failed, skipped = _split_report(report)

            if skipped:
                results_skipped.extend((mname, tid, why)
                                       for tid, why in skipped)
            if failed:
                result["failed_tweaks"].extend(
                    (mname, tid, verdict) for tid, verdict in failed)
                log.info(f"[PROFILE] {mname} — частично: "
                         f"{len(failed)} не применилось")
            else:
                result["ok"].append(mname)

            if skipped:
                log.info(f"[PROFILE] {mname} — пропущено по "
                         f"совместимости: {len(skipped)}")

        except Exception as e:
            result["errors"].append((mname, str(e)))
            log.error(f"[PROFILE] {mname}: {e}")

    if profile.get("safe_after"):
        try:
            # ⚠ restore_all() проверяет конфликты сама и без них
            # ничего не делает: DNS всех адаптеров и 6 глобальных
            # параметров TCP менялись даже когда ломать было нечего.
            fixed = bypass_guard.restore_all()
            if fixed:
                result["bypass_fixed"] = fixed
                log.info(f"[PROFILE] bypass fixed: {fixed}")
        except Exception as e:
            log.error(f"[PROFILE] bypass: {e}")

    set_active_profile(name)
    log.info("=" * 60)
    log.info(f"ПРОФИЛЬ: применено {len(result['ok'])}/{total}")
    log.info("=" * 60)

    return result


def revert_profile(progress_callback=None) -> dict:
    from . import master
    log = logger.get_logger()
    log.info("=" * 60)
    log.info("ПРОФИЛЬ: ОТКАТ ВСЕГО")
    log.info("=" * 60)

    result = master.revert_all(progress_callback=progress_callback)

    # Откат Ultimate-состояния: бустер и слежение за играми
    try:
        from . import game_booster_ultimate as _booster
        if _booster.is_active():
            _booster.stop(manual=True)
            result.setdefault("booster", "откачен")
    except Exception as e:
        log.error(f"[PROFILE] revert booster: {e}")

    try:
        from . import game_profiles as _gp
        _gp.revert_all()
        _gp.stop_monitor()
        result.setdefault("game_profiles", "откачены")
    except Exception as e:
        log.error(f"[PROFILE] revert game profiles: {e}")

    try:
        from . import config
        s = config.load_settings()
        s["active_profile"] = ""
        config.save_settings(s)
    except Exception:
        pass

    return result
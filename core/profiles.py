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
        "label": "🛡  Безопасный",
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
        "label": "⚖  Сбалансированный",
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
        "label": "🔥  Агрессивный",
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
    "network": {
        "label": "📡  Сеть и пинг",
        "description": "Только сетевое: Nagle, autotuning, TCP, DNS-кэш, "
                       "буферы адаптера. Для стабильного PING в онлайн-играх.",
        "modules": [network_tweaks],
        "safe_after": True,
        "allow_warnings": False,
    },
    "gpu": {
        "label": "🎮  GPU и игры",
        "description": "GPU + DirectX + игровые твики. Максимум FPS, "
                       "минимум input lag.",
        "modules": [
            gpu_tweaks, directx_tweaks, game_booster, performance_tweaks,
        ],
        "safe_after": False,
        "allow_warnings": True,
    },
    "privacy": {
        "label": "🔒  Приватность",
        "description": "Телеметрия, Copilot, рекламный ID, фоновые UWP. "
                       "Edge, Store, Content Delivery.",
        "modules": [privacy_tweaks, uwp_tweaks, debloat, edge_tweaks],
        "safe_after": False,
        "allow_warnings": False,
    },
    "ultimate": {
        "label": "🌟  ULTIMATE",
        "description": "Всё из агрессивного + глубокая настройка NVIDIA "
                       "+ планировщик фоновых задач. Только в редакции Ultimate.",
        "modules": [
            game_booster, performance_tweaks, power_tweaks,
            input_tweaks, directx_tweaks, gpu_tweaks,
            network_tweaks, privacy_tweaks, disk_tweaks,
            service_tweaks, extra_tweaks, uwp_tweaks,
            debloat, edge_tweaks,
        ],
        # Модули Ultimate, которые добавляются после основных
        "ultimate_modules": True,
        "safe_after": True,
        "allow_warnings": True,
    },
}


def list_profiles() -> list:
    return ["safe", "balanced", "aggressive", "network", "gpu",
            "privacy", "ultimate"]


def get_profile(name: str) -> dict:
    return PROFILES.get(name)


def get_active_profile() -> str:
    try:
        from . import config
        s = config.load_settings()
        return s.get("active_profile", "")
    except Exception:
        return ""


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
        log.error(f"backup: {e}", e)

    result = {"profile": name, "ok": [], "errors": [], "bypass_fixed": []}
    modules = list(profile["modules"])

    # Профиль ULTIMATE дополнительно подключает модули редакции Ultimate
    if profile.get("ultimate_modules"):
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

    for i, module in enumerate(modules):
        mname = module.__name__.split(".")[-1]
        if progress_callback:
            progress_callback(mname, i, total)
        try:
            log.info(f"[PROFILE] {mname}...")
            module.apply_all()
            result["ok"].append(mname)
            log.info(f"[PROFILE] {mname} — OK")
        except Exception as e:
            result["errors"].append((mname, str(e)))
            log.error(f"[PROFILE] {mname}: {e}", e)

    if profile.get("safe_after"):
        try:
            fixed = bypass_guard.restore_all()
            if fixed:
                result["bypass_fixed"] = fixed
                log.info(f"[PROFILE] bypass fixed: {fixed}")
        except Exception as e:
            log.error(f"[PROFILE] bypass: {e}", e)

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
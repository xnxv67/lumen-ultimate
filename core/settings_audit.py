"""
core/settings_audit.py  🌟 ULTIMATE
Проверка: а то, что мы настроили, ещё работает?

⚠ Зачем это нужно. Пользователь настроил 14 параметров, через месяц
обновил Windows или переустановил драйвер — половина настроек слетела
молча. Он думает, что всё настроено, а на деле нет. Или наоборот:
настройки работают, но он не помнит, что включал, и не может откатить.

Здесь приложение честно отвечает на оба вопроса:
  1. что из настроенного ещё применяется
  2. что слетело и почему

Результат не страшный: сначала проверка только читает реестр,
ничего не меняет. Потом отдельно можно нажать «восстановить».
"""

from . import power_tweaks
from . import game_booster
from . import network_tweaks
from . import privacy_tweaks
from . import gpu_tweaks
from . import extra_tweaks


# ============================================================
# ПАРАМЕТРЫ NVIDIA
# ============================================================
# Ручные настройки, которые мы выставляли. Их легко потерять:
# обновление драйвера пересоздаёт ветку реестра.
NVIDA_KEYS = [
    "3D_AnisotropicFiltering",
    "3D_AntiAliasing",
    "3D_MaxFPS",
    "3D_VSync",
    "3D_ThreadedOptimization",
    "3D_ShaderCache",
    "PowerMgt",
    "PState",
    "PowerMgt2",
    "LowLatencyMode",
    "HwSchMode",
    "TdrDelay",
]


# ============================================================
# ПАРАМЕТРЫ WINDOWS
# ============================================================
# (человеческое имя, функция чтения, ожидаемое «применено»)
WINDOWS_CHECKS = [
    # (имя, функция проверки, ожидаемое значение, тип проверки)
    # "want"  — должно быть включено
    # "fix"   — вредная настройка, должна быть ВЫКЛЮЧЕНА
    ("План питания — максимум",
     lambda: power_tweaks.power_plan_get() == "ultimate", "want"),
    ("Очередь прерываний в порядке",
     lambda: not power_tweaks.dpc_get(), "fix"),
    ("Системный приоритет в норме",
     lambda: not game_booster.sysresp_get(), "fix"),
    ("Приоритет игровых потоков",
     lambda: power_tweaks.mmcss_get(), "want"),
    ("Убрано троттлинг фоновой сети",
     lambda: game_booster.get_all_status().get("network_throttle"), "want"),
    ("Анимации выключены",
     lambda: game_booster.get_all_status().get("animations"), "want"),
    ("Game Mode включён",
     lambda: game_booster.get_all_status().get("gamemode"), "want"),
    ("Запись игр выключена",
     lambda: game_booster.get_all_status().get("gamebar"), "want"),
    ("Стартовая задержка вкладок убрана",
     lambda: game_booster.get_all_status().get("startup_delay"), "want"),
    ("Блокировка сети включена",
     lambda: network_tweaks.get_all_status().get("nagle_off"), "want"),
    ("Телеметрия выключена",
     lambda: privacy_tweaks.get_all_status().get("telemetry"), "want"),
    ("Троттлинг GPU выключен",
     lambda: gpu_tweaks.get_all_status().get("power_plan"), "want"),
]

# Настройки, которые наоборот нужно починить
NEEDS_FIX = {
    "Очередь прерываний в порядке": (
        "включён вредный твик DPC — он режет FPS на Ryzen"),
    "Системный приоритет в норме": (
        "SystemResponsiveness = 0 — отнимает ресурсы у игры"),
}


def audit_nvidia() -> dict:
    """
    Проверяет, что наши настройки видеокарты на месте.

    Возвращает: applied (список живых), lost (список пропавших).
    """
    try:
        from . import nvidia_profiles as np
    except Exception:
        return {"ok": False, "applied": [], "lost": [], "total": 0}

    try:
        card = np.first_nvidia()
    except Exception:
        card = None

    if not card:
        return {"ok": False, "applied": [], "lost": [], "total": 0,
                "note": "Видеокарта NVIDIA не найдена"}

    applied, lost = [], []

    for key in NVIDA_KEYS:
        try:
            val = np.reg.get_value(
                f"{np.NVIDIA_CLASS}\\{card['key']}", key, None)
        except Exception:
            continue

        if val is None:
            # нет записи: настройка либо не выставлялась, либо слетела
            lost.append(key)
        else:
            applied.append(key)

    return {
        "ok": True,
        "applied": applied,
        "lost": lost,
        "total": len(NVIDA_KEYS),
    }


def audit_windows() -> dict:
    """Проверяет настройки Windows."""
    applied, lost, harmful, errors = [], [], [], []

    for name, check, kind in WINDOWS_CHECKS:
        try:
            good = bool(check())
        except Exception as e:
            errors.append(f"{name}: {e}")
            continue

        if good:
            applied.append(name)
        elif kind == "fix":
            # наоборот: настройка вредная и её надо убрать
            harmful.append(name)
        else:
            lost.append(name)

    return {
        "ok": True,
        "applied": applied,
        "lost": lost,
        "harmful": harmful,
        "errors": errors,
        "total": len(WINDOWS_CHECKS),
    }


def run_audit() -> dict:
    """
    Полная проверка. Только читает состояние, ничего не меняет.
    """
    win = audit_windows()
    nv = audit_nvidia()

    return {
        "ok": win.get("ok", False) and nv.get("ok", False),
        "windows": win,
        "nvidia": nv,
        "total": win.get("total", 0) + nv.get("total", 0),
        "applied": len(win.get("applied", [])) + len(nv.get("applied", [])),
        "lost": len(win.get("lost", [])) + len(nv.get("lost", [])),
        "harmful": win.get("harmful", []),
    }


# ============================================================
# КРАСИВЫЕ НАЗВАНИЯ ДЛЯ ИНТЕРФЕЙСА
# ============================================================
NVIDA_LABELS = {
    "3D_AnisotropicFiltering": "Анизотропная фильтрация",
    "3D_AntiAliasing": "Режим сглаживания",
    "3D_MaxFPS": "Потолок FPS",
    "3D_VSync": "Вертикальная синхронизация",
    "3D_ThreadedOptimization": "Threaded Optimization",
    "3D_ShaderCache": "Кэш шейдеров",
    "PowerMgt": "Видеокарта на максимум",
    "PState": "Принудительная скорость",
    "PowerMgt2": "Доп. переключатель",
    "LowLatencyMode": "Быстрый отклик",
    "HwSchMode": "Умный планировщик",
    "TdrDelay": "Задержка TDR",
}


def summary_line(res: dict) -> str:
    """Короткая строка для главного экрана."""
    if not res.get("ok"):
        return "проверка недоступна"
    return f"работает {res['applied']} из {res['total']}"


def verdict(res: dict) -> tuple:
    """
    Итог проверки: (статус, текст).

    Статусы:
      ok       — всё на месте
      partial  — часть слетела
      lost     — слетело почти всё
      harmful  — наоборот, нашлось включённое вредное
    """
    if not res.get("ok"):
        return "unknown", res.get("nvidia", {}).get("note", "проверка недоступна")

    applied = res["applied"]
    lost = res["lost"]
    harmful = res.get("harmful", [])

    if harmful:
        return "harmful", (
            f"Найдена вредная настройка: {harmful[0]}. "
            "Её нужно убрать — она снижает FPS."
            + (f" Остальное работает: {applied} из {res['total']}."
               if applied else ""))

    if lost == 0:
        return "ok", f"Все настройки работают ({applied} шт.)"

    if applied == 0:
        return "lost", (
            "Ни одна настройка не работает. Возможно, было "
            "обновление Windows или драйвера.")

    return "partial", (
        f"Работает {applied} из {res['total']}. Слетело: {lost}.")

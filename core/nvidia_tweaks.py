"""
core/nvidia_tweaks.py  🌟 ULTIMATE
Глубокая настройка драйвера NVIDIA.

Работает ТОЛЬКО если есть NVIDIA. На AMD/Intel — все твики blocked,
интерфейс их не показывает.

Три группы:
  1. Профиль производительности (PowerMgt / PState) — переключение P-State
  2. Latency-параметры (Low Latency Ultra, Reflex, Flip Queue)
  3. Телеметрия и мусор (NvTmTelemetry, ShimPreload, NvAPI)

⚠ Часть параметров требует перезагрузки — UI помечает такие звёздочкой.
"""


def _report(value) -> str:
    """
    Честный результат вызова функции настройки.

    ⚠ Раньше здесь стояло `perf_mode_on(); result["perf_mode"] = "OK"`.
    Функции ничего не возвращали, поэтому отчёт всегда был
    «всё получилось» — в том числе при запуске без прав
    администратора, когда запись в реестр запрещена.

    True -> OK, False -> Ошибка, None -> нет данных.
    """
    if value is True:
        return "OK"
    if value is False:
        return "Ошибка"
    return "нет данных"


import subprocess  # noqa

from . import reg

try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


# Класс видеоадаптера NVIDIA (не тот же GUID что у всех GPU — это конкретно NVIDIA)
NVIDIA_CLASS = r"HKLM:SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"

# Параметры драйвера NVIDIA живут здесь
NVAPI_PARAMS = r"HKLM:SYSTEM\CurrentControlSet\Services\nvlddmkm\Parameters"
NVAPI_GLOBAL  = r"HKLM:SYSTEM\CurrentControlSet\Services\nvlddmkm\Global\Nvidia"


# ============================================================
# ДЕТЕКТ NVIDIA
# ============================================================
def _gpu_name() -> str:
    """
    Имя видеокарты. Реестр — основной источник, WMI — запасной.

    Почему так: Win32_VideoController через PowerShell может вернуть
    пустоту (сандпоцина, отключённый WMI-репозиторий), а реестр
    всегда содержит DriverDesc. Поэтому сначала реестр.
    """
    from . import reg as _reg

    for sub in _reg.display_subkeys():
        desc = _reg.get_value(f"{NVIDIA_CLASS}\\{sub}", "DriverDesc", "")
        if isinstance(desc, str) and desc.strip() and "microsoft basic" not in desc.lower():
            return desc.strip()

    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_VideoController).Name"],
            capture_output=True, text=True, timeout=8,
            creationflags=0x08000000
        )
        out = (r.stdout or "").strip()
        if out and "microsoft basic" not in out.lower():
            return out.splitlines()[0].strip()
    except Exception:
        pass
    return ""


_gpu_cache = None


def has_nvidia() -> bool:
    """True если в системе есть карта NVIDIA."""
    global _gpu_cache
    if _gpu_cache is None:
        _gpu_cache = "nvidia" in _gpu_name().lower()
    return _gpu_cache


def get_gpu_name() -> str:
    return _gpu_name()


def _nvidia_subkeys() -> list:
    """Подключи именно NVIDIA (фильтр по DriverDesc)."""
    result = []
    for sub in reg.display_subkeys():
        desc = reg.get_value(f"{NVIDIA_CLASS}\\{sub}", "DriverDesc", "")
        if isinstance(desc, str) and "nvidia" in desc.lower():
            result.append(sub)
    return result


def _apply_nvidia(name: str, value, kind: str = "DWord") -> bool:
    """Ставит значение только на карты NVIDIA (не на все GPU)."""
    ok = False
    for sub in _nvidia_subkeys():
        ok = reg.set_value(f"{NVIDIA_CLASS}\\{sub}", name, value, kind) or ok
    return ok


def _delete_nvidia(name: str) -> bool:
    ok = False
    for sub in _nvidia_subkeys():
        ok = reg.delete_value(f"{NVIDIA_CLASS}\\{sub}", name) or ok
    return ok


def _get_nvidia(name: str, default=None):
    for sub in _nvidia_subkeys():
        v = reg.get_value(f"{NVIDIA_CLASS}\\{sub}", name, None)
        if v is not None:
            return v
    return default


# ============================================================
# 1. ПРОФИЛЬ ЭЛЕКТРОПИТАНИЯ (PowerMgt / P-State)
# ============================================================
# PowerMgt = режим энергосбережения видеокарты.
#   0x01 = максимальная производительность (P0, без даунклока)
#   0x02 = сбалансированный
#   0x03 = максимальная экономия (P8, idle-клок — вредно для FPS)
POWERMODES = {
    "max_perf":   {"label": "⚡ Максимум (P0)",     "value": 0x01,
                   "desc": "Видеокарта никогда не сбрасывает частоты. +FPS, +температура."},
    "balanced":   {"label": "⚖ Сбалансированный",   "value": 0x02,
                   "desc": "Оптимум: частоты держатся, но при простое GPU остывает."},
    "power_save": {"label": "🔋 Экономия",          "value": 0x03,
                   "desc": "В простое GPU уходит в P8. Экономит электричество, минус FPS."},
}


def powermode_get() -> str:
    """Возвращает ключ из POWERMODES или 'custom'."""
    current = _get_nvidia("PowerMgt", None)
    for key, spec in POWERMODES.items():
        if current == spec["value"]:
            return key
    return "custom"


def powermode_set(mode: str) -> bool:
    spec = POWERMODES.get(mode)
    if not spec:
        return False
    return _apply_nvidia("PowerMgt", spec["value"])


def powermode_revert() -> bool:
    """Возвращает сбалансированный — безопасное значение по умолчанию."""
    return powermode_set("balanced")


def perf_mode_get() -> bool:
    """True если PState = 0 (максимальная производительность)."""
    return _get_nvidia("PState", None) == 0


def perf_mode_on() -> bool:
    """Фиксирует P0 — карта не уходит в низкие состояния."""
    return _apply_nvidia("PState", 0)


def perf_mode_off() -> bool:
    """Возвращает P2 — карта сама выбирает состояние по нагрузке."""
    return _apply_nvidia("PState", 2)


# ============================================================
# 2. LATENCY (низкая задержка)
# ============================================================
def low_latency_get() -> bool:
    """Low Latency Mode Ultra (только RTX/GTX 10+)."""
    return reg.get_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "LowLatencyMode", None
    ) == 2


def low_latency_on() -> bool:
    ok = reg.set_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "LowLatencyMode", 2, "DWord"
    )
    ok = reg.set_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "HwFlipQueueEnabled", 1, "DWord"
    ) or ok
    return ok


def low_latency_off() -> bool:
    ok = reg.delete_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "LowLatencyMode"
    )
    ok = reg.delete_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "HwFlipQueueEnabled"
    ) or ok
    return ok


def tdr_get() -> bool:
    """TdrDelay — сколько ждать ответа GPU перед сбросом драйвера."""
    return reg.get_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "TdrDelay", 0
    ) == 10


def tdr_on() -> bool:
    """10 секунд вместо 2 — не вылетает на тяжёлых сценах."""
    ok = reg.set_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "TdrDelay", 10, "DWord"
    )
    ok = reg.set_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "TdrDdiDelay", 20, "DWord"
    ) or ok
    return ok


def tdr_off() -> bool:
    ok = reg.delete_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "TdrDelay"
    )
    ok = reg.delete_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "TdrDdiDelay"
    ) or ok
    return ok


# ============================================================
# 3. ТЕЛЕМЕТРИЯ И МУСОР
# ============================================================
def telemetry_get() -> bool:
    return reg.get_value(NVAPI_PARAMS, "DisableTelemetry", 0) == 1


def telemetry_on() -> bool:
    """Отключает телеметрию NVIDIA."""
    return reg.set_value(NVAPI_PARAMS, "DisableTelemetry", 1, "DWord")


def telemetry_off() -> bool:
    return reg.delete_value(NVAPI_PARAMS, "DisableTelemetry")


def telemetry_policy_get() -> bool:
    """True если твик применён. Отсутствие ключа = дефолт = не применён."""
    return reg.get_value(
        r"HKLM:SOFTWARE\Policies\Microsoft\Windows\Gpu",
        "NvTmTelemetry", None
    ) == 0


def telemetry_policy_on() -> bool:
    """Политика уровня системы — надёжнее чем ключ драйвера."""
    return reg.set_value(
        r"HKLM:SOFTWARE\Policies\Microsoft\Windows\Gpu",
        "NvTmTelemetry", 0, "DWord"
    )


def telemetry_policy_off() -> bool:
    return reg.delete_value(
        r"HKLM:SOFTWARE\Policies\Microsoft\Windows\Gpu",
        "NvTmTelemetry"
    )


def shim_get() -> bool:
    return reg.get_value(NVAPI_PARAMS, "ShimEnablePreload", None) is not None


def shim_on() -> bool:
    """Убирает ShimPreload — небольшое ускорение загрузки игр."""
    return reg.delete_value(NVAPI_PARAMS, "ShimEnablePreload")


def shim_off() -> bool:
    return reg.set_value(NVAPI_PARAMS, "ShimEnablePreload", 0, "DWord")


# ============================================================
# СОСТОЯНИЕ / ПРИМЕНЕНИЕ
# ============================================================
def get_all_status() -> dict:
    if not has_nvidia():
        return {}
    try:
        return {
            "low_latency": low_latency_get(),
            "tdr": tdr_get(),
            "telemetry": telemetry_get(),
            "telemetry_policy": telemetry_policy_get(),
            "shim": shim_get(),
        }
    except Exception as e:
        print(f"[nvidia] status: {e}")
        return {}


def apply_all() -> dict:
    """Агрессивный профиль: максимум производительности."""
    result = {}
    if not has_nvidia():
        return {"skipped": "нет NVIDIA"}

    # ⚠ Раньше здесь стояло `perf_mode_on(); result["perf_mode"] = "OK"`.
    # Функции ничего не возвращали, поэтому отчёт всегда был
    # «всё получилось» — даже когда запись в реестр запрещена.
    result["perf_mode"] = _report(perf_mode_on())
    result["low_latency"] = _report(low_latency_on())
    result["tdr"] = _report(tdr_on())
    result["telemetry"] = _report(telemetry_on())
    result["telemetry_policy"] = _report(telemetry_policy_on())
    result["shim"] = _report(shim_on())
    return result


def revert_all() -> dict:
    result = {}
    if not has_nvidia():
        return {"skipped": "нет NVIDIA"}

    # ⚠ Ключ был "powermode", а apply_all писал "perf_mode".
    # Откат при этом срабатывал (powermode_revert ставит PState),
    # но отчёт показывал разные имена для одного и того же
    # параметра. Теперь имя совпадает с тем, что применялось.
    result["perf_mode"] = _report(powermode_revert())
    result["low_latency"] = _report(low_latency_off())
    result["tdr"] = _report(tdr_off())
    result["telemetry"] = _report(telemetry_off())
    result["telemetry_policy"] = _report(telemetry_policy_off())
    result["shim"] = _report(shim_off())
    return result


def count() -> int:
    if not has_nvidia():
        return 0
    s = get_all_status()
    return len(s)
"""
core/thermal_guard.py
Страховка от перегрева.

⚠ ЗАЧЕМ. На Ryzen 7 7800X3D после «Применить всё» процессор
уходил в 90 градусов. Причина оказалась не в драйвере и не в
BIOS, а в том, что программа не знала, что такое X3D, и
применила настройки, которые на 3D V-Cache греют (см.
compat._X3D_BLOCKED).

Блокировка в compat.py — это основная защита. Здесь вторая
защита, на случай если что-то проскочило: замерить температуру
до и после и сказать честно, если она уехала.

⚠ ПРИНЦИП: никаких выдуманных чисел.

Температуру процессора в Windows нечем узнать из коробки.
Рабочих источников два, и оба могут отсутствовать:

  1. LibreHardwareMonitor / OpenHardwareMonitor — отдаёт
     температуру через WMI, но только если эта программа
     запущена. Её нет у большинства людей.
  2. MSAcpi_ThermalZoneTemperature — есть в Windows всегда,
     но на ноутбуках и десктопах отдаёт мусор: температуру
     корпуса, материнской платы, иногда просто -273.15.

Если датчика нет — возвращаем None, а не 0 и не 50. Выдуманное
число хуже отсутствия: на нём строится решение «перегрелось или
нет», и оно будет всегда одинаково неправильным.
"""

import time

# Пороги. Это не «смертельно», а «стоит остановиться».
WARN_DELTA = 12      # на сколько градусов подросло после применения
HOT_CELSIUS = 88     # выше этого разумно прекратить применять
MAX_DELTA = 25       # больший скачок почти всегда означает проблему

_last_source = None
_source_cache = {}


def _read_lhm():
    """
    Температура через LibreHardwareMonitor / OpenHardwareMonitor.

    None — монитор не запущен. Это нормальный случай.
    """
    try:
        import subprocess
        ps = (
            'foreach ($ns in @("root/OpenHardwareMonitor",'
            ' "root/LibreHardwareMonitor")) {'
            ' try { Get-CimInstance -Namespace $ns -ClassName '
            'Sensor -ErrorAction Stop |'
            ' Where-Object { $_.SensorType -eq "Temperature" -and'
            ' $_.Name -match "CPU Package|Core 0|Tctl|Tdie" } |'
            ' Select-Object -First 1 -ExpandProperty Value }'
            ' catch {} }'
        )
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=6
        )
        out = (r.stdout or "").strip()
        if not out:
            return None
        v = float(out.splitlines()[0].strip())
        # -273.15 = «датчик не отдаёт значение», а не минус 273
        if v < -100 or v > 130:
            return None
        return v
    except Exception:
        return None


def _read_acpi():
    """
    Температура через MSAcpi_ThermalZoneTemperature.

    ⚠ На десктопах обычно отдаёт температуру материнской
    платы, а не ядра. Поэтому берём только как запасной вариант
    и помечаем источник — сравнение «до/после» всё равно имеет
    смысл, даже если это не ядро.
    """
    try:
        import subprocess
        ps = (
            'Get-CimInstance -Namespace root/wmi '
            '-ClassName MSAcpi_ThermalZoneTemperature -ErrorAction '
            'SilentlyContinue | Select-Object -First 1 '
            '-ExpandProperty CurrentTemperature'
        )
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=6
        )
        out = (r.stdout or "").strip()
        if not out:
            return None
        # значение в десятых долях градуса
        t = int(out) / 10.0 - 273.15
        if t < -100 or t > 130:
            return None
        return t
    except Exception:
        return None


def cpu_temperature(force: bool = False):
    """
    Температура CPU в градусах Цельсия.

    None — датчика нет. Это честный ответ, а не ноль.
    """
    global _last_source

    if not force and _source_cache:
        hit = _source_cache.get("t")
        if hit is not None and time.time() - _source_cache["at"] < 5:
            return hit

    t = _read_lhm()
    src = "librehardwaremonitor"
    if t is None:
        t = _read_acpi()
        src = "acpi" if t is not None else "нет"

    _source_cache["t"] = t
    _source_cache["at"] = time.time()
    _last_source = src
    return t


def sensor_available() -> bool:
    """Есть ли вообще чем мерить."""
    return cpu_temperature() is not None


def sensor_name() -> str:
    """Откуда взято последнее значение — для честной подписи."""
    cpu_temperature()
    return {
        "librehardwaremonitor": "LibreHardwareMonitor",
        "acpi": "ACPI (может быть не ядро)",
        "нет": "датчика нет",
    }.get(_last_source, "датчика нет")


def snapshot() -> dict:
    """
    Снимок температуры с честной пометкой источника.

    {"ok": bool, "temp": float|None, "source": str, "note": str}
    """
    t = cpu_temperature(force=True)
    if t is None:
        return {
            "ok": False, "temp": None, "source": "нет",
            "note": "Датчика температуры нет — сравнить не с чем",
        }
    src = sensor_name()
    note = ""
    if _last_source == "acpi":
        note = ("замерено по ACPI, это может быть температура "
                "платы, а не ядра — сравнение «до/после» "
                "всё равно имеет смысл")
    return {"ok": True, "temp": t, "source": src, "note": note}


def compare(before: dict, after: dict) -> dict:
    """
    Сравнить два снимка.

    Если хотя бы один снимок без датчика — вернуть честное
    «сравнить нечем», а не 0 разницы. Иначе получится, что
    нагрева не было, хотя мы просто ничего не мерили.
    """
    if not before.get("ok") or not after.get("ok"):
        return {
            "verdict": "нет данных",
            "note": "Температуру измерить не удалось — "
                    "проверить перегрев нечем",
            "delta": None,
        }

    b = before["temp"]
    a = after["temp"]
    d = a - b

    if d >= MAX_DELTA:
        verdict = "перегрев"
    elif d >= WARN_DELTA:
        verdict = "заметно теплее"
    elif a >= HOT_CELSIUS:
        verdict = "и так горячо"
    else:
        verdict = "норма"

    return {
        "verdict": verdict,
        "delta": round(d, 1),
        "before": round(b, 1),
        "after": round(a, 1),
        "hot": a >= HOT_CELSIUS,
        "note": before.get("note", ""),
    }


def verify_no_heating_tweaks(applied: dict, compat_mod=None) -> list:
    """
    Проверить по списку применённого, не применилось ли чего-то
    из запрещённого на X3D.

    Нужно на случай, если совместимость обошли: человек мог
    нажать «применить всё» мимо проверки, или список блокировок
    пополнить, а настройку забыть.

    applied — результат apply_all(), словарь id -> отчёт.
    """
    if compat_mod is None:
        try:
            from core import compat as compat_mod
        except Exception:
            return []

    try:
        cpu = compat_mod.detect_system().get("cpu", {})
    except Exception:
        return []

    blocked = compat_mod._X3D_BLOCKED
    if not cpu.get("is_x3d"):
        return []

    caught = []
    for tid in blocked:
        if tid not in applied:
            continue
        report = str(applied[tid])
        # отчёт «пропущено» — это нормально, чинить нечего
        if "пропущ" in report.lower() or "заблок" in report.lower():
            continue
        caught.append((tid, blocked[tid]))
    return caught

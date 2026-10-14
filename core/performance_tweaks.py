def _report(value) -> str:
    """
    Честный результат вызова функции настройки.

    ⚠ Раньше здесь стояло `xxx_on(); result["k"] = "OK"`.
    Функция ничего не возвращала, поэтому отчёт всегда был
    «всё получилось» — в том числе при запуске без прав
    администратора, когда запись в реестр запрещена.

    True -> OK, False -> Ошибка, None -> нет данных.
    """
    if value is True:
        return "OK"
    if value is False:
        return "Ошибка"
    return "нет данных"


"""
core/performance_tweaks.py
Core Parking, MSI Priority, VRR, Windowed Games, Force High Perf GPU.
"""

import subprocess  # noqa

from . import shell

try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


def _run(cmd: str) -> bool:
    try:
        r = shell.run(cmd, shell=True, capture_output=True, timeout=15)
        if r.returncode != 0:
            err = (r.stderr or b"").decode("cp866", errors="ignore")
            print(f"[perf] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[perf] {e}")
        return False


def _reg_set(path: str, name: str, value, type_: str = "DWord") -> bool:
    if not HAS_WINREG:
        return False
    try:
        if path.startswith("HKLM:"):
            hive = winreg.HKEY_LOCAL_MACHINE
            subpath = path[6:].lstrip("\\")
        elif path.startswith("HKCU:"):
            hive = winreg.HKEY_CURRENT_USER
            subpath = path[6:].lstrip("\\")
        else:
            return False

        if type_ == "DWord":
            kind = winreg.REG_DWORD
            value = int(value) & 0xFFFFFFFF
        elif type_ == "String":
            kind = winreg.REG_SZ
            value = str(value)
        else:
            kind = winreg.REG_DWORD

        with winreg.CreateKeyEx(hive, subpath, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, kind, value)
        return True
    except Exception as e:
        print(f"[perf] reg error {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


# ============================================================
# 1. CPU CORE PARKING OFF
# ============================================================
def core_parking_get() -> bool:
    """True = паркинг ядер отключён (PROCTHROTTLEMIN = 100)."""
    try:
        import re
        r = shell.run("powercfg /getactivescheme", shell=True,
                           capture_output=True, timeout=5)
        raw = r.stdout or b""
        out = raw.decode("cp866", errors="ignore").lower()

        m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", out)
        if not m:
            return False
        guid = m.group(1)

        r2 = shell.run(
            f'powercfg /query {guid} SUB_PROCESSOR PROCTHROTTLEMIN',
            shell=True, capture_output=True, timeout=5
        )
        out2 = (r2.stdout or b"").decode("cp866", errors="ignore").lower()

        # Ищем строку "от сети" (AC) и её hex значение
        # Формат: "текущий индекс настройки питания от сети: 0x00000064"
        for line in out2.splitlines():
            if "от сети" in line:
                if "0x00000064" in line:
                    return True
                return False

        return False
    except Exception:
        return False


def core_parking_off():
    ok = False
    try:
        ok = _run('powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMIN 100') or ok
        ok = _run('powercfg /setdcvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMIN 100') or ok
        ok = _run('powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR CPMINCORES 100') or ok
        ok = _run('powercfg /setdcvalueindex SCHEME_CURRENT SUB_PROCESSOR CPMINCORES 100') or ok
        ok = _run('powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PERFEPP 0') or ok
        ok = _run('powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PERFBOOSTMODE 2') or ok
        ok = _run('powercfg /setactive SCHEME_CURRENT') or ok
    except Exception as e:
        print(f"[perf] core_parking_off: {e}")
    return ok


def core_parking_on():
    ok = False
    try:
        ok = _run('powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMIN 5') or ok
        ok = _run('powercfg /setdcvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMIN 5') or ok
        ok = _run('powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR CPMINCORES 10') or ok
        ok = _run('powercfg /setdcvalueindex SCHEME_CURRENT SUB_PROCESSOR CPMINCORES 10') or ok
        ok = _run('powercfg /setactive SCHEME_CURRENT') or ok
    except Exception:
        pass
    return ok


# ============================================================
# 2. MSI INTERRUPT PRIORITY HIGH
# ============================================================
def _get_gpu_instance_ids() -> list:
    try:
        ps = (
            'Get-PnpDevice -Class Display -Status OK | '
            'Select-Object -ExpandProperty InstanceId'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            shell=True, capture_output=True, text=True, timeout=10
        )
        return [line.strip() for line in r.stdout.splitlines() if line.strip()]
    except Exception:
        return []


def msi_priority_get() -> bool:
    ids = _get_gpu_instance_ids()
    if not ids:
        return False
    try:
        path = (
            f"HKLM:\\SYSTEM\\CurrentControlSet\\Enum\\{ids[0]}"
            f"\\Device Parameters\\Interrupt Management"
            f"\\Affinity Policy"
        )
        ps = (
            f'(Get-ItemProperty -Path "{path}" '
            f'-Name "DevicePolicy" -ErrorAction SilentlyContinue).DevicePolicy'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            shell=True, capture_output=True, text=True, timeout=5
        )
        return r.stdout.strip() == "4"
    except Exception:
        return False


def msi_priority_on():
    ids = _get_gpu_instance_ids()
    if not ids:
        return False

    ok = 0
    for iid in ids:
        try:
            path = (
                f"HKLM:\\SYSTEM\\CurrentControlSet\\Enum\\{iid}"
                f"\\Device Parameters\\Interrupt Management"
                f"\\Affinity Policy"
            )
            ps = (
                f'New-Item -Path "{path}" -Force | Out-Null; '
                f'New-ItemProperty -Path "{path}" '
                f'-Name "DevicePolicy" -Value 4 -PropertyType DWord -Force | Out-Null; '
                f'New-ItemProperty -Path "{path}" '
                f'-Name "DevicePriority" -Value 3 -PropertyType DWord -Force | Out-Null'
            )
            r = shell.run(
                ["powershell", "-NoProfile", "-Command", ps],
                shell=True, capture_output=True, text=True, timeout=10
            )
            if r.returncode == 0:
                ok += 1
        except Exception:
            continue
    return ok > 0


def msi_priority_off():
    ids = _get_gpu_instance_ids()
    if not ids:
        return False
    ok = 0
    for iid in ids:
        try:
            path = (
                f"HKLM:\\SYSTEM\\CurrentControlSet\\Enum\\{iid}"
                f"\\Device Parameters\\Interrupt Management"
                f"\\Affinity Policy"
            )
            ps = (
                f'Remove-ItemProperty -Path "{path}" '
                f'-Name "DevicePolicy" -Force -ErrorAction SilentlyContinue; '
                f'Remove-ItemProperty -Path "{path}" '
                f'-Name "DevicePriority" -Force -ErrorAction SilentlyContinue'
            )
            r = shell.run(
                ["powershell", "-NoProfile", "-Command", ps],
                shell=True, capture_output=True, text=True, timeout=10
            )
            if r.returncode == 0:
                ok += 1
        except Exception:
            continue
    return ok > 0


# ============================================================
# 3. VRR
# ============================================================
def vrr_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\DirectX\UserGpuPreferences",
                 "DirectXUserGlobalSettings", "")
    return "VRROptimizeEnable=1" in str(v)


def vrr_on():
    path = r"HKCU:\Software\Microsoft\DirectX\UserGpuPreferences"
    current = _reg_get(winreg.HKEY_CURRENT_USER,
                       r"Software\Microsoft\DirectX\UserGpuPreferences",
                       "DirectXUserGlobalSettings", "")
    current_str = str(current) if current else ""

    import re
    if "VRROptimizeEnable=" in current_str:
        current_str = re.sub(r"VRROptimizeEnable=\d", "VRROptimizeEnable=1", current_str)
    else:
        if current_str and not current_str.endswith(";"):
            current_str += ";"
        current_str += "VRROptimizeEnable=1;"

    return _reg_set(path, "DirectXUserGlobalSettings", current_str, "String")


def vrr_off():
    path = r"HKCU:\Software\Microsoft\DirectX\UserGpuPreferences"
    current = _reg_get(winreg.HKEY_CURRENT_USER,
                       r"Software\Microsoft\DirectX\UserGpuPreferences",
                       "DirectXUserGlobalSettings", "")
    current_str = str(current) if current else ""

    import re
    current_str = re.sub(r"VRROptimizeEnable=\d;?", "", current_str)
    return _reg_set(path, "DirectXUserGlobalSettings", current_str, "String")


# ============================================================
# 4. WINDOWED GAMES
# ============================================================
def windowed_games_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\DirectX\UserGpuPreferences",
                 "DirectXUserGlobalSettings", "")
    return "SwapEffectUpgradeEnable=1" in str(v)


def windowed_games_on():
    path = r"HKCU:\Software\Microsoft\DirectX\UserGpuPreferences"
    current = _reg_get(winreg.HKEY_CURRENT_USER,
                       r"Software\Microsoft\DirectX\UserGpuPreferences",
                       "DirectXUserGlobalSettings", "")
    current_str = str(current) if current else ""

    import re
    if "SwapEffectUpgradeEnable=" in current_str:
        current_str = re.sub(r"SwapEffectUpgradeEnable=\d", "SwapEffectUpgradeEnable=1", current_str)
    else:
        if current_str and not current_str.endswith(";"):
            current_str += ";"
        current_str += "SwapEffectUpgradeEnable=1;"

    return _reg_set(path, "DirectXUserGlobalSettings", current_str, "String")


def windowed_games_off():
    path = r"HKCU:\Software\Microsoft\DirectX\UserGpuPreferences"
    current = _reg_get(winreg.HKEY_CURRENT_USER,
                       r"Software\Microsoft\DirectX\UserGpuPreferences",
                       "DirectXUserGlobalSettings", "")
    current_str = str(current) if current else ""

    import re
    current_str = re.sub(r"SwapEffectUpgradeEnable=\d;?", "", current_str)
    return _reg_set(path, "DirectXUserGlobalSettings", current_str, "String")


# ============================================================
# 5. FORCE HIGH PERFORMANCE GPU
# ============================================================
def high_perf_gpu_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\DirectX\UserGpuPreferences",
                 "DirectXUserGlobalSettings", "")
    return "GpuPreference=2" in str(v)


def high_perf_gpu_on():
    path = r"HKCU:\Software\Microsoft\DirectX\UserGpuPreferences"
    current = _reg_get(winreg.HKEY_CURRENT_USER,
                       r"Software\Microsoft\DirectX\UserGpuPreferences",
                       "DirectXUserGlobalSettings", "")
    current_str = str(current) if current else ""

    import re
    if "GpuPreference=" in current_str:
        current_str = re.sub(r"GpuPreference=\d", "GpuPreference=2", current_str)
    else:
        if current_str and not current_str.endswith(";"):
            current_str += ";"
        current_str += "GpuPreference=2;"

    return _reg_set(path, "DirectXUserGlobalSettings", current_str, "String")


def high_perf_gpu_off():
    path = r"HKCU:\Software\Microsoft\DirectX\UserGpuPreferences"
    current = _reg_get(winreg.HKEY_CURRENT_USER,
                       r"Software\Microsoft\DirectX\UserGpuPreferences",
                       "DirectXUserGlobalSettings", "")
    current_str = str(current) if current else ""

    import re
    current_str = re.sub(r"GpuPreference=\d;?", "", current_str)
    return _reg_set(path, "DirectXUserGlobalSettings", current_str, "String")


# ============================================================
# СТАТУС
# ============================================================
def get_all_status() -> dict:
    try:
        return {
            "core_parking": core_parking_get(),
            "msi_priority": msi_priority_get(),
            "vrr": vrr_get(),
            "windowed_games": windowed_games_get(),
            "high_perf_gpu": high_perf_gpu_get(),
        }
    except Exception as e:
        print(f"[perf] Статус: {e}")
        return {}


def apply_all(allow_warnings: bool = False) -> dict:
    """
    ⚠ Раньше каждая настройка применялась безусловно, минуя
    compat.check_tweak. То есть профиль «Максимум» ставил:

      • core_parking  — «Держит ядра 100% — троттлинг» на Zen 3+;
      • msi_priority  — «без эффекта на новых GPU».

    Обе пометки compat даёт для этого железа, и обе при этом
    попадали в apply_all(), который звал profiles.apply_profile()
    без всякой проверки. Теперь спрашиваем apply_gate.

    allow_warnings=True — осознанно применить и рискованное.
    Ставит профиль «Максимум». По умолчанию False, то есть
    любой вызов, который не подтвердил риск, рискованное не трогает.
    """
    from . import compat

    result = {}

    for tid, fn in (
        ("core_parking", core_parking_off),
        ("msi_priority", msi_priority_on),
        ("vrr", vrr_on),
        ("windowed_games", windowed_games_on),
        ("high_perf_gpu", high_perf_gpu_on),
    ):
        reason = compat.apply_gate(tid, allow_warnings)
        result[tid] = f"пропущено: {reason}" if reason else _report(fn())

    return result


def revert_all() -> dict:
    result = {}
    result["core_parking"] = _report(core_parking_on())
    result["msi_priority"] = _report(msi_priority_off())
    result["vrr"] = _report(vrr_off())
    result["windowed_games"] = _report(windowed_games_off())
    result["high_perf_gpu"] = _report(high_perf_gpu_off())
    return result
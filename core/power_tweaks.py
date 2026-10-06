"""
core/power_tweaks.py
План питания, DPC, MMCSS.
"""

import re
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
            print(f"[power] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[power] {e}")
        return False


def _decode_powercfg_output(raw: bytes) -> str:
    for enc in ("cp866", "cp1251", "utf-8", "mbcs"):
        try:
            decoded = raw.decode(enc, errors="strict")
            test = decoded.lower()
            if any(w in test for w in ("схем", "производительность", "сбалансирован",
                                        "экономия", "высок", "максим", "питани")):
                return decoded
        except (UnicodeDecodeError, Exception):
            continue
    return raw.decode("cp866", errors="ignore")


def _ps_reg_set(path: str, name: str, value, type_: str = "DWord") -> bool:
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
        print(f"[power] reg error {path}\\{name}: {e}")
        return False


def _ps_reg_del(path: str, name: str) -> bool:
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

        try:
            with winreg.OpenKey(hive, subpath, 0, winreg.KEY_WRITE) as k:
                winreg.DeleteValue(k, name)
        except FileNotFoundError:
            pass
        return True
    except Exception as e:
        print(f"[power] reg del error {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


ULTIMATE_GUID = "e9a42b02-d5df-448d-aa00-03f14749eb61"
HIGH_GUID = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
BALANCED_GUID = "381b4222-f694-41f0-9685-ff5bb260df2e"


def _get_active_guid() -> str:
    try:
        r = shell.run("powercfg /getactivescheme",
                           shell=True, capture_output=True, timeout=5)
        out = _decode_powercfg_output(r.stdout or b"")
        m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
                      out.lower())
        if m:
            return m.group(1)
    except Exception:
        pass
    return ""


def _find_ultimate_guid() -> str:
    try:
        r = shell.run("powercfg /list",
                           shell=True, capture_output=True, timeout=5)
        out = _decode_powercfg_output(r.stdout or b"")

        for line in out.splitlines():
            low = line.lower()
            if ("максимальная производительность" in low
                    or "ultimate performance" in low
                    or "maximum performance" in low):
                m = re.search(
                    r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
                    low
                )
                if m:
                    return m.group(1)
    except Exception as e:
        print(f"[power] find ultimate: {e}")

    return ULTIMATE_GUID


def power_plan_get() -> str:
    try:
        r = shell.run("powercfg /getactivescheme",
                           shell=True, capture_output=True, timeout=5)
        out = _decode_powercfg_output(r.stdout or b"").lower()

        if "максимальная производительность" in out or "ultimate" in out:
            return "ultimate"
        if HIGH_GUID in out or "высокая производительность" in out:
            return "high"
        if BALANCED_GUID in out or "сбалансированная" in out:
            return "balanced"
        return "other"
    except Exception:
        return "other"


def power_plan_ultimate():
    if power_plan_get() == "ultimate":
        return

    guid = _find_ultimate_guid()
    _run(f"powercfg /setactive {guid}")

    if power_plan_get() != "ultimate":
        _run("powercfg /setactive SCHEME_MIN")

    if power_plan_get() != "ultimate":
        _run(f"powercfg -duplicatescheme {ULTIMATE_GUID}")
        _run("powercfg /setactive SCHEME_MIN")


def power_plan_high():
    _run(f"powercfg /setactive {HIGH_GUID}")


def power_plan_balanced():
    _run(f"powercfg /setactive {BALANCED_GUID}")


# ============================================================
# POWER THROTTLING
# ============================================================
def power_throttling_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
                 "PowerThrottlingOff", 0)
    return v == 1


def power_throttling_off():
    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
        "PowerThrottlingOff", 1
    )


def power_throttling_on():
    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
        "PowerThrottlingOff", 0
    )


# ============================================================
# DPC-ISR Latency
# ============================================================
def dpc_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\Session Manager\kernel",
                 "UnlimitDpcQueue", 0)
    return v == 1


def dpc_off():
    vals = [
        ("DpcWatchdogProfileOffset", 0),
        ("DpcTimeout", 0),
        ("IdealDpcRate", 1),
        ("MaximumDpcQueueDepth", 1),
        ("MinimumDpcRate", 1),
        ("DpcWatchdogPeriod", 0),
        ("UnlimitDpcQueue", 1),
    ]
    for name, val in vals:
        _ps_reg_set(
            r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\kernel",
            name, val
        )


def dpc_on():
    vals = [
        "DpcWatchdogProfileOffset", "DpcTimeout", "IdealDpcRate",
        "MaximumDpcQueueDepth", "MinimumDpcRate", "DpcWatchdogPeriod",
        "UnlimitDpcQueue",
    ]
    for name in vals:
        _ps_reg_del(
            r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\kernel",
            name
        )


# ============================================================
# MMCSS Games Profile
# ============================================================
def mmcss_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Games",
                 "Priority", 2)
    return v == 6


def mmcss_on():
    _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
        "SystemResponsiveness", 0
    )
    base = r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Games"
    _ps_reg_set(base, "Priority", 6)
    _ps_reg_set(base, "Scheduling Category", "High", "String")
    _ps_reg_set(base, "SFIO Priority", "High", "String")
    _ps_reg_set(base, "GPU Priority", 8)

    audio = r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Audio"
    _ps_reg_set(audio, "Priority", 6)
    _ps_reg_set(audio, "Scheduling Category", "Medium", "String")
    _ps_reg_set(audio, "SFIO Priority", "Normal", "String")

    pro_audio = r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Pro Audio"
    _ps_reg_set(pro_audio, "Priority", 8)
    _ps_reg_set(pro_audio, "Scheduling Category", "High", "String")
    _ps_reg_set(pro_audio, "SFIO Priority", "Critical", "String")
    _ps_reg_set(pro_audio, "GPU Priority", 8)


def mmcss_off():
    base = r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Games"
    _ps_reg_del(base, "Priority")
    _ps_reg_del(base, "Scheduling Category")
    _ps_reg_del(base, "SFIO Priority")
    _ps_reg_del(base, "GPU Priority")


# ============================================================
# СТАТУС
# ============================================================
def get_all_status() -> dict:
    try:
        plan = power_plan_get()
        return {
            "ultimate": plan == "ultimate",
            "power_throttling": power_throttling_get(),
            "dpc": dpc_get(),
            "mmcss": mmcss_get(),
        }
    except Exception as e:
        print(f"[power] Статус: {e}")
        return {}


def apply_all() -> dict:
    result = {}
    power_plan_ultimate(); result["ultimate"] = "OK"
    power_throttling_off(); result["power_throttling"] = "OK"
    dpc_off(); result["dpc"] = "OK"
    mmcss_on(); result["mmcss"] = "OK"
    return result


def revert_all() -> dict:
    result = {}
    power_plan_balanced(); result["ultimate"] = "OK"
    power_throttling_on(); result["power_throttling"] = "OK"
    dpc_on(); result["dpc"] = "OK"
    mmcss_off(); result["mmcss"] = "OK"
    return result
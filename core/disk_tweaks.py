"""
core/disk_tweaks.py
Твики диска, памяти, prefetch.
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
            print(f"[disk] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[disk] {e}")
        return False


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
        elif type_ == "Binary":
            kind = winreg.REG_BINARY
        else:
            kind = winreg.REG_DWORD

        with winreg.CreateKeyEx(hive, subpath, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, kind, value)
        return True
    except Exception as e:
        print(f"[disk] reg error {path}\\{name}: {e}")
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
        print(f"[disk] reg del error {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


def _get_ram_gb() -> int:
    try:
        import psutil
        return int(round(psutil.virtual_memory().total / (1024**3)))
    except Exception:
        return 8


# ============================================================
# PREFETCH
# ============================================================
def prefetch_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
                 "EnablePrefetcher", 3)
    return v == 0


def prefetch_off():
    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnablePrefetcher", 0
    )


def prefetch_on():
    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnablePrefetcher", 3
    )


# ============================================================
# SUPERFETCH
# ============================================================
def superfetch_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
                 "EnableSuperfetch", 3)
    return v == 0


def superfetch_off():
    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnableSuperfetch", 0
    )
    _run("sc stop SysMain")
    _run("sc config SysMain start= disabled")


def superfetch_on():
    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnableSuperfetch", 3
    )
    _run("sc config SysMain start= auto")
    _run("sc start SysMain")


# ============================================================
# WINDOWS SEARCH
# ============================================================
def wsearch_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Services\WSearch",
                 "Start", 2)
    return v == 4


def wsearch_off():
    _run("sc stop WSearch")
    _run("sc config WSearch start= disabled")
    _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Services\WSearch", "Start", 4)


def wsearch_on():
    # ⚠ Раньше здесь откатывалась только служба (sc config / sc start),
    # а значение Start = 4, которое писал wsearch_off, оставалось
    # навсегда. Служба запускалась вручную, но реестр продолжал
    # говорить «отключена» — рассинхрон, который всплывает при
    # следующей загрузке.
    _ps_reg_del(r"HKLM:\SYSTEM\CurrentControlSet\Services\WSearch", "Start")
    _run("sc config WSearch start= delayed-auto")
    _run("sc start WSearch")


# ============================================================
# SVCHOST SPLIT
# ============================================================
def svchost_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control",
                 "SvcHostSplitThresholdInKB", 0)
    return v > 0


def svchost_on():
    ram = _get_ram_gb()
    mapping = {
        4: 4194304, 6: 6291456, 8: 8388608,
        12: 12582912, 16: 16777216, 24: 25165824,
        32: 33554432, 64: 67108864,
    }
    best = 8388608
    for size, kb in mapping.items():
        if ram <= size:
            best = kb
            break
    else:
        best = 67108864

    _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control",
                "SvcHostSplitThresholdInKB", best)


def svchost_off():
    _ps_reg_del(r"HKLM:\SYSTEM\CurrentControlSet\Control",
                "SvcHostSplitThresholdInKB")


# ============================================================
# ALWAYS UNLOAD DLL
# ============================================================
def unload_dll_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer",
                 "AlwaysUnloadDll", 0)
    return v == 1


def unload_dll_on():
    _ps_reg_set(r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer",
                "AlwaysUnloadDll", 1)


def unload_dll_off():
    _ps_reg_del(r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer",
                "AlwaysUnloadDll")


# ============================================================
# CRASH DUMP
# ============================================================
def crash_dump_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\CrashControl",
                 "CrashDumpEnabled", 7)
    return v == 0


def crash_dump_off():
    _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                "CrashDumpEnabled", 0)
    _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                "LogEvent", 0)


def crash_dump_on():
    _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                "CrashDumpEnabled", 7)
    _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                "LogEvent", 1)


def ensure_crash_dumps() -> bool:
    """
    Включает запись дампов, если она выключена.

    ⚠ Зачем. Твик «Crash Dump OFF» ставит CrashDumpEnabled = 0
    ради экономии места на диске. Экономия — несколько гигабайт,
    цена — невозможность разобрать BSOD.

    Именно так и вышло у пользователя: игра уронила систему с
    KMODE_EXCEPTION_NOT_HANDLED, а на машине не оказалось ни
    одного файла в Minidump и ни MEMORY.DMP. Виновник остался
    неизвестным, потому что следов не было.

    Значение 1 — полный дамп, 2 — ядро, 7 — автоматический.
    Ставим 1: он пишет всё, что нужно для разбора, и не
    требует нескольких гигабайт подряд.

    Возвращает True, если включилось.
    """
    path = r"SYSTEM\CurrentControlSet\Control\CrashControl"

    try:
        cur = _reg_get(winreg.HKEY_LOCAL_MACHINE, path,
                       "CrashDumpEnabled", 0)
    except Exception:
        return False

    try:
        if int(cur) != 0:
            return False          # уже включено, ничего не трогаем
    except (TypeError, ValueError):
        return False

    ok = _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                     "CrashDumpEnabled", 1)
    ok = _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                     "DumpFile", r"%SystemRoot%\MEMORY.DMP", "ExpandString")
    ok = _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                     "MinidumpDir", r"%SystemRoot%\Minidump", "ExpandString")
    ok = _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                     "AutoReboot", 1)
    return ok


# ============================================================
# LANMAN SERVER
# ============================================================
def lanman_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters",
                 "Size", 1)
    return v == 3


def lanman_on():
    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters",
        "Size", 3
    )


def lanman_off():
    _ps_reg_del(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters",
        "Size"
    )


# ============================================================
# СТАТУС
# ============================================================
def get_all_status() -> dict:
    try:
        return {
            "prefetch": prefetch_get(),
            "superfetch": superfetch_get(),
            "wsearch": wsearch_get(),
            "svchost": svchost_get(),
            "unload_dll": unload_dll_get(),
            "crash_dump": crash_dump_get(),
            "lanman": lanman_get(),
        }
    except Exception as e:
        print(f"[disk] Статус: {e}")
        return {}


def apply_all() -> dict:
    result = {}
    prefetch_off(); result["prefetch"] = "OK"
    superfetch_off(); result["superfetch"] = "OK"
    wsearch_off(); result["wsearch"] = "OK"
    svchost_on(); result["svchost"] = "OK"
    unload_dll_on(); result["unload_dll"] = "OK"
    crash_dump_off(); result["crash_dump"] = "OK"
    lanman_on(); result["lanman"] = "OK"
    return result


def revert_all() -> dict:
    result = {}
    prefetch_on(); result["prefetch"] = "OK"
    superfetch_on(); result["superfetch"] = "OK"
    wsearch_on(); result["wsearch"] = "OK"
    svchost_off(); result["svchost"] = "OK"
    unload_dll_off(); result["unload_dll"] = "OK"
    crash_dump_on(); result["crash_dump"] = "OK"
    lanman_off(); result["lanman"] = "OK"
    return result
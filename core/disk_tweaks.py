"""
core/disk_tweaks.py
Твики диска, памяти, prefetch.
"""


def _report(value) -> str:
    """
    Честный результат вызова функции настройки.

    ⚠ Раньше здесь стояло `prefetch_off(); result["prefetch"] = "OK"`.
    Функция ничего не возвращала, поэтому отчёт всегда был
    «всё получилось» — в том числе при запуске без прав
    администратора, когда запись в HKLM запрещена.

    True -> OK, False -> Ошибка, None -> нет данных.
    """
    if value is True:
        return "OK"
    if value is False:
        return "Ошибка"
    return "нет данных"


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
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnablePrefetcher", 0
    ))


def prefetch_on():
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnablePrefetcher", 3
    ))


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
    ok = bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnableSuperfetch", 0
    ))
    ok = _run("sc stop SysMain") or ok
    ok = _run("sc config SysMain start= disabled") or ok
    return ok


def superfetch_on():
    ok = bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnableSuperfetch", 3
    ))
    ok = _run("sc config SysMain start= auto") or ok
    ok = _run("sc start SysMain") or ok
    return ok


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
    ok = bool(_run("sc stop WSearch"))
    ok = _run("sc config WSearch start= disabled") or ok
    ok = _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\WSearch", "Start", 4) or ok
    return ok


def wsearch_on():
    # ⚠ Раньше здесь откатывалась только служба (sc config / sc start),
    # а значение Start = 4, которое писал wsearch_off, оставалось
    # навсегда. Служба запускалась вручную, но реестр продолжал
    # говорить «отключена» — рассинхрон, который всплывает при
    # следующей загрузке.
    ok = bool(_ps_reg_del(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\WSearch", "Start"))
    ok = _run("sc config WSearch start= delayed-auto") or ok
    ok = _run("sc start WSearch") or ok
    return ok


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

    return bool(_ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control",
                             "SvcHostSplitThresholdInKB", best))


def svchost_off():
    return bool(_ps_reg_del(r"HKLM:\SYSTEM\CurrentControlSet\Control",
                             "SvcHostSplitThresholdInKB"))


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
    return bool(_ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer",
        "AlwaysUnloadDll", 1))


def unload_dll_off():
    return bool(_ps_reg_del(
        r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer",
        "AlwaysUnloadDll"))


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
    # ⚠ Эта функция больше не вызывается из безопасного набора и
    # из пресетов: выключение дампов лишает возможности разобрать
    # BSOD. На случай ручного вызова результат всё равно честный.
    ok = bool(_ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                           "CrashDumpEnabled", 0))
    ok = _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                     "LogEvent", 0) or ok
    return ok


def crash_dump_on():
    ok = bool(_ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                           "CrashDumpEnabled", 7))
    ok = _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl",
                     "LogEvent", 1) or ok
    return ok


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
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters",
        "Size", 3
    ))


def lanman_off():
    return bool(_ps_reg_del(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters",
        "Size"
    ))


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
    result["prefetch"] = _report(prefetch_off())
    result["superfetch"] = _report(superfetch_off())
    result["wsearch"] = _report(wsearch_off())
    result["svchost"] = _report(svchost_on())
    result["unload_dll"] = _report(unload_dll_on())
    # ⚠ Раньше здесь стоял _report(crash_dump_off()).
    #
    # Прошлый проход убрал твик из master.TWEAK_MODULE_MAP и из
    # пресетов вкладки FPS — мол, он ставит CrashDumpEnabled = 0,
    # после чего Windows перестаёт писать дампы и BSOD становится
    # невозможно разобрать. Так и вышло: у пользователя пропал
    # единственный KMODE_EXCEPTION_NOT_HANDLED.
    #
    # Но из apply_all() модуля строку убрать забыли. А apply_all()
    # зовут profiles.apply_profile() (все три профиля) и
    # master.apply_all() — то есть нажатие «Сбалансированный»
    # или «Оптимизировать всё» снова гасило дампы. Правка в
    # master.py и fps_profiles.py была безобидной: обе точки
    # смотрели на этот список, а не на сам модуль.
    result["lanman"] = _report(lanman_on())
    return result


def revert_all() -> dict:
    result = {}
    result["prefetch"] = _report(prefetch_on())
    result["superfetch"] = _report(superfetch_on())
    result["wsearch"] = _report(wsearch_on())
    result["svchost"] = _report(svchost_off())
    result["unload_dll"] = _report(unload_dll_off())
    # crash_dump_on() здесь остаётся намеренно: если дампы были
    # выключены раньше (ручным тумблером, старой версией,
    # чужим оптимизатором), откат должен их вернуть.
    result["crash_dump"] = _report(crash_dump_on())
    result["lanman"] = _report(lanman_off())
    return result
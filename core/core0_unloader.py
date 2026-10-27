"""
core/core0_unloader.py
Разгрузка ядра 0 для фоновых процессов.
"""

import os
import ctypes
from ctypes import wintypes
from typing import Dict, List, Any

try:
    import psutil
except Exception:
    psutil = None


PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_SET_INFORMATION = 0x0200


kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)


class HANDLE(ctypes.Structure):
    pass


PHANDLE = ctypes.POINTER(HANDLE)

# ⚠ ULONG_PTR не существует в ctypes.wintypes —
# это был ImportError/AttributeError при импорте модуля.
# Указатель машинного слова — это c_size_t.
ULONG_PTR = ctypes.c_size_t


kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE

kernel32.GetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ULONG_PTR), ctypes.POINTER(ULONG_PTR)]
kernel32.GetProcessAffinityMask.restype = wintypes.BOOL

kernel32.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ULONG_PTR]
kernel32.SetProcessAffinityMask.restype = wintypes.BOOL

kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL


CRITICAL_PROCESSES = {
    "system", "smss.exe", "csrss.exe", "wininit.exe", "services.exe", "lsass.exe",
    "winlogon.exe", "svchost.exe", "dwm.exe", "fontdrvhost.exe", "sihost.exe",
    "taskhostw.exe", "explorer.exe", "ntoskrnl.exe", "audiodg.exe"
}


def _is_critical(proc_name: str) -> bool:
    if not proc_name:
        return True
    name = proc_name.lower()
    for crit in CRITICAL_PROCESSES:
        if name == crit or name.startswith(crit):
            return True
    return False


_original_affinities: Dict[int, int] = {}


def unload_core0(exclude_critical: bool = True) -> Dict[str, Any]:
    """
    Убирает ядро 0 из маски аффинности фоновых процессов.
    """
    result = {
        "ok": True,
        "moved": [],
        "skipped_critical": [],
        "errors": []
    }

    if psutil is None:
        result["ok"] = False
        result["errors"].append("psutil не установлен")
        return result

    try:
        logical = psutil.cpu_count(logical=True) or 1
        if logical <= 1:
            result["errors"].append("Недостаточно ядер для разгрузки")
            return result

        full_mask = ((1 << logical) - 1) & ~1  # все кроме ядра 0

        for proc in psutil.process_iter(['pid', 'name']):
            try:
                pid = proc.info['pid']
                name = proc.info.get('name') or ''

                if exclude_critical and _is_critical(name):
                    result["skipped_critical"].append(name)
                    continue

                if pid == os.getpid():
                    continue

                try:
                    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_SET_INFORMATION, False, pid)
                    if not handle:
                        continue

                    proc_mask = ULONG_PTR()
                    sys_mask = ULONG_PTR()
                    if not kernel32.GetProcessAffinityMask(handle, ctypes.byref(proc_mask), ctypes.byref(sys_mask)):
                        kernel32.CloseHandle(handle)
                        continue

                    orig_mask = int(proc_mask.value)
                    if pid not in _original_affinities:
                        _original_affinities[pid] = orig_mask

                    new_mask = orig_mask & full_mask
                    if new_mask == 0:
                        new_mask = orig_mask

                    if new_mask != orig_mask:
                        if kernel32.SetProcessAffinityMask(handle, ULONG_PTR(new_mask)):
                            result["moved"].append({"pid": pid, "name": name, "mask_old": hex(orig_mask), "mask_new": hex(new_mask)})

                    kernel32.CloseHandle(handle)
                except Exception as e:
                    result["errors"].append(str(e))
            except Exception:
                continue
    except Exception as e:
        result["ok"] = False
        result["errors"].append(str(e))

    return result


def restore_all() -> Dict[str, Any]:
    """
    Возвращает маски аффинности всех процессов в исходное состояние.
    """
    result = {"restored": [], "errors": []}

    if psutil is None:
        result["errors"].append("psutil не установлен")
        return result

    for pid, orig_mask in list(_original_affinities.items()):
        try:
            handle = kernel32.OpenProcess(PROCESS_SET_INFORMATION, False, pid)
            if not handle:
                continue
            if kernel32.SetProcessAffinityMask(handle, ULONG_PTR(orig_mask)):
                result["restored"].append({"pid": pid, "mask": hex(orig_mask)})
            kernel32.CloseHandle(handle)
        except Exception as e:
            result["errors"].append(str(e))

    _original_affinities.clear()
    return result


def get_status() -> Dict[str, Any]:
    return {"tracked": len(_original_affinities)}

"""
core/restore_point.py
Создание точки восстановления системы Windows перед применением твиков.
"""
from __future__ import annotations

import subprocess
import sys


def create_system_restore_point(description: str = "Lumen Ultimate - перед применением твиков") -> bool:
    """
    Создаёт точку восстановления системы.
    Пытается через WMI (SystemRestore.CreateRestorePoint), при неудаче - через PowerShell/WMIC fallback.
    """
    try:
        import win32com.client  # type: ignore
        sr = win32com.client.Dispatch("WbemScripting.SWbemLocator")
        # Попробуем подключиться к корневому namespace
        try:
            obj = sr.ConnectServer(".", r"root\default")
            srp = obj.Get("SystemRestore")
            # Тип 0 - APP_INSTALL, Description
            res = srp.CreateRestorePoint(description, 0, 100)
            return int(res) == 0
        except Exception:
            pass
    except Exception:
        pass

    # Fallback через PowerShell
    try:
        ps = (
            "$desc = '%s'; "
            "Checkpoint-Computer -Description $desc -RestorePointType MODIFY_SETTINGS -ErrorAction Stop" % description.replace("'", "`'")
        )
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                           capture_output=True, text=True, timeout=120)
        if r.returncode == 0:
            return True
    except Exception:
        pass

    # Fallback через vssadmin/wmi через cmd + powershell alternative
    try:
        ps2 = (
            "[wmiclass]'\\\\.\\root\\default:SystemRestore'|%{$_.CreateRestorePoint('%s',0,100)}" % description.replace("'", "`'")
        )
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps2],
                           capture_output=True, text=True, timeout=120)
        if r.returncode == 0:
            return True
    except Exception:
        pass

    # Последняя попытка - вызвать через WMI из Python без win32com
    try:
        import wmi  # type: ignore
        c = wmi.WMI(namespace="root/default")
        sr = c.SystemRestore
        sr.CreateRestorePoint(description, 0, 100)
        return True
    except Exception:
        pass

    return False


def ensure_restore_point(description: str = "Lumen Ultimate - перед применением твиков") -> bool:
    """Создаёт точку восстановления. Возвращает True если успешно."""
    try:
        ok = create_system_restore_point(description)
        return bool(ok)
    except Exception:
        return False

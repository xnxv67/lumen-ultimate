"""
core/msi_mode.py
MSI Mode для снижения DPC Latency видеокарты.
Для применения требуется перезагрузка.
"""

import winreg
from typing import Dict, Any, List

DISPLAY_CLASS_GUID = "{4d36e968-e325-11ce-bfc1-08002be10318}"


def enable_msi_mode() -> Dict[str, Any]:
    """
    Включает MSI Mode для устройств Display.
    Устанавливает MSISupported=1 и MessageNumberLimit.
    Требуется перезагрузка для полного эффекта.
    """
    result = {"ok": True, "applied": [], "errors": [], "reboot_required": True}

    base_paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\PCI"),
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\ACPI"),
    ]

    try:
        for hive, base in base_paths:
            try:
                with winreg.OpenKey(hive, base) as key:
                    i = 0
                    while True:
                        try:
                            vendor_dev = winreg.EnumKey(key, i)
                            i += 1
                            try:
                                vendor_key_path = f"{base}\\{vendor_dev}"
                                with winreg.OpenKey(hive, vendor_key_path) as vkey:
                                    j = 0
                                    while True:
                                        try:
                                            instance = winreg.EnumKey(vkey, j)
                                            j += 1
                                            full_path = f"{base}\\{vendor_dev}\\{instance}\\Device Parameters\\Interrupt Management\\MessageSignaledInterruptProperties"
                                            try:
                                                with winreg.CreateKey(hive, full_path) as msi_key:
                                                    try:
                                                        winreg.SetValueEx(msi_key, "MSISupported", 0, winreg.REG_DWORD, 1)
                                                    except Exception as e:
                                                        result["errors"].append(f"MSISupported: {e}")
                                                    try:
                                                        winreg.SetValueEx(msi_key, "MessageNumberLimit", 0, winreg.REG_DWORD, 64)
                                                    except Exception as e:
                                                        result["errors"].append(f"MessageNumberLimit: {e}")
                                                    result["applied"].append(full_path)
                                            except Exception as e:
                                                result["errors"].append(str(e))
                                        except OSError:
                                            break
                            except Exception:
                                continue
                        except OSError:
                            break
            except Exception as e:
                result["errors"].append(str(e))
    except Exception as e:
        result["ok"] = False
        result["errors"].append(str(e))

    return result


def disable_msi_mode() -> Dict[str, Any]:
    """
    Отключает MSI Mode (для отката). Требуется перезагрузка.
    """
    result = {"ok": True, "applied": [], "errors": [], "reboot_required": True}

    base_paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\PCI"),
    ]

    try:
        for hive, base in base_paths:
            try:
                with winreg.OpenKey(hive, base) as key:
                    i = 0
                    while True:
                        try:
                            vendor_dev = winreg.EnumKey(key, i)
                            i += 1
                            try:
                                vendor_key_path = f"{base}\\{vendor_dev}"
                                with winreg.OpenKey(hive, vendor_key_path) as vkey:
                                    j = 0
                                    while True:
                                        try:
                                            instance = winreg.EnumKey(vkey, j)
                                            j += 1
                                            full_path = f"{base}\\{vendor_dev}\\{instance}\\Device Parameters\\Interrupt Management\\MessageSignaledInterruptProperties"
                                            try:
                                                with winreg.OpenKey(hive, full_path, 0, winreg.KEY_SET_VALUE) as msi_key:
                                                    try:
                                                        winreg.SetValueEx(msi_key, "MSISupported", 0, winreg.REG_DWORD, 0)
                                                        result["applied"].append(full_path)
                                                    except Exception as e:
                                                        result["errors"].append(str(e))
                                            except FileNotFoundError:
                                                pass
                                            except Exception as e:
                                                result["errors"].append(str(e))
                                        except OSError:
                                            break
                            except Exception:
                                continue
                        except OSError:
                            break
            except Exception as e:
                result["errors"].append(str(e))
    except Exception as e:
        result["ok"] = False
        result["errors"].append(str(e))

    return result


def get_status() -> Dict[str, Any]:
    return {"reboot_required": True, "description": "MSI Mode требует перезагрузки"}

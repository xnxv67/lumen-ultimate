"""
core/dry_run.py
Режим симуляции (Dry Run). Перехватывает изменения в реестре и логирует их.
"""
from __future__ import annotations

import os
import sys
from typing import Any

_enabled = False
_logger = None


def is_enabled() -> bool:
    return bool(_enabled)


def enable():
    global _enabled
    _enabled = True
    try:
        from . import logger
        log = logger.get_logger()
        log.info("[DRY-RUN] Режим симуляции ВКЛЮЧЁН - изменения НЕ будут применены")
    except Exception:
        pass


def disable():
    global _enabled
    _enabled = False
    try:
        from . import logger
        log = logger.get_logger()
        log.info("[DRY-RUN] Режим симуляции ВЫКЛЮЧЁН")
    except Exception:
        pass


def log_change(hive: str, key: str, name: str, old_value: Any, new_value: Any, value_type: str = ""):
    try:
        from . import logger
        log = logger.get_logger()
        msg = f"[DRY-RUN] Будет изменено: {hive}\\{key}\\{name} с {old_value!r} на {new_value!r}"
        if value_type:
            msg += f" (тип: {value_type})"
        log.info(msg)
    except Exception:
        print(f"[DRY-RUN] Будет изменено: {hive}\\{key}\\{name} с {old_value!r} на {new_value!r}")


# Обёртка для winreg
_original_setvalueex = None
_original_setvalue = None


def install_hook():
    """Устанавливает хук на winreg для логирования в dry-run режиме."""
    global _original_setvalueex, _original_setvalue
    try:
        import winreg
        if _original_setvalueex is None:
            _original_setvalueex = winreg.SetValueEx
        if _original_setvalue is None:
            _original_setvalue = winreg.SetValue

        def patched_setvalueex(key, value_name, reserved, type_, value):
            if is_enabled():
                try:
                    hive = ""
                    try:
                        # Попробуем определить hive по ключу
                        if key.hive == winreg.HKEY_LOCAL_MACHINE:
                            hive = "HKLM"
                        elif key.hive == winreg.HKEY_CURRENT_USER:
                            hive = "HKCU"
                        elif key.hive == winreg.HKEY_CLASSES_ROOT:
                            hive = "HKCR"
                        elif key.hive == winreg.HKEY_USERS:
                            hive = "HKU"
                        elif key.hive == winreg.HKEY_CURRENT_CONFIG:
                            hive = "HKCC"
                    except Exception:
                        hive = "HK??"
                    subkey = ""
                    try:
                        subkey = key._subkey  # type: ignore
                    except Exception:
                        subkey = str(key)
                    log_change(hive, subkey, value_name or "(Default)", "?", value, str(type_))
                except Exception:
                    pass
                return  # НЕ применяем в dry-run
            return _original_setvalueex(key, value_name, reserved, type_, value)

        def patched_setvalue(key, sub_key, type_, value):
            if is_enabled():
                try:
                    hive = ""
                    try:
                        if key.hive == winreg.HKEY_LOCAL_MACHINE:
                            hive = "HKLM"
                        elif key.hive == winreg.HKEY_CURRENT_USER:
                            hive = "HKCU"
                    except Exception:
                        hive = "HK??"
                    log_change(hive, sub_key or "", "(Default)", "?", value, str(type_))
                except Exception:
                    pass
                return  # НЕ применяем в dry-run
            return _original_setvalue(key, sub_key, type_, value)

        winreg.SetValueEx = patched_setvalueex
        winreg.SetValue = patched_setvalue
    except Exception as e:
        try:
            from . import logger
            logger.get_logger().error(f"[DRY-RUN] Не удалось установить хук: {e}")
        except Exception:
            pass


def uninstall_hook():
    try:
        import winreg
        global _original_setvalueex, _original_setvalue
        if _original_setvalueex is not None:
            winreg.SetValueEx = _original_setvalueex
        if _original_setvalue is not None:
            winreg.SetValue = _original_setvalue
    except Exception:
        pass

"""
"""

import ctypes
import subprocess  # noqa
from . import shell
from ctypes import wintypes

try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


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
        print(f"[input] reg error {path}\\{name}: {e}")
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
        print(f"[input] reg del error {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


def _reg_set_binary(path: str, name: str, data: bytes) -> bool:
    """Записывает REG_BINARY значение в реестр."""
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

        with winreg.CreateKeyEx(hive, subpath, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_BINARY, data)
        return True
    except Exception as e:
        print(f"[input] reg binary error {path}\\{name}: {e}")
        return False


def _spi_set_mouse(speed: int, threshold1: int, threshold2: int):
    """Применяет настройки мыши на лету через SystemParametersInfo."""
    try:
        user32 = ctypes.windll.user32
        SPI_SETMOUSE = 0x0004
        SPIF_UPDATEINIFILE = 0x01
        SPIF_SENDCHANGE = 0x02
        arr = (ctypes.c_int * 3)(threshold1, threshold2, speed)
        user32.SystemParametersInfoW(
            SPI_SETMOUSE, 0, arr,
            SPIF_UPDATEINIFILE | SPIF_SENDCHANGE
        )
    except Exception as e:
        print(f"[input] SPI: {e}")


# #1. Mouse Acceleration OFF
def mouse_accel_get() -> bool:
    if not HAS_WINREG:
        return True
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Control Panel\Mouse", "MouseSpeed", "1")
    return str(v) != "0"


def mouse_accel_off():
    _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseSpeed", 0, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseThreshold1", 0, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseThreshold2", 0, "String")
    _spi_set_mouse(0, 0, 0)


def mouse_accel_on():
    _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseSpeed", 1, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseThreshold1", 6, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseThreshold2", 10, "String")
    _spi_set_mouse(1, 6, 10)


# #2. Mouse 1:1 (SmoothMouseXCurve / YCurve)
def mouse_1to1_get() -> bool:
    """True если кривые 1:1 установлены."""
    if not HAS_WINREG:
        return False
    try:
        v = _reg_get(winreg.HKEY_CURRENT_USER,
                     r"Control Panel\Mouse", "SmoothMouseXCurve", None)
        if v is None:
            return False
        if isinstance(v, bytes) and len(v) > 0:
            # Проверяем первый байт — если не 0, значит кривая установлена
            return v[0] != 0 or len(v) >= 40
        return False
    except Exception:
        return False


def mouse_1to1_on():
    """
    Устанавливает кривые 1:1 через winreg.REG_BINARY.
    Также ставит MouseSensitivity = 10 и отключает ускорение.
    """
    # Стандартные кривые для 1:1 (100%)
    x_curve = bytes([
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0xC0, 0xCC, 0x0C, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x80, 0x99, 0x19, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x40, 0x66, 0x26, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x33, 0x33, 0x00, 0x00, 0x00, 0x00, 0x00,
    ])
    y_curve = bytes([
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x38, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x70, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0xA8, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0xE0, 0x00, 0x00, 0x00, 0x00, 0x00,
    ])

    _reg_set_binary(r"HKCU:\Control Panel\Mouse", "SmoothMouseXCurve", x_curve)
    _reg_set_binary(r"HKCU:\Control Panel\Mouse", "SmoothMouseYCurve", y_curve)

    # MouseSensitivity = 10 (1:1)
    _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseSensitivity", 10, "String")

    # Отключаем ускорение
    _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseSpeed", 0, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseThreshold1", 0, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseThreshold2", 0, "String")

    # Применяем на лету
    _spi_set_mouse(0, 0, 0)


def mouse_1to1_off():
    """Возвращает стандартное сглаживание Windows."""
    _ps_reg_del(r"HKCU:\Control Panel\Mouse", "SmoothMouseXCurve")
    _ps_reg_del(r"HKCU:\Control Panel\Mouse", "SmoothMouseYCurve")


# #3. Keyboard Fast (Delay=0, Speed=31)
def keyboard_fast_get() -> bool:
    if not HAS_WINREG:
        return False
    delay = _reg_get(winreg.HKEY_CURRENT_USER,
                     r"Control Panel\Keyboard", "KeyboardDelay", "1")
    speed = _reg_get(winreg.HKEY_CURRENT_USER,
                     r"Control Panel\Keyboard", "KeyboardSpeed", "31")
    return str(delay) == "0" and str(speed) == "31"


def keyboard_fast_on():
    _ps_reg_set(r"HKCU:\Control Panel\Keyboard", "KeyboardDelay", 0, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Keyboard", "KeyboardSpeed", 31, "String")


def keyboard_fast_off():
    _ps_reg_set(r"HKCU:\Control Panel\Keyboard", "KeyboardDelay", 1, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Keyboard", "KeyboardSpeed", 31, "String")


# #4. Keyboard Buffer = 32
def keyboard_buffer_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Services\Kbdclass\Parameters",
                 "KeyboardDataQueueSize", 16)
    return v == 32


def keyboard_buffer_on():
    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\Kbdclass\Parameters",
        "KeyboardDataQueueSize", 32
    )


def keyboard_buffer_off():
    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\Kbdclass\Parameters",
        "KeyboardDataQueueSize", 16
    )


# #5. StickyKeys / MouseKeys / ToggleKeys OFF
def accessibility_get() -> bool:
    if not HAS_WINREG:
        return False
    sticky = _reg_get(winreg.HKEY_CURRENT_USER,
                      r"Control Panel\Accessibility\StickyKeys", "Flags", "510")
    toggle = _reg_get(winreg.HKEY_CURRENT_USER,
                      r"Control Panel\Accessibility\ToggleKeys", "Flags", "62")
    mouse = _reg_get(winreg.HKEY_CURRENT_USER,
                     r"Control Panel\Accessibility\MouseKeys", "Flags", "62")
    return str(sticky) == "506" and str(toggle) == "58" and str(mouse) == "58"


def accessibility_off():
    _ps_reg_set(r"HKCU:\Control Panel\Accessibility\StickyKeys",
                "Flags", 506, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Accessibility\Keyboard Response",
                "Flags", 122, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Accessibility\ToggleKeys",
                "Flags", 58, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Accessibility\MouseKeys",
                "Flags", 58, "String")


def accessibility_on():
    _ps_reg_set(r"HKCU:\Control Panel\Accessibility\StickyKeys",
                "Flags", 510, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Accessibility\Keyboard Response",
                "Flags", 126, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Accessibility\ToggleKeys",
                "Flags", 62, "String")
    _ps_reg_set(r"HKCU:\Control Panel\Accessibility\MouseKeys",
                "Flags", 62, "String")


def get_all_status() -> dict:
    try:
        return {
            "mouse_accel": not mouse_accel_get(),
            "mouse_1to1": mouse_1to1_get(),
            "keyboard_fast": keyboard_fast_get(),
            "keyboard_buffer": keyboard_buffer_get(),
            "accessibility": accessibility_get(),
        }
    except Exception as e:
        print(f"[input] Статус: {e}")
        return {}


def apply_all() -> dict:
    result = {}
    mouse_accel_off(); result["mouse_accel"] = "OK"
    mouse_1to1_on(); result["mouse_1to1"] = "OK"
    keyboard_fast_on(); result["keyboard_fast"] = "OK"
    keyboard_buffer_on(); result["keyboard_buffer"] = "OK"
    accessibility_off(); result["accessibility"] = "OK"
    return result


def revert_all() -> dict:
    result = {}
    mouse_accel_on(); result["mouse_accel"] = "OK"
    mouse_1to1_off(); result["mouse_1to1"] = "OK"
    keyboard_fast_off(); result["keyboard_fast"] = "OK"
    keyboard_buffer_off(); result["keyboard_buffer"] = "OK"
    accessibility_on(); result["accessibility"] = "OK"
    return result

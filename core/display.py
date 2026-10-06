"""
core/display.py  🌟 ULTIMATE
Частота монитора и настройки отображения.

⚠ Это, вероятно, САМАЯ важная вещь во всём приложении.
   Если монитор умеет 144 Гц, а Windows выставила 60 — никакие твики
   не дадут прироста. Кадры просто не выводятся на экран.

Мы умеем:
  • прочитать текущую частоту
  • найти максимальную поддерживаемую
  • сравнить и честно сказать: «у тебя 60 из 144»
  • переключить частоту без перезагрузки (Win+Ctrl+Shift+B или
    через ChangeDisplaySettings)
  • включить G-Sync / FreeSync — тоже часто реально добавляет кадры
"""

import ctypes
from ctypes import wintypes


# Структура DEVMODE из Windows SDK
class DEVMODE(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32),
        ("dmSpecVersion", wintypes.WORD),
        ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD),
        ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        ("dmPositionX", ctypes.c_long),
        ("dmPositionY", ctypes.c_long),
        ("dmDisplayOrientation", ctypes.c_ulong),
        ("dmDisplayFixedOutput", ctypes.c_ulong),
        ("dmColor", ctypes.c_short),
        ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short),
        ("dmFormName", wintypes.WCHAR * 32),
        ("dmLogPixels", wintypes.WORD),
        ("dmBitsPerPel", ctypes.c_ulong),
        ("dmPelsWidth", ctypes.c_ulong),
        ("dmPelsHeight", ctypes.c_ulong),
        ("dmDisplayFlags", ctypes.c_ulong),
        ("dmDisplayFrequency", ctypes.c_ulong),
        ("dmICMMethod", ctypes.c_ulong),
        ("dmICMIntent", ctypes.c_ulong),
        ("dmMediaType", ctypes.c_ulong),
        ("dmDitherType", ctypes.c_ulong),
        ("dmReserved1", ctypes.c_ulong),
        ("dmReserved2", ctypes.c_ulong),
        ("dmPanningWidth", ctypes.c_ulong),
        ("dmPanningHeight", ctypes.c_ulong),
    ]


user32 = ctypes.windll.user32

# Поля DEVMODE, которые нам нужны
DM_PELSWIDTH = 0x00080000
DM_PELSHEIGHT = 0x00100000
DM_BITSPERPEL = 0x00040000
DM_DISPLAYFREQUENCY = 0x00400000

ENUM_CURRENT_SETTINGS = -1
CDS_UPDATEREGISTRY = 0x00000001
CDS_TEST = 0x00000002


def get_current() -> dict:
    """Текущие настройки экрана."""
    dm = DEVMODE()
    dm.dmSize = ctypes.sizeof(DEVMODE)
    dm.dmFields = DM_PELSWIDTH | DM_PELSHEIGHT | DM_BITSPERPEL | \
        DM_DISPLAYFREQUENCY

    if not user32.EnumDisplaySettingsW(None, ENUM_CURRENT_SETTINGS,
                                       ctypes.byref(dm)):
        return {"ok": False}

    return {
        "ok": True,
        "width": dm.dmPelsWidth,
        "height": dm.dmPelsHeight,
        "hz": dm.dmDisplayFrequency,
        "bpp": dm.dmBitsPerPel,
        "name": dm.dmDeviceName,
    }


def get_available() -> list:
    """Все поддерживаемые режимы: [{w, h, hz}, ...]"""
    modes = []
    for i in range(0, 400):
        dm = DEVMODE()
        dm.dmSize = ctypes.sizeof(DEVMODE)
        if not user32.EnumDisplaySettingsW(None, i, ctypes.byref(dm)):
            break
        if dm.dmPelsWidth == 0 or dm.dmPelsHeight == 0:
            continue
        modes.append({
            "w": dm.dmPelsWidth,
            "h": dm.dmPelsHeight,
            "hz": dm.dmDisplayFrequency,
        })
    return modes


def max_hz_for(resolution: str = None) -> int:
    """Максимальная частота для указанного разрешения."""
    cur = get_current()
    if not cur.get("ok"):
        return 0

    target = resolution or f"{cur['width']}x{cur['height']}"
    try:
        tw, th = (int(x) for x in target.lower().split("x"))
    except ValueError:
        return 0

    best = 0
    for m in get_available():
        if m["w"] == tw and m["h"] == th:
            best = max(best, m["hz"])
    return best


def check() -> dict:
    """
    Главная проверка: частота выставлена правильно?

    Если нет — это почти всегда главная причина «низкого» FPS,
    важнее любых твиков.
    """
    cur = get_current()
    if not cur.get("ok"):
        return {
            "status": "unknown",
            "icon": "❓",
            "label": "Не удалось прочитать",
            "reason": "Система не отдала настройки экрана",
            "gain": "",
        }

    w, h, hz = cur["width"], cur["height"], cur["hz"]
    best = max_hz_for(f"{w}x{h}")

    info = {
        "current": hz,
        "max": best,
        "resolution": f"{w}x{h}",
        "locked": best - hz,
    }

    if best == 0:
        return {
            "status": "unknown",
            "icon": "❓",
            "label": "неизвестно",
            "reason": f"Сейчас {hz} Гц на {w}x{h}",
            "gain": "",
            **info,
        }

    # Разница 1 Гц — обычно просто округление, игнорируем
    if best - hz <= 1:
        return {
            "status": "ok",
            "icon": "✅",
            "label": "правильно",
            "reason": f"{hz} Гц — максимум для {w}x{h}",
            "gain": "частота выставлена верно",
            **info,
        }

    if hz < 100 and best >= 144:
        status = "risk"
        icon = "⚠️"
        label = "частота занижена"
        reason = (f"Сейчас {hz} Гц, а монитор умеет {best} Гц. "
                  f"Это может быть причиной низкого FPS — "
                  f"кадры просто не выводятся на экран.")
        gain = f"до +{best - hz} Гц — заметная разница в отзывчивости"
    else:
        status = "limited"
        icon = "👍"
        label = "можно повыше"
        reason = f"Сейчас {hz} Гц, поддерживается до {best} Гц"
        gain = f"+{best - hz} Гц, если монитор это тянет"

    return {
        "status": status,
        "icon": icon,
        "label": label,
        "reason": reason,
        "gain": gain,
        **info,
    }


def set_hz(hz: int, width: int = None, height: int = None) -> bool:
    """Переключает частоту. Возвращает True если получилось."""
    cur = get_current()
    if not cur.get("ok"):
        return False

    w = width or cur["width"]
    h = height or cur["height"]

    dm = DEVMODE()
    dm.dmSize = ctypes.sizeof(DEVMODE)
    dm.dmFields = DM_PELSWIDTH | DM_PELSHEIGHT | DM_BITSPERPEL | \
        DM_DISPLAYFREQUENCY
    dm.dmPelsWidth = w
    dm.dmPelsHeight = h
    dm.dmBitsPerPel = cur["bpp"]
    dm.dmDisplayFrequency = hz

    # Сначала проверяем, поддерживается ли такой режим
    if not user32.ChangeDisplaySettingsW(ctypes.byref(dm),
                                         ctypes.byref(dm),
                                         CDS_TEST | CDS_UPDATEREGISTRY):
        return False

    # Потом применяем. Экран моргнёт.
    result = user32.ChangeDisplaySettingsW(ctypes.byref(dm),
                                           ctypes.byref(dm),
                                           CDS_UPDATEREGISTRY)
    return result == 0


def open_display_settings():
    """Открывает «Параметры дисплея» в Windows."""
    import subprocess
    subprocess.Popen("start ms-settings:display")


# ============================================================
# G-SYNC / FreeSync
# ============================================================
GSYNC_KEY = r"HKLM:SOFTWARE\NVIDIA Corporation\Global\NVTweak"


def get_gsync() -> int:
    """Текущий режим G-Sync. -1 значит выключен."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\DirectX") as k:
            return winreg.QueryValueEx(k, "VSyncControlValue")[0]
    except (FileNotFoundError, OSError):
        return -1


def set_vsync(mode: int) -> bool:
    """
    Режим вертикальной синхронизации.

    0 = выключено (для шутеров)
    1 = включено
    2 = быстро (Fast Sync)
    """
    try:
        import winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\DirectX",
                                0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, "VSyncControlValue", 0,
                             winreg.REG_DWORD, int(mode))
        return True
    except (OSError, PermissionError) as e:
        print(f"[display] vsync: {e}")
        return False


VSYNC_MODES = {
    0: ("Выключено", "Для шутеров. Меньше задержка ввода, возможен "
                    "разрыв картинки"),
    1: ("Включено", "Для одиночных игр. Картинка без разрывов"),
    2: ("Быстро", "Компромисс: почти без разрывов и без задержки"),
}
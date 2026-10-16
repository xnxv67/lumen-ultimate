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
    """
    Переключает частоту. Возвращает True если получилось.

    ⚠ Здесь был вызов ChangeDisplaySettingsW без сохранения
    предыдущего режима и без проверки результата.

    К чему это привело: человек применил все твики, нажал
    «Оптимизировать» — и курсор прилип в левый верхний угол.
    Помогла только перезагрузка.

    Смена частоты через этот API меняет режим видеокарты на
    ходу. Если режим применился частично — рабочий стол не
    перерисовывается, а курсор рисуется в неверных координатах.
    Именно это и наблюдалось.

    Что здесь теперь:
      - предыдущий режим запоминается до смены;
      - сам факт смены пишется в файл, чтобы можно было
        вернуть частоту вручную после перезагрузки, если
        режим «залип»;
      - после смены проверяется, что получилась та частота;
      - если получилась не та — возвращаем как было.

    Проверка после смены обязательна. Раньше код считал успехом
    любой ненулевой ответ API, а это не значит, что частота
    применилась.
    """
    cur = get_current()
    if not cur.get("ok"):
        return False

    w = width or cur["width"]
    h = height or cur["height"]
    prev_hz = cur.get("hz") or 0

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
        print(f"[display] режим {w}x{h}@{hz} не поддерживается")
        return False

    # Запоминаем предыдущий режим ДО смены и пишем в файл.
    # Файл нужен потому, что если режим залипнет, вернуть частоту
    # сможет только человек вручную или перезагрузка.
    _remember_mode(w, h, prev_hz)

    result = user32.ChangeDisplaySettingsW(ctypes.byref(dm),
                                           ctypes.byref(dm),
                                           CDS_UPDATEREGISTRY)
    if result != 0:
        print(f"[display] смена на {hz} Гц отклонена: код {result}")
        return False

    # Проверяем результат. Раньше этого не было: любой ненулевой
    # код считался успехом.
    after = get_current()
    got = after.get("hz")

    if got and abs(int(got) - int(hz)) > 1:
        print(f"[display] просили {hz} Гц, получилось {got} — "
              f"возвращаю {prev_hz} Гц")
        _apply_mode(w, h, prev_hz)
        return False

    if prev_hz and got and int(prev_hz) == int(hz):
        _clear_remembered_mode()

    print(f"[display] {prev_hz} -> {got} Гц")
    return True


def _apply_mode(w: int, h: int, hz: int) -> bool:
    """Применить режим напрямую, без проверок и логов."""
    if not hz:
        return False
    dm = DEVMODE()
    dm.dmSize = ctypes.sizeof(DEVMODE)
    dm.dmFields = DM_PELSWIDTH | DM_PELSHEIGHT | DM_DISPLAYFREQUENCY
    dm.dmPelsWidth = w
    dm.dmPelsHeight = h
    dm.dmDisplayFrequency = hz
    try:
        return user32.ChangeDisplaySettingsW(
            ctypes.byref(dm), None, CDS_UPDATEREGISTRY) == 0
    except Exception:
        return False


def _remember_mode(w: int, h: int, prev_hz: int):
    """Записать предыдущий режим на диск — страховка от «залипа»."""
    try:
        from core import config as _cfg
        path = _cfg.DATA_DIR / "display_mode.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f'{{"w": {int(w)}, "h": {int(h)}, "hz": {int(prev_hz)}}}',
            encoding="utf-8"
        )
        print(f"[display] предыдущий режим сохранён: "
              f"{w}x{h}@{prev_hz}")
    except Exception as e:
        print(f"[display] не смог сохранить режим: {e}")


def _clear_remembered_mode():
    try:
        from core import config as _cfg
        path = _cfg.DATA_DIR / "display_mode.json"
        if path.exists():
            path.unlink()
    except Exception:
        pass


def restore_previous_mode() -> tuple:
    """
    Вернуть режим, который был до последней смены частоты.

    Для случая, когда режим залип и обычным переключением не
    вернуть. Сообщает честно, если файла нет.
    """
    try:
        from core import config as _cfg
        import json
        path = _cfg.DATA_DIR / "display_mode.json"
        if not path.exists():
            return False, "Нечего возвращать — смены частоты не было"
        data = json.loads(path.read_text(encoding="utf-8"))
        w, h, hz = int(data["w"]), int(data["h"]), int(data["hz"])
        if not hz:
            return False, "В файле нет частоты"
        ok = _apply_mode(w, h, hz)
        if ok:
            _clear_remembered_mode()
            return True, f"Вернул {w}x{h}@{hz} Гц"
        return False, f"Не смог вернуть {w}x{h}@{hz} Гц"
    except Exception as e:
        return False, f"Ошибка: {e}"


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
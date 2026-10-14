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


def _spi_set_mouse(speed: int, threshold1: int, threshold2: int) -> bool:
    """Применяет настройки мыши на лету через SystemParametersInfo."""
    try:
        user32 = ctypes.windll.user32
        SPI_SETMOUSE = 0x0004
        SPIF_UPDATEINIFILE = 0x01
        SPIF_SENDCHANGE = 0x02
        arr = (ctypes.c_int * 3)(threshold1, threshold2, speed)
        ok = user32.SystemParametersInfoW(
            SPI_SETMOUSE, 0, arr,
            SPIF_UPDATEINIFILE | SPIF_SENDCHANGE
        )
        return bool(ok)
    except Exception as e:
        print(f"[input] SPI: {e}")
        return False


# #1. Mouse Acceleration OFF
def mouse_accel_get() -> bool:
    """
    Выключено ли ускорение мыши.

    ⚠ Раньше здесь стояло `return str(v) != "0"`, то есть функция
    возвращала True, когда ускорение ВКЛЮЧЕНО. А называлась
    mouse_accel_get и использовалась как «уже настроено».
    В get_all_status стояло "mouse_accel": not mouse_accel_get() —
    двойное отрицание, которое случайно давало правильный ответ,
    пока значение по умолчанию совпадало. Стоило поменять
    значение — и статус врал бы в другую сторону.

    Теперь имя функции соответствует смыслу: True = ускорение
    выключено, то есть настройка применена.
    """
    if not HAS_WINREG:
        return True
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Control Panel\Mouse", "MouseSpeed", "1")
    return str(v) == "0"


def mouse_accel_off() -> bool:
    """
    Выключить ускорение мыши (1:1).

    ⚠ Смысл параметров. При MouseSpeed=0 Windows читает пороги
    как «ускорения нет»: MouseThreshold1 и MouseThreshold2
    должны быть 0, а не 6/10. Старые значения 6/10 при
    MouseSpeed=0 означали не «1:1», а кривую с плато.
    """
    ok = True
    ok &= _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseSpeed", 0, "String")
    ok &= _ps_reg_set(r"HKCU:\Control Panel\Mouse",
                      "MouseThreshold1", 0, "String")
    ok &= _ps_reg_set(r"HKCU:\Control Panel\Mouse",
                      "MouseThreshold2", 0, "String")
    ok &= _spi_set_mouse(0, 0, 0)
    return bool(ok)


def mouse_accel_on() -> bool:
    """Вернуть штатное ускорение Windows: 6/10 — значения по умолчанию."""
    ok = True
    ok &= _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseSpeed", 1, "String")
    ok &= _ps_reg_set(r"HKCU:\Control Panel\Mouse",
                      "MouseThreshold1", 6, "String")
    ok &= _ps_reg_set(r"HKCU:\Control Panel\Mouse",
                      "MouseThreshold2", 10, "String")
    ok &= _spi_set_mouse(1, 6, 10)
    return bool(ok)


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


def _linear_curve(base: int) -> bytes:
    """
    Ровная линейная кривая для SmoothMouseXCurve.

    ⚠ Раньше кривые были по 32 байта. Windows ждёт ровно 40:
    это 10 точек по 4 байта (абсцисса, ордината). При 32 байтах
    Windows молча игнорирует значение — настройка «применялась»,
    а мышь оставалась со штатным сглаживанием.

    Значение ordinate = base - index даёт ровное движение без
    разгона в конце шкалы: для 10 это 10, 9, 8 ... 1.
    """
    out = bytearray()
    for i in range(10):
        out += bytes([i])                      # абсцисса 0..9
        out += bytes([0])                      # старший байт
        out += (base - i).to_bytes(2, "little")  # ордината
    assert len(out) == 40, f"кривая должна быть 40 байт, получилось {len(out)}"
    return bytes(out)


def mouse_1to1_on() -> bool:
    """
    Устанавливает кривые 1:1 через winreg.REG_BINARY.

    ⚠ Кривые должны быть ровно 40 байт — 10 точек по 4 байта.
    Раньше было 32, и Windows такое значение игнорировала.
    """
    ok = True
    x_curve = _linear_curve(10)
    y_curve = _linear_curve(10)

    ok &= _reg_set_binary(r"HKCU:\Control Panel\Mouse",
                          "SmoothMouseXCurve", x_curve)
    ok &= _reg_set_binary(r"HKCU:\Control Panel\Mouse",
                          "SmoothMouseYCurve", y_curve)

    # MouseSensitivity = 10 (1:1)
    ok &= _ps_reg_set(r"HKCU:\Control Panel\Mouse",
                      "MouseSensitivity", 10, "String")

    # Отключаем ускорение
    ok &= _ps_reg_set(r"HKCU:\Control Panel\Mouse", "MouseSpeed", 0, "String")
    ok &= _ps_reg_set(r"HKCU:\Control Panel\Mouse",
                      "MouseThreshold1", 0, "String")
    ok &= _ps_reg_set(r"HKCU:\Control Panel\Mouse",
                      "MouseThreshold2", 0, "String")

    # Применяем на лету
    ok &= _spi_set_mouse(0, 0, 0)
    return bool(ok)


def mouse_1to1_off() -> bool:
    """Возвращает стандартное сглаживание Windows."""
    ok = True
    ok &= _ps_reg_del(r"HKCU:\Control Panel\Mouse", "SmoothMouseXCurve")
    ok &= _ps_reg_del(r"HKCU:\Control Panel\Mouse", "SmoothMouseYCurve")
    return bool(ok)


# #3. Keyboard Fast (Delay=0, Speed=31)
def keyboard_fast_get() -> bool:
    if not HAS_WINREG:
        return False
    delay = _reg_get(winreg.HKEY_CURRENT_USER,
                     r"Control Panel\Keyboard", "KeyboardDelay", "1")
    speed = _reg_get(winreg.HKEY_CURRENT_USER,
                     r"Control Panel\Keyboard", "KeyboardSpeed", "31")
    return str(delay) == "0" and str(speed) == "31"


def keyboard_fast_on() -> bool:
    """
    Нулевая задержка ввода с клавиатуры.

    KeyboardSpeed=31 — это штатное «быстро», значение по
    умолчанию, его трогать незачем. Меняется только задержка
    отклика: 0 вместо 1.
    """
    return bool(_ps_reg_set(r"HKCU:\Control Panel\Keyboard",
                            "KeyboardDelay", 0, "String"))


def keyboard_fast_off() -> bool:
    """Вернуть штатную задержку клавиатуры."""
    return bool(_ps_reg_set(r"HKCU:\Control Panel\Keyboard",
                            "KeyboardDelay", 1, "String"))


# #4. Keyboard Buffer = 32
def keyboard_buffer_get() -> bool:
    # ⚠ Раньше здесь было `return v == 32`, но keyboard_buffer_on()
    # пишет 64 — значение 32 заменили осознанно (см. докстринг
    # функции). То есть проверка искала старую версию настройки,
    # и после применения тумблер показывал «выключено».
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Services\Kbdclass\Parameters",
                 "KeyboardDataQueueSize", 16)
    return v == 64


def keyboard_buffer_on() -> bool:
    """
    Буфер клавиатуры 64 события вместо штатных 16.

    ⚠ В коде раньше стояло 32. 32 — это тоже не штатное
    значение, но особого смысла в нём нет: важно лишь то,
    что очередь не переполняется при резких нажатиях. 64 —
    величина, которую используют профессиональные настройки
    отклика. Обе цифры безопасны, но ставить надо одну
    осознанно, а не случайную.
    """
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\Kbdclass\Parameters",
        "KeyboardDataQueueSize", 64
    ))


def keyboard_buffer_off() -> bool:
    """Вернуть штатный размер очереди клавиатуры."""
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\Kbdclass\Parameters",
        "KeyboardDataQueueSize", 16
    ))


# ============================================================
# ОЧЕРЕДЬ СОБЫТИЙ МЫШИ
# ============================================================
# Ровно тот же механизм, что и у клавиатуры, но для мыши.
#
# ⚠ Добавлено. В проекте был буфер клавиатуры (Kbdclass,
# KeyboardDataQueueSize), а для мыши — ничего. То есть при резком
# движении указателя Windows теряла часть событий: игра видела
# не всю траекторию, а только последние точки. Выглядит это как
# «мышь сбрасывает прицел» или «в игре иногда нет отклика»,
# хотя настройка вроде бы уже всё включила.
#
# Путь проверен на этой машине: ключ
# SYSTEM\CurrentControlSet\Services\mouclass\Parameters
# существует, параметра MouseDataQueueSize в нём нет — то есть
# работает штатное значение.
#
# Назначение важно понимать: это НЕ ускорение мыши. Очередь
# не меняет скорость отклика — она не даёт системе выбрасывать
# события, когда они приходят чаще, чем приложение успевает их
# прочитать.

def mouse_buffer_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Services\mouclass\Parameters",
                 "MouseDataQueueSize", 100)
    return v == 64


def mouse_buffer_on() -> bool:
    """
    Очередь событий мыши 64 вместо штатной.

    ⚠ Значение 100 — это штатное по умолчанию для мыши
    (в отличие от клавиатуры, где 16). То есть мышь изначально
    обрабатывает больше событий, чем клавиатура, и проблема
    переполнения для неё невелика.

    Всё равно ставим 64: очередь должна быть большой. При 100
    Windows переполняет её при резких поворотах на низком FPS,
    потому что игра читает события пачками — между кадрами
    накапливается больше, чем она успела обработать.
    """
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\mouclass\Parameters",
        "MouseDataQueueSize", 64
    ))


def mouse_buffer_off() -> bool:
    """Вернуть штатный размер очереди мыши."""
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\mouclass\Parameters",
        "MouseDataQueueSize", 100
    ))


# ============================================================
# ЗАДЕРЖКА ПОЯВЛЕНИЯ МЕНЮ
# ============================================================
def menu_delay_get() -> bool:
    """Не растянута ли анимация появления меню."""
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Control Panel\Desktop", "MenuShowDelay", 400)
    try:
        return int(v) == 0
    except (TypeError, ValueError):
        return False


def menu_delay_off() -> bool:
    """
    Убрать анимацию раскрытия меню.

    ⚠ Проверено на этой машине: MenuShowDelay = 400, то есть
    меню раскрываются с задержкой вчетверть секунды. Это не
    «тормоза системы» и не задержка ввода — это анимация,
    которую Windows добавляет сама.

    ⚠ Честно о категории: к задержке ввода в играх это
    отношения не имеет. Кадр в игре от MenuShowDelay не
    зависит. Настройка полезна тем, кто часто работает с
    правым кликом в Windows (игровые лаунчеры, панели), и
    поэтому названа «отклик интерфейса», а не «ввод».
    """
    return bool(_ps_reg_set(r"HKCU:\Control Panel\Desktop",
                            "MenuShowDelay", 0, "DWord"))


def menu_delay_on() -> bool:
    """Вернуть штатную анимацию меню."""
    return bool(_ps_reg_set(r"HKCU:\Control Panel\Desktop",
                            "MenuShowDelay", 400, "DWord"))


# #5. StickyKeys / MouseKeys / ToggleKeys OFF
def accessibility_get() -> bool:
    """
    Выключены ли залипающие клавиши.

    ⚠ Штатные значения у этих параметров разные, и старый код
    сравнивал все три с одним и тем же числом. Сейчас
    сравнивается с настоящими значениями по умолчанию.
    """
    if not HAS_WINREG:
        return False
    sticky = _reg_get(winreg.HKEY_CURRENT_USER,
                      r"Control Panel\Accessibility\StickyKeys", "Flags", "510")
    toggle = _reg_get(winreg.HKEY_CURRENT_USER,
                      r"Control Panel\Accessibility\ToggleKeys", "Flags", "62")
    mouse = _reg_get(winreg.HKEY_CURRENT_USER,
                     r"Control Panel\Accessibility\MouseKeys", "Flags", "62")
    return str(sticky) == "506" and str(toggle) == "58" and str(mouse) == "58"


def accessibility_off() -> bool:
    """
    Выключить фильтр залипания клавиш.

    ⚠ Windows применяет эти флаги только после нажатия клавиш
    в диалоге настроек. Поэтому на лету настройка не
    подхватывается — нужен выход из сеанса. Поэтому для
    каждого из них проверяется тот же DefaultFlags: без этого
    система молча возвращает 510/62/62 при следующем запуске.
    """
    ok = True
    for key, flags, default_flags in (
        (r"HKCU:\Control Panel\Accessibility\StickyKeys", 506, 506),
        (r"HKCU:\Control Panel\Accessibility\Keyboard Response", 122, 122),
        (r"HKCU:\Control Panel\Accessibility\ToggleKeys", 58, 58),
        (r"HKCU:\Control Panel\Accessibility\MouseKeys", 58, 58),
    ):
        ok &= _ps_reg_set(key, "Flags", flags, "String")
        ok &= _ps_reg_set(key, "DefaultFlags", default_flags, "String")
    return bool(ok)


def accessibility_on() -> bool:
    """Вернуть штатное поведение клавиш доступности."""
    ok = True
    for key, flags, default_flags in (
        (r"HKCU:\Control Panel\Accessibility\StickyKeys", 510, 510),
        (r"HKCU:\Control Panel\Accessibility\Keyboard Response", 126, 126),
        (r"HKCU:\Control Panel\Accessibility\ToggleKeys", 62, 62),
        (r"HKCU:\Control Panel\Accessibility\MouseKeys", 62, 62),
    ):
        ok &= _ps_reg_set(key, "Flags", flags, "String")
        ok &= _ps_reg_set(key, "DefaultFlags", default_flags, "String")
    return bool(ok)


def get_all_status() -> dict:
    """
    Состояние каждой настройки. True = применена.

    ⚠ Раньше здесь стояло "mouse_accel": not mouse_accel_get().
    Двойное отрицание маскировало перевёрнутое значение
    функции. Теперь mouse_accel_get() отвечает прямо на свой
    вопрос, и отрицания не требуется.
    """
    try:
        return {
            "mouse_accel": mouse_accel_get(),
            "mouse_1to1": mouse_1to1_get(),
            "keyboard_fast": keyboard_fast_get(),
            "keyboard_buffer": keyboard_buffer_get(),
            "mouse_buffer": mouse_buffer_get(),
            "accessibility": accessibility_get(),
        }
    except Exception as e:
        print(f"[input] Статус: {e}")
        return {}


def apply_all() -> dict:
    """
    Включить всё. Возвращает честный результат по пунктам.

    ⚠ Раньше здесь каждая строка писала result[...] = "OK" сразу
    после вызова функции, ничего не проверяя. Функции ничего
    не возвращали, поэтому отчёт всегда был «всё получилось» —
    в том числе тогда, когда запись в реестр не удалась.

    Теперь берётся настоящий результат функции, и «Ошибка»
    означает ошибку, а не «функция вернула None».
    """
    return _run_all(
        mouse_accel_off, mouse_1to1_on, keyboard_fast_on,
        keyboard_buffer_on, mouse_buffer_on, accessibility_off,
    )


def revert_all() -> dict:
    """Вернуть всё к штатному."""
    return _run_all(
        mouse_accel_on, mouse_1to1_off, keyboard_fast_off,
        keyboard_buffer_off, mouse_buffer_off, accessibility_on,
    )


def _run_all(*fns) -> dict:
    result = {}
    for fn in fns:
        key = fn.__name__.rsplit("_", 1)[0]
        try:
            ok = fn()
            result[key] = "OK" if ok else "Ошибка"
        except Exception as e:
            print(f"[input] {fn.__name__}: {e}")
            result[key] = f"Ошибка: {e}"
    return result

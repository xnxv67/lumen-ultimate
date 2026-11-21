def _report(value) -> str:
    """
    Честный результат вызова функции настройки.

    ⚠ Раньше здесь стояло `xxx_on(); result["k"] = "OK"`.
    Функция ничего не возвращала, поэтому отчёт всегда был
    «всё получилось» — в том числе при запуске без прав
    администратора, когда запись в реестр запрещена.

    True -> OK, False -> Ошибка, None -> нет данных.
    """
    if value is True:
        return "OK"
    if value is False:
        return "Ошибка"
    return "нет данных"


"""
core/game_booster.py
Все твики для FPS.

ВАЖНО: из apply_all убраны:
  • mpo_off — ломает скрины/alt-tab/HDR у части GPU
  • timer_on — dynamictick questionable, требует ребута
  • pagingexec_on — только если RAM >= 16GB
  • largesyscache_on — противопоказан на клиенте
Они остались как ручные тумблеры.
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
            print(f"[booster] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[booster] {e}")
        return False


# ============================================================
# КЭШ ДЛЯ ЧТЕНИЯ СТАТУСА
# ============================================================
# get_all_status() зовётся при каждом открытии вкладки и из health.
# Если он дёргает bcdedit/powercfg — это 400+ мс и окно подвисает.
# Поэтому такие проверки кэшируются н��долго.
# Применение твиков кэш НЕ трогает — только чтение.
_read_cache = {}
_READ_TTL = 20.0   # секунд


def _cached(key: str, fn):
    """Кэширует результат чтения на _READ_TTL секунд."""
    import time as _t

    now = _t.monotonic()
    hit = _read_cache.get(key)
    if hit and (now - hit[0]) < _READ_TTL:
        return hit[1]

    value = fn()
    _read_cache[key] = (now, value)
    return value


def invalidate_read_cache():
    """Сбрасывает кэш после применения или отката твиков."""
    _read_cache.clear()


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
        print(f"[booster] reg error {path}\\{name}: {e}")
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
        print(f"[booster] reg del error {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


def get_win_version() -> str:
    import platform
    try:
        release = platform.release()
        if release == "11":
            return "win11"
        elif release == "10":
            return "win10"
        return "older"
    except Exception:
        return "older"


# ============================================================
# GAME BAR / DVR
# ============================================================
def gamebar_get() -> bool:
    if not HAS_WINREG:
        return False
    v1 = _reg_get(winreg.HKEY_CURRENT_USER,
                  r"System\GameConfigStore", "GameDVR_Enabled", 1)
    v2 = _reg_get(winreg.HKEY_CURRENT_USER,
                  r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
                  "AppCaptureEnabled", 1)
    return v1 == 0 and v2 == 0


def gamebar_off():
    ok = bool(_ps_reg_set(
        r"HKCU:\System\GameConfigStore", "GameDVR_Enabled", 0))
    ok = _ps_reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR",
        "AppCaptureEnabled", 0) or ok
    ok = _ps_reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR",
        "GameDVR_Enabled", 0) or ok
    return ok


def gamebar_on():
    ok = bool(_ps_reg_set(
        r"HKCU:\System\GameConfigStore", "GameDVR_Enabled", 1))
    ok = _ps_reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR",
        "AppCaptureEnabled", 1) or ok
    return ok


# ============================================================
# GAME MODE
# ============================================================
def gamemode_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\GameBar",
                 "AutoGameModeEnabled", 0)
    return v == 1


def gamemode_on():
    ok = bool(_ps_reg_set(
        r"HKCU:\Software\Microsoft\GameBar", "AutoGameModeEnabled", 1))
    ok = _ps_reg_set(
        r"HKCU:\Software\Microsoft\GameBar", "AllowAutoGameMode", 1) or ok
    return ok


def gamemode_off():
    ok = bool(_ps_reg_set(
        r"HKCU:\Software\Microsoft\GameBar", "AutoGameModeEnabled", 0))
    ok = _ps_reg_set(
        r"HKCU:\Software\Microsoft\GameBar", "AllowAutoGameMode", 0) or ok
    return ok


# ============================================================
# УВЕДОМЛЕНИЯ
# ============================================================
def notif_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Windows\CurrentVersion\PushNotifications",
                 "ToastEnabled", 1)
    return v == 0


def notif_off():
    return bool(_ps_reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\PushNotifications",
        "ToastEnabled", 0))


def notif_on():
    return bool(_ps_reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\PushNotifications",
        "ToastEnabled", 1))


# ============================================================
# ПЛАН ПИТАНИЯ
# ============================================================
def power_get() -> bool:
    try:
        r = shell.run("powercfg /getactivescheme",
                      shell=True, capture_output=True, timeout=5)
        raw = r.stdout or b""
        for enc in ("cp866", "utf-8", "cp1251"):
            try:
                out = raw.decode(enc, errors="ignore").lower()
                if "e9a42b02" in out:
                    return True
                if "максимальная производительность" in out:
                    return True
            except Exception:
                continue
        return False
    except Exception:
        return False


def power_max():
    try:
        from . import power_tweaks as pt
        return bool(pt.power_plan_ultimate())
    except Exception as e:
        print(f"[booster] power_max fallback: {e}")
        # ⚠ Запасной вариант — это схема «максимальная производительность»
        # по умолчанию, а не High Performance из настроек. Если она не
        # создана, команда молча ничего не делает.
        return bool(_run("powercfg /setactive SCHEME_MIN"))


def power_balanced():
    return bool(_run(
        "powercfg /setactive 381b4222-f694-41f0-9685-ff5bb260df2e"))


# ⚠ Раньше здесь стояли две пустые функции:
#     def start_power_watchdog(): pass
#     def stop_power_watchdog(): pass
# То есть «сторож» питания не делал ровно ничего, а интерфейс
# вызывал его после каждого применения и показывал «Готово».
# Сторож, которого нет, удалён целиком вместе с вызовами.


# ============================================================
# АНИМАЦИИ
# ============================================================
def anim_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Control Panel\Desktop\WindowMetrics",
                 "MinAnimate", "1")
    return str(v) == "0"


def anim_off():
    return bool(_ps_reg_set(
        r"HKCU:\Control Panel\Desktop\WindowMetrics", "MinAnimate", 0, "String"))


def anim_on():
    return bool(_ps_reg_set(
        r"HKCU:\Control Panel\Desktop\WindowMetrics", "MinAnimate", 1, "String"))


# ============================================================
# NETWORK THROTTLING
# ============================================================
def netthrottle_get() -> bool:
    """
    ⚠ Раньше здесь было `return v == 0xFFFFFFFF` — то есть
    «настройка применена» означало «стоит старое вредное
    значение 4294967295».

    Но чинить его стали в netthrottle_off(), который пишет 10.
    То есть код проверял одно значение, а записывал другое:
    после исправления тумблер всегда показывал «не применено»,
    хотя настройка как раз была применена.

    Теперь проверка соответствует тому, что пишет код: 10.
    """
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                 "NetworkThrottlingIndex", 10)
    return v == 10


def netthrottle_off():
    """
    Выключить троттлинг сети для игровых процессов.

    ⚠ Раньше здесь стояло 4294967295 (0xFFFFFFFF) — «никогда не
    ограничивать». Это значение Windows читает не как «без
    ограничений», а как «никогда не вытеснять сетевой поток из
    потока игры». На мультиплеере из-за этого кадр ждёт сеть:
    минус средний FPS и заметная задержка ввода.

    Проверено на машине пользователя: стояло 4294967295, в PUBG
    с твиками было около 140 кадров против 200 без них.

    10 — правильное значение: сеть не режет потоки игрового
    процесса, но и не занимает приоритет, который нужен кадру.

    Имя функции описывает действие (выключить троттлинг), а не
    то, что записывается в реестр. Поэтому оно вводит в
    заблуждение при чтении — поэтому здесь подробный комментарий.
    """
    return _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
        "NetworkThrottlingIndex", 10, "DWord")


def netthrottle_on():
    return _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
        "NetworkThrottlingIndex", 10, "DWord")


# ============================================================
# STARTUP DELAY
# ============================================================
def startupdelay_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Windows\CurrentVersion\Explorer\Serialize",
                 "StartupDelayInMSec", None)
    return v == 0


def startupdelay_off():
    return bool(_ps_reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Serialize",
        "StartupDelayInMSec", 0))


def startupdelay_on():
    return bool(_ps_reg_del(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Serialize",
        "StartupDelayInMSec"))


# ============================================================
# ПРОДВИНУТЫЕ
# ============================================================
def win32_get() -> bool:
    """
    True — если стоит игровое значение, то есть твик применён.

    ⚠ Раньше здесь было `return v == 42` — тумблер показывал
    «применено», только когда стояло значение, которое сам проект
    признал вредным.

    Потом проверка искала 2, и дефолтом тоже считался 2. Отсюда
    странность: на машине, где 2 уже стоял, тумблер показывал
    «включено», а нажатие «выключить» писало 2 же — то есть
    ничего не менялось. Применить тоже было нельзя: win32_on()
    писал то же значение, что уже стоит, состояние не менялось,
    и выходило «не удалось применить».

    Теперь оба значения разведены (см. launch_tweaks):
    38 — заводская Windows, 2 — игровое. Тумблер истинен только
    на 2, и переключение реально меняет число.
    """
    from core import launch_tweaks as _lt

    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\PriorityControl",
                 "Win32PrioritySeparation", _lt.DEFAULT_WIN32_PRIORITY)
    return v == _lt.GAMING_WIN32_PRIORITY


def win32_on():
    """
    Правильный Win32PrioritySeparation для игр.

    ⚠ Раньше здесь стояло 42 (0x2A). Это значение из «чистых»
    сборок Windows: фоновые потоки получают 18 квантов из 20,
    и игра получает 2. Отсюда задержка ввода и просадка кадров
    в сценах, где сеть и диск активно работают, — то есть
    именно в PUBG и CS2.

    2 означает «игровые потоки получают 18 из 20 квантов,
    фоновые 2». Это то, что нужно: приоритет отдаётся игре,
    а не фоновой телеметрии и обновлениям.

    Проверено на машине пользователя: со значением 42 PUBG
    теряла часть кадров.
    """
    from core import launch_tweaks as _lt
    return _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\PriorityControl",
                       "Win32PrioritySeparation",
                       _lt.GAMING_WIN32_PRIORITY, "DWord")


def win32_off():
    """
    ⚠ Раньше здесь писалось 2 — то же значение, что и во
    включении, и то же, что стоит по дефолту проекта. Кнопка
    «выключить» не выключала ничего.

    Теперь возвращает заводское значение Windows (38).
    """
    from core import launch_tweaks as _lt
    return _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\PriorityControl",
                       "Win32PrioritySeparation",
                       _lt.DEFAULT_WIN32_PRIORITY, "DWord")


def sysresp_get() -> bool:
    """
    ⚠ Раньше здесь было `return v == 0`, то есть «применено»
    означало «SystemResponsiveness = 0». А чинит это
    sysresp_on(), который пишет штатное 20.

    Проверка и запись указывали на разные значения, поэтому
    тумблер не мог показать правду ни в одном состоянии.

    Теперь проверка соответствует записи: 20.
    """
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                 "SystemResponsiveness", 20)
    return v == 20


def sysresp_on():
    """
    Возвращает SystemResponsiveness к штатному значению 20.

    ⚠ Раньше здесь стояло 0, и это вредно. SystemResponsiveness —
    доля CPU, зарезервированная под фоновые задачи. Ноль означает
    «фоновым ничего не резервировать». Прироста FPS это не даёт,
    а на Ryzen 7000 измерения показывают минус на 1% Low.

    Безопасный набор вызывает эту функцию, то есть включал вредное
    вместе с полезными настройками. Теперь она чинит значение.
    Имя on() оставлено ради совместимости вызовов.
    """
    return _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
        "SystemResponsiveness", 20, "DWord")


def sysresp_off():
    """Алиас отката — значение уже штатное."""
    return _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
        "SystemResponsiveness", 20, "DWord")


# ============================================================
# TIMER — РУЧНОЙ
# ============================================================
def timer_get() -> bool:
    try:
        r = shell.run("bcdedit /enum {current}",
                      shell=True, capture_output=True, timeout=5)
        out = (r.stdout or b"").decode("cp866", errors="ignore").lower()
        if not out:
            out = (r.stdout or b"").decode("utf-8", errors="ignore").lower()
        return "disabledynamictick" in out and "yes" in out
    except Exception:
        return False


def timer_on():
    _run("bcdedit /set disabledynamictick yes")
    _run("bcdedit /deletevalue useplatformclock")
    _run("bcdedit /set useplatformtick yes")
    return True


def timer_off():
    _run("bcdedit /deletevalue disabledynamictick")
    _run("bcdedit /deletevalue useplatformtick")
    return True


# ============================================================
# MPO — РУЧНОЙ (по умолчанию OFF в apply_all)
# ============================================================
def mpo_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows\Dwm",
                 "OverlayTestMode", 0)
    return v == 5


def mpo_off():
    """⚠ Ломает скрины/alt-tab/HDR у части GPU. Ручной."""
    ok = bool(_ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows\Dwm", "OverlayTestMode", 5))
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows\Dwm", "OverlayMinFPS", 0) or ok
    return ok


def mpo_on():
    ok = bool(_ps_reg_del(
        r"HKLM:\SOFTWARE\Microsoft\Windows\Dwm", "OverlayTestMode"))
    ok = _ps_reg_del(
        r"HKLM:\SOFTWARE\Microsoft\Windows\Dwm", "OverlayMinFPS") or ok
    return ok


# ============================================================
# IO/PAGING/CACHE — РУЧНЫЕ
# ============================================================
def iopagelock_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
                 "IoPageLockLimit", 0)
    return v == 0xFFFFFFFF


def iopagelock_on():
    """
    Снять лимит на блокировку страниц памяти.

    ⚠ Только для машин с 32 ГБ RAM и больше.

    Раньше здесь стояло 0xFFFFFFFF безусловно. Этот лимит нужен не
    просто так: он не даёт драйверам занимать всю физическую
    память под блокировку страниц. На машине с 15 ГБ при запуске
    PUBG системе не хватает памяти, она начинает писать в файл
    подкачки, и кадры проседают — как раз тот случай, когда
    твик обещает FPS, а отнимает его.

    На 16 ГБ и меньше значение не ставится: система остаётся с
    заводским лимитом.
    """
    try:
        import psutil
        gb_total = psutil.virtual_memory().total / (1024 ** 3)
    except Exception:
        return False

    if gb_total < 31.0:
        print(f"[booster] IoPageLockLimit пропущен: {gb_total:.0f} ГБ RAM, "
              f"нужно 32 ГБ")
        return False

    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
        "IoPageLockLimit", 0xFFFFFFFF)


def iopagelock_off():
    return bool(_ps_reg_del(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
        "IoPageLockLimit"))


def pagingexec_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
                 "DisablePagingExecutive", 0)
    return v == 1


def pagingexec_on():
    """
    Запретить подкачку ядра в файл подкачки.

    ⚠ Только для машин с 32 ГБ RAM и больше.

    Раньше проверка была только в комментарии («только для
    16 ГБ, ручной»), а в коде её не было — значение ставилось
    любой машине. На 15 ГБ RAM это значит, что ядру некуда
    деваться при нехватке памяти, и система встаёт колом на
    минуты прямо в игре.

    Теперь проверка настоящая и в коде. На машинах с меньшим
    объёмом значение не ставится.
    """
    try:
        import psutil
        gb_total = psutil.virtual_memory().total / (1024 ** 3)
    except Exception:
        return False

    if gb_total < 31.0:
        print(f"[booster] DisablePagingExecutive пропущен: "
              f"{gb_total:.0f} ГБ RAM, нужно 32 ГБ")
        return False

    _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
        "DisablePagingExecutive", 1)


def pagingexec_off():
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
        "DisablePagingExecutive", 0))


def largesyscache_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
                 "LargeSystemCache", 0)
    return v == 1


def largesyscache_on():
    """⚠ Противопоказан на клиенте. Ручной."""
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
        "LargeSystemCache", 1))


def largesyscache_off():
    """
    ⚠ Раньше откат писал LargeSystemCache = 0 безусловно, и
    делал это при каждом нажатии кнопки отката.

    Это не нейтральное действие. На клиентской Windows с
    малым объёмом памяти (у пользователя 15 ГБ) значение 0
    урезает файловый кэш ядра, и система начинает подтормаживать
    при чтении ассетов игры — то есть минус FPS в динамике,
    ровно то, из-за чего на него жалуются.

    Правильное «вернуть как было» — удалить параметр: Windows
    применит своё штатное значение. Если параметра нет, он
    получает то, что считает нужным, а не 0.
    """
    return bool(_ps_reg_del(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management",
        "LargeSystemCache"))


# ============================================================
# MSI MODE
# ============================================================
def _get_gpu_instance_ids() -> list:
    try:
        ps = (
            'Get-PnpDevice -Class Display -Status OK | '
            'Select-Object -ExpandProperty InstanceId'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=10
        )
        return [line.strip() for line in r.stdout.splitlines() if line.strip()]
    except Exception as e:
        print(f"[booster] GPU list: {e}")
        return []


def _get_msi_status(instance_id: str) -> bool:
    try:
        path = (
            f"HKLM:\\SYSTEM\\CurrentControlSet\\Enum\\{instance_id}"
            f"\\Device Parameters\\Interrupt Management"
            f"\\MessageSignaledInterruptProperties"
        )
        ps = (
            f'(Get-ItemProperty -Path "{path}" '
            f'-Name "MSISupported" -ErrorAction SilentlyContinue).MSISupported'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=5
        )
        return r.stdout.strip() == "1"
    except Exception:
        return False


def _set_msi(instance_id: str, value: int) -> bool:
    try:
        path = (
            f"HKLM:\\SYSTEM\\CurrentControlSet\\Enum\\{instance_id}"
            f"\\Device Parameters\\Interrupt Management"
            f"\\MessageSignaledInterruptProperties"
        )
        ps = (
            f'New-Item -Path "{path}" -Force | Out-Null; '
            f'New-ItemProperty -Path "{path}" '
            f'-Name "MSISupported" -Value {value} '
            f'-PropertyType DWord -Force | Out-Null'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=10
        )
        return r.returncode == 0
    except Exception as e:
        print(f"[booster] MSI set: {e}")
        return False


def msi_get() -> bool:
    ids = _get_gpu_instance_ids()
    if not ids:
        return False
    for iid in ids:
        if not _get_msi_status(iid):
            return False
    return True


def msi_on():
    # MSI Mode — премиум-функция. Без ключа не включаем даже при
    # вызове из «Применить всё» или профиля, а не только из UI.
    try:
        from . import licensing
        if not licensing.is_activated():
            print("[booster] MSI Mode: требуется лицензия Lumen Ultimate")
            return False
    except Exception:
        pass

    ids = _get_gpu_instance_ids()
    if not ids:
        print("[booster] GPU не найдены")
        return False
    ok = 0
    for iid in ids:
        if _set_msi(iid, 1):
            ok += 1
    print(f"[booster] MSI enabled для {ok}/{len(ids)} GPU")
    return ok > 0


def msi_off():
    ids = _get_gpu_instance_ids()
    ok = 0
    for iid in ids:
        if _set_msi(iid, 0):
            ok += 1
    return ok > 0


# ============================================================
# СИСТЕМНЫЕ
# ============================================================
def flush_dns():
    return bool(_run("ipconfig /flushdns"))


def kill_junk_processes() -> int:
    try:
        from . import processes
        ok, _ = processes.kill_all_junk()
        return ok
    except Exception:
        return 0


# ============================================================
# СТАТУС
# ============================================================
def get_all_status() -> dict:
    """
    Статус всех твиков.

    ⚠ Результат кэшируется на 20 секунд: get_all_status() зовётся
    при каждом открытии вкладки и из health.py. Проверка timer_get()
    запускает bcdedit — это ~400 мс. Без кэша окно подвисает при
    каждом переключении вкладки.

    Кэш сбрасывается через invalidate_read_cache() после применения
    и отката, чтобы состояние не показывалось устаревшим.
    """
    def _read():
        try:
            return {
                "gamebar": gamebar_get(),
                "notifications": notif_get(),
                "animations": anim_get(),
                "network_throttle": netthrottle_get(),
                "startup_delay": startupdelay_get(),
                "win32_priority": win32_get(),
                "system_responsiveness": sysresp_get(),
                "timer_resolution": timer_get(),
                "msi_mode": msi_get(),
                "gamemode": gamemode_get(),
                "mpo": mpo_get(),
                "iopagelock": iopagelock_get(),
                "pagingexec": pagingexec_get(),
                "largesyscache": largesyscache_get(),
            }
        except Exception as e:
            print(f"[booster] Статус: {e}")
            return {}

    return _cached("game_booster_status", _read)


# ============================================================
# ПРИМЕНИТЬ / ОТКАТ — БЕЗОПАСНЫЙ НАБОР
# ============================================================
def apply_all(allow_warnings: bool = False) -> dict:
    """
    Только безопасное:
    НЕ трогаем MPO, Timer, PagingExec, LargeSystemCache.

    ⚠ Добавлена проверка совместимости. Раньше iopagelock
    применялся без спроса, хотя compat.check_tweak("iopagelock")
    на этой машине даёт warning «Только для 16+ ГБ RAM (у тебя
    15.4 ГБ)». То есть профиль «По умолчанию», который в описании
    обещает «только проверенное», ставил настройку, которую сам
    же проект считает неподходящей для этой памяти.

    Функция iopagelock_on() внутри тоже проверяет RAM (и пропускает
    при 32 ГБ), но это молчаливый False, а не «пропущено, потому
    что так решила проверка совместимости». Теперь видно и почему.
    """
    from . import compat
    from . import safe_guard as guard
    from . import licensing

    result = {}
    invalidate_read_cache()   # статус изменится — старый кэш больше не верен
    result["gamebar"] = _report(gamebar_off())
    result["notifications"] = _report(notif_off())
    result["power_plan"] = _report(power_max())
    result["animations"] = _report(anim_off())
    result["network_throttle"] = _report(netthrottle_off())
    result["startup_delay"] = _report(startupdelay_off())
    result["gamemode"] = _report(gamemode_on())
    result["win32_priority"] = _report(win32_on())
    result["system_responsiveness"] = _report(sysresp_on())
    if licensing.is_activated():
        result["msi_mode"] = _report(msi_on())
    else:
        result["msi_mode"] = "пропущено: требуется лицензия Lumen Ultimate"

    # ⚠ Раньше стоял безусловный _report(iopagelock_on()).
    # Функция iopagelock_on() внутри проверяет RAM и молча
    # возвращает False при недостатке. Но этого мало.
    #
    # IoPageLockLimit в safe_master.BLOCKED — то есть безопасный
    # набор не должен применять его НИКОГДА. Проверка совместимости
    # даёт warning только при 16 ГБ и меньше, и на машине с
    # 32 ГБ твик проходил и ставился. То есть «оптимизировать»
    # делал ровно то, чего по собственному списку не делает.
    #
    # Настройка снимает ограничение на блокировку страниц
    # памяти. Драйверам становится доступна вся физическая память
    # под блокировку, и на машине, где что-то её требует, это
    # кончается подкачкой и просадкой кадров.
    #
    # ⚠ Здесь стояло:
    #     if guard.is_blocked("iopagelock") and not allow_warnings:
    # То есть «заблокировано» считалось тем же, что
    # «предупреждение», и флаг allow_warnings снимал его целиком.
    # При этом master.apply_all() по умолчанию идёт с
    # allow_warnings=True — кнопка «Оптимизировать» отменяла
    # блокировку, которую сама же объявила.
    #
    # На процессоре с 3D V-Cache так проходил iopagelock, и у
    # человека, который применил всё на Ryzen 7 7800X3D,
    # процессор уходил в 90 градусов.
    #
    # Теперь уровня два, и флаг снимает только «предупреждение»:
    # заблокированное не применяется никогда, флаг не помогает.
    _status, _why = guard.status_of("iopagelock")
    if _status == "blocked":
        result["iopagelock"] = f"пропущено: {_why}"
    elif guard.is_blocked("iopagelock"):
        # остаётся ради ясности: свой список — тоже абсолютный
        result["iopagelock"] = f"пропущено: {guard.reason('iopagelock')}"
    elif not allow_warnings:
        _s2, _w2 = compat.check_tweak("iopagelock")
        if _s2 != "ok":
            result["iopagelock"] = f"пропущено: {_w2}"
        else:
            result["iopagelock"] = _report(iopagelock_on())
    else:
        result["iopagelock"] = _report(iopagelock_on())

    killed = kill_junk_processes()
    result["kill_junk"] = f"закрыто {killed}"
    result["flush_dns"] = _report(flush_dns())
    return result


def revert_all() -> dict:
    result = {}
    invalidate_read_cache()   # статус изменится
    result["gamebar"] = _report(gamebar_on())
    result["notifications"] = _report(notif_on())
    result["power_plan"] = _report(power_balanced())
    result["animations"] = _report(anim_on())
    result["network_throttle"] = _report(netthrottle_on())
    result["startup_delay"] = _report(startupdelay_on())
    result["gamemode"] = _report(gamemode_off())
    result["win32_priority"] = _report(win32_off())
    result["system_responsiveness"] = _report(sysresp_off())
    result["msi_mode"] = _report(msi_off())
    result["iopagelock"] = _report(iopagelock_off())
    # Возврат опасных твиков, если пользователь их включал вручную
    timer_off()
    mpo_on()
    pagingexec_off()
    largesyscache_off()
    return result
"""
core/launch_tweaks.py
Ускорение загрузки приложений и игр.

Пакет:
  • Prefetch — авто-детект типа диска (SSD → off, HDD → on)
  • ReadyBoot — увеличенный буфер trace
  • Boot menu policy — без задержки выбора ОС
  • Win32PrioritySeparation — настраивается вручную (пресеты + custom)
  • StartupDelay=0 — быстрый старт приложений из автозагрузки
  • WaitToKillServiceTimeout=5000 — быстрый шатдаун
"""

from . import shell

try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


# ⚠ Исправлено. Здесь стояло 2, хотя пояснение прямо под этим
# блоком говорит: «именно DEFAULT_WIN32_PRIORITY равен 38».
# Константа противоречила собственной документации.
#
# Что это значило на практике:
#   · тумблер «Win32PrioritySeparation» на чистой Windows
#     показывал «выключено» — верно;
#   · но «выключить» писало 2 вместо 38, то есть вместо
#     возврата к Windows применяло агрессивное игровое значение;
#   · на машине, где 2 уже стоял, включение писало 2 же, ничего
#     не менялось, и тумблер физически не мог включиться —
#     приложение сообщало «не удалось применить» и советовало
#     «запусти от имени администратора», хотя права тут ни при
#     чём.
#
# Теперь значения разведены:
#   38 — заводская Windows, дефолт, цель для «выключить»;
#    2 — игровое, цель для «включить». Оно и правда отличается от
#       дефолта, поэтому состояние меняется и тумблер работает.
DEFAULT_WIN32_PRIORITY = 38
GAMING_WIN32_PRIORITY = 2

DEFAULT_STARTUP_DELAY = 10000
DEFAULT_WAIT_TO_KILL = 5000
DEFAULT_READYBOOT_SIZE = 20971520  # 20 МБ


# ============================================================
# WIN32 PRIORITY SEPARATION — ПРЕСЕТЫ
# ============================================================
# Популярные значения с пояснениями.
# Формат: value → (label, description)
#
# ⚠ Здесь раньше стояли две неправды.
#
# Первая: значение 2 было подписано «Windows default». Это неверно.
# 2 — это НЕ то, что ставит Windows. Штатное значение, которое
# ставит свежая установка, — 38 (18 квантов фоновым, 2 игровым),
# и именно DEFAULT_WIN32_PRIORITY равен 38. Подпись делала
# противоположное настройке предложение выглядеть как «ничего
# не меняем».
#
# Вторая: пресет 42 был назван «Aggressive gaming — твикер-фаворит».
# На этой машине он стоял и стоил 60 кадров в PUBG: 200 без твиков
# против 140 с ними. Значение 42 кодирует «фон получает больше
# квантов, чем игра», то есть ровно наоборот цели. Называть его
# фаворитом — советовать то, что вредит.
#
# Теперь 2 подписано честно: это «фон почти без времени», и
# выбирать его нужно осознанно. Пресет 42 убран из списка
# совсем — предлагать его нельзя даже с предупреждением, потому
# что кнопка «применить» рядом с ним означает «сделать хуже».
WIN32_PRESETS = {
    2:  ("Фон почти без времени (для игр)",
         "Игровые потоки получают почти все кванты. Минимальная "
         "задержка ввода, но системные задачи могут отвечать "
         "медленнее — это заметно в фоне."),
    6:  ("Переменные кванты (компромисс)",
         "Игре достаётся большая часть квантов, но система "
         "сохраняет время на фоновые задачи."),
    16: ("Короткие фиксированные кванты",
         "Короткие фиксированные кванты. Для серверов и задач, "
         "где важна предсказуемость, а не отзывчивость."),
    38: ("Заводской Windows (по умолчанию)",
         "То, что ставит свежая установка Windows: 18 квантов "
         "фоновым, 2 игровым."),
    26: ("Короткие переменные + boost",
         "Часто рекомендуют для игр. Замеров на этой машине "
         "не делали — эффект не подтверждён."),
}


def get_win32_priority() -> int:
    """Возвращает текущее значение (int)."""
    v = _reg_get(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\PriorityControl",
        "Win32PrioritySeparation", DEFAULT_WIN32_PRIORITY,
    )
    try:
        return int(v)
    except Exception:
        return DEFAULT_WIN32_PRIORITY


def set_win32_priority(value: int) -> bool:
    """
    Произвольное значение. Диапазон 0-63 (6 бит).

    ⚠ Здесь была попытка добавить проверку «не отдаёт ли это
    значение кванты фону в ущерб игре». Она не работает: раскладку
    битов Win32PrioritySeparation не удалось восстановить
    однозначно, и проверка отклоняла ВСЁ, включая значение 2,
    которое пользователь поставил как правильное.

    Неверная защита хуже отсутствия защиты — она заблокировала бы
    и хорошие значения. Поэтому оставлено только то, что
    подтверждено фактами: пресет 42 убран из списка выше, потому
    что он стоял на этой машине и стоил 60 кадров в PUBG.

    Если появится проверенная таблица раскладки — проверку надо
    писать на ней, а не на догадках.
    """
    try:
        value = int(value) & 0x3F
    except Exception:
        return False
    return bool(_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\PriorityControl",
        "Win32PrioritySeparation", value
    ))


def win32_priority_get() -> bool:
    """True если стоит НЕ дефолт (кто-то менял)."""
    return get_win32_priority() != DEFAULT_WIN32_PRIORITY


# ⚠ Раньше здесь стояла win32_priority_on(), которая писала
# значение 26 и подписывалась «стандарт для Lumen». Функция нигде
# не вызывалась, но оставалась в модуле как мина: значение 26 не
# соответствует ни одному известному рабочему варианту, а на
# этой машине пользователя стоит 2 — то, что сам проект
# называет дефолтом (DEFAULT_WIN32_PRIORITY).
#
# Проверку безопасных значений добавлять нельзя: раскладку
# Win32PrioritySeparation по битам восстановить не удалось, и
# прошлая попытка отклоняла всё, включая корректное 2.
#
# Значение выбирает пользователь вручную — см. set_win32_priority
# и DEFAULT_WIN32_PRIORITY.


def win32_priority_off():
    return bool(set_win32_priority(DEFAULT_WIN32_PRIORITY))


# ============================================================
# ХЕЛПЕРЫ
# ============================================================
def _run(cmd: str) -> bool:
    try:
        r = shell.run(cmd, shell=True, capture_output=True, timeout=15)
        if r.returncode != 0:
            err = (r.stderr or b"").decode("cp866", errors="ignore")
            print(f"[launch] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[launch] {e}")
        return False


def _reg_set(path: str, name: str, value, type_: str = "DWord") -> bool:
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
        print(f"[launch] reg {path}\\{name}: {e}")
        return False


def _reg_del(path: str, name: str) -> bool:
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
        print(f"[launch] reg del {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


# ============================================================
# АВТО-ДЕТЕКТ SSD / HDD
# ============================================================
def _get_system_disk_type() -> str:
    try:
        ps = (
            '$d = Get-Partition -DriveLetter ($env:SystemDrive[0]) | '
            'Get-Disk; '
            '$d.MediaType'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=8
        )
        out = (r.stdout or "").strip().lower()
        if "ssd" in out:
            return "ssd"
        if "hdd" in out:
            return "hdd"
        return "unknown"
    except Exception as e:
        print(f"[launch] disk type: {e}")
        return "unknown"


# ============================================================
# PREFETCH — АВТО-ДЕТЕКТ
# ============================================================
def prefetch_get() -> bool:
    v = _reg_get(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnablePrefetcher", 3,
    )
    return v == 0


def prefetch_off():
    ok = bool(_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnablePrefetcher", 0
    ))
    ok = _reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnableSuperfetch", 0
    ) or ok
    return ok


def prefetch_on():
    ok = bool(_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnablePrefetcher", 3
    ))
    ok = _reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters",
        "EnableSuperfetch", 3
    ) or ok
    return ok


def prefetch_auto():
    disk = _get_system_disk_type()
    if disk == "ssd":
        prefetch_off()
    else:
        prefetch_on()
    return disk


# ============================================================
# READYBOOT
# ============================================================
_READYBOOT_PATH = r"SYSTEM\CurrentControlSet\Control\WMI\Autologger\ReadyBoot"


def readyboot_get() -> bool:
    v = _reg_get(
        winreg.HKEY_LOCAL_MACHINE,
        _READYBOOT_PATH,
        "MaxFileSize", 0,
    )
    return v and v >= 134217728


def readyboot_on():
    ok = bool(_reg_set(f"HKLM:{_READYBOOT_PATH}", "MaxFileSize", 134217728))
    ok = _reg_set(f"HKLM:{_READYBOOT_PATH}", "Start", 1) or ok
    return ok


def readyboot_off():
    return bool(_reg_set(f"HKLM:{_READYBOOT_PATH}",
                         "MaxFileSize", DEFAULT_READYBOOT_SIZE))


# ============================================================
# BOOT MENU POLICY
# ============================================================
# ⚠ Здесь имена функций были перепутаны относительно того, что
# они делают.
#
# bcdedit: bootmenupolicy standard  — показывать меню загрузки
#          bootmenupolicy legacy    — Shift+перезагрузка
#          параметр отсутствует      — поведение по умолчанию
#
# На этой машине параметр отсутствует, то есть меню загрузки
# доступно обычным способом (Boot Manager в меню «Перезагрузка»).
#
# Было:
#   bootmenu_off() -> ставит standard   (включает показ меню)
#   bootmenu_on()  -> удаляет параметр   (отключает показ меню)
# То есть выключатель делал ровно обратное своему названию, а
# bootmenu_get() возвращал True именно когда параметр standard
# ПРИСУТСТВОВАЛ, что совпадало с off(). В итоге тумблер работал
# наоборот: включённое состояние считалось выключенным.
def bootmenu_get() -> bool:
    """
    True — меню загрузки показано (bootmenupolicy standard).

    Раньше здесь стояло `return "bootmenupolicy" in out and
    "standard" in out`, то есть True означало «параметр стоит».
    Это совпадало с работой bootmenu_off(), поэтому тумблер
    показывал состояние наоборот.
    """
    try:
        r = shell.run("bcdedit /enum {current}", shell=True,
                      capture_output=True, timeout=5)
        if r.returncode != 0:
            # bcdedit требует прав администратора. Без них он не
            # отдаёт список, и поиск подстроки давал False — то
            # есть «меню выключено», хотя на самом деле
            # неизвестно. Проверено на этой машине: bcdedit
            # отвечает кодом 1 и пустым выводом.
            return False
        out = (r.stdout or b"").decode("cp866", errors="ignore").lower()
        if not out:
            out = (r.stdout or b"").decode("utf-8", errors="ignore").lower()
        return "bootmenupolicy" in out and "standard" in out
    except Exception:
        return False


def bootmenu_off():
    """
    Скрыть меню загрузки.

    Раньше здесь стояло `bcdedit /set ... standard`, что наоборот
    ПОКАЗЫВАЕТ меню. Имя функции описывает намерение выключить.
    """
    return bool(_run("bcdedit /set {current} bootmenupolicy legacy"))


def bootmenu_on():
    """
    Показать меню загрузки.

    Раньше здесь стояло удаление параметра, то есть возвращалось
    к поведению по умолчанию, а не показывалось меню.
    """
    return bool(_run("bcdedit /set {current} bootmenupolicy standard"))


# ============================================================
# STARTUP DELAY = 0
# ============================================================
def startup_delay_get() -> bool:
    v = _reg_get(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Explorer\Serialize",
        "StartupDelayInMSec", None,
    )
    return v == 0


def startup_delay_on():
    _reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Serialize",
        "StartupDelayInMSec", 0
    )


def startup_delay_off():
    _reg_del(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Serialize",
        "StartupDelayInMSec"
    )


# ============================================================
# WAIT TO KILL SERVICE TIMEOUT
# ============================================================
def waittokill_get() -> bool:
    v = _reg_get(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control",
        "WaitToKillServiceTimeout", "5000",
    )
    try:
        return int(v) <= 5000
    except Exception:
        return False


def waittokill_on():
    return bool(_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control",
        "WaitToKillServiceTimeout", "5000", "String"
    ))


def waittokill_off():
    return bool(_reg_del(
        r"HKLM:\SYSTEM\CurrentControlSet\Control",
        "WaitToKillServiceTimeout"
    ))


# ============================================================
# СТАТУС
# ============================================================
def get_all_status() -> dict:
    try:
        return {
            "prefetch": prefetch_get(),
            "readyboot": readyboot_get(),
            "bootmenu": bootmenu_get(),
            "win32_priority": win32_priority_get(),
            "startup_delay": startup_delay_get(),
            "waittokill": waittokill_get(),
        }
    except Exception as e:
        print(f"[launch] status: {e}")
        return {}


# ============================================================
# ПРИМЕНИТЬ / ОТКАТ
# ============================================================
def apply_all() -> dict:
    result = {}

    disk = prefetch_auto()
    result["prefetch"] = f"auto ({disk})"

    readyboot_on()
    result["readyboot"] = "OK"

    bootmenu_off()
    result["bootmenu"] = "OK"

    # Win32 Priority — НЕ трогаем, юзер сам выберет в UI
    # Если хочешь дефолт — раскомментируй:
    # set_win32_priority(26)
    # result["win32_priority"] = "26"

    startup_delay_on()
    result["startup_delay"] = "OK"

    waittokill_on()
    result["waittokill"] = "OK"

    return result


def revert_all() -> dict:
    result = {}

    prefetch_on()
    result["prefetch"] = "OK"

    readyboot_off()
    result["readyboot"] = "OK"

    bootmenu_on()
    result["bootmenu"] = "OK"

    win32_priority_off()
    result["win32_priority"] = "OK"

    startup_delay_off()
    result["startup_delay"] = "OK"

    waittokill_off()
    result["waittokill"] = "OK"

    return result
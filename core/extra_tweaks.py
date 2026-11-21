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
core/extra_tweaks.py
Дополнительные твики.

ВАЖНО: из apply_all() убраны твики, ломающие обход блокировок
(IPv6 OFF, Teredo OFF, ECN OFF, TCP Timestamps OFF, QoS OFF).
Они остались как ручные переключатели.
Камера/микрофон privacy — тоже ручные (иначе ломают Discord/Zoom/OBS).
"""

import re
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
            print(f"[extra] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[extra] {e}")
        return False


def _split_path(path: str):
    """
    'HKCU:\\Software\\Foo' -> (HKEY_CURRENT_USER, 'Software\\Foo')

    ⚠ Раньше в трёх местах стояло `path[6:]` — срез на шесть
    символов от начала строки. Для HKLM:, HKCU:, HKCR: это
    работало, потому что после двоеточия сразу шёл слеш. Но для
    numlock путь задан как 'HKU:\\.DEFAULT\\Control Panel\\Keyboard',
    и символы идут так: H K U : \\ . D... Шестой символ (индекс 5) —
    это точка перед DEFAULT, и срез её съедал.

    Итог: numlock_on писал в HKU\\DEFAULT\\Control Panel\\Keyboard.
    Такой ветки на машине нет — она создавалась заново и оставалась
    пустой, а настоящее значение в HKU\\.DEFAULT\\... не менялось.
    Тумблер показывал «выключено» при любом состоянии, потому что
    numlock_get читал правильную ветку.

    Проверено перехватом: до правки ветка записи была
    HKU:DEFAULT\\Control Panel\\Keyboard, после — HKU:.DEFAULT\\...

    Разбор через partition, а не срез: длина префикса не важна.
    """
    if not HAS_WINREG or not path:
        return None, None
    head, sep, tail = path.partition(":")
    if not sep:
        return None, None
    hives = {
        "HKLM": winreg.HKEY_LOCAL_MACHINE,
        "HKCU": winreg.HKEY_CURRENT_USER,
        "HKCR": winreg.HKEY_CLASSES_ROOT,
        "HKU": winreg.HKEY_USERS,
    }
    hive = hives.get(head.strip().upper())
    if hive is None:
        return None, None
    return hive, tail.lstrip("\\")


def _reg_set(path: str, name: str, value, type_: str = "DWord") -> bool:
    if not HAS_WINREG:
        return False
    try:
        hive, subpath = _split_path(path)
        if hive is None:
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
        print(f"[reg] {path}\\{name}: {e}")
        return False


def _reg_del(path: str, name: str) -> bool:
    if not HAS_WINREG:
        return False
    try:
        hive, subpath = _split_path(path)
        if hive is None:
            return False
        try:
            with winreg.OpenKey(hive, subpath, 0, winreg.KEY_WRITE) as k:
                winreg.DeleteValue(k, name)
        except FileNotFoundError:
            pass
        return True
    except Exception as e:
        print(f"[reg] del {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


def _reg_read(path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        hive, subpath = _split_path(path)
        if hive is None:
            return default
        with winreg.OpenKey(hive, subpath, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except Exception:
        return default


_netsh_cache = {"data": None, "time": 0.0}
_NETSH_TTL = 20.0


def _netsh_global_get(keyword: str) -> str:
    """
    Читает вывод netsh int tcp show global.

    ⚠ Без кэша вкладка «Опасные твики» зависала на 1.3 секунды:
    каждый netsh занимает ~70 мс, а читается он для 6 разных параметров
    (ecn, chimney, timestamps, rss, rsc). Итого ~400 мс на одно
    обновление, при каждом переключении.
    """
    import time as _t

    now = _t.monotonic()
    if _netsh_cache["data"] is None or \
            (now - _netsh_cache["time"]) > _NETSH_TTL:
        try:
            cmd = 'chcp 65001 >nul & netsh int tcp show global'
            r = shell.run(cmd, shell=True, capture_output=True, timeout=5)
            raw = r.stdout or b""
            _netsh_cache["data"] = {
                "utf8": raw.decode("utf-8", errors="ignore").lower(),
                "cp866": raw.decode("cp866", errors="ignore").lower(),
            }
            _netsh_cache["time"] = now
        except Exception:
            _netsh_cache["data"] = {"utf8": "", "cp866": ""}
            _netsh_cache["time"] = now

    out = _netsh_cache["data"]["utf8"]
    kw = keyword.lower()
    if kw not in out and kw in _netsh_cache["data"]["cp866"]:
        out = _netsh_cache["data"]["cp866"]

    for line in out.splitlines():
        if kw in line:
            return line.strip()
    return ""


def invalidate_netsh_cache():
    """Сбросить кэш netsh — после применения или отката твиков."""
    _netsh_cache["data"] = None
    _netsh_cache["time"] = 0.0


# ============================================================
# WINDOWS UI
# ============================================================
def bing_search_get() -> bool:
    return _reg_read(
        r"HKCU:\Software\Policies\Microsoft\Windows\Explorer",
        "DisableSearchBoxSuggestions", 0
    ) == 1


def bing_search_off():
    return _reg_set('HKCU:\\Software\\Policies\\Microsoft\\Windows\\Explorer', 'DisableSearchBoxSuggestions', 1)


def bing_search_on():
    return _reg_del('HKCU:\\Software\\Policies\\Microsoft\\Windows\\Explorer', 'DisableSearchBoxSuggestions')


def widgets_get() -> bool:
    v1 = _reg_read(r"HKLM:\SOFTWARE\Policies\Microsoft\Dsh",
                   "AllowNewsAndInterests", None)
    v2 = _reg_read(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                   "TaskbarDa", None)
    if v1 == 0:
        return True
    if v2 == 0:
        return True
    return False


def widgets_off():
    _reg_set(r"HKLM:\SOFTWARE\Policies\Microsoft\Dsh",
             "AllowNewsAndInterests", 0)
    _reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
             "TaskbarDa", 0)
    return _reg_set('HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced', 'TaskbarMn', 0)


def widgets_on():
    # ⚠ Раньше здесь откатывались два значения из трёх.
    # TaskbarMn оставался в 0 навсегда — это кнопка «Показать все
    # значки» на панели задач, то есть после отката значки
    # нельзя было развернуть вообще.
    _reg_del(r"HKLM:\SOFTWARE\Policies\Microsoft\Dsh",
             "AllowNewsAndInterests")
    _reg_del(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
             "TaskbarDa")
    return _reg_del('HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\Advanced', 'TaskbarMn')


def onedrive_explorer_get() -> bool:
    v = _reg_get(winreg.HKEY_CLASSES_ROOT,
                 r"CLSID\{018D5C66-4533-4307-9B53-224DE2ED1FE6}",
                 "System.IsPinnedToNameSpaceTree", 1)
    return v == 0


def onedrive_explorer_off():
    _reg_set(r"HKCR:\CLSID\{018D5C66-4533-4307-9B53-224DE2ED1FE6}",
             "System.IsPinnedToNameSpaceTree", 0)
    return _reg_set('HKCR:\\Wow6432Node\\CLSID\\{018D5C66-4533-4307-9B53-224DE2ED1FE6}', 'System.IsPinnedToNameSpaceTree', 0)


def onedrive_explorer_on():
    _reg_set(r"HKCR:\CLSID\{018D5C66-4533-4307-9B53-224DE2ED1FE6}",
             "System.IsPinnedToNameSpaceTree", 1)
    return _reg_set('HKCR:\\Wow6432Node\\CLSID\\{018D5C66-4533-4307-9B53-224DE2ED1FE6}', 'System.IsPinnedToNameSpaceTree', 1)


def menu_delay_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop",
                 "MenuShowDelay", "400")
    return str(v) == "0"


def menu_delay_off():
    return _reg_set(r"HKCU:\Control Panel\Desktop", "MenuShowDelay", "0", "String")


def menu_delay_on():
    return _reg_set(r"HKCU:\Control Panel\Desktop", "MenuShowDelay", "400", "String")


def drag_full_windows_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop",
                 "DragFullWindows", "1")
    return str(v) == "0"


def drag_full_windows_off():
    return _reg_set(r"HKCU:\Control Panel\Desktop", "DragFullWindows", "0", "String")


def drag_full_windows_on():
    return _reg_set(r"HKCU:\Control Panel\Desktop", "DragFullWindows", "1", "String")


def autorun_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Windows\CurrentVersion\Explorer\AutoplayHandlers",
                 "DisableAutoplay", 0)
    return v == 1


def autorun_off():
    _reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\AutoplayHandlers",
             "DisableAutoplay", 1)
    return _reg_set('HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer', 'NoDriveTypeAutoRun', 255)


def autorun_on():
    _reg_del(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\AutoplayHandlers",
             "DisableAutoplay")
    return _reg_set('HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Policies\\Explorer', 'NoDriveTypeAutoRun', 149)


# ============================================================
# СИСТЕМНЫЕ
# ============================================================
def hibernate_get() -> bool:
    try:
        r = shell.run("powercfg /a", shell=True,
                      capture_output=True, timeout=5)
        raw = r.stdout or b""
        for enc in ("cp866", "utf-8", "cp1251"):
            try:
                out = raw.decode(enc, errors="ignore").lower()
                if "гибернаци" not in out:
                    continue
                if "не включен" in out or "недоступ" in out:
                    return True
            except Exception:
                continue
        return False
    except Exception:
        return False


def hibernate_off():
    return _run("powercfg /h off")


def hibernate_on():
    return _run("powercfg /h on")


def usb_suspend_get() -> bool:
    return False


def usb_suspend_off():
    _run('powercfg /setacvalueindex SCHEME_CURRENT 2a737441-1930-4402-8d77-b2bebba308a3 48e6b7a6-50f5-4782-a5d4-53bb8f07e226 0')
    _run('powercfg /setdcvalueindex SCHEME_CURRENT 2a737441-1930-4402-8d77-b2bebba308a3 48e6b7a6-50f5-4782-a5d4-53bb8f07e226 0')
    return _run("powercfg /setactive SCHEME_CURRENT")


def usb_suspend_on():
    _run('powercfg /setacvalueindex SCHEME_CURRENT 2a737441-1930-4402-8d77-b2bebba308a3 48e6b7a6-50f5-4782-a5d4-53bb8f07e226 1')
    return _run("powercfg /setactive SCHEME_CURRENT")


def boot_timeout_get() -> bool:
    try:
        r = shell.run("bcdedit /timeout", shell=True,
                      capture_output=True, timeout=5)
        raw = r.stdout or b""
        out = raw.decode("utf-8", errors="ignore").lower()
        if not out:
            out = raw.decode("cp866", errors="ignore").lower()
        numbers = re.findall(r"\b(\d+)\b", out)
        for n in numbers:
            if int(n) <= 3:
                return True
        return False
    except Exception:
        return False


def boot_timeout_off():
    return _run("bcdedit /timeout 3")


def boot_timeout_on():
    return _run("bcdedit /timeout 30")


# ============================================================
# ДИСК: РЕЗЕРВНОЕ ХРАНИЛИЩЕ
# ============================================================
# Windows держит 7–8 ГБ «на обновления». На маленьком SSD это
# заметная потеря, а обновления всё равно требуют места только
# на время установки. Настройка меняется штатным cmdlet, поэтому
# откат — такая же команда, а не догадка о реестре.
def _ps_text(cmd: str, timeout: int = 60) -> str:
    try:
        r = shell.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
            capture_output=True, timeout=timeout)
        raw = r.stdout or b""
        for enc in ("utf-8", "cp866", "cp1251"):
            try:
                out = raw.decode(enc)
                if out.strip():
                    return out
            except Exception:
                continue
        return raw.decode("utf-8", errors="ignore")
    except Exception as e:
        print(f"[extra] {e}")
        return ""


def reserved_storage_get() -> bool:
    out = _ps_text("(Get-WindowsReservedStorageState).State", timeout=30)
    low = out.lower()
    return "disabled" in low or "отключ" in low


def reserved_storage_off():
    r = shell.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command",
         "Set-WindowsReservedStorageState -State Disabled"],
        capture_output=True, timeout=120)
    if r.returncode != 0:
        err = (r.stderr or b"").decode("cp866", errors="ignore")
        print(f"[extra] reserved storage off: {err.strip()}")
        return False
    return True


def reserved_storage_on():
    r = shell.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command",
         "Set-WindowsReservedStorageState -State Enabled"],
        capture_output=True, timeout=120)
    if r.returncode != 0:
        err = (r.stderr or b"").decode("cp866", errors="ignore")
        print(f"[extra] reserved storage on: {err.strip()}")
        return False
    return True


# ============================================================
# ЗВУК: ПРИГЛУШЕНИЕ ПРИ СВЯЗИ
# ============================================================
# Панель «Звук» → «Связь» умеет глушить остальные звуки при
# звонке. Значение 3 — «ничего не делать»: уведомления и игра
# не проседают, когда активен микрофон.
def audio_ducking_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Multimedia\Audio",
                 "UserDuckingPreference", 1)
    return v == 3


def audio_ducking_off():
    return _reg_set(r"HKCU:\Software\Microsoft\Multimedia\Audio",
                    "UserDuckingPreference", 3)


def audio_ducking_on():
    return _reg_del(r"HKCU:\Software\Microsoft\Multimedia\Audio",
                    "UserDuckingPreference")



def numlock_get() -> bool:
    v = _reg_get(winreg.HKEY_USERS,
                 r".DEFAULT\Control Panel\Keyboard",
                 "InitialKeyboardIndicators", "0")
    return str(v) == "2"


def numlock_on():
    # ⚠ Раньше здесь стоял путь 'HKU:\\.DEFAULT\\Control Panel\
    # Keyboard'. _reg_set отрезает префикс куста по path[6:], то
    # есть шесть символов, и точка перед DEFAULT терялась. Запись
    # уходила в HKU\DEFAULT\... — такой ветки на машине нет, она
    # просто создавалась заново, а настоящее значение в
    # HKU\.DEFAULT\... оставалось прежним.
    #
    # Проверено перехватом: numlock_on писал в
    # HKU:DEFAULT\Control Panel\Keyboard, тогда как numlock_get
    # читал HKU:.DEFAULT\Control Panel\Keyboard. На этой машине
    # первая ветка не существует, вторая есть и содержит
    # InitialKeyboardIndicators = '2147483648'.
    return _reg_set('HKU:\\.DEFAULT\\Control Panel\\Keyboard',
                    'InitialKeyboardIndicators', '2', 'String')


def numlock_off():
    return _reg_set('HKU:\\.DEFAULT\\Control Panel\\Keyboard',
                    'InitialKeyboardIndicators', '0', 'String')


def auto_reboot_get() -> bool:
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU",
                 "NoAutoRebootWithLoggedOnUsers", 0)
    return v == 1


def auto_reboot_off():
    return _reg_set('HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\WindowsUpdate\\AU', 'NoAutoRebootWithLoggedOnUsers', 1)


def auto_reboot_on():
    return _reg_del('HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\WindowsUpdate\\AU', 'NoAutoRebootWithLoggedOnUsers')


# ============================================================
# СЕТЬ (ручные переключатели, НЕ в apply_all)
# ============================================================
def tcp_chimney_get() -> bool:
    line = _netsh_global_get("chimney")
    if not line:
        return False
    return "disabled" in line or "отключен" in line


def tcp_chimney_off():
    return _run("netsh int tcp set global chimney=disabled")


def tcp_chimney_on():
    return _run("netsh int tcp set global chimney=default")


def ecn_get() -> bool:
    line = _netsh_global_get("ecn")
    if not line:
        return False
    return "disabled" in line or "отключен" in line


def ecn_off():
    """⚠ Ломает обход блокировок — ручной тумблер."""
    return _run("netsh int tcp set global ecncapability=disabled")


def ecn_on():
    return _run("netsh int tcp set global ecncapability=enabled")


def tcp_timestamps_get() -> bool:
    line = _netsh_global_get("timestamp")
    if not line:
        return False
    return "disabled" in line or "отключен" in line


def tcp_timestamps_off():
    """⚠ Ломает Zapret — ручной тумблер."""
    return _run("netsh int tcp set global timestamps=disabled")


def tcp_timestamps_on():
    return _run("netsh int tcp set global timestamps=enabled")


def rss_get() -> bool:
    line = _netsh_global_get("rss")
    if not line:
        return False
    return "enabled" in line or "включен" in line


def rss_on():
    return _run("netsh int tcp set global rss=enabled")


def rss_off():
    return _run("netsh int tcp set global rss=disabled")


def rsc_get() -> bool:
    line = _netsh_global_get("rsc")
    if not line:
        return False
    return "disabled" in line or "отключен" in line


def rsc_off():
    return _run("netsh int tcp set global rsc=disabled")


def rsc_on():
    return _run("netsh int tcp set global rsc=enabled")


def dns_cloudflare_on():
    """⚠ Может конфликтовать с Zapret — ручной тумблер."""
    ps = (
        'Get-NetAdapter | Where-Object {$_.Status -eq "Up"} | '
        'ForEach-Object { '
        'Set-DnsClientServerAddress -InterfaceIndex $_.ifIndex '
        '-ServerAddresses ("1.1.1.1","1.0.0.1") '
        '}'
    )
    return _run(f'powershell -NoProfile -Command "{ps}"')


def dns_google_on():
    """⚠ Может конфликтовать с Zapret — ручной тумблер."""
    ps = (
        'Get-NetAdapter | Where-Object {$_.Status -eq "Up"} | '
        'ForEach-Object { '
        'Set-DnsClientServerAddress -InterfaceIndex $_.ifIndex '
        '-ServerAddresses ("8.8.8.8","8.8.4.4") '
        '}'
    )
    return _run(f'powershell -NoProfile -Command "{ps}"')


def dns_reset():
    ps = (
        'Get-NetAdapter | Where-Object {$_.Status -eq "Up"} | '
        'ForEach-Object { '
        'Set-DnsClientServerAddress -InterfaceIndex $_.ifIndex '
        '-ResetServerAddresses '
        '}'
    )
    return _run(f'powershell -NoProfile -Command "{ps}"')


def _dns_servers() -> list:
    """Какие DNS сейчас прописаны. Из реестра, без PowerShell."""
    try:
        import winreg
        base = (r"SYSTEM\CurrentControlSet\Services"
                r"\Tcpip\Parameters\Interfaces")
        out = []
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    continue
                try:
                    with winreg.OpenKey(k, sub) as sk:
                        # NameServer — список через запятую
                        _n, v, _ = winreg.QueryValueEx(sk, "NameServer")
                        out.append(str(v))
                except (FileNotFoundError, OSError):
                    continue
        return out
    except Exception:
        return []


def dns_get() -> str:
    """
    Какой DNS прописан сейчас.

    ⚠ Добавлено, чтобы переключатель показывал реальное
    состояние: без этого он всегда выглядел выключенным.
    """
    servers = _dns_servers()
    if not servers:
        return "—"
    joined = ", ".join(servers)
    if "8.8.8.8" in joined:
        return "Google (8.8.8.8)"
    if "1.1.1.1" in joined:
        return "Cloudflare (1.1.1.1)"
    if "DHCP" in joined or "—" in joined:
        return "получается автоматически (DHCP)"
    return joined[:60]


def dns_google_get() -> bool:
    return "8.8.8.8" in ", ".join(_dns_servers())


def dns_cloudflare_get() -> bool:
    return "1.1.1.1" in ", ".join(_dns_servers())


# ============================================================
# ТОП ТВИКИ (ручные)
# ============================================================
def llmnr_get() -> bool:
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Policies\Microsoft\Windows NT\DNSClient",
                 "EnableMulticast", 1)
    return v == 0


def llmnr_off():
    return _reg_set('HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows NT\\DNSClient', 'EnableMulticast', 0)


def llmnr_on():
    return _reg_del('HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows NT\\DNSClient', 'EnableMulticast')


def netbios_get() -> bool:
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Services\NetBT\Parameters",
                 "NodeType", 0)
    return v == 2


def netbios_off():
    _reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Services\NetBT\Parameters",
             "NodeType", 2)
    ps = (
        'Get-WmiObject Win32_NetworkAdapterConfiguration '
        '-Filter "IPEnabled=true" | '
        'ForEach-Object { $_.SetTcpipNetbios(2) }'
    )
    return _run(f'powershell -NoProfile -Command "{ps}"')


def netbios_on():
    return _reg_set('HKLM:\\SYSTEM\\CurrentControlSet\\Services\\NetBT\\Parameters', 'NodeType', 8)


def smb1_get() -> bool:
    try:
        r = shell.run(
            'powershell -NoProfile -Command "(Get-SmbServerConfiguration).EnableSMB1Protocol"',
            shell=True, capture_output=True, timeout=5
        )
        out = (r.stdout or b"").decode("utf-8", errors="ignore").lower()
        return "false" in out
    except Exception:
        return False


def smb1_off():
    _run('powershell -NoProfile -Command "Set-SmbServerConfiguration -EnableSMB1Protocol $false -Force"')
    return _reg_set('HKLM:\\SYSTEM\\CurrentControlSet\\Services\\LanmanServer\\Parameters', 'SMB1', 0)


def smb1_on():
    _run('powershell -NoProfile -Command "Set-SmbServerConfiguration -EnableSMB1Protocol $true -Force"')
    # ⚠ Раньше реестр здесь не трогали: off писал
    # LanmanServer\Parameters\SMB1 = 0, и это значение оставалось
    # после отката. PowerShell-команда меняет состояние службы, но
    # не убирает запись, которую сделал off.
    return _reg_del('HKLM:\\SYSTEM\\CurrentControlSet\\Services\\LanmanServer\\Parameters', 'SMB1')


def wpad_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Windows\CurrentVersion\Internet Settings\Wpad",
                 "WpadOverride", 0)
    return v == 1


def wpad_off():
    return _reg_set('HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings\\Wpad', 'WpadOverride', 1)


def wpad_on():
    return _reg_del('HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings\\Wpad', 'WpadOverride')


def teredo_get() -> bool:
    try:
        r = shell.run("netsh interface teredo show state", shell=True,
                      capture_output=True, timeout=5)
        raw = r.stdout or b""
        out = raw.decode("utf-8", errors="ignore").lower()
        if not out:
            out = raw.decode("cp866", errors="ignore").lower()
        return "disabled" in out or "отключен" in out
    except Exception:
        return False


def teredo_off():
    """⚠ Ломает обход блокировок — ручной тумблер."""
    return _run("netsh interface teredo set state disabled")


def teredo_on():
    return _run("netsh interface teredo set state default")


def ipv6_get() -> bool:
    try:
        v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                     r"SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters",
                     "DisabledComponents", None)
        if v is None:
            return False
        return v == 0xFFFFFFFF or v == 0xFF
    except Exception:
        return False


def ipv6_off():
    """⚠ Ломает обход блокировок — ручной тумблер."""
    _reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters",
             "DisabledComponents", 0xFFFFFFFF)
    ps = (
        'Disable-NetAdapterBinding -Name "*" '
        '-ComponentID ms_tcpip6 -ErrorAction SilentlyContinue'
    )
    return _run(f'powershell -NoProfile -Command "{ps}"')


def ipv6_on():
    _reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters",
             "DisabledComponents", 0)
    ps = (
        'Enable-NetAdapterBinding -Name "*" '
        '-ComponentID ms_tcpip6 -ErrorAction SilentlyContinue'
    )
    return _run(f'powershell -NoProfile -Command "{ps}"')


def recall_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Policies\Microsoft\Windows\WindowsAI",
                 "DisableAIDataAnalysis", 0)
    return v == 1


def recall_off():
    _reg_set(r"HKCU:\Software\Policies\Microsoft\Windows\WindowsAI",
             "DisableAIDataAnalysis", 1)
    return _reg_set('HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\WindowsAI', 'DisableAIDataAnalysis', 1)


def recall_on():
    # ⚠ Раньше удалялась только ветка HKCU. Политика уровня системы
    # (HKLM) оставалась навсегда, то есть откат был неполным.
    _reg_del(r"HKCU:\Software\Policies\Microsoft\Windows\WindowsAI",
             "DisableAIDataAnalysis")
    return _reg_del('HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\WindowsAI', 'DisableAIDataAnalysis')


def camera_privacy_get() -> bool:
    v = _reg_read(
        r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\webcam",
        "Value", "Allow"
    )
    return str(v).lower() == "deny"


def camera_privacy_off():
    """⚠ Ручной — блокирует вебку во всех приложениях (Discord/OBS/Zoom)."""
    return _reg_set('HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\webcam', 'Value', 'Deny', 'String')


def camera_privacy_on():
    return _reg_set('HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\webcam', 'Value', 'Allow', 'String')


def mic_privacy_get() -> bool:
    v = _reg_read(
        r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone",
        "Value", "Allow"
    )
    return str(v).lower() == "deny"


def mic_privacy_off():
    """⚠ Ручной — блокирует микрофон во всех приложениях."""
    return _reg_set('HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\microphone', 'Value', 'Deny', 'String')


def mic_privacy_on():
    return _reg_set('HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\microphone', 'Value', 'Allow', 'String')


def fullscreen_opt_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"System\GameConfigStore",
                 "GameDVR_FSEBehaviorMode", 2)
    return v == 2


def fullscreen_opt_off():
    _reg_set(r"HKCU:\System\GameConfigStore", "GameDVR_FSEBehaviorMode", 2)
    _reg_set(r"HKCU:\System\GameConfigStore", "GameDVR_HonorUserFSEBehaviorMode", 1)
    _reg_set(r"HKCU:\System\GameConfigStore", "GameDVR_DXGIHonorFSEWindowsCompatible", 1)
    return _reg_set(r"HKCU:\System\GameConfigStore", "GameDVR_EFSEFeatureFlags", 0)


def fullscreen_opt_on():
    _reg_del(r"HKCU:\System\GameConfigStore", "GameDVR_FSEBehaviorMode")
    _reg_del(r"HKCU:\System\GameConfigStore", "GameDVR_HonorUserFSEBehaviorMode")
    _reg_del(r"HKCU:\System\GameConfigStore", "GameDVR_DXGIHonorFSEWindowsCompatible")
    return _reg_del(r"HKCU:\System\GameConfigStore", "GameDVR_EFSEFeatureFlags")


def delivery_opt_get() -> bool:
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization",
                 "DODownloadMode", 1)
    return v == 0


def delivery_opt_off():
    return _reg_set('HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\DeliveryOptimization', 'DODownloadMode', 0)


def delivery_opt_on():
    return _reg_del('HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\DeliveryOptimization', 'DODownloadMode')


def gamebar_tips_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\GameBar",
                 "ShowStartupPanel", 1)
    return v == 0


def gamebar_tips_off():
    _reg_set(r"HKCU:\Software\Microsoft\GameBar", "ShowStartupPanel", 0)
    return _reg_set(r"HKCU:\Software\Microsoft\GameBar", "UseNexusForGameBarEnabled", 0)


def gamebar_tips_on():
    # ⚠ Раньше возвращался только ShowStartupPanel, а
    # UseNexusForGameBarEnabled оставался в 0 навсегда.
    _reg_del(r"HKCU:\Software\Microsoft\GameBar", "ShowStartupPanel")
    return _reg_del(r"HKCU:\Software\Microsoft\GameBar", "UseNexusForGameBarEnabled")


_ps_cache = {}
_PS_TTL = 30.0


def _ps_get(cmd: str):
    """
    Выполняет PowerShell-команду для ЧТЕНИЯ состояния.

    ⚠ PowerShell стартует ~200-400 мс. Эти проверки вызываются
    при каждом обновлении вкладки, поэтому результат кэшируется.
    Для применения твиков используется _run() — она не кэшируется.
    """
    import time as _t

    now = _t.monotonic()
    hit = _ps_cache.get(cmd)
    if hit and (now - hit[0]) < _PS_TTL:
        return hit[1]

    value = None
    try:
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            shell=True, capture_output=True, timeout=8
        )
        value = (r.stdout or b"").decode("utf-8", errors="ignore").strip()
    except Exception:
        value = None

    _ps_cache[cmd] = (now, value)
    return value


def invalidate_ps_cache():
    """Сбросить кэш PowerShell-проверок."""
    return _ps_cache.clear()


def qos_get() -> bool:
    try:
        ps = (
            '(Get-NetAdapterBinding -ComponentID ms_pacer '
            '| Where-Object {$_.Enabled -eq $true}).Count'
        )
        out = _ps_get(ps)
        return out == "0"
    except Exception:
        return False


def qos_off():
    """⚠ Ломает обход блокировок — ручной тумблер."""
    ps = (
        'Disable-NetAdapterBinding -Name "*" '
        '-ComponentID ms_pacer -ErrorAction SilentlyContinue'
    )
    return _run(f'powershell -NoProfile -Command "{ps}"')


def qos_on():
    ps = (
        'Enable-NetAdapterBinding -Name "*" '
        '-ComponentID ms_pacer -ErrorAction SilentlyContinue'
    )
    return _run(f'powershell -NoProfile -Command "{ps}"')


def clipboard_sync_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Clipboard",
                 "EnableClipboardHistory", 1)
    return v == 0


def clipboard_sync_off():
    _reg_set(r"HKCU:\Software\Microsoft\Clipboard",
             "EnableClipboardHistory", 0)
    return _reg_set('HKCU:\\Software\\Microsoft\\Clipboard', 'CloudClipboardAutomaticUpload', 0)


def clipboard_sync_on():
    # ⚠ Раньше возвращался только EnableClipboardHistory, а
    # CloudClipboardAutomaticUpload оставался в 0 — то есть
    # после отката буфер обмена не синхронизировался между
    # устройствами навсегда.
    _reg_set(r"HKCU:\Software\Microsoft\Clipboard",
             "EnableClipboardHistory", 1)
    return _reg_set('HKCU:\\Software\\Microsoft\\Clipboard', 'CloudClipboardAutomaticUpload', 1)


def nearby_sharing_get() -> bool:
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Windows\CurrentVersion\CDP",
                 "NearShareChannelUserAuthzPolicy", 2)
    return v == 0


def nearby_sharing_off():
    _reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\CDP",
             "NearShareChannelUserAuthzPolicy", 0)
    return _reg_set('HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\CDP', 'RomeSdkChannelUserAuthzPolicy', 0)


def nearby_sharing_on():
    # ⚠ Раньше возвращался только NearShareChannelUserAuthzPolicy,
    # а RomeSdkChannelUserAuthzPolicy оставался в 0.
    _reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\CDP",
             "NearShareChannelUserAuthzPolicy", 2)
    return _reg_set('HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\CDP', 'RomeSdkChannelUserAuthzPolicy', 2)


# ============================================================
# СТАТУС
# ============================================================
def get_all_status() -> dict:
    try:
        return {
            "bing_search": bing_search_get(),
            "widgets": widgets_get(),
            "onedrive_explorer": onedrive_explorer_get(),
            "menu_delay": menu_delay_get(),
            "drag_full_windows": drag_full_windows_get(),
            "autorun": autorun_get(),
            "hibernate": hibernate_get(),
            "boot_timeout": boot_timeout_get(),
            "auto_reboot": auto_reboot_get(),
            "tcp_chimney": tcp_chimney_get(),
            "ecn": ecn_get(),
            "tcp_timestamps": tcp_timestamps_get(),
            "rss": rss_get(),
            "rsc": rsc_get(),
            "llmnr": llmnr_get(),
            "netbios": netbios_get(),
            "smb1": smb1_get(),
            "wpad": wpad_get(),
            "teredo": teredo_get(),
            "ipv6": ipv6_get(),
            "recall": recall_get(),
            "camera_privacy": camera_privacy_get(),
            "mic_privacy": mic_privacy_get(),
            "fullscreen_opt": fullscreen_opt_get(),
            "delivery_opt": delivery_opt_get(),
            "gamebar_tips": gamebar_tips_get(),
            "qos": qos_get(),
            "clipboard_sync": clipboard_sync_get(),
            "nearby_sharing": nearby_sharing_get(),
        }
    except Exception as e:
        print(f"[extra] Статус: {e}")
        return {}


def apply_all(allow_warnings: bool = False) -> dict:
    """
    БЕЗОПАСНЫЙ набор для FREE.
    Не трогает: IPv6, Teredo, ECN, TCP timestamps, QoS, DNS,
    камеру, микрофон, autotuning.

    ⚠ Раньше применялись все 16 безусловно, минуя compat.
    На этой машине (Win11 28000, 24H2+25H2) compat даёт warning:

      • widgets        — «Win11 24H2 защищает TaskbarDa (HKCU ACL)»,
                         то есть твик просто не срабатывает;
      • smb1           — «SMB1 удалён из Windows 11»;
      • fullscreen_opt — «FSO OFF ломает DirectFlip на 24H2».

    Из них smb1 и widgets — бесполезные, fullscreen_opt — вредный.
    Теперь спрашиваем apply_gate.
    """
    from . import compat

    result = {}

    for tid, fn in (
        ("bing_search", bing_search_off),
        ("widgets", widgets_off),
        ("onedrive_explorer", onedrive_explorer_off),
        ("menu_delay", menu_delay_off),
        ("drag_full_windows", drag_full_windows_off),
        ("autorun", autorun_off),
        ("llmnr", llmnr_off),
        ("netbios", netbios_off),
        ("smb1", smb1_off),
        ("wpad", wpad_off),
        ("recall", recall_off),
        ("fullscreen_opt", fullscreen_opt_off),
        ("delivery_opt", delivery_opt_off),
        ("gamebar_tips", gamebar_tips_off),
        ("clipboard_sync", clipboard_sync_off),
        ("nearby_sharing", nearby_sharing_off),
    ):
        reason = compat.apply_gate(tid, allow_warnings)
        result[tid] = f"пропущено: {reason}" if reason else _report(fn())

    return result


def revert_all() -> dict:
    result = {}
    result["bing_search"] = _report(bing_search_on())
    result["widgets"] = _report(widgets_on())
    result["onedrive_explorer"] = _report(onedrive_explorer_on())
    result["menu_delay"] = _report(menu_delay_on())
    result["drag_full_windows"] = _report(drag_full_windows_on())
    result["autorun"] = _report(autorun_on())
    result["llmnr"] = _report(llmnr_on())
    result["netbios"] = _report(netbios_on())
    result["smb1"] = _report(smb1_on())
    result["wpad"] = _report(wpad_on())
    result["recall"] = _report(recall_on())
    result["fullscreen_opt"] = _report(fullscreen_opt_on())
    result["delivery_opt"] = _report(delivery_opt_on())
    result["gamebar_tips"] = _report(gamebar_tips_on())
    result["clipboard_sync"] = _report(clipboard_sync_on())
    result["nearby_sharing"] = _report(nearby_sharing_on())
    # На всякий случай возвращаем DPI-совместимые настройки
    ipv6_on(); teredo_on(); ecn_on(); tcp_timestamps_on()
    qos_on(); dns_reset()
    return result
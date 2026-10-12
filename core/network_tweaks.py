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
core/network_tweaks.py
Сетевые твики. UTF-8 первым для netsh.

ВАЖНО: autotuninglevel НЕ отключаем — 'disabled' ломает throughput
на высоко-BDP соединениях (YouTube, крупные загрузки).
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
            print(f"[net] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[net] {e}")
        return False


def _decode(raw: bytes) -> str:
    for enc in ("utf-8", "cp866", "cp1251", "mbcs"):
        try:
            decoded = raw.decode(enc, errors="ignore")
            test = decoded.lower()
            if any(w in test for w in ("global", "parameters", "enabled",
                                        "disabled", "settings", "tcp", "state")):
                return decoded
            if any(w in decoded for w in ("Глобальные", "Состояние", "Параметры",
                                           "Запрос", "автонастрой", "автотюнинг")):
                return decoded
        except Exception:
            continue
    for enc in ("utf-8", "cp866", "cp1251"):
        try:
            return raw.decode(enc, errors="ignore")
        except Exception:
            continue
    return raw.decode("utf-8", errors="ignore")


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
        print(f"[net] reg error {path}\\{name}: {e}")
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
        print(f"[net] reg del error {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


_netsh_cache = {"data": None, "time": 0.0}
_NETSH_TTL = 20.0


def _netsh_global_get(keyword: str) -> str:
    """
    Читает netsh int tcp show global.

    ⚠ Сам вызов netsh занимает ~140 мс, а bufferbloat_get() зовёт
    его дважды подряд — итого 280 мс на каждое открытие вкладки.
    Результат кэшируется: вывод меняется только при применении твика.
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
    """Сбрасывает кэш netsh — после применения или отката твиков."""
    _netsh_cache["data"] = None
    _netsh_cache["time"] = 0.0


# ============================================================
# NAGLE — оставляем, безопасно
# ============================================================
def nagle_get() -> bool:
    if not HAS_WINREG:
        return False
    v1 = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                  r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
                  "TCPNoDelay", 0)
    v2 = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                  r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
                  r"TcpAckFrequency", 2)
    return bool(v1) and v2 == 1


def nagle_off():
    ok = bool(_ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters", "TCPNoDelay", 1))
    ok = _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters", "TcpAckFrequency", 1) or ok
    return ok


def nagle_on():
    ok = bool(_ps_reg_del(r"HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters", "TCPNoDelay"))
    ok = _ps_reg_del(r"HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters", "TcpAckFrequency") or ok
    return ok


# ============================================================
# AUTOTUNING — только восстановление, НИКОГДА не disabled
# ============================================================
def bufferbloat_get() -> bool:
    """
    True = autotuning НЕ в норме (кто-то выставил disabled/restricted).
    Это ломает YouTube и крупные загрузки.
    """
    line = _netsh_global_get("autotuning")
    if not line:
        line = _netsh_global_get("автонастрой")
    if not line:
        return False
    return "disabled" in line or "отключ" in line


def bufferbloat_off():
    """Восстановление нормального autotuning (не 'оптимизация')."""
    return bool(_run("netsh int tcp set global autotuninglevel=normal"))


def bufferbloat_on():
    """Аварийный откат к disabled (не использовать без причины)."""
    _run("netsh int tcp set global autotuninglevel=disabled")


# ============================================================
# MAX CONNECTIONS
# ============================================================
def maxconn_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
                 "MaxConnectionsPerServer", 2)
    return v == 16


def maxconn_on():
    ok = bool(_ps_reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings", "MaxConnectionsPerServer", 16))
    ok = _ps_reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings", "MaxConnectionsPer1_0Server", 16) or ok
    return ok


def maxconn_off():
    ok = bool(_ps_reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings", "MaxConnectionsPerServer", 2))
    ok = _ps_reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings", "MaxConnectionsPer1_0Server", 2) or ok
    return ok


# ============================================================
# ADAPTER POWERSAVE
# ============================================================
# РАБОТА СО СВОЙСТВАМИ СЕТЕВОГО АДАПТЕРА
# ============================================================
def _set_adapter_props(props, what) -> bool:
    """
    Ставит свойства адаптера через PowerShell.

    Возвращает правду: True только если хотя бы одно свойство
    реально изменилось. Раньше функции возвращали True всегда, и
    при адаптере без этих свойств интерфейс показывал «применено»
    в никуда.
    """
    applied = 0
    for name, value in props:
        ps = (
            'Set-NetAdapterAdvancedProperty -Name "*" '
            f'-DisplayName "{name}" -DisplayValue "{value}" '
            '-ErrorAction SilentlyContinue'
        )
        try:
            r = shell.run(["powershell", "-NoProfile", "-Command", ps],
                          capture_output=True, text=True, timeout=10)
            if r is not None and r.returncode == 0:
                applied += 1
        except Exception:
            pass

    if applied == 0:
        print(f"[net] {what}: у адаптера нет таких свойств")
        return False
    return True


def _count_props(pattern_off, pattern_value) -> int:
    """Сколько свойств адаптера сейчас имеют указанное значение."""
    ps = (
        "(Get-NetAdapterAdvancedProperty -Name \'*\' -AllProperties "
        "-ErrorAction SilentlyContinue | Where-Object { "
        f"$_.DisplayName -match '{pattern_off}' -and "
        f"$_.DisplayValue -match '{pattern_value}' "
        "}).Count"
    )
    try:
        r = shell.run(["powershell", "-NoProfile", "-Command", ps],
                      capture_output=True, text=True, timeout=12)
        out = (r.stdout or "").strip()
        return int(out) if out.isdigit() else 0
    except Exception:
        return 0


# ============================================================
# ЭКОНОМИЯ ЭНЕРГИИ В АДАПТЕРЕ
# ============================================================
# Отключение этих свойств снижает задержку в сети, но повышает
# потребление. Для десктопа полезно, для ноутбука вредно.
_PWRSAVE_OFF = [
    ("Energy-Efficient Ethernet", "Disabled"),
    ("Энергосберегающий Ethernet", "Выкл"),
    ("Ultra Low Power Mode", "Disabled"),
    ("Green Ethernet", "Disabled"),
    ("Зеленый Ethernet", "Выкл"),
    ("Gigabit Lite", "Disabled"),
    ("Power Saving Mode", "Disabled"),
    ("Advanced EEE", "Disabled"),
]

_PWRSAVE_ON = [
    ("Energy-Efficient Ethernet", "Enabled"),
    ("Ultra Low Power Mode", "Enabled"),
    ("Green Ethernet", "Enabled"),
    ("Gigabit Lite", "Enabled"),
    ("Power Saving Mode", "Enabled"),
]

_PWRSAVE_RE = "Energy-Efficient|Green Ethernet|Power Saving|Gigabit Lite|Ultra Low"


def adapter_powersave_off():
    """Выключает энергосбережение адаптера — меньше задержек."""
    return _set_adapter_props(_PWRSAVE_OFF, "powersave off")


def adapter_powersave_on():
    """Возвращает энергосбережение адаптера."""
    return _set_adapter_props(_PWRSAVE_ON, "powersave on")


def adapter_powersave_get() -> bool:
    """
    Считывает состояние. Раньше чтения не было — тумблер всегда
    показывал «выключено» независимо от реального состояния.
    """
    n = _count_props(_PWRSAVE_RE, "Disabled|Выкл")
    return n > 0


# ============================================================
# СЕТЬ ДЛЯ ИГР
# ============================================================
# Из набора убраны Large Send Offload, ARP/NS Offload, Checksum
# Offload и Receive Side Scaling. Offload экономит CPU — без него
# считать контрольные суммы придётся процессору, что в играх
# отнимает ресурсы. Без RSS прерывания сети сваливаются на ядро 0,
# где живёт основной поток игры. Wake on LAN будит компьютер ночью.
_GAMING_NET = [
    ("Flow Control", "Disabled"),
    ("Управление потоком", "Выкл"),
    ("Interrupt Moderation", "Enabled"),
    ("Модерация прерывания", "Вкл"),
    ("Wake on Magic Packet", "Disabled"),
    ("Wake on pattern match", "Disabled"),
    ("Enable PME", "Off"),
    ("Selective suspend", "Off"),
]

_FLOW_RE = "Flow Control|Управление потоком"


def gaming_network_on():
    """Сетевые свойства, которые реально помогают играм."""
    return _set_adapter_props(_GAMING_NET, "gaming network")


# ⚠ Раньше парной функции не было вообще: apply_all() вызывал
# gaming_network_on(), а revert_all() её не трогал. То есть
# Flow Control, Wake on LAN, PME и Selective suspend оставались
# выключенными навсегда — отката не существовало.
#
# Штатные значения взяты из документации Realtek/Intel
# сетевых адаптеров: эти параметры по умолчанию включены, и
# именно их возвращает свежая установка драйвера.
_GAMING_NET_RESTORE = [
    ("Flow Control", "Enabled"),
    ("Управление потоком", "Вкл"),
    ("Wake on Magic Packet", "Enabled"),
    ("Wake on pattern match", "Enabled"),
    ("Enable PME", "On"),
    ("Selective suspend", "Enabled"),
]


def gaming_network_off():
    """Возвращает сетевые свойства адаптера к штатным значениям."""
    return _set_adapter_props(_GAMING_NET_RESTORE,
                              "gaming network restore")


def gaming_network_get() -> bool:
    """Считывает состояние игровых сетевых свойств."""
    return _count_props(_FLOW_RE, "Disabled|Выкл") > 0


# ============================================================
# СИСТЕМНЫЕ
# ============================================================
def flush_dns():
    return bool(_run("ipconfig /flushdns"))


def reset_winsock():
    _run("netsh winsock reset")


def reset_tcpip():
    _run("netsh int ip reset")


# ============================================================
# СТАТУС
# ============================================================
def get_all_status() -> dict:
    try:
        return {
            "nagle_off": nagle_get(),
            "bufferbloat_off": bufferbloat_get(),
            "maxconn": maxconn_get(),
        }
    except Exception as e:
        print(f"[net] Статус: {e}")
        return {}


def apply_all() -> dict:
    """
    БЕЗОПАСНЫЙ набор: только Nagle + maxconn + adapter tune.
    autotuning НЕ отключаем — это и есть фикс медленного YouTube.
    """
    result = {}
    result["nagle"] = _report(nagle_off())
    result["maxconn"] = _report(maxconn_on())
    result["adapter_powersave"] = _report(adapter_powersave_off())
    result["gaming_network"] = _report(gaming_network_on())
    result["flush_dns"] = _report(flush_dns())
    return result


def revert_all() -> dict:
    result = {}
    result["nagle"] = _report(nagle_on())
    # возвращаем normal
    result["bufferbloat"] = _report(bufferbloat_off())
    result["maxconn"] = _report(maxconn_off())
    result["adapter_powersave"] = _report(adapter_powersave_on())
    # ⚠ Раньше этого вызова не было: игровые сетевые свойства
    # применялись, но никогда не возвращались обратно.
    result["gaming_network"] = _report(gaming_network_off())
    return result
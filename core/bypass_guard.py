"""
core/bypass_guard.py — защита обхода блокировок (Goodbye DPI / Zapret / VPN).

Симптомы сломанного обхода:
  • YouTube грузится медленно
  • Discord чаты коннектятся долго
  • VPN работает нестабильно, обрывается
  • Ряд сайтов через раз открывается

Причина — твики, конфликтующие с DPI-обходом:
  IPv6 OFF, ECN OFF, TCP Timestamps OFF, autotuning=disabled,
  форс-DNS (Cloudflare/Google), QoS off, Teredo off, MSS/Window вручную.

API:
  get_all_status()  → список {id, label, current, safe, broken}
  has_conflicts()   → True если хоть что-то сломано
  restore_all()     → вернуть все конфликтные значения к дефолту
  apply_all()       → синоним restore_all()
  revert_all()      → no-op
  get_status_text() → строка для UI
"""

import re
import winreg

from core.shell import run


# (key_id, label, hive, path, value_name, safe_value)
# safe_value is None → значение удаляется (дефолт Windows)
_TARGETS = [
    (
        "ipv6_components",
        "IPv6 (DisabledComponents)",
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters",
        "DisabledComponents",
        0,
    ),
    (
        "ecn",
        "ECN (EnableECN)",
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
        "EnableECN",
        1,
    ),
    (
        "tcp1323",
        "TCP Timestamps (Tcp1323Opts)",
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
        "Tcp1323Opts",
        3,
    ),
    (
        "autotuning",
        "TCP Autotuning (EnableAutoTuning)",
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
        "EnableAutoTuning",
        1,
    ),
    (
        "tcpwinsize",
        "TcpWindowSize",
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
        "TcpWindowSize",
        None,
    ),
    (
        "global_tcpwin",
        "GlobalMaxTcpWindowSize",
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
        "GlobalMaxTcpWindowSize",
        None,
    ),
    (
        "default_mss",
        "DefaultMSS",
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
        "DefaultMSS",
        None,
    ),
    (
        "qos_reserve",
        "QoS NonBestEffortLimit (Psched)",
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Policies\Microsoft\Windows\Psched",
        "NonBestEffortLimit",
        None,
    ),
    (
        "dns_socketpool",
        "Dnscache SocketPoolSize (взломанный)",
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Services\Dnscache\Parameters",
        "SocketPoolSize",
        None,
    ),
    (
        "dns_max_udp",
        "Dnscache MaximumUdpDatagramSize",
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Services\Dnscache\Parameters",
        "MaximumUdpDatagramSize",
        None,
    ),
    (
        "dns_cache_hash",
        "Dnscache CacheHashTableSize",
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Services\Dnscache\Parameters",
        "CacheHashTableSize",
        None,
    ),
]


def _read(hive, path, name):
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            v, _ = winreg.QueryValueEx(k, name)
            return v
    except (FileNotFoundError, OSError):
        return None


def _write(hive, path, name, value):
    with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(value))


def _delete(hive, path, name):
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
    except (FileNotFoundError, OSError):
        pass


def get_all_status():
    out = []
    for key_id, label, hive, path, name, safe in _TARGETS:
        cur = _read(hive, path, name)
        if safe is None:
            broken = cur is not None
        else:
            broken = cur is not None and cur != safe
        out.append({
            "id": key_id,
            "label": label,
            "current": cur,
            "safe": safe,
            "broken": broken,
        })
    return out


def has_conflicts():
    return any(s["broken"] for s in get_all_status())


def _restore_dns_dhcp():
    """Сбрасывает DNS всех интерфейсов на автоматический (DHCP)."""
    try:
        out = run("netsh interface show interface", check=False) or ""
    except Exception:
        return
    for line in out.splitlines():
        line = line.strip()
        if not line or line.lower().startswith(("admin", "---")):
            continue
        parts = re.split(r"\s{2,}", line, maxsplit=3)
        if len(parts) < 4:
            continue
        name = parts[3].strip()
        if not name:
            continue
        try:
            run(f'netsh interface ip set dns name="{name}" source=dhcp', check=False)
            run(f'netsh interface ipv6 set dns name="{name}" source=dhcp', check=False)
        except Exception:
            pass


def _restore_ipv6_binding():
    """Возвращает привязку ms_tcpip6 на всех адаптерах."""
    ps = (
        'Enable-NetAdapterBinding -Name "*" '
        '-ComponentID ms_tcpip6 -ErrorAction SilentlyContinue'
    )
    try:
        run(["powershell", "-NoProfile", "-Command", ps], check=False)
    except Exception:
        pass


def restore_all(only_if_conflicts: bool = True):
    """
    Возвращает все конфликтные значения в дефолт.
    Возвращает список id, которые были исправлены.

    ⚠ only_if_conflicts — важнее, чем кажется.

    Даже когда конфликтов нет, функция делала:
      • DNS всех адаптеров → dhcp (netsh interface ip/ipv6 set dns)
      • привязку ms_tcpip6 на всех адаптерах (PowerShell)
      • 6 глобальных параметров netsh: autotuninglevel=normal,
        ecncapability, timestamps, rss, chimney, teredo
      • ipconfig /flushdns

    То есть «Оптимизировать всё» молча трогал сеть у человека,
    который ничего не просил: он не включал Zapret, не ставил
    Cloudflare DNS и не менял TCP-параметры.

    Проверено на машине пользователя: конфликтов 0, а
    restore_all() всё равно сбрасывал DNS на всех адаптерах.

    Теперь по умолчанию функция сначала проверяет, есть ли
    хоть один конфликт, и если нет — возвращает пустой список,
    ничего не меняя. Прямой вызов с only_if_conflicts=False
    оставлен для кнопки «Починить обход блокировок» в
    настройках: там человек сам нажал и знает, что получит.
    """
    if only_if_conflicts:
        broken = [i for i in get_all_status() if i.get("broken")]
        if not broken:
            return []

    fixed = []
    for key_id, label, hive, path, name, safe in _TARGETS:
        cur = _read(hive, path, name)
        if safe is None:
            if cur is not None:
                _delete(hive, path, name)
                fixed.append(key_id)
        else:
            if cur is not None and cur != safe:
                _write(hive, path, name, safe)
                fixed.append(key_id)

    _restore_dns_dhcp()
    _restore_ipv6_binding()

    # netsh глобальные настройки TCP → дефолт
    try:
        run("netsh int tcp set global autotuninglevel=normal", check=False)
        run("netsh int tcp set global ecncapability=enabled", check=False)
        run("netsh int tcp set global timestamps=enabled", check=False)
        run("netsh int tcp set global rss=enabled", check=False)
        run("netsh int tcp set global chimney=default", check=False)
        run("netsh interface teredo set state default", check=False)
    except Exception:
        pass

    # Перезапуск DNS-кэша для применения
    try:
        run("ipconfig /flushdns", check=False)
    except Exception:
        pass

    return fixed


# --- совместимость с core/master.py ---

def apply_all():
    # применяется вместе с остальными твиками — только если
    # кто-то из них действительно сломал обход блокировок
    return restore_all(only_if_conflicts=True)


def revert_all():
    return []


def get_status_text():
    items = get_all_status()
    broken = [i for i in items if i["broken"]]
    if not broken:
        return "Обход блокировок: конфликтов нет ✓"
    lines = ["Обход блокировок: найдены конфликты ⚠"]
    for b in broken:
        lines.append(f"  • {b['label']}: {b['current']} → {b['safe']}")
    return "\n".join(lines)
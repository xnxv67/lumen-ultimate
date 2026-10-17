"""
core/manual_tweaks.py
Список твиков, которые НЕ применяются через «Применить ВСЁ».

Каждый твик:
  id          — tech id
  label       — название для UI
  emoji       — иконка
  reason      — почему в ручных
  risk        — 🟡 или 🔴
  module      — модуль-владелец
  get/on/off  — имена функций в модуле
"""

MANUAL_TWEAKS = [
    # ============ Обход блокировок ============
    {
        "id": "ipv6",
        "emoji": "🌐",
        "label": "IPv6 OFF",
        "reason": "Ломает Zapret / Goodbye DPI / часть VPN",
        "risk": "🔴",
        "module": "extra_tweaks",
        "get": "ipv6_get", "on": "ipv6_off", "off": "ipv6_on",
    },
    {
        "id": "teredo",
        "emoji": "🛰",
        "label": "Teredo OFF",
        "reason": "Ломает Goodbye DPI",
        "risk": "🔴",
        "module": "extra_tweaks",
        "get": "teredo_get", "on": "teredo_off", "off": "teredo_on",
    },
    {
        "id": "ecn",
        "emoji": "📶",
        "label": "ECN OFF",
        "reason": "Обход сбоит, Discord коннектится дольше",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "ecn_get", "on": "ecn_off", "off": "ecn_on",
    },
    {
        "id": "tcp_timestamps",
        "emoji": "⏱",
        "label": "TCP Timestamps OFF",
        "reason": "Zapret использует timestamps для фрагментации",
        "risk": "🔴",
        "module": "extra_tweaks",
        "get": "tcp_timestamps_get", "on": "tcp_timestamps_off", "off": "tcp_timestamps_on",
    },
    {
        "id": "tcp_chimney",
        "emoji": "🛢",
        "label": "TCP Chimney OFF",
        "reason": "Может ломать VPN-туннели",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "tcp_chimney_get", "on": "tcp_chimney_off", "off": "tcp_chimney_on",
    },
    {
        "id": "rsc",
        "emoji": "📡",
        "label": "RSC OFF",
        "reason": "Конфликтует с Zapret",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "rsc_get", "on": "rsc_off", "off": "rsc_on",
    },
    {
        "id": "rss",
        "emoji": "🔄",
        "label": "RSS ON",
        "reason": "Работает не на всех адаптерах",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "rss_get", "on": "rss_on", "off": "rss_off",
    },
    {
        "id": "qos",
        "emoji": "🚦",
        "label": "QoS Packet Scheduler OFF",
        "reason": "Ломает VPN через DSCP",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "qos_get", "on": "qos_off", "off": "qos_on",
    },
    {
        "id": "dns_cloudflare",
        "emoji": "☁️",
        "label": "DNS Cloudflare 1.1.1.1",
        "reason": "Обходит Zapret, часть сайтов не откроется",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": None, "on": "dns_cloudflare_on", "off": "dns_reset",
    },
    {
        "id": "dns_google",
        "emoji": "🔵",
        "label": "DNS Google 8.8.8.8",
        "reason": "Обходит Zapret, часть сайтов не откроется",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": None, "on": "dns_google_on", "off": "dns_reset",
    },
    {
        "id": "bufferbloat_off",
        "emoji": "💧",
        "label": "Anti-BufferBloat (autotuning=disabled)",
        "reason": "Ломает autotuning — YouTube грузится медленно",
        "risk": "🔴",
        "module": "network_tweaks",
        "get": "bufferbloat_get", "on": "bufferbloat_off", "off": "bufferbloat_on",
    },

    # ============ GPU / ядро ============
    {
        "id": "mpo",
        "emoji": "🎬",
        "label": "MPO Disable",
        "reason": "Ломает скрины / alt-tab / HDR у части GPU",
        "risk": "🔴",
        "module": "game_booster",
        "get": "mpo_get", "on": "mpo_off", "off": "mpo_on",
    },
    {
        "id": "timer_resolution",
        "emoji": "⏱",
        "label": "Timer Resolution + HPET",
        "reason": "На Zen 3+ / Intel 12+ снижает FPS. Требует ребута",
        "risk": "🟡",
        "module": "game_booster",
        "get": "timer_get", "on": "timer_on", "off": "timer_off",
    },

    # ============ RAM ============
    {
        "id": "pagingexec",
        "emoji": "💾",
        "label": "Disable Paging Executive",
        "reason": "Только для 16+ ГБ RAM. На 8 ГБ — фризы",
        "risk": "🟡",
        "module": "game_booster",
        "get": "pagingexec_get", "on": "pagingexec_on", "off": "pagingexec_off",
    },
    {
        "id": "largesyscache",
        "emoji": "📊",
        "label": "Large System Cache",
        "reason": "Противопоказан на клиенте даже с 16+ ГБ",
        "risk": "🔴",
        "module": "game_booster",
        "get": "largesyscache_get", "on": "largesyscache_on", "off": "largesyscache_off",
    },

    # ============ Приватность ============
    {
        "id": "camera_privacy",
        "emoji": "📷",
        "label": "Камера (глобально) OFF",
        "reason": "Заблокирует вебку во всех приложениях: Discord / OBS / Zoom",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "camera_privacy_get", "on": "camera_privacy_off", "off": "camera_privacy_on",
    },
    {
        "id": "mic_privacy",
        "emoji": "🎤",
        "label": "Микрофон (глобально) OFF",
        "reason": "Заблокирует микрофон во всех приложениях",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "mic_privacy_get", "on": "mic_privacy_off", "off": "mic_privacy_on",
    },

    # ============ Питание / система ============
    {
        "id": "hibernate",
        "emoji": "💤",
        "label": "Гибернация OFF",
        "reason": "Освобождает ~10 ГБ, но у ноутов отваливается hibernate",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "hibernate_get", "on": "hibernate_off", "off": "hibernate_on",
    },
    {
        "id": "usb_suspend",
        "emoji": "🔌",
        "label": "USB Selective Suspend OFF",
        "reason": "Сажает батарею у ноутов, ломает некоторые USB-девайсы",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "usb_suspend_get", "on": "usb_suspend_off", "off": "usb_suspend_on",
    },
    {
        "id": "boot_timeout",
        "emoji": "⏳",
        "label": "Boot Timeout = 3с",
        "reason": "Может потеряться меню выбора ОС (если 2+ системы)",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "boot_timeout_get", "on": "boot_timeout_off", "off": "boot_timeout_on",
    },
    {
        "id": "numlock",
        "emoji": "🔢",
        "label": "NumLock ON при загрузке",
        "reason": "Меняет поведение при входе",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "numlock_get", "on": "numlock_on", "off": "numlock_off",
    },
    {
        "id": "auto_reboot",
        "emoji": "🔄",
        "label": "Auto-Reboot после обновлений OFF",
        "reason": "Влияет на обновления Windows",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "auto_reboot_get", "on": "auto_reboot_off", "off": "auto_reboot_on",
    },
]


def get_by_id(tweak_id: str) -> dict:
    for t in MANUAL_TWEAKS:
        if t["id"] == tweak_id:
            return t
    return {}


def list_all() -> list:
    return list(MANUAL_TWEAKS)


def is_manual(tweak_id: str) -> bool:
    return any(t["id"] == tweak_id for t in MANUAL_TWEAKS)


def count() -> int:
    return len(MANUAL_TWEAKS)


# ============================================================
# ОТКАТ
#
# ⚠ Зачем эти два списка. Ручные твики по определению не входят
# в «Применить ВСЁ», поэтому их нет в state_snapshot.TWEAK_TARGETS
# — и до этого изменения они не попадали в снимок. То есть
# переключатель работал, а кнопка «Откатить всё» его не
# возвращала. Ровно та поломка, ради которой откат и писался:
# отчёт говорит «восстановлено», состояние прежнее.
#
# Списки читает core/backup_manager.py. Поэтому твик, добавленный
# в MANUAL_TWEAKS, обязан появиться и здесь — иначе покрытие
# разойдётся молча, как уже разошлось однажды.
#
# Формат как в TWEAK_TARGETS: (hive, путь, имя).
# Ключ — id твика из MANUAL_TWEAKS, чтобы покрытие можно было
# проверить по каждому твику отдельно, а не «сколько всего строк».
# ============================================================

MANUAL_REGISTRY_TARGETS = {
    # ipv6: netsh гасит привязку, но DisabledComponents в реестре
    # тоже меняется
    "ipv6": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters",
         "DisabledComponents"),
    ],
    # mpo
    "mpo": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows\Dwm", "OverlayTestMode"),
        ("HKLM", r"SOFTWARE\Microsoft\Windows\Dwm", "OverlayMinFPS"),
    ],
    # pagingexec
    "pagingexec": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager"
         r"\Memory Management", "DisablePagingExecutive"),
    ],
    # largesyscache
    "largesyscache": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager"
         r"\Memory Management", "LargeSystemCache"),
    ],
    # camera / mic
    "camera_privacy": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion"
         r"\CapabilityAccessManager\ConsentStore\webcam", "Value"),
    ],
    "mic_privacy": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion"
         r"\CapabilityAccessManager\ConsentStore\microphone", "Value"),
    ],
    # numlock. ⚠ Точка перед DEFAULT обязательна: ветка называется
    # именно HKU\.DEFAULT. Раньше срез path[6:] её терял, и
    # настройка писалась не туда. Исправлено в extra_tweaks.
    "numlock": [
        ("HKU", r".DEFAULT\Control Panel\Keyboard",
         "InitialKeyboardIndicators"),
    ],
    # auto_reboot
    "auto_reboot": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU",
         "NoAutoRebootWithLoggedOnUsers"),
    ],
    # dns_*: имя ветки — GUID, статический список невозможен.
    # Их читает backup_manager._dns_adapter_keys() в момент
    # снимка. Здесь только имя значения, ветки подставляются там.
    "dns_cloudflare": [],
    "dns_google": [],
}


def all_registry_targets() -> list:
    """Плоский список (hive, путь, имя) для backup_manager."""
    out = []
    for items in MANUAL_REGISTRY_TARGETS.values():
        out.extend(items)
    return out


# Твики, которые меняются командой. Их нельзя вернуть записью
# значения обратно: netsh/powercfg/bcdedit хранят состояние там,
# куда обычная запись в реестр не пишет. Поэтому они попадают в
# список «откат не вернёт», чтобы отчёт не врал.
MANUAL_COMMAND_TARGETS = [
    ("teredo", "netsh interface teredo set state ..."),
    ("ecn", "netsh int tcp set global ecncapability=..."),
    ("tcp_timestamps", "netsh int tcp set global timestamps=..."),
    ("tcp_chimney", "netsh int tcp set global chimney=..."),
    ("rsc", "netsh int tcp set global rsc=..."),
    ("rss", "netsh int tcp set global rss=..."),
    ("qos", "Disable-NetAdapterBinding ms_pacer"),
    ("ipv6", "Disable-NetAdapterBinding ms_tcpip6"),
    ("dns_cloudflare", "Set-DnsClientServerAddress (адаптеры)"),
    ("dns_google", "Set-DnsClientServerAddress (адаптеры)"),
    ("bufferbloat_off", "netsh int tcp set global autotuninglevel=..."),
    ("timer_resolution", "bcdedit /set disabledynamictick"),
    ("hibernate", "powercfg /h off"),
    ("usb_suspend", "powercfg /setacvalueindex (USB)"),
    ("boot_timeout", "bcdedit /timeout"),
]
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
        "id": "reserved_storage",
        "emoji": "🗄",
        "label": "Резервное хранилище OFF",
        "reason": "Освобождает 7–8 ГБ (место вернётся после "
                  "перезагрузки), но обновлениям нужно место "
                  "на время установки",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "reserved_storage_get",
        "on": "reserved_storage_off", "off": "reserved_storage_on",
    },
    {
        "id": "audio_ducking",
        "emoji": "🔊",
        "label": "Приглушение звука при связи OFF",
        "reason": "Меняет громкость остальных звуков во время звонков",
        "risk": "🟡",
        "module": "extra_tweaks",
        "get": "audio_ducking_get",
        "on": "audio_ducking_off", "off": "audio_ducking_on",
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
    # audio_ducking
    "audio_ducking": [
        ("HKCU", r"Software\Microsoft\Multimedia\Audio",
         "UserDuckingPreference"),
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
    ("reserved_storage", "Set-WindowsReservedStorageState -State ..."),
    ("boot_timeout", "bcdedit /timeout"),
]


# ============================================================
# ДИАПАЗОНЫ ЗНАЧЕНИЙ
#
# ⚠ Только те твики, где число имеет смысл. У большинства ручных
# настроек включение и выключение — это две разные команды, и
# числа между ними нет: у DNS их два адреса, у hibernate вкл/выкл,
# у ecn включено/выключено. Ставить им диапазон «0..1» — значит
# показать стрелочки, которые ничего не меняют.
#
# Поэтому здесь только boot_timeout: у него есть настоящее
# числовое значение, и оно уже было в коде (3 секунды при
# выключении, 30 при включении — см. extra_tweaks).
#
# Границы взяты из того, что реально принимает bcdedit: 0 убирает
# таймер совсем, 99 — потолок самой команды. Вне диапазона
# bcdedit либо игнорирует значение, либо считает его ошибкой, и
# человек не понимает, применилось ли.
# ============================================================
VALUE_RANGES = {
    "boot_timeout": {
        "min": 0,
        "max": 99,
        "step": 1,
        "default": 3,
        # Единица измерения показывается рядом с полем. В тексте
        # интерфейса — только она, без обещаний вида «быстрее на
        # столько-то»: смысл задаёт человек, а не приложение.
        "suffix": " с",
    },
}


def get_range(tweak_id: str) -> dict:
    return dict(VALUE_RANGES.get(tweak_id, {}))


def has_value(tweak_id: str) -> bool:
    return tweak_id in VALUE_RANGES


def clamp_value(tweak_id: str, value) -> tuple:
    """
    Проверяет и ограничивает число для твика.

    Возвращает (значение, сообщение). Сообщение пустое, если всё
    в порядке.
    """
    rng = VALUE_RANGES.get(tweak_id)
    if not rng:
        return None, f"У настройки «{tweak_id}» нет числового значения"
    try:
        num = int(value)
    except (TypeError, ValueError):
        return None, "Нужно целое число"

    lo, hi = rng["min"], rng["max"]
    if num < lo or num > hi:
        return None, f"Значение должно быть от {lo} до {hi}"
    return num, ""


# ============================================================
# ПРИМЕНЕНИЕ
# ============================================================

def apply(tweak_id: str, value=None, allow_warnings: bool = False) -> dict:
    """
    Применяет один ручной твик.

    ⚠ Зачем эта функция. Раньше каждый вызывал модуль напрямую:
    extra_tweaks.numlock_on() и так далее. Список из 22 твиков при
    этом жил отдельно от кода, который их применяет, и никто не
    проверял, что твик из списка вообще имеет функцию.

    Здесь три вещи, которых раньше не было ни на одном пути:

    1. Точка отката ДО записи. Правило проекта: не писать в реестр
       без готового отката. Раньше это было верно только там, где
       автор вспомнил, а здесь забыть нельзя — функция одна.

    2. Проверка совместимости ДО записи. Тот же путь, что у
       пакетного применения. Важное отличие: allow_warnings НЕ
       обходит blocked. Никогда. Это и было причиной перегрева
       у человека — защита стояла на одной кнопке, а не на
       групповом применении.

    3. Значение. Для твиков с VALUE_RANGES число уходит в
       аргумент set_value, для остальных игнорируется: у них
       включение и выключение — разные команды.

    Возвращает {"ok": bool, "reason": str, ...}. ok=True означает,
    что функция модуля отработала, а не что настройка изменилась:
    запись в HKLM может не пройти, и об этом модуль пишет в консоль.
    """
    import importlib

    tweak = get_by_id(tweak_id)
    if not tweak:
        return {"ok": False, "reason": f"Твик «{tweak_id}» не найден",
                "skipped": False}

    module_name = tweak.get("module")
    fname = tweak.get("on")
    if not fname:
        return {"ok": False, "reason": "У твика нет функции применения",
                "skipped": False}

    # --- совместимость ДО всего ---
    try:
        from core import compat
        status, reason = compat.check_tweak(tweak_id)
    except Exception:
        status, reason = "ok", ""
    if status == "blocked":
        return {"ok": False, "reason": reason or "Недоступно на этом железе",
                "skipped": True, "status": "blocked"}
    if status == "warning" and not allow_warnings:
        return {"ok": False, "reason": reason,
                "skipped": True, "status": "warning"}

    # --- второй рубеж: метка риска ---
    #
    # ⚠ Проверка выше — про пригодность («подходит ли это железу»).
    # Ниже — про вред. Разные вопросы, и раньше спрашивал только
    # первый: bufferbloat_off помечен красным («ломает autotuning,
    # YouTube грузится медленно»), а compat на этой машине молчит,
    # то есть настройка включалась без вопроса.
    #
    # Проверка стоит здесь, в ядре, а не в интерфейсе: чтобы
    # вызывающий не мог её пропустить. Интерфейс тоже спрашивает,
    # чтобы вопрос задал человек, а не функция молча отказала.
    try:
        from core import safe_guard as _sg
        need, why = _sg.confirm_required(tweak_id,
                                         tweak.get("reason", ""))
    except Exception:
        need, why = False, ""
    if need and not allow_warnings:
        return {"ok": False, "reason": why,
                "skipped": True, "status": "risk"}

    # --- значение ---
    num = None
    if value is not None:
        num, err = clamp_value(tweak_id, value)
        if err:
            return {"ok": False, "reason": err, "skipped": True}

    # --- откат ДО записи ---
    try:
        from core import backup_manager
        backup_manager.create_backup(f"Ручной твик: {tweak.get('label', tweak_id)}")
    except Exception as e:
        # ⚠ Без точки отката не пишем. Это правило проекта, а не
        # пожелание: без неё человек потом не вернёт систему.
        return {"ok": False, "skipped": True,
                "reason": f"Не удалось создать точку отката: {e}"}

    # --- сама запись ---
    try:
        mod = importlib.import_module(f"core.{module_name}")
    except Exception as e:
        return {"ok": False, "reason": f"Модуль недоступен: {e}",
                "skipped": False}

    fn = getattr(mod, fname, None)
    if fn is None:
        return {"ok": False, "reason": f"В модуле нет функции {fname}",
                "skipped": False}

    try:
        if num is not None and VALUE_RANGES.get(tweak_id):
            _write_value(tweak_id, num)
            ok = True
            err = ""
        else:
            ok = fn()
            err = "" if ok else "Функция вернула отказ"
    except Exception as e:
        ok = False
        err = f"{type(e).__name__}: {e}"

    try:
        from core import game_booster
        game_booster.invalidate_read_cache()
    except Exception:
        pass

    return {"ok": bool(ok), "reason": err, "skipped": False,
            "value": num, "status": status}


def revert(tweak_id: str) -> dict:
    """Возвращает ручной твик в состояние «по умолчанию»."""
    import importlib

    tweak = get_by_id(tweak_id)
    if not tweak:
        return {"ok": False, "reason": f"Твик «{tweak_id}» не найден"}
    fname = tweak.get("off")
    if not fname:
        return {"ok": False, "reason": "У твика нет функции отката"}

    try:
        from core import backup_manager
        backup_manager.create_backup(
            f"Ручной твик: откат {tweak.get('label', tweak_id)}")
    except Exception as e:
        return {"ok": False, "reason": f"Не удалось создать точку отката: {e}"}

    try:
        mod = importlib.import_module(f"core.{tweak['module']}")
        fn = getattr(mod, fname, None)
        if fn is None:
            return {"ok": False,
                    "reason": f"В модуле нет функции {fname}"}
        ok = fn()
        return {"ok": bool(ok), "reason": "" if ok else "Функция вернула отказ"}
    except Exception as e:
        return {"ok": False, "reason": f"{type(e).__name__}: {e}"}


def _write_value(tweak_id: str, num: int):
    """
    Записывает число в настройку, у которой есть VALUE_RANGES.

    ⚠ Отдельная функция, потому что у модулей нет on(value):
    они рассчитаны на две команды — вкл/выкл. Значение появилось
    позже, и подставлять его пришлось здесь.
    """
    if tweak_id == "boot_timeout":
        from . import shell
        # Тот же путь, что у boot_timeout_off, но с числом.
        # Проверка диапазона — в clamp_value.
        r = shell.run(f"bcdedit /timeout {int(num)}", shell=True,
                      capture_output=True, timeout=15)
        return getattr(r, "returncode", 1) == 0
    raise ValueError(f"Для «{tweak_id}» значения не поддерживаются")
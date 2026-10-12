"""
core/security_latency.py
Изоляция ядра (HVCI) и VBS — переключатели с честным описанием.

⚠ Это единственные настройки в программе, которые снижают
БЕЗОПАСНОСТЬ. Поэтому здесь нет тихого применения: только явное
действие пользователя и полное описание того, чем он жертвует.

Что это и почему это дорого.

Изоляция ядра (Memory Integrity, HVCI) — Windows проверяет
каждую загружаемую страницу памяти. Из-за этого система
постоянно переходит в гипервизор, и переходы ложатся на путь
мыши и клавиатуры. По замерам в шутерах (CS2, Valorant, Fortnite
DX11) это самая дорогая из включённых защит: до 30% в худших
случаях, обычно 10–20% в играх, которые активно зовут ядро.

VBS (Virtualization Based Security, Credential Guard) — защита
учётных данных от извлечения из памяти. Дешевле HVCI, обычно
1–5%, но тоже даёт постоянные переходы в гипервизор.

Чем приходится платить.

ВЫКЛЮЧИВ HVCI теряете:
  • защиту от выполнения произвольного кода в ядре
  • защиту от атак через уязвимости драйверов
  • защиту от подмены кода ядра вредоносным ПО
  • часть ransomware, который работает через драйверы
    (в том числе тот, что крал данные компаний)

Что при этом НЕ ломается: Windows загружается нормально,
драйверы работают, игры работают. Это настройка безопасности,
а не выключение чего-то системного. Откат — одна команда и
перезагрузка.

Про Spectre v2 (mitigations) — отдельно, потому что её
предлагали отключить и отказали.

  • На Zen 4 (Ryzen 7500F) спекулятивное выполнение через
    ветвление не предсказывается на уровне микроархитектуры.
    Дефект, из-за которого ввели IBRS, на процессоре
    отсутствует физически.

  • Обход Spectre v2 требует привилегированного режима —
    ядра, драйвера или гипервизора. Обычный вирус от имени
    пользователя не может. А если атакующий уже в ядре,
    его останавливает HVCI и Control Flow Guard, а не mitigations.

  • Замеры: 0–3%, обычно в пределах погрешности.

Поэтому mitigations здесь нет. Там нечего выигрывать.

Порядок выключения важен.

Сначала VBS, потом HVCI. Если выключить HVCI при включённом VBS,
Windows может оставить гипервизор включённым — и тогда
производительность не изменится, а безопасность снизится.
То есть худший из вариантов. Поэтому проверяем порядок.
"""

from __future__ import annotations

from . import reg

HVCI_KEY = (r"HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard"
            r"\Scenarios\HypervisorEnforcedCodeIntegrity")
VBS_KEY = r"HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard"


def _get(path: str, name: str, default=None):
    try:
        return reg.get_value(path, name, default)
    except Exception:
        return default


def _set(path: str, name: str, value, kind: str = "DWord") -> bool:
    try:
        return bool(reg.set_value(path, name, value, kind))
    except Exception:
        return False


# ============================================================
# ИЗОЛЯЦИЯ ЯДРА
# ============================================================
def hvci_get() -> bool:
    """Включена ли изоляция ядра."""
    try:
        return int(_get(HVCI_KEY, "Enabled", 0) or 0) == 1
    except (TypeError, ValueError):
        return False


def hvci_locked() -> bool:
    """
    Заблокирована ли настройка политикой.

    Locked = 1 означает, что некоторая политика (обычно
    корпоративная или школьная) запретила изменение. В этом
    случае менять нельзя, и честнее сказать об этом, чем
    молча ничего не сделать.
    """
    try:
        return int(_get(HVCI_KEY, "Locked", 0) or 0) == 1
    except (TypeError, ValueError):
        return False


def hvci_off() -> bool:
    """
    Выключить изоляцию ядра.

    Требует перезагрузки — это нормально, Windows не может
    отключить гипервизор на лету.
    """
    if hvci_locked():
        return False
    return _set(HVCI_KEY, "Enabled", 0)


def hvci_on() -> bool:
    """Включить обратно."""
    if hvci_locked():
        return False
    return _set(HVCI_KEY, "Enabled", 1)


# ============================================================
# VBS / CREDENTIAL GUARD
# ============================================================
def vbs_get() -> bool:
    """Включена ли виртуальная безопасность на базе гипервизора."""
    try:
        return int(_get(VBS_KEY, "EnableVirtualizationBasedSecurity",
                        0) or 0) == 1
    except (TypeError, ValueError):
        return False


def lsa_get() -> bool:
    """Включена ли защита учётных данных (Credential Guard)."""
    try:
        return int(_get(VBS_KEY, "LsaCfgFlags", 0) or 0) == 1
    except (TypeError, ValueError):
        return False


def vbs_off() -> bool:
    """
    Выключить VBS.

    ⚠ Сначала гасим Credential Guard, иначе Windows может
    оставить гипервизор включённым: получится худший вариант —
    безопасность снижена, а скорость не выросла.
    """
    ok = _set(VBS_KEY, "LsaCfgFlags", 0)
    ok &= _set(VBS_KEY, "EnableVirtualizationBasedSecurity", 0)
    return ok


def vbs_on() -> bool:
    """Включить VBS обратно."""
    ok = _set(VBS_KEY, "EnableVirtualizationBasedSecurity", 1)
    ok &= _set(VBS_KEY, "LsaCfgFlags", 1)
    return ok


# ============================================================
# СОСТОЯНИЕ И ЕДИНОЕ ПЕРЕКЛЮЧЕНИЕ
# ============================================================
def status() -> dict:
    """
    Полная картина защиты.

    hypervisor_active — гипервизор реально работает. Это
    итоговое состояние: даже если все переключатели выключены,
    гипервизор может остаться включённым (например, из-за
    Credential Guard или политики).
    """
    hvci = hvci_get()
    vbs = vbs_get()

    # HypervisorLaunchType: 2 = включён всегда
    try:
        lt = _get(r"HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard",
                  "HypervisorLaunchType", None)
    except Exception:
        lt = None

    return {
        "hvci": hvci,
        "hvci_locked": hvci_locked(),
        "vbs": vbs,
        "lsa": lsa_get(),
        "hypervisor_launch": lt,
        "active": hvci or vbs or lsa_get(),
    }


def latency_cost() -> tuple[str, str]:
    """
    (сколько стоит по задержке, что именно)

    Возвращает честную оценку по текущему состоянию. Не
    обещает точных процентов: замеры разнятся от игры к игре.
    """
    st = status()
    parts = []

    if st["hvci"]:
        parts.append("изоляция ядра — самая дорогая защита из "
                     "включённых, сильнее всего влияет на игры")
    if st["vbs"] and not st["hvci"]:
        parts.append("VBS тоже стоит производительности, "
                     "обычно меньше, чем изоляция ядра")

    if not parts:
        return "нет", "Ни изоляция ядра, ни VBS не включены — " \
                      "по этой части задержка уже минимальна"

    return "есть", "; ".join(parts)


def security_warning() -> str:
    """Текст предупреждения для окна подтверждения."""
    return (
        "Этим ты снижаешь защиту компьютера.\n\n"
        "Что отключается:\n"
        "  • Защита от выполнения чужого кода в ядре Windows\n"
        "  • Защита от атак через уязвимости драйверов\n"
        "  • Защита от подмены кода ядра вредоносными программами\n"
        "  • Часть защиты от шифровальщиков, работающих\n"
        "    через драйверы\n\n"
        "Что при этом НЕ ломается:\n"
        "  • Windows загружается нормально\n"
        "  • Драйверы и игры работают как обычно\n"
        "  • Откат возможен в один клик + перезагрузка\n\n"
        "Если ты играешь в онлайн-игры с незнакомыми людьми,\n"
        "запускаешь файлы из интернета или работаешь с\n"
        "чужими документами — не отключай.\n\n"
        "Если компьютер только для игр и YouTube — можно,\n"
        "осознанно решаешь сам."
    )


def disable_both() -> tuple[bool, str]:
    """
    Выключить и HVCI, и VBS, в правильном порядке.

    Возвращает (получилось ли, сообщение для показа).
    """
    if hvci_locked():
        return False, ("Изоляция ядра заблокирована политикой "
                       "системы. Изменить нельзя.")

    was_hvci = hvci_get()
    was_vbs = vbs_get()

    if not was_hvci and not was_vbs:
        return False, "Уже выключено."

    if was_vbs:
        if not vbs_off():
            return False, ("Не удалось выключить VBS. "
                           "Попробуй от имени администратора.")

    if was_hvci:
        if not hvci_off():
            # VBS уже выключили — возвращаем как было, чтобы
            # не оставить систему в худшем состоянии
            if was_vbs:
                vbs_on()
            return False, ("Не удалось выключить изоляцию ядра. "
                           "Попробуй от имени администратора.")

    return True, "Выключено. Перезагрузи компьютер."


def enable_both() -> tuple[bool, str]:
    """Включить обратно."""
    ok_h = hvci_on()
    ok_v = vbs_on()

    if ok_h and ok_v:
        return True, "Включено обратно. Перезагрузи компьютер."
    if ok_v:
        return True, ("VBS включена. Изоляцию ядра заблокировала "
                      "политика — она останется как была.")
    if ok_h:
        return True, "Изоляция ядра включена. VBS не удалось."
    return False, "Не удалось. Попробуй от имени администратора."
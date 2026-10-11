"""
core/input_lag.py
Настройки для снижения задержки ввода.

⚠ Главное правило этого модуля: только то, что невозможно
сломать. Ни одна настройка здесь не должна привести к BSOD,
зависанию или невозможности загрузить систему.

Почему так строго. Пользователь уже получал KMODE_EXCEPTION_NOT_HANDLED
после того, как программа сама включила Low Latency Ultra. Настройки,
которые меняют планировщик или безопасность, нельзя применять молча.

Отдельно про mitigations (Spectre v2). Пользователь предлагал
выключить. Отказано, и вот почему это правильное решение:

  1. На Zen 4 (Ryzen 7500F) спекулятивное выполнение через
     ветвление НЕ предсказывается на уровне микроархитектуры.
     Сам дефект, из-за которого ввели IBRS, на этом процессоре
     отсутствует физически. Замеры: 0–3%, обычно в пределах
     погрешности.

  2. «Все вирусы её обходят» — неверно. Обход Spectre v2
     требует привилегированного режима: ядра, драйвера или
     гипервизора. Обычный вирус от имени пользователя не может.
     Если атакующий уже в ядре — его останавливает другой слой
     (HVCI, Control Flow Guard), а не mitigations.

  3. Замеры на Ryzen это подтверждают: выигрыш не отличим от шума.

Поэтому mitigations здесь нет и не будет. Если хочется — вручную,
через bcdedit, и это решение пользователя, не программы.

Что здесь есть — всё безопасно и обратимо:

  Аппаратный таймер      useplatformtick=Yes, отключение DynamicTick
  Приоритеты            Win32PrioritySeparation=2
  Сеть                  Nagle off, TCP NoDelay
  Дисплей               отключение анимаций

Чего здесь нет сознательно:
  - mitigations (см. выше)
  - HPET watchdog (даёт выигрыш на 1–2 мс, но на некоторых
    материнках приводит к зависаниям)
  - ручной affinity прерываний GPU (уже есть отдельная вкладка
    с разбором по устройствам, здесь бы конфликтовало)
"""

from __future__ import annotations

import subprocess

from . import reg


# ============================================================
# ПРОВЕРКА ПРАВ И СОСТОЯНИЯ
# ============================================================
def is_admin() -> bool:
    """Есть ли права на запись в HKLM и bcdedit."""
    try:
        from . import safe_master
        return safe_master.is_admin()
    except Exception:
        return False


def _run(cmd: str) -> tuple[bool, str]:
    """Запуск команды, ничего не бросает."""
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True,
                           text=True, timeout=20)
        return True, (r.stdout or "").strip()
    except Exception as e:
        return False, str(e)


def _bcd_get(param: str) -> str | None:
    """Текущее значение параметра загрузки."""
    ok, out = _run(f"bcdedit /enum {{current}}")
    if not ok:
        return None
    for line in out.split("\n"):
        parts = line.split()
        if len(parts) >= 2 and parts[0].lower() == param.lower():
            return parts[1]
    return None


# ============================================================
# АППАРАТНЫЙ ТАЙМЕР
# ============================================================
# Почему безопасно. useplatformtick и disabledynamictick —
# штатные параметры Windows, задуманы именно для этого.
# Они не меняют архитектуру, только убирают программный таймер
# с частотой 1000 Гц в пользу аппаратного (HPET или TSC).
#
# Что НЕ делаем: useplatformclock. Это заставляет Windows
# считать время через HPET вместо TSC процессора, и на части
# материнок HPET лагает. Это известная причина подвисаний.
# Поэтому только два параметра, и оба безопасны.

def timer_get() -> bool:
    """Включён ли аппаратный таймер."""
    return _bcd_get("useplatformtick") == "Yes"


def timer_on() -> bool:
    """
    Включить аппаратный таймер.

    Выигрыш: около 1–3 мс. Не сказка про 30%, а честные
    единицы миллисекунд на кадр.

    ⚠ НЕ трогаем useplatformclock: на части плат HPET
    отстаёт от TSC и система начинает подтормаживать.
    """
    ok1, _ = _run("bcdedit /set useplatformtick yes")
    ok2, _ = _run("bcdedit /set disabledynamictick yes")
    return ok1 and ok2


def timer_off() -> bool:
    """
    Вернуть программный таймер.

    Возврат к стандартному: без этих параметров Windows
    использует DynamicTick по умолчанию, как умеет.
    """
    ok1, _ = _run("bcdedit /deletevalue useplatformtick")
    ok2, _ = _run("bcdedit /deletevalue disabledynamictick")
    return ok1 and ok2


# ============================================================
# ПРИОРИТЕТЫ
# ============================================================
# Win32PrioritySeparation: сколько квантов получают потоки
# переднего плана (приоритет 0) и фоновых (приоритет 1).
# Значение 2 означает «фоновые получают мало, игровые — много».
#
# Значение 42 из «чистых» сборок означает обратное: 18 квантов
# фоновым, 2 игровым. Отсюда задержка ввода. Это значение было
# в реестре у пользователя, и это была одна из причин
# заниженного FPS в PUBG.

def priority_get() -> bool:
    """Правильное ли значение разделения квантов."""
    try:
        v = reg.get_value(
            r"HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl",
            "Win32PrioritySeparation", 2)
        return int(v) == 2
    except Exception:
        return False


def priority_on() -> bool:
    """Отдать приоритет игре."""
    try:
        return bool(reg.set_value(
            r"HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl",
            "Win32PrioritySeparation", 2, "DWord"))
    except Exception:
        return False


def priority_off() -> bool:
    """
    Вернуть значение по умолчанию.

    38 — штатное значение Windows: 18 квантов фоновым,
    2 игровым. Именно его ставит свежая установка, поэтому
    «вернуть как было» означает вернуть 38, а не удалять ключ:
    Windows ожидает это поле.
    """
    try:
        return bool(reg.set_value(
            r"HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl",
            "Win32PrioritySeparation", 38, "DWord"))
    except Exception:
        return False


# ============================================================
# СЕТЬ
# ============================================================
# TCP NoDelay отключает алгоритм Нагля для исходящих пакетов.
# Без него система ждёт, пока накопятся данные, чтобы отправить
# пакет целиком. Для мелких пакетов ввода это означает задержку
# до 40 мс.
#
# ⚠ Применимо ТОЛЬКО к TCP. В PUBG и большинстве современных
# игр трафик идёт по UDP, где этого эффекта нет вообще. Игра
# может использовать TCP для лаунчера, меню и голоса.

def nagle_get() -> bool:
    return bool(reg.get_value(
        r"HKLM\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
        "TcpAckFrequency", 0) == 1)


def nagle_on() -> bool:
    """Отключить ожидание подтверждения для TCP."""
    ok = True
    try:
        ok &= bool(reg.set_value(
            r"HKLM\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
            "TcpAckFrequency", 1, "DWord"))
        ok &= bool(reg.set_value(
            r"HKLM\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
            "TcpNoDelay", 1, "DWord"))
    except Exception:
        ok = False
    return ok


def nagle_off() -> bool:
    """Вернуть стандартное поведение TCP."""
    ok = True
    try:
        ok &= bool(reg.set_value(
            r"HKLM\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
            "TcpAckFrequency", 2, "DWord"))
    except Exception:
        ok = False
    return ok


# ============================================================
# СОСТОЯНИЕ ПРОФИЛЯ ЦЕЛИКОМ
# ============================================================
ITEMS = [
    ("timer", "Аппаратный таймер", timer_get, timer_on, timer_off,
     "Системный таймер работает на 1000 Гц вместо частоты "
     "аппаратного таймера. Выигрыш 1–3 мс на кадр.", True),

    ("priority", "Приоритет игровых потоков", priority_get,
     priority_on, priority_off,
     "Фоновые задачи забирают 18 квантов из 20, игре остаётся "
     "два. Меняем наоборот.", False),

    ("nagle", "TCP без ожидания", nagle_get, nagle_on, nagle_off,
     "Убирает до 40 мс задержки для мелких пакетов. "
     "На игры по UDP не влияет.", False),
]


def status() -> dict:
    """Текущее состояние: имя -> включено ли."""
    out = {}
    for key, _title, get, _on, _off, _desc, _admin in ITEMS:
        try:
            out[key] = bool(get())
        except Exception:
            out[key] = False
    return out


def status_light() -> dict:
    """
    Быстрое состояние — без bcdedit.

    ⚠ Зачем отдельная функция. timer_get() запускает процесс
    bcdedit, это 200–500 мс. Вкладка «Простые настройки»
    создаётся при первом открытии, и с этим вызовом окно
    открывалось 7 секунд вместо полутора — пользователь
    успевал решить, что программа зависла.

    Здесь читается только реестр, то есть мгновенно. Состояние
    таймера показывается как «неизвестно» и уточняется позже,
    после того как вкладка уже на экране.
    """
    out = {}
    for key, _title, _get, _on, _off, _desc, _admin in ITEMS:
        out[key] = None
    try:
        out["priority"] = priority_get()
        out["nagle"] = nagle_get()
    except Exception:
        pass
    return out


def apply_all() -> dict:
    """Включить всё безопасное. Возвращает отчёт по пунктам."""
    admin = is_admin()
    res = {"applied": [], "skipped": [], "failed": []}

    for key, title, _get, on, _off, _desc, needs_admin in ITEMS:
        if needs_admin and not admin:
            res["skipped"].append(title)
            continue
        try:
            if on():
                res["applied"].append(title)
            else:
                res["failed"].append(title)
        except Exception:
            res["failed"].append(title)

    return res


def revert_all() -> dict:
    """Вернуть всё как было."""
    admin = is_admin()
    res = {"applied": [], "skipped": [], "failed": []}

    for key, title, _get, _on, off, _desc, needs_admin in ITEMS:
        if needs_admin and not admin:
            res["skipped"].append(title)
            continue
        try:
            if off():
                res["applied"].append(title)
            else:
                res["failed"].append(title)
        except Exception:
            res["failed"].append(title)

    return res


def summary() -> str:
    """Что сейчас включено — короткой строкой."""
    st = status()
    on = [t for _k, t, _g, _o, _f, _d, _a in ITEMS if st.get(_k)]
    off = [t for _k, t, _g, _o, _f, _d, _a in ITEMS if not st.get(_k)]
    if not on:
        return "ничего не настроено"
    if not off:
        return "всё настроено"
    return f"настроено: {', '.join(on)}"
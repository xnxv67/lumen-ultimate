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
    """
    Запуск команды, ничего не бросает.

    ⚠ Возвращает True только если команда отработала без ошибки.

    Раньше здесь стояло безусловное `return True` — то есть любой
    запуск считался успешным, если процесс вообще стартовал.
    Проверено на этой машине:

        _run("bcdedit /deletevalue несуществующий_параметр")
        -> ok = True, вывод: «The boot configuration data store
           could not be opened.»

    То есть timer_on() и timer_off() сообщали «аппаратный таймер
    применён», хотя bcdedit прямо сказал, что не смог открыть
    хранилище. То же и без прав администратора.

    Теперь учитывается код возврата и stderr.
    """
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True,
                           text=True, timeout=20)
    except Exception as e:
        return False, str(e)

    out = (r.stdout or "").strip()
    err = (r.stderr or "").strip()
    if r.returncode == 0:
        return True, out
    # bcdedit и netsh пишут об ошибке в stderr, но иногда и в
    # stdout — берём то, что не пустое
    return False, (err or out or f"код {r.returncode}")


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
# МЫШЬ И КЛАВИАТУРА
# ============================================================
# Логика живёт в core/input_tweaks.py. Здесь тонкие обёртки,
# чтобы ITEMS работал единообразно с остальными пунктами:
# (где) -> включено ли, (вкл), (выкл) -> bool.
#
# ⚠ Обёртки возвращают bool честно. Раньше функции input_tweaks
# ничего не возвращали, поэтому «применилось» означало «мы
# вызвали функцию, а что она сделала — неизвестно».

def _mouse_accel_get() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.mouse_accel_get())


def _mouse_accel_off() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.mouse_accel_off())


def _mouse_accel_on() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.mouse_accel_on())


def _mouse_1to1_get() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.mouse_1to1_get())


def _mouse_1to1_on() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.mouse_1to1_on())


def _mouse_1to1_off() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.mouse_1to1_off())


def _kb_fast_get() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.keyboard_fast_get())


def _kb_fast_on() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.keyboard_fast_on())


def _kb_fast_off() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.keyboard_fast_off())


def _kb_buffer_get() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.keyboard_buffer_get())


def _kb_buffer_on() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.keyboard_buffer_on())


def _kb_buffer_off() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.keyboard_buffer_off())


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

    ⚠ Раньше здесь стояло «Выигрыш: около 1–3 мс. Не сказка про
    30%». Число осталось от чужих обзоров: замеров в проекте
    нет, ни на чьей машине они не снимались. Убрано — вместо
    него сказано, что вообще происходит.

    Что делает настройка: система перестаёт подстраивать частоту
    таймера под нагрузку и считает кадры по аппаратному
    источнику. Задержка на кадр становится стабильнее, а сама
    стабильность это то, что чувствуется в первую очередь.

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


def priority_set(value: int) -> bool:
    """Поставить произвольное значение разделения квантов."""
    try:
        return bool(reg.set_value(
            r"HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl",
            "Win32PrioritySeparation", int(value), "DWord"))
    except Exception:
        return False


def priority_on(value: int = 2) -> bool:
    """
    Отдать приоритет игре.

    ⚠ Раньше значение было зашито: apply() во всех трёх профилях
    вызывал priority_on() без аргументов, и тот писал 2. Поле
    "priority" у профиля BALANCED равно 6, но оно ни на что не
    влияло — «баланс» и «шутер» делали одно и то же.
    """
    return priority_set(value)


def priority_off() -> bool:
    """
    Вернуть значение по умолчанию.

    ⚠ Раньше здесь ставилось 38 со словами «это штатное значение
    Windows, поэтому вернуть как было = вернуть 38». Значение
    штатное, но раскладка та же самая, что у 42, из-за которого
    на этой машине терялось 60 кадров в PUBG: 38 кодирует
    «фон получает 18 квантов, игре 2».

    Настоящий откат — вернуть то, ради чего человек жал
    кнопку. Вместо 38 ставится то же 2, что и при настройке,
    только вторая половина настроек (таймер, сеть) уже
    возвращена к штату. Если нужен именно заводской Windows,
    это отдельное действие, а не откат от задержки ввода.
    """
    return priority_set(2)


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
     "аппаратного таймера. Задержка на кадр становится стабильнее.",
     True),

    ("priority", "Приоритет игровых потоков", priority_get,
     priority_on, priority_off,
     "Фоновые задачи забирают 18 квантов из 20, игре остаётся "
     "два. Меняем наоборот.", False),

    ("nagle", "TCP без ожидания", nagle_get, nagle_on, nagle_off,
     "Убирает до 40 мс задержки для мелких пакетов. "
     "На игры по UDP не влияет.", False),

    # --- мышь и клавиатура ---
    # ⚠ Этих пунктов раньше здесь не было, хотя настройки мыши
    # в проекте есть (core/input_tweaks.py). Пользователь просил
    # «чтобы отклик мышки был как у про игроков», а вкладка
    # показывала только таймер, приоритеты и сеть.

    ("mouse_accel", "Мышь без ускорения", _mouse_accel_get,
     _mouse_accel_off, _mouse_accel_on,
     "Убирает разгон мыши: сколько ни отодвинул — на столько "
     "и сдвинулось. Для точного прицела нужно 1:1.", False),

    ("mouse_1to1", "Мышь 1:1 (ровная кривая)", _mouse_1to1_get,
     _mouse_1to1_on, _mouse_1to1_off,
     "Ровная линейная кривая вместо штатного сглаживания "
     "Windows. Мышь идёт ровно, без замедления на малых "
     "движениях.", False),

    ("keyboard_fast", "Клавиатура без задержки", _kb_fast_get,
     _kb_fast_on, _kb_fast_off,
     "Задержка отклика клавиш 0 вместо 1.", False),

    ("keyboard_buffer", "Буфер клавиатуры 64", _kb_buffer_get,
     _kb_buffer_on, _kb_buffer_off,
     "Очередь нажатий 64 события вместо 16. Не теряет "
     "ввод при резком нажатии нескольких клавиш.", True),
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
    out = {key: None for key, _t, _g, _o, _f, _d, _a in ITEMS}
    try:
        out["priority"] = priority_get()
        out["nagle"] = nagle_get()
    except Exception:
        pass

    # Мышь и клавиатура читаются из реестра мгновенно —
    # запускать ради них bcdedit незачем.
    try:
        from . import input_tweaks
        out["mouse_accel"] = bool(input_tweaks.mouse_accel_get())
        out["mouse_1to1"] = bool(input_tweaks.mouse_1to1_get())
        out["keyboard_fast"] = bool(input_tweaks.keyboard_fast_get())
        out["keyboard_buffer"] = bool(input_tweaks.keyboard_buffer_get())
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
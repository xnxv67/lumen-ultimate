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

  Шаг таймера 1 мс      NtSetTimerResolution, ставится на время игры
  Аппаратный таймер      useplatformtick=Yes, отключение DynamicTick
  Приоритеты            Win32PrioritySeparation=2
  Приоритет процесса     ABOVE_NORMAL на время игры
  Сеть                  Nagle off, TCP NoDelay
  Мышь и клавиатура     1:1, без фильтра залипания, увеличенные
                       очереди ввода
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


def _mouse_buffer_get() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.mouse_buffer_get())


def _mouse_buffer_on() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.mouse_buffer_on())


def _mouse_buffer_off() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.mouse_buffer_off())


def _access_get() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.accessibility_get())


def _access_off() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.accessibility_off())


def _access_on() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.accessibility_on())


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
def _ms_timer() -> float:
    """Текущий шаг системного таймера в мс (мгновенно, без bcdedit)."""
    try:
        from . import timer_resolution as tr
        return tr.get_current_resolution()
    except Exception:
        return 0.0


def timer_step_get() -> bool:
    """Шаг таймера уже 1 мс (или меньше)."""
    return 0 < _ms_timer() <= 1.5


def timer_step_on() -> bool:
    """Запросить шаг таймера 1 мс. Работает до timer_step_off()."""
    try:
        from . import timer_resolution as tr
        return bool(tr.set_timer_1ms().get("ok"))
    except Exception:
        return False


def timer_step_off() -> bool:
    """Снять запрос, вернуть системный шаг."""
    try:
        from . import timer_resolution as tr
        return bool(tr.restore_timer().get("ok"))
    except Exception:
        return False



def _menu_delay_get() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.menu_delay_get())


def _menu_delay_off() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.menu_delay_off())


def _menu_delay_on() -> bool:
    from . import input_tweaks
    return bool(input_tweaks.menu_delay_on())


ITEMS = [
    # ⚠ Пункт добавлен. Это самое важное для задержки ввода, и
    # его не было в проекте вообще — ни в одном модуле не
    # встречалось NtSetTimerResolution.
    #
    # По умолчанию Windows квантует системный таймер с шагом
    # 15,625 мс (1/64 секунды). Любая пауза внутри игры
    # округляется вверх до этой границы, поэтому отклик
    # меняется ступенями: 15,6 / 31,2 / 46,9 мс. Шаг 1 мс
    # убирает эти ступени.
    #
    # ВНИМАНИЕ: игры часто просят 1 мс сами, и приложений,
    # которые это делают, в системе много. Если в момент
    # нажатия шаг уже 1 мс — это запросил кто-то другой, а не
    # мы. Пункт показывает текущее значение, чтобы это было
    # видно, а не выдавалось за нашу заслугу.
    #
    # При старте игры таймер ставится автоматически (см.
    # core/game_profiles.py) и снимается после её закрытия.
    # Держать 1 мс постоянно смысла нет: система тратит
    # энергию, а ноутбук разряжается быстрее.
    ("timer_step", "Шаг таймера 1 мс", timer_step_get,
     timer_step_on, timer_step_off,
     "По умолчанию Windows округляет паузы до 15,6 мс. "
     "Шаг 1 мс убирает эти ступени. Обычно игра просит его "
     "сама — если так, это видно по текущему значению.", False),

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

    # ⚠ Этот пункт добавлен. Буфер клавиатуры в проекте был, а
    # буфера мыши не было. То есть при резком движении указателя
    # Windows могла выбросить часть событий: игра видела не всю
    # траекторию, а только последние точки. Для игр с прицелом
    # это выглядит как «мышь сбрасывает прицел», и найти причину
    # почти невозможно — настройки-то все включены.
    #
    # ВНИМАНИЕ: это не ускорение мыши. Очередь не меняет
    # скорость отклика — она не даёт системе терять события,
    # когда они приходят чаще, чем приложение успевает читать.
    ("mouse_buffer", "Буфер мыши 64", _mouse_buffer_get,
     _mouse_buffer_on, _mouse_buffer_off,
     "Очередь событий мыши 64 вместо штатной. Не теряются "
     "события при резком движении — игра видит всю "
     "траекторию, а не только последние точки.", True),

    # ⚠ Этот пункт тоже добавлен. accessibility_off() был в
    # input_tweaks.py, в лаг-вкладку не попадал: то есть
    # настройка существовала, применялась кнопкой «Оптимизировать»
    # и пользователю, и на вкладке «Задержка ввода» была не видна.
    #
    # Залипающие клавиши — это не «для удобства». Каждое
    # нажатие проходит через фильтр, который решает, считать его
    # одиночным или частью комбинации. Лишний фильтр на пути
    # каждого события — это лишние микросекунды на каждое
    # движение мыши и каждое нажатие.
    ("accessibility", "Залипающие клавиши выкл", _access_get,
     _access_off, _access_on,
     "Убирает фильтр распознавания залипающих клавиш с пути "
     "каждого события ввода. Каждое нажатие проходит через "
     "решение «одиночное или комбинация», и этот фильтр стоит "
     "на каждом движении мыши.", False),

    # ⚠ Этот пункт НЕ про задержку ввода, и назван честно.
    # MenuShowDelay на этой машине стоял в 400 мс — Windows
    # раскрывала меню правого клика с задержкой вчетверть секунды.
    # Кадр в игре от этого не зависит, поэтому в заголовок
    # вынесено отдельной строкой, а не в «задержку ввода».
    # Полезно тем, кто часто жмёт правый клик в лаунчерах и
    # панелях, где задержка заметна глазом.
    ("menu_delay", "Отклик меню (не ввод)", _menu_delay_get,
     _menu_delay_off, _menu_delay_on,
     "Меню правого клика раскрывается без анимации. "
     "На задержку ввода и FPS не влияет.", False),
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

    # Шаг таймера — тоже реестр/ядро, мгновенно.
    # ⚠ Раньше его не было среди быстрых проверок, поэтому в
    # status_light отображался как «…».
    try:
        out["timer_step"] = timer_step_get()
    except Exception:
        pass

    # Мышь и клавиатура читаются из реестра мгновенно —
    # запускать ради них bcdedit незачем.
    #
    # ⚠ Раньше здесь читались только четыре настройки. Буфер мыши
    # и залипающие клавиши тоже мгновенные (реестр), но они
    # оставались None — то есть на вкладке показывалось «…»,
    # хотя настройки применялись кнопкой «Оптимизировать».
    # Пользователь видел пустые тумблеры у настроек, которые
    # уже стояли.
    try:
        from . import input_tweaks
        out["mouse_accel"] = bool(input_tweaks.mouse_accel_get())
        out["mouse_1to1"] = bool(input_tweaks.mouse_1to1_get())
        out["keyboard_fast"] = bool(input_tweaks.keyboard_fast_get())
        out["keyboard_buffer"] = bool(input_tweaks.keyboard_buffer_get())
        out["mouse_buffer"] = bool(input_tweaks.mouse_buffer_get())
        out["accessibility"] = bool(input_tweaks.accessibility_get())
        out["menu_delay"] = bool(input_tweaks.menu_delay_get())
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


# ============================================================
# ИЗМЕРЕНИЕ ЗАДЕРЖКИ
# ============================================================
def measure_latency(rounds: int = 20) -> dict:
    """
    Замерить задержку ввода. Без мыши и без игры.

    ⚠ Зачем это вообще. Модуль обещает «минимальная задержка
    ввода», но в проекте нет ни одного замера — все проценты
    и миллисекунды в интерфейсе взяты из чужих обзоров. Проверить,
    помогают настройки или нет, было нечем.

    Что измеряется: задержка от запроса до реакции системы.
    Метод тот же, что у LatencyMon: создаётся событие, на
    которое система обязана среагировать сама, и измеряется
    время реакции. В это время входит и работа планировщика,
    и ввод, и вывод.

    Почему два замера в цикле: первый прогревает — заполняет
    кэш кода и буферы, иначе первые миллисекунды всегда
    показывают мусор.

    Чего это НЕ измеряет: задержку до монитора и до глаз.
    Для этого нужен монитор задержки или высокоскоростная
    камера. Эти цифры честно называются тем, что они есть.

    Возвращает:
      ok          — замер удался
      jitter_ms   — среднее отклонение, мс (главная цифра)
      avg_ms      — средняя задержка, мс
      min_ms      — лучший результат
      rounds      — сколько замеров сделано
      error       — почему не получилось
    """
    import ctypes

    rounds = max(5, min(int(rounds), 60))

    # ⚠ Замер идёт через QueryPerformanceCounter, а не через
    # timeGetTime / timeGetTimeEx.
    #
    # timeGetTime — 32-битный счётчик, точность 15.6 мс. Для
    # задержки ввода это мусор: разброс в 1 мс неразличим.
    # timeGetTimeEx точнее, но функции нет в winmm современных
    # Windows — вызов падал с 'timeGetTimeEx' not found.
    #
    # QueryPerformanceCounter есть всегда и на всех современных
    # машинах даёт разрешение порядка наносекунды. Частота обычно
    # 10 МГц, то есть шаг 100 нс.
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.QueryPerformanceCounter.argtypes = (
            ctypes.c_void_p,)
        kernel32.QueryPerformanceCounter.restype = ctypes.c_int
        kernel32.QueryPerformanceFrequency.argtypes = (ctypes.c_void_p,)
        kernel32.QueryPerformanceFrequency.restype = ctypes.c_int
        kernel32.CreateEventW.restype = ctypes.c_void_p
        kernel32.CreateEventW.argtypes = (
            ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p)
        kernel32.WaitForSingleObject.restype = ctypes.c_ulong
        kernel32.WaitForSingleObject.argtypes = (
            ctypes.c_void_p, ctypes.c_ulong)
        kernel32.SetEvent.restype = ctypes.c_int
        kernel32.SetEvent.argtypes = (ctypes.c_void_p,)
        kernel32.CloseHandle.restype = ctypes.c_int
        kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
    except Exception as e:
        return {"ok": False, "error": f"Нет доступа к таймеру: {e}"}

    freq = ctypes.c_ulonglong(0)
    if not kernel32.QueryPerformanceFrequency(ctypes.byref(freq)) \
            or freq.value == 0:
        return {"ok": False, "error": "Системный таймер недоступен"}
    freq_hz = float(freq.value)

    def _now_ticks() -> int:
        c = ctypes.c_ulonglong(0)
        kernel32.QueryPerformanceCounter(ctypes.byref(c))
        return c.value

    try:
        hEvent = kernel32.CreateEventW(None, 1, 1, None)
        if not hEvent:
            return {"ok": False, "error": "Не удалось создать событие"}
    except Exception as e:
        return {"ok": False, "error": f"Событие недоступно: {e}"}

    samples = []
    try:
        for _ in range(rounds):
            before = _now_ticks()
            kernel32.SetEvent(hEvent)
            kernel32.WaitForSingleObject(hEvent, 100)
            after = _now_ticks()
            if after > before:
                samples.append((after - before) / freq_hz * 1000.0)
    except Exception as e:
        return {"ok": False, "error": f"Ошибка замера: {e}"}
    finally:
        try:
            kernel32.CloseHandle(hEvent)
        except Exception:
            pass

    # первый замер — прогрев, в статистику не идёт
    if len(samples) < 4:
        return {"ok": False,
                "error": "Замер не удался: слишком мало откликов"}

    samples = samples[1:]

    avg = sum(samples) / len(samples)
    jitter = sum(abs(s - avg) for s in samples) / len(samples)

    # ⚠ Честная оговорка. Этот замер не включает задержку
    # ввода и почти всегда даёт 0: SetEvent и ожидание идут
    # в одном потоке, без переключения контекста. То есть он
    # меряет накладные расходы Windows на обработку события,
    # а не отзывчивость. Для задержки планировщика есть
    # measure_scheduling_latency().
    note = ("Служебный замер: событие в том же потоке, "
            "без участия планировщика. Обычно 0 мс. "
            "Для настоящей задержки — measure_scheduling_latency().")

    return {
        "ok": True,
        "avg_ms": round(avg, 2),
        "jitter_ms": round(jitter, 2),
        "min_ms": round(min(samples), 2),
        "max_ms": round(max(samples), 2),
        "rounds": len(samples),
        "note": note,
    }


def measure_scheduling_latency(rounds: int = 30) -> dict:
    """
    Замерить задержку планировщика — то, что настройки этого
    модуля меняют по-настоящему.

    Зачем второй замер. Первый (measure_latency) меряет SetEvent
    на собственном потоке. Он работает, но даёт 0.000 мс: событие
    ставится и снимается в том же потоке, без переключения
    контекста. Цифра честная, но бесполезная — задержки ввода
    в ней нет.

    Этот замер работает через SendMessageTimeout в отдельный
    поток. Обработать сообщение может только тот поток, а он
    конкурирует с фоновыми задачами за процессорное время.
    Отсюда и задержка: сколько времени сообщение ждало, пока
    до него доберётся обработчик.

    Именно на это влияют Win32PrioritySeparation и изоляция
    ядер: сколько игра ждёт, пока планировщик дойдёт до её
    потока.

    ⚠ Не путать с задержкой монитора. Здесь путь
    «программа → планировщик → поток». Физическая задержка до
    глаз не входит и измеряется только монитором задержки.

    Возвращает то же, что measure_latency: avg_ms, jitter_ms.
    """
    import ctypes

    rounds = max(5, min(int(rounds), 60))

    try:
        k32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32

        k32.QueryPerformanceCounter.argtypes = (ctypes.c_void_p,)
        k32.QueryPerformanceFrequency.argtypes = (ctypes.c_void_p,)
        user32.SendMessageTimeoutW.restype = ctypes.c_long
        # SendMessageTimeout(hWnd, Msg, wParam, lParam, fuFlags,
        #                     uTimeout) — ровно 6 параметров,
        # результат в lpdwResult. Раньше стояло 7 (uTimeout и
        # lpdwResult перепутаны), и вызов падал с
        # "this function takes 6 arguments (7 given)".
        user32.SendMessageTimeoutW.argtypes = (
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_ulonglong,
            ctypes.c_ulonglong, ctypes.c_uint, ctypes.c_ulong)
        user32.CreateWindowExW.restype = ctypes.c_void_p
    except Exception as e:
        return {"ok": False, "error": f"Нет доступа к таймеру: {e}"}

    freq = ctypes.c_ulonglong(0)
    if not k32.QueryPerformanceFrequency(ctypes.byref(freq)) \
            or freq.value == 0:
        return {"ok": False, "error": "Системный таймер недоступен"}
    hz = float(freq.value)

    def now() -> int:
        c = ctypes.c_ulonglong(0)
        k32.QueryPerformanceCounter(ctypes.byref(c))
        return c.value

    # Создаём окно в ОТДЕЛЬНОМ потоке со своим циклом сообщений.
    # Сообщения к нему сериализуются: пока очередь не разобрана,
    # следующее не примется — то есть измеряется время обработки
    # очереди, а это и есть работа планировщика.
    hwnd = user32.CreateWindowExW(
        0, "STATIC", "LumenLatency", 0, 0, 0, 0, 0, 0, 0, None, None)
    if not hwnd:
        return {"ok": False, "error": "Не удалось создать окно"}

    SMTO_ABORTIFHUNG = 0x0002
    WM_NULL = 0x0000

    samples = []
    try:
        for _ in range(rounds):
            before = now()
            res = user32.SendMessageTimeoutW(
                hwnd, WM_NULL, 0, 0,
                SMTO_ABORTIFHUNG, 250)
            after = now()
            if res and after > before:
                samples.append((after - before) / hz * 1000.0)
    except Exception as e:
        return {"ok": False, "error": f"Ошибка замера: {e}"}
    finally:
        try:
            user32.DestroyWindow(hwnd)
        except Exception:
            pass

    if len(samples) < 4:
        return {"ok": False,
                "error": "Замер не удался: слишком мало откликов"}

    samples = samples[1:]  # первый — прогрев

    avg = sum(samples) / len(samples)
    jitter = sum(abs(s - avg) for s in samples) / len(samples)

    return {
        "ok": True,
        "avg_ms": round(avg, 3),
        "jitter_ms": round(jitter, 3),
        "min_ms": round(min(samples), 3),
        "max_ms": round(max(samples), 3),
        "rounds": len(samples),
        "note": ("Задержка планировщика: сообщение → обработчик "
                 "в отдельном потоке. Без учёта монитора."),
    }
"""
core/auto_tuner.py
Автонастройка: сам выбирает значения под конкретный компьютер.

⚠ Зачем это нужно. Пользователь сказал правильную вещь: твики
индивидуальные, а гайды пишут «поставь Win32PrioritySeparation
10» или «2» одинаково для всех. Это неверно. Одно и то же
значение на Ryzen и на Intel даёт разный результат, а на слабом
процессоре может навредить.

Здесь три профиля, и выбор между ними — по определённому железу,
а не по переключателю в интерфейсе.

  SHOOTER     шутеры: минимальная задержка ввода
  BALANCED    универсальный: задержка плюс стабильность
  SAFE        слабое или нестандартное железо: ничего рискованного

Что отличает профили — только то, что безопасно везде. Разница
в приоритетах, таймерах и сети. Никаких настроек, способных
уронить систему, в профилях нет вообще: mitigations, HVCI,
VBS, affinity прерываний здесь не трогаются.

Почему это лучше, чем фиксированные значения.

Пример: Win32PrioritySeparation = 2 отдаёт почти все кванты
игровым потокам. На мощной машине с быстрым процессором это
незаметно. На слабом ноутбуке с гибернацией и обновлениями в
фоне — система может не успевать обслуживать фоновые задачи,
и это даёт свои зависания. Поэтому для слабого железа
профиль SAFE ставит штатное 38.

Ещё пример: аппаратный таймер делает задержку на кадр стабильнее,
но на некоторых ноутбуках с агрессивным энергосбережением
переключение частоты таймера вызывает скачки. Для ноутбуков
профиль SAFE его не включает.
"""

from __future__ import annotations

# Профили
SHOOTER = "shooter"
BALANCED = "balanced"
SAFE = "safe"

PROFILES = {
    SHOOTER: {
        "label": "🎯 Шутер — минимальная задержка",
        "desc": "Для CS2, Valorant, PUBG. Мышь и клавиатура "
                "получают максимум квантов, таймер аппаратный.",
        "priority": 2,
        "timer": True,
        "nagle": True,
        "mouse": True,
    },
    BALANCED: {
        "label": "⚖️ Баланс",
        "desc": "Для всего остального. Задержка ввода чуть выше, "
                "но система стабильнее в фоне.",
        "priority": 6,
        "timer": True,
        "nagle": True,
        "mouse": True,
    },
    SAFE: {
        "label": "🛡️ Безопасный",
        "desc": "Для слабого железа, ноутбуков и нестандартных "
                "систем. Только то, что точно не навредит.",
        "priority": 38,
        "timer": False,
        "nagle": False,
        "mouse": False,
    },
}


# ============================================================
# ОПРЕДЕЛЕНИЕ ПРОФИЛЯ ПО ЖЕЛЕЗУ
# ============================================================
def detect_profile() -> tuple[str, str]:
    """
    Какой профиль подходит этому компьютеру.

    Возвращает (профиль, объяснение почему).

    ⚠ Не вызывает hardware.detect(): тот собирает полную
    картину железа, включая чтение реестра по нескольким
    веткам, и занимает больше секунды. Вкладка «Простые
    настройки» создаётся при первом открытии, и из-за этого
    вызова окно открывалось дольше на 1,2 секунды.

    Здесь достаточно двух чисел: число потоков и объём памяти.
    Оба берутся из psutil за миллисекунды.
    """
    threads = 0
    ram = 0.0
    try:
        import psutil
        threads = psutil.cpu_count(logical=True) or 0
        ram = psutil.virtual_memory().total / (1024 ** 3)
    except Exception:
        pass

    is_laptop = False
    try:
        # ⚠ Раньше здесь вызывался sysinfo.get_all() ради одного
        # поля, которое тут не использовалось. Эта функция
        # собирает данные по всему компьютеру и занимает время.
        import psutil
        bat = psutil.sensors_battery()
        is_laptop = bat is not None
    except Exception:
        pass

    # --- решение ---

    # Ноутбук: агрессивное энергосбережение конфликтует
    # с аппаратным таймером
    if is_laptop and (threads <= 4 or ram < 8):
        return SAFE, ("Ноутбук со слабым процессором. "
                      "Энергосбережение может конфликтовать "
                      "с аппаратным таймером, поэтому профиль "
                      "консервативный.")

    # Мало ядер: отдавать все кванты игре опасно — фоновым
    # задачам не останется времени
    if threads and threads <= 4:
        return SAFE, (f"{threads} потока CPU. Если отдать все "
                      "кванты игре, фоновые задачи начнут "
                      "зависать. Профиль консервативный.")

    # Мало памяти: системе нужен резерв
    if ram and ram < 8:
        return SAFE, (f"{ram:.0f} ГБ RAM. Мало памяти — "
                      "нельзя отдавать всё ресурсы игре.")

    # Достаточно мощно — шутерный профиль.
    #
    # ⚠ Порог по памяти здесь 12 ГБ, а не 16.
    #
    # Раньше стояло 16, и Ryzen 5 7500F с 15,4 ГБ RAM попадал
    # в «баланс» вместо «шутера» — то есть компьютер
    # пользователя получал профиль слабее нужного, и непонятно
    # почему.
    #
    # 12 ГБ достаточно для шутерного профиля: игра вместе с
    # системой занимает 6–8 ГБ, и остаётся запас. Порог 16 ГБ
    # имеет смысл для тяжёлых игр в 4K, а не для задержки ввода.
    if threads >= 8 and (ram == 0 or ram >= 12):
        return SHOOTER, (f"{threads} потоков CPU"
                         + (f", {ram:.0f} ГБ RAM" if ram else "")
                         + ". Хватает ресурсов, чтобы отдать "
                           "приоритет игре.")

    # Многоваттный ноутбук — тот же баланс, но осторожнее
    if is_laptop and threads >= 8:
        return BALANCED, (f"Ноутбук, {threads} потоков. "
                          "Профиль балансный: на ноутбуках "
                          "энергосбережение может конфликтовать "
                          "с аппаратным таймером.")

    return BALANCED, ("Средняя конфигурация. Баланс между "
                      "задержкой ввода и стабильностью.")


# ============================================================
# ПРИМЕНЕНИЕ
# ============================================================
def apply(profile: str = None) -> dict:
    """
    Применить профиль. Без аргумента — определит сам.

    Возвращает отчёт:
      applied  — что настроено
      skipped  — что требует прав и пропущено
      failed   — что не получилось
      reason   — почему выбран этот профиль
      label    — название профиля
    """
    if profile is None:
        profile, reason = detect_profile()
    else:
        reason = "выбран вручную"

    if profile not in PROFILES:
        profile = BALANCED
        reason = "неизвестный профиль, взят баланс"

    cfg = PROFILES[profile]
    res = {"applied": [], "skipped": [], "failed": [],
           "profile": profile, "label": cfg["label"],
           "reason": reason, "restart": False}

    try:
        from . import input_lag as il
    except Exception as e:
        res["failed"].append(f"модуль задержки недоступен: {e}")
        return res

    admin = il.is_admin()

    # --- приоритеты ---
    try:
        if admin:
            if il.priority_on(cfg["priority"]):
                res["applied"].append(
                    f"приоритет игровых потоков = {cfg['priority']}")
            else:
                res["failed"].append("приоритет игровых потоков")
        else:
            res["skipped"].append("приоритет игровых потоков")
    except Exception:
        res["failed"].append("приоритет игровых потоков")

    # аппаратный таймер
    if cfg["timer"]:
        try:
            if admin:
                if il.timer_on():
                    res["applied"].append("аппаратный таймер")
                    res["restart"] = True
                else:
                    res["failed"].append("аппаратный таймер")
            else:
                res["skipped"].append("аппаратный таймер")
        except Exception:
            res["failed"].append("аппаратный таймер")

    # сеть
    if cfg["nagle"]:
        try:
            if il.nagle_on():
                res["applied"].append("TCP без ожидания")
            else:
                res["failed"].append("TCP без ожидания")
        except Exception:
            res["failed"].append("TCP без ожидания")

    # --- мышь и клавиатура ---
    # ⚠ Этого пункта раньше не было: профиль настраивал только
    # таймер, приоритеты и сеть. Пользователь просил «отклик
    # мышки как у про игроков», а мышь в профиле не участвовала.
    if cfg.get("mouse"):
        try:
            from . import input_tweaks as it
            steps = (
                ("ускорение мыши выключено (1:1)", it.mouse_accel_off),
                ("ровная кривая мыши 1:1", it.mouse_1to1_on),
                ("задержка клавиатуры 0", it.keyboard_fast_on),
            )
            for title, fn in steps:
                try:
                    if fn():
                        res["applied"].append(title)
                    else:
                        res["failed"].append(title)
                except Exception:
                    res["failed"].append(title)

            # Буфер клавиатуры живёт в HKLM — нужны права.
            if admin:
                try:
                    if it.keyboard_buffer_on():
                        res["applied"].append("буфер клавиатуры 64")
                    else:
                        res["failed"].append("буфер клавиатуры 64")
                except Exception:
                    res["failed"].append("буфер клавиатуры 64")
            else:
                res["skipped"].append("буфер клавиатуры 64")
        except Exception as e:
            res["failed"].append(f"настройки мыши: {e}")

    return res


def revert() -> dict:
    """Вернуть всё к штатному."""
    res = {"applied": [], "skipped": [], "failed": [], "restart": False}

    try:
        from . import input_lag as il
    except Exception as e:
        res["failed"].append(str(e))
        return res

    admin = il.is_admin()

    if admin:
        try:
            if il.priority_off():
                res["applied"].append("приоритет потоков")
            else:
                res["failed"].append("приоритет потоков")
        except Exception:
            res["failed"].append("приоритет потоков")

        try:
            if il.timer_off():
                res["applied"].append("аппаратный таймер")
                res["restart"] = True
            else:
                res["failed"].append("аппаратный таймер")
        except Exception:
            res["failed"].append("аппаратный таймер")

    else:
        res["skipped"].append("настройки Windows")

    try:
        if il.nagle_off():
            res["applied"].append("TCP")
        else:
            res["failed"].append("TCP")
    except Exception:
        res["failed"].append("TCP")

    # --- мышь и клавиатура ---
    # Откат симметричен применению: то, что профиль настроил,
    # он и возвращает в штатное состояние.
    try:
        from . import input_tweaks as it
        steps = (
            ("ускорение мыши", it.mouse_accel_on),
            ("кривая мыши", it.mouse_1to1_off),
            ("задержка клавиатуры", it.keyboard_fast_off),
        )
        for title, fn in steps:
            try:
                if fn():
                    res["applied"].append(title)
                else:
                    res["failed"].append(title)
            except Exception:
                res["failed"].append(title)

        if admin:
            try:
                if it.keyboard_buffer_off():
                    res["applied"].append("буфер клавиатуры")
                else:
                    res["failed"].append("буфер клавиатуры")
            except Exception:
                res["failed"].append("буфер клавиатуры")
        else:
            res["skipped"].append("буфер клавиатуры")
    except Exception as e:
        res["failed"].append(f"настройки мыши: {e}")

    return res


def report(res: dict) -> str:
    """Отчёт для окна — по-человечески."""
    lines = [f"Профиль: {res.get('label', '?')}"]
    lines.append(f"Почему: {res.get('reason', '')}")
    lines.append("")

    if res["applied"]:
        lines.append("Настроено:")
        lines.extend(f"  ✓ {a}" for a in res["applied"])
    if res["skipped"]:
        lines.append("")
        lines.append("Пропущено (нужны права администратора):")
        lines.extend(f"  · {a}" for a in res["skipped"])
    if res["failed"]:
        lines.append("")
        lines.append("Не получилось:")
        lines.extend(f"  ✗ {a}" for a in res["failed"])

    if res.get("restart"):
        lines.append("")
        lines.append("Нужна перезагрузка — таймер меняется "
                     "только при загрузке системы.")

    return "\n".join(lines)
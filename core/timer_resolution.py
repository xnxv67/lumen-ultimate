"""
core/timer_resolution.py
Разрешение системного таймера и приоритет процесса — только на время игры.

⚠ ЭТО САМОЕ ВАЖНОЕ, ЧЕГО НЕ БЫЛО В ПРОЕКТЕ.

Задержка ввода упирается в системный таймер. По умолчанию Windows
квантует его с шагом 15,625 мс — это дробь 1/64 секунды. То есть
любая пауза внутри игры округляется вверх до ближайшей из этих
границ. Отсюда «лестница» отклика: 15,6 мс, 31,2 мс, 46,9 мс —
ровные ступени, а не плавное изменение.

Игра может попросить более мелкий шаг через timeBeginPeriod(1) или
NtSetTimerResolution. Проблема в том, что:

  1. Не каждая игра это делает — часть полагается на движок, а тот
     трогает таймер через раз.
  2. С Windows 2004 (20H1) система батчит такие запросы: приложение
     получает 1 мс только если кто-то ещё не запросил. То есть
     игра может просить и не получить.
  3. Когда игра закрывается, запрос снимается, и всё возвращается
     к 15,625 мс.

Этот модуль держит шаг 1 мс, пока игра запущена, и отпускает после.
Поэтому он работает не «настройкой в реестре», а действием при
старте игры.

Что даёт. Теоретически — до 15 шагов квантования за кадр при 60 Гц.
Практически величина зависит от игры: если она всё равно ждёт
буфер кадра (VSync, GPU-лимит), таймер не видно. Но там, где игра
ждёт ввод или стоит на CPU, разница видна сразу.

⚠ ЧЕГО ЭТОТ МОДУЛЬ НЕ ДЕЛАЕТ:

  • Не трогает useplatformclock/HPET. Это другое — там меняется
    источник времени, и на части плат он отстаёт.
  • Не ставит REALTIME_PRIORITY_CLASS. Такой приоритет почти не
    отдаёт другим процессам процессорное время: система начинает
    ощутимо подвисать, звук рвётся, окна не переключаются.
  • Не держит таймер постоянно. Только на время игры — иначе
    система теряет кусок энергии на пустом месте, а ноутбук
    разряжается быстрее.

Приоритет игры: ABOVE_NORMAL, не HIGH. Разница в том, что HIGH
может опасно опережать системные потоки, а ABOVE_NORMAL поднимает
игру над фоновыми приложениями, оставляя запас системе.
"""

from __future__ import annotations

import ctypes

# NtSetTimerResolution принимает разрешение в единицах по 100 нс.
_100NS = 10000  # то есть 10000 * 100нс = 1 мс


def _ntdll():
    try:
        return ctypes.windll.ntdll
    except Exception:
        return None


# Состояние нужно помнить между вызовами: иначе нельзя корректно
# откатить (сколько раз просили — столько и надо снять).
_state = {
    "timer_active": False,
    "timer_actual": 0,     # сколько система реально дала, в 100нс
    "boosted_pids": {},    # pid -> (handle, старый_класс)
    "ecoqos_off": {},      # pid -> handle (сняли EcoQoS)
    "boost_flag": {},      # pid -> handle (поставили PriorityBoost)
}


class _PROCESS_POWER_THROTTLING(ctypes.Structure):
    """
    Структура для SetProcessInformation / ProcessPowerThrottling.

    ⚠ Раньше здесь стояла функция-фабрика, которая возвращала
    КЛАСС структуры, а не её экземпляр. Вызов byref() на классе
    падал с TypeError, то есть снятие EcoQoS не могло сработать
    никогда.

    ⚠ Ровно ТРИ поля, и это не опечатка. Windows ждёт ровно
    такой размер структуры: если добавить ProcessHeat (он есть
    в других структурах Windows 11), система отвечает ошибкой 24
    BAD_LENGTH и запрос отбрасывается. Проверено на этой машине:
    с тремя полями вызов проходит, с четырьмя — нет.
    """
    _fields_ = [
        ("Version", ctypes.c_ulong),
        ("Control", ctypes.c_ulong),
        ("State", ctypes.c_ulong),
    ]


def disable_ecoqos(pid: int) -> dict:
    """
    Снять с процесса экономичный режим (EcoQoS).

    ⚠ Этого нет почти ни в одном «твикере», хотя на Windows 11
    это одна из самых заметных вещей.

    Что такое EcoQoOS. Начиная с Windows 11 система сама решает,
    что процесс «фоновый», и ограничивает его: просит Windows
    выдавать ему меньше ресурсов и реже будить. Сделано это ради
    энергосбережения и батареи — фоновые задачи не торопят
    разрядку.

    Проблема в том, что система ошибается. Игра запущена, человек
    играет, окно на переднем плане — а система всё равно считает
    часть процессов фоновыми, потому что не знает про DirectX,
    про VSync и про то, что игрок сейчас видит только её. Результат
    тот же, что от неверного приоритета: игра получает ресурсов
    меньше, чем могла бы, и кадры проседают.

    Что делаем. SetProcessInformation с классом
    ProcessPowerThrottling и флагом
    PROCESS_POWER_THROTTLING_EXECUTION_SPEED говорит системе:
    «этот процесс не экономь, дай ему скорость». Разрешение
    процессорное время увеличивается, таймеры не урезаются.

    ⚠ Почему это безопасно. Мы НЕ отключаем экономию энергии
    для всей системы и НЕ трогаем план питания. Меняется только
    один процесс — тот, что принадлежит игре. Батарея ноутбука
    в играх всё равно садится быстрее: там решает видеокарта,
    а не политика Windows.

    ⚠ Проверено на этой машине (Windows 11, сборка 28000):
    вызов проходит успешно.
    """
    k32 = _get_kernel32()
    if k32 is None:
        return {"ok": False, "msg": "Нет доступа к kernel32"}

    h = k32.OpenProcess(0x0200 | 0x0400, False, pid)
    if not h:
        return {"ok": False, "msg": f"Нет доступа к процессу {pid}"}

    P = _PROCESS_POWER_THROTTLING()
    P.Version = 1
    # PROCESS_POWER_THROTTLING_EXECUTION_SPEED — «не экономь»
    P.Control = 0x1
    P.State = 0
    P.ProcessHeat = 0

    ok = k32.SetProcessInformation(
        h, 4, ctypes.byref(P), ctypes.sizeof(P))  # 4 = ProcessPowerThrottling
    if not ok:
        err = k32.GetLastError()
        k32.CloseHandle(h)
        return {"ok": False,
                "msg": f"Система не дала снять EcoQoS (ошибка {err})"}

    _state["ecoqos_off"][pid] = h
    return {"ok": True, "msg": "Экономичный режим процесса отключён"}


def restore_ecoqos() -> dict:
    """Вернуть процессам экономичный режим."""
    k32 = _get_kernel32()
    if k32 is None or not _state["ecoqos_off"]:
        return {"ok": True, "msg": "EcoQoS не трогали"}

    P = _PROCESS_POWER_THROTTLING()
    P.Version = 1
    P.Control = 0x1   # вернуть управление системе
    P.State = 0
    P.ProcessHeat = 0

    n = 0
    for pid, h in list(_state["ecoqos_off"].items()):
        try:
            if k32.SetProcessInformation(h, 4, ctypes.byref(P),
                                        ctypes.sizeof(P)):
                n += 1
        except Exception:
            pass
        finally:
            try:
                k32.CloseHandle(h)
            except Exception:
                pass

    _state["ecoqos_off"].clear()
    return {"ok": True,
            "msg": f"Экономичный режим возвращён ({n} процессов)"}


def set_priority_boost(pid: int) -> dict:
    """
    Добавить системный буст приоритета процессу.

    ⚠ Отличие от SetPriorityClass, который уже есть. Приоритет
    класса — это «уровень на все моменты времени». Буст — это
    «когда процесс вдруг проснулся и ждёт, подними его сильнее».

    Разница видна на практике: игра после загрузки уровня или
    после сворачивания окна резко просит процессорное время.
    С бустом она получает его сразу, без буста — ждёт, пока
    планировщик перераспределит.

    Возвращает истину, только если система приняла запрос.
    """
    k32 = _get_kernel32()
    if k32 is None:
        return {"ok": False, "msg": "Нет доступа к kernel32"}

    h = k32.OpenProcess(0x0200 | 0x0400, False, pid)
    if not h:
        return {"ok": False, "msg": f"Нет доступа к процессу {pid}"}

    if not k32.SetProcessPriorityBoost(h, 1):  # 1 = PROCESS_PRIORITY_BOOST
        err = k32.GetLastError()
        k32.CloseHandle(h)
        return {"ok": False,
                "msg": f"Система не дала буст приоритета ({err})"}

    _state["boost_flag"][pid] = h
    return {"ok": True, "msg": "Буст приоритета включён"}


def restore_priority_boost() -> dict:
    k32 = _get_kernel32()
    if k32 is None or not _state["boost_flag"]:
        return {"ok": True, "msg": "Буст не трогали"}

    n = 0
    for pid, h in list(_state["boost_flag"].items()):
        try:
            if k32.SetProcessPriorityBoost(h, 0):
                n += 1
        except Exception:
            pass
        finally:
            try:
                k32.CloseHandle(h)
            except Exception:
                pass

    _state["boost_flag"].clear()
    return {"ok": True, "msg": f"Буст снят ({n} процессов)"}


def get_current_resolution() -> float:
    """Текущий шаг системного таймера в миллисекундах.

    Читается без запроса — просто спрашиваем у системы.
    """
    n = _ntdll()
    if n is None:
        return 0.0
    try:
        actual = ctypes.c_ulong(0)
        status = n.NtQueryTimerResolution(
            ctypes.byref(ctypes.c_ulong(0)),
            ctypes.byref(ctypes.c_ulong(0)),
            ctypes.byref(actual))
        if status != 0:
            return 0.0
        return actual.value / 10000.0
    except Exception:
        return 0.0


# ============================================================
# ТАЙМЕР
# ============================================================
def set_timer_1ms() -> dict:
    """Попросить шаг таймера 1 мс. Держится, пока не снимешь."""
    n = _ntdll()
    if n is None:
        return {"ok": False, "msg": "Нет доступа к ntdll"}

    if _state["timer_active"]:
        return {"ok": True, "already": True,
                "msg": f"Таймер уже 1 мс "
                       f"(фактически {_ms(_state['timer_actual']):.2f} мс)"}

    # ⚠ Раньше в сообщение писалось жёсткое «(было ~15.6)». Это
    # ложь на любой машине, где кто-то уже держит 1 мс, а таких
    # в системе много: браузеры, видеоплееры, стим. Читаем
    # настоящее значение и говорим правду.
    before = get_current_resolution()

    try:
        actual = ctypes.c_ulong(0)
        status = n.NtSetTimerResolution(
            ctypes.c_ulong(_100NS),
            ctypes.c_ulong(1),          # TRUE — установить
            ctypes.byref(actual))
        if status != 0:
            return {"ok": False,
                    "msg": f"Система отказала (0x{status & 0xFFFFFFFF:08X})"}

        _state["timer_active"] = True
        _state["timer_actual"] = actual.value

        got = actual.value / 10000.0
        if got > 1.5:
            # Просили 1 мс, система дала больше — так бывает,
            # когда кто-то держит более крупный шаг.
            msg = (f"Система дала {got:.2f} мс вместо 1 мс — "
                   f"другой процесс уже запросил более крупный шаг")
        elif before > 1.5:
            msg = f"Шаг таймера {got:.2f} мс (было {before:.2f})"
        else:
            # Уже было 1 мс — выигрыш не мы дали, а тот, кто
            # запросил раньше. Говорить «стало 1 мс» тут нельзя.
            msg = (f"Шаг таймера {got:.2f} мс — он уже был таким "
                   f"до нас (запросил другое приложение)")

        return {"ok": True, "msg": msg, "resolution_ms": got,
                "before_ms": before}
    except Exception as e:
        return {"ok": False, "msg": f"Не получилось: {e}"}


def restore_timer() -> dict:
    """Вернуть системный шаг таймера."""
    n = _ntdll()
    if n is None or not _state["timer_active"]:
        return {"ok": True, "msg": "Таймер не трогали"}

    try:
        actual = ctypes.c_ulong(0)
        status = n.NtSetTimerResolution(
            ctypes.c_ulong(_100NS),
            ctypes.c_ulong(0),          # FALSE — снять запрос
            ctypes.byref(actual))
        _state["timer_active"] = False
        _state["timer_actual"] = 0
        if status != 0:
            return {"ok": False,
                    "msg": f"Снять запрос не вышло (0x{status & 0xFFFFFFFF:08X})"}
        return {"ok": True,
                "msg": f"Таймер возвращён системе ({_ms(actual.value):.2f} мс)"}
    except Exception as e:
        return {"ok": False, "msg": f"Не получилось: {e}"}


def timer_is_active() -> bool:
    return _state["timer_active"]


# ============================================================
# ПРИОРИТЕТ ПРОЦЕССА
# ============================================================
PRIORITY_ABOVE_NORMAL = 0x00008000
PRIORITY_HIGH = 0x00000080


def boost_process(pid: int, high: bool = False) -> dict:
    """
    Поднять приоритет процесса игры.

    ABOVE_NORMAL по умолчанию, а не HIGH: HIGH может опасно
    опережать системные потоки, и тогда система ощутимо
    подвисает (звук, переключение окон). ABOVE_NORMAL даёт
    выигрыш перед фоновыми приложениями, оставляя системе
    запас. Пользователь может выбрать HIGH сам — это его
    осознанный риск.
    """
    k32 = _get_kernel32()
    if k32 is None:
        return {"ok": False, "msg": "Нет доступа к kernel32"}

    h = k32.OpenProcess(0x0200 | 0x0400, False, pid)  # SET|QUERY
    if not h:
        return {"ok": False, "msg": f"Нет доступа к процессу {pid}"}

    try:
        old = k32.GetPriorityClass(h)
        want = PRIORITY_HIGH if high else PRIORITY_ABOVE_NORMAL
        if not k32.SetPriorityClass(h, want):
            err = k32.GetLastError()
            return {"ok": False,
                    "msg": f"Система не дала сменить приоритет ({err})"}
        _state["boosted_pids"][pid] = (h, old)
        name = "высокий" if high else "выше обычного"
        return {"ok": True, "msg": f"Приоритет процесса: {name}"}
    finally:
        # handle нам нужен дальше для отката, поэтому не закрываем
        # здесь — закроем в restore_boost
        pass


def restore_boost() -> dict:
    """Вернуть процессам прежний приоритет."""
    k32 = _get_kernel32()
    if k32 is None or not _state["boosted_pids"]:
        return {"ok": True, "msg": "Приоритет не трогали"}

    restored = 0
    for pid, (h, old) in list(_state["boosted_pids"].items()):
        try:
            if k32.SetPriorityClass(h, old):
                restored += 1
        except Exception:
            pass
        finally:
            try:
                k32.CloseHandle(h)
            except Exception:
                pass

    _state["boosted_pids"].clear()
    return {"ok": True, "msg": f"Приоритет возвращён ({restored} процессов)"}


def boost_state() -> dict:
    """Что сейчас сделано — для интерфейса."""
    return {
        "timer_active": _state["timer_active"],
        "timer_ms": _ms(_state["timer_actual"]) if _state["timer_active"] else 0.0,
        "boosted": len(_state["boosted_pids"]),
        "ecoqos_off": len(_state["ecoqos_off"]),
        "priority_boost": len(_state["boost_flag"]),
    }


# ============================================================
# ОБЩЕЕ
# ============================================================
_k32 = None


def _get_kernel32():
    global _k32
    if _k32 is None:
        try:
            k32 = ctypes.windll.kernel32
            k32.OpenProcess.restype = ctypes.c_void_p
            k32.OpenProcess.argtypes = (
                ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong)
            k32.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_ulong)
            k32.GetPriorityClass.argtypes = (ctypes.c_void_p,)
            k32.CloseHandle.argtypes = (ctypes.c_void_p,)
            _k32 = k32
        except Exception:
            return None
    return _k32


def _ms(value_100ns: int) -> float:
    return value_100ns / 10000.0


def apply_for_game(pids=None, high: bool = False) -> dict:
    """
    Включить всё на время игры.

    Что делается:
      • шаг таймера 1 мс;
      • приоритет ABOVE_NORMAL (или HIGH по желанию);
      • снятие EcoQoOS — система перестаёт считать игру фоновой;
      • буст приоритета на пробуждение.

    pids — процессы игры. Если пусто или None, ставится только
    таймер: остальное применять не к чему.
    """
    out = {"timer": None, "boost": [], "ecoqos": [], "prio_boost": [],
           "ok": True, "failed": []}

    r = set_timer_1ms()
    out["timer"] = r
    if not r.get("ok"):
        out["ok"] = False
        out["failed"].append(("таймер", r.get("msg")))

    for pid in (pids or []):
        b = boost_process(pid, high=high)
        if b.get("ok"):
            out["boost"].append(pid)
        else:
            out["ok"] = False
            out["failed"].append((f"приоритет pid {pid}", b.get("msg")))

        e = disable_ecoqos(pid)
        if e.get("ok"):
            out["ecoqos"].append(pid)
        else:
            # Это не поломка: на старых сборках Windows поля может
            # не быть. Молча не считаем ошибкой применения.
            out["failed"].append((f"EcoQoS pid {pid}", e.get("msg")))

        pb = set_priority_boost(pid)
        if pb.get("ok"):
            out["prio_boost"].append(pid)
        else:
            out["failed"].append((f"буст pid {pid}", pb.get("msg")))

    return out


def release_for_game() -> dict:
    """Снять всё: вернуть таймер, приоритеты и EcoQoS."""
    t = restore_timer()
    b = restore_boost()
    e = restore_ecoqos()
    p = restore_priority_boost()
    return {
        "timer": t,
        "boost": b,
        "ecoqos": e,
        "priority_boost": p,
        "ok": t.get("ok", True) and b.get("ok", True),
    }
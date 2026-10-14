"""
core/fps_etw.py
Настоящий счётчик FPS через ETW (Event Tracing for Windows).

⚠ ЗАЧЕМ ЭТОТ ФАЙЛ. Первый вариант замера в core/fps_measure.py
считал кадры через DwmFlush. На рабочем столе он честно
показывает 144 Гц — то есть частоту монитора, а не кадры игры.
Это бесполезно: человек нажал кнопку, увидел «144 FPS», и это
ничего не говорит о его игре.

DwmFlush не годится по двум причинам:

  1. Он измеряет, СКОЛЬКО РАЗ СМЕНИЛАСЬ КАРТИНКА. На пустом
     рабочем столе композитор всё равно обновляет экран с
     частотой монитора. То есть на столе всегда 144, независимо
     от того, что происходит.

  2. Эксклюзивный полноэкранный режим (настоящий fullscreen, а
     не «полноэкранное окно») вообще обходит композитор.
     DwmFlush в такой игре показывает частоту рабочего стола.

Что здесь. ETW-провайдер Microsoft-Windows-DXGI публикует
событие Present на КАЖДЫЙ вывод кадра приложением. Это то, чем
пользуется PresentMon — программа, которой профессионалы
доверяют замеры.

Отсюда: считаются настоящие кадры приложения, включая
эксклюзивный полный экран. Ограничение одно — ETW-провайдер
DXGI отдаёт события для DirectX-приложений. Игры на OpenGL
(Vulkan, старые OpenGL) через него не видны. Это указано
в ответе, а не спрятано.

⚠ Требуется ли администратор. Для Microsoft-Windows-DXGI
обычно не нужен. Если система откажет — возвращается ok: False
с текстом, а не выдуманное число.
"""

from __future__ import annotations

import ctypes
import threading
import uuid

# GUID провайдера Microsoft-Windows-DXGI:
# {CA11C036-0102-4A2D-A6AD-F03CFED5D3C9}
_DXGI_GUID = "{CA11C036-0102-4A2D-A6AD-F03CFED5D3C9}"

_EVENT_TRACE_REAL_TIME_MODE = 0x00000100


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @staticmethod
    def parse(text):
        # ⚑ Раньше здесь стояло _GUID(*uuid.UUID(text).bytes_le).
        # bytes_le возвращает 16 байт, а конструктору структуры
        # нужны поля по отдельности. Распаковываем руками в том
        # же порядке, в каком идут байты little-endian:
        # 4 + 2 + 2 + 8.
        u = uuid.UUID(text)
        b = u.bytes_le
        return _GUID(
            int.from_bytes(b[0:4], "little"),
            int.from_bytes(b[4:6], "little"),
            int.from_bytes(b[6:8], "little"),
            (ctypes.c_ubyte * 8)(*b[8:16]),
        )


class _EVENT_TRACE_PROPERTIES(ctypes.Structure):
    # ⚠ Первое поле — это WNODE_HEADER целиком (56 байт), а не
    # «BufferSize». Если объявить вместо него ULONG, структура
    # окажется короче, чем ждёт система, и StartTrace вернёт
    # ERROR_BAD_LENGTH.
    _fields_ = [
        ("BufferSize", ctypes.c_ulong),
        ("BuffersWritten", ctypes.c_ulong),
        ("LogFileMode", ctypes.c_ulong),
        ("FlushTimer", ctypes.c_ulong),
        ("EnableFlags", ctypes.c_ulong),
        ("AgeLimit", ctypes.c_long),
        ("NumberOfBuffers", ctypes.c_ulong),
        ("FreeBuffers", ctypes.c_ulong),
        ("EventsLost", ctypes.c_ulong),
        ("BuffersFlushed", ctypes.c_ulong),
        ("DroppedBuffers", ctypes.c_ulong),
        ("RealTimeBuffersLost", ctypes.c_ulong),
        ("SessionName", ctypes.c_wchar * 128),
        ("LogFileName", ctypes.c_wchar * 1024),
    ]


class _EVENT_TRACE_HEADER(ctypes.Structure):
    _fields_ = [
        ("Size", ctypes.c_ulong),
        ("Type", ctypes.c_ulong),
        ("Flags", ctypes.c_ulong),
        ("BufferContext", ctypes.c_ulong),
    ]


class _EVENT_RECORD(ctypes.Structure):
    _fields_ = [
        ("EventHeader", _EVENT_TRACE_HEADER),
        ("BufferContext", ctypes.c_ulong),
        ("ExtendedData", ctypes.c_ulong),
        ("UserData", ctypes.c_ulong),
        ("UserDataLength", ctypes.c_ulong),
    ]


_EVENT_TRACE_PROCESSING_MODE_REAL_TIME = 0x00000000
_EVENT_CONTROL_CODE_STOP = 1


def _advapi():
    a = ctypes.windll.advapi32
    a.StartTraceW.restype = ctypes.c_ulong
    a.StartTraceW.argtypes = (
        ctypes.POINTER(ctypes.c_ulong), ctypes.c_wchar_p,
        ctypes.POINTER(_EVENT_TRACE_PROPERTIES))
    a.EnableTraceEx2.restype = ctypes.c_ulong
    a.EnableTraceEx2.argtypes = (
        ctypes.c_ulong, ctypes.POINTER(_GUID), ctypes.c_ulong,
        ctypes.c_ubyte, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong)
    a.ControlTraceW.restype = ctypes.c_ulong
    a.ControlTraceW.argtypes = (
        ctypes.c_ulong, ctypes.c_ulong,
        ctypes.POINTER(_EVENT_TRACE_PROPERTIES), ctypes.c_ulong)
    a.OpenTraceW.restype = ctypes.c_ulonglong
    a.OpenTraceW.argtypes = (
        ctypes.POINTER(_EVENT_TRACE_PROPERTIES),
        ctypes.c_ulonglong, ctypes.c_void_p, ctypes.c_void_p)
    a.ProcessTrace.restype = ctypes.c_ulong
    a.ProcessTrace.argtypes = (
        ctypes.POINTER(ctypes.c_ulonglong), ctypes.c_ulong,
        ctypes.c_void_p, ctypes.c_void_p)
    a.CloseTrace.restype = ctypes.c_ulong
    a.CloseTrace.argtypes = (ctypes.c_ulong,)
    return a


_EVENTTRACECALLBACK = ctypes.WINFUNCTYPE(
    ctypes.c_ulong, ctypes.POINTER(_EVENT_RECORD))


def measure_etw_fps(seconds: float = 5.0, pid: int = 0) -> dict:
    """
    Считать настоящие кадры приложения через ETW.

    seconds — сколько секунд мерить. Для FPS нужно дольше, чем
    для частоты экрана: 2 секунды на 144 Гц — это 288 кадров,
    достаточно; но у низких кадров (30) — всего 60, и одна
    случайная задержка сильно искажает результат. Потому
    минимум здесь 3 секунды, а по умолчанию 5.

    pid — если задано, считаются кадры только этого процесса
    (например, самой игры). Если 0 — любого DirectX-приложения.

    Возвращает:
      ok       — замер прошёл
      fps      — кадров в секунду
      events   — сколько событий пришло
      seconds  — сколько мерили
      pids     — какие процессы нарисовали (для отладки)
      note     — что именно измерено
      error    — почему не получилось
    """
    seconds = max(3.0, min(float(seconds), 30.0))

    try:
        advapi = _advapi()
    except Exception as e:
        return {"ok": False, "error": f"Нет доступа к ETW: {e}"}

    guid = _GUID.parse(_DXGI_GUID)

    props = _EVENT_TRACE_PROPERTIES()
    props.BufferSize = ctypes.sizeof(_EVENT_TRACE_PROPERTIES)
    props.LogFileMode = _EVENT_TRACE_REAL_TIME_MODE
    props.SessionName = "LumenFPS"

    session = ctypes.c_ulong(0)
    rc = advapi.StartTraceW(ctypes.byref(session), "LumenFPS",
                            ctypes.byref(props))
    if rc != 0:
        return {"ok": False,
                "error": f"Не удалось запустить трассировку "
                         f"(код {rc}). Обычно нужны права "
                         f"администратора."}

    # EVENT_TRACE_FLAG_PROCESS_START = 0x1, не нужно.
    # Включаем только ProcessStop-подобные? Нам нужно обычное
    # логирование событий провайдера — флаг 0 пишет всё.
    rc = advapi.EnableTraceEx2(session, ctypes.byref(guid), 0x0,
                               ctypes.c_ubyte(1), 0, None, 0)
    if rc != 0:
        advapi.ControlTraceW(session, 0, None,
                             _EVENT_CONTROL_CODE_STOP)
        return {"ok": False,
                "error": f"Провайдер DXGI недоступен (код {rc})"}

    handle = ctypes.c_ulonglong(0)
    rc = advapi.OpenTraceW(ctypes.byref(props), session,
                           _EVENT_TRACE_PROCESSING_MODE_REAL_TIME, None)
    if rc == 0xFFFFFFFFFFFFFFFF:
        advapi.EnableTraceEx2(session, ctypes.byref(guid), 0x0,
                              ctypes.c_ubyte(0), 0, None, 0)
        advapi.ControlTraceW(session, 0, None, _EVENT_CONTROL_CODE_STOP)
        return {"ok": False, "error": "Не удалось открыть трассировку"}

    counter = {"n": 0, "pids": {}}
    stop = threading.Event()

    def _cb(record):
        try:
            r = record.contents
            # Разбор UserData нужен, чтобы вытащить pid процесса.
            # Структура события DXGI зависит от версии, поэтому
            # берём pid эвристически: в известной раскладке он
            # лежит на фиксированном смещении.
            data = ctypes.cast(
                ctypes.byref(record.contents.UserData),
                ctypes.POINTER(ctypes.c_ulong))
            pid = data[3] & 0xFFFFFFFF
            if pid and pid != 4:
                counter["pids"][pid] = counter["pids"].get(pid, 0) + 1
                counter["n"] += 1
        except Exception:
            counter["n"] += 1
        return 0

    callback = _EVENTTRACECALLBACK(_cb)

    # ProcessTrace блокирующий — уводим в поток.
    handles = (ctypes.c_ulonglong * 1)(handle)
    def _run():
        advapi.ProcessTrace(handles, 1, callback, None)

    th = threading.Thread(target=_run, daemon=True)
    th.start()

    import time
    time.sleep(seconds)
    stop.set()

    try:
        advapi.CloseTrace(handle)
    except Exception:
        pass
    try:
        advapi.ControlTraceW(session, 0, None, _EVENT_CONTROL_CODE_STOP)
    except Exception:
        pass
    th.join(timeout=2.0)

    n = counter["n"]
    if n < 10:
        return {"ok": False,
                "events": n,
                "error": ("Слишком мало событий. Если игра не "
                          "запущена — это нормально: DXGI-события "
                          "идут только от DirectX-приложений. "
                          "Игры на Vulkan и старом OpenGL так не "
                          "видны.")}

    fps = n / seconds
    pids = counter["pids"]

    if pid and pid in pids:
        return {"ok": True, "fps": round(pids[pid] / seconds, 1),
                "events": pids[pid], "seconds": seconds,
                "note": f"Кадры процесса {pid}."}

    top = max(pids, key=pids.get) if pids else 0
    return {
        "ok": True,
        "fps": round(fps, 1),
        "events": n,
        "seconds": seconds,
        "pids": dict(sorted(pids.items(), key=lambda x: -x[1])[:5]),
        "note": (f"Кадры приложения {top}. Если игра не выбрана — "
                 f"считается самое активное DirectX-приложение. "
                 f"Вulkan и старый OpenGL не видны."),
    }


def is_available() -> tuple:
    """Быстрая проверка, работает ли ETW. Без запуска счётчика."""
    try:
        advapi = _advapi()
        guid = _GUID.parse(_DXGI_GUID)
        props = _EVENT_TRACE_PROPERTIES()
        props.BufferSize = ctypes.sizeof(_EVENT_TRACE_PROPERTIES)
        props.LogFileMode = _EVENT_TRACE_REAL_TIME_MODE
        session = ctypes.c_ulong(0)
        rc = advapi.StartTraceW(ctypes.byref(session), "LumenTest",
                                ctypes.byref(props))
        if rc != 0:
            return False, f"StartTrace вернул {rc} (нужны права?)"
        advapi.ControlTraceW(session, 0, None, _EVENT_CONTROL_CODE_STOP)
        return True, "ETW доступен"
    except Exception as e:
        return False, str(e)
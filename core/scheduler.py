"""
core/scheduler.py  🌟 ULTIMATE
Планировщик фоновых задач.

Следит за состоянием системы и реагирует на пороги:
  • CPU горячее X°C       → уведомление / переход в сбалансированный план
  • DNS не отвечает       → сброс DNS-кэша
  • старые файлы в %TEMP% → удаление

Работает отдельным потоком, не грузит UI.
Каждая задача может быть включена/выключена и имеет период.

⚠ Задачи «Сброс standby-кэша RAM» здесь больше нет.

Она была включена по умолчанию, срабатывала каждые 60 секунд
при 85% занятой памяти и запускала EmptyStandbyList.exe.

На 15 ГБ RAM порог в играх превышался постоянно. Сброс standby-
кэша ПРИНУДИТЕЛЬНО вытесняет закэшированные страницы, и системе
приходится заново читать файлы с диска. Это не «приложения
получили память», это регулярные микрофризы на ровном месте —
ровно тот симптом, из-за которого жалуются на просадку FPS.

Если памяти реально не хватает, дефолтная очистка Windows
(Standby Cache) освобождает её сама. Принудительная чистка
вреднее той проблемы, которую решает.

Настройки живут в scheduler.json рядом с другими данными Ultimate.
"""

import json
import threading
import time
from pathlib import Path


_STATE_FILE = "scheduler.json"


def _state_path() -> Path:
    from . import config
    return config.DATA_DIR / _STATE_FILE


# ============================================================
# КАТАЛОГ ЗАДАЧ
# ============================================================
# interval — как часто проверять (секунды)
# threshold — порог срабатывания
TASKS = {
    # ⚠ "ram_cleanup" удалён из каталога целиком. Раньше он был
    # здесь с enabled=True и срабатывал каждые 60 секунд при 85%
    # памяти, запуская EmptyStandbyList.exe. Принудительный сброс
    # standby-кэша вытесняет закэшированные страницы и заставляет
    # систему перечитывать файлы с диска — на 15 ГБ RAM это были
    # регулярные микрофризы во время игры. Причина разбора в
    # шапке модуля.

    "temp_watch": {
        "label": "🌡 Слежение за температурой CPU",
        "desc": "Если CPU держится выше порога — переходим на "
                "сбалансированный план питания, чтобы не перегреться.",
        "unit": "°C",
        "threshold": 85,
        "interval": 120,
        "enabled": False,
        "action": "cooldown",
    },
    "dns_flush": {
        "label": "🌐 Сброс DNS-кэша",
        "desc": "Периодически чистим DNS-кэш — убирает зависшие соединения "
                "при смене сети или после обрыва.",
        "unit": "мин",
        "threshold": 30,
        "interval": 30,
        "enabled": False,
        "action": "flush_dns",
    },
    "cleanup_temp": {
        "label": "🗑 Чистка временных файлов",
        "desc": "Периодически удаляем содержимое %TEMP% старше указанного "
                "возраста. Освобождает место без ручной уборки.",
        "unit": "ч",
        "threshold": 24,
        "interval": 60,
        "enabled": False,
        "action": "clean_temp",
    },
}


def list_tasks() -> dict:
    return TASKS


def _load() -> dict:
    """Загружает состояние, применяя дефолты для новых задач."""
    p = _state_path()
    data = {}
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            data = {}

    out = {}
    for tid, spec in TASKS.items():
        saved = data.get(tid, {})
        out[tid] = {
            "id": tid,
            "label": spec["label"],
            "desc": spec["desc"],
            "unit": spec["unit"],
            "enabled": saved.get("enabled", spec["enabled"]),
            "threshold": saved.get("threshold", spec["threshold"]),
            "interval": saved.get("interval", spec["interval"]),
            "action": spec["action"],
            "last_run": saved.get("last_run", 0),
        }
    return out


def _save(state: dict):
    p = _state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def get_state() -> dict:
    return _load()


def set_task(task_id: str, **kwargs):
    """Меняет настройки задачи: enabled / threshold / interval."""
    state = _load()
    if task_id not in state:
        return None

    for key in ("enabled", "threshold", "interval"):
        if key in kwargs:
            value = kwargs[key]
            if key == "enabled":
                value = bool(value)
            elif key == "threshold":
                value = float(value) if "." in str(value) else int(value)
            else:
                value = max(10, int(value))
            state[task_id][key] = value

    _save(state)
    return state[task_id]


# ============================================================
# ИЗМЕРЕНИЯ
# ============================================================
def get_ram_percent() -> float:
    try:
        import psutil
        return psutil.virtual_memory().percent
    except ImportError:
        pass
    try:
        import ctypes
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        return float(stat.dwMemoryLoad)
    except Exception:
        return 0.0


def get_cpu_temp() -> int:
    """Температура CPU в °C. 0 если не удалось определить."""
    # Пробуем Open Hardware Monitor / LibreHardwareMonitor (WMI)
    try:
        from . import shell
        r = shell.run(
            'powershell -NoProfile -Command "(Get-CimInstance -Namespace root/OpenHardwareMonitor '
            '-ClassName Sensor -ErrorAction SilentlyContinue | '
            "Where-Object {$_.SensorType -eq 'Temperature' -and $_.Name -match 'CPU'} "
            '| Select-Object -First 1 -ExpandProperty Value)"',
            shell=True, capture_output=True, text=True, timeout=8
        )
        out = (r.stdout or "").strip()
        if out:
            return int(float(out))
    except Exception:
        pass

    # Пробуем прямой доступ к сенсорам материнки
    try:
        from . import reg
        # AMD Zen: температура CPU набора через HWiNFO-подобные ключи
        v = reg.get_value(
            r"HKLM:HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            "Temperature", None
        )
        if v is not None:
            return int(v)
    except Exception:
        pass

    return 0


# ============================================================
# ДЕЙСТВИЯ
# ============================================================
def _is_admin() -> bool:
    """Есть ли права администратора (реально, не через UAC-фильтр)."""
    try:
        import winreg
        k = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, "SOFTWARE", 0, winreg.KEY_WRITE
        )
        winreg.CloseKey(k)
        return True
    except (PermissionError, OSError):
        return False


def _flush_dns() -> dict:
    try:
        from . import shell
        r = shell.run("ipconfig /flushdns", shell=True,
                      capture_output=True, timeout=15)
        return {"ok": r.returncode == 0, "msg": "DNS-кэш сброшен"}
    except Exception as e:
        return {"ok": False, "msg": str(e)}


def _cooldown() -> dict:
    """
    Переход на сбалансированный план при высокой температуре.

    ⚠ Раньше здесь стояло безусловное `return {"ok": True}` —
    вывод команды отбрасывался. То есть при перегреве
    сообщалось «охлаждение применено», хотя без прав
    администратора powercfg отвечает кодом 1 и план оставался
    прежним. Само сообщение об охлаждении — ложное обещание
    в худшем месте: человек ждёт, что температура упадёт.
    """
    try:
        from . import shell
        r = shell.run("powercfg /setactive SCHEME_BALANCED",
                      shell=True, capture_output=True, timeout=10)
        code = getattr(r, "returncode", 0)
    except Exception as e:
        return {"ok": False, "msg": str(e)}

    if code != 0:
        err = (getattr(r, "stderr", b"") or b"")
        if isinstance(err, bytes):
            err = err.decode("cp866", errors="ignore")
        return {"ok": False,
                "msg": ("План питания не переключился — нет прав "
                        "администратора" if not err.strip()
                        else f"План питания не переключился: "
                             f"{err.strip()[:60]}")}
    return {"ok": True,
            "msg": "План питания → Сбалансированный (охлаждение)"}


def _clean_temp() -> dict:
    """Удаление старых файлов из %TEMP%."""
    import os
    import tempfile
    import time as _t

    hours = TASKS["cleanup_temp"]["threshold"]
    cutoff = _t.time() - hours * 3600
    temp = tempfile.gettempdir()

    removed = 0
    freed = 0
    try:
        for root, dirs, files in os.walk(temp, topdown=False):
            for name in files:
                path = os.path.join(root, name)
                try:
                    st = os.stat(path)
                    if st.st_mtime < cutoff:
                        os.remove(path)
                        removed += 1
                        freed += st.st_size
                except (OSError, PermissionError):
                    continue
    except Exception as e:
        return {"ok": False, "msg": str(e), "removed": removed}

    mb = freed / (1024 * 1024)
    return {"ok": True, "msg": f"удалено {removed} файлов ({mb:.1f} МБ)"}


ACTIONS = {
    "flush_dns": _flush_dns,
    "cooldown": _cooldown,
    "clean_temp": _clean_temp,
}


def run_task_now(task_id: str) -> dict:
    """Запустить задачу вручную, независимо от порогов."""
    state = _load()
    if task_id not in state:
        return {"ok": False, "msg": "Задача не найдена"}

    action = ACTIONS.get(state[task_id]["action"])
    if not action:
        return {"ok": False, "msg": "Неизвестное действие"}

    result = action()
    state[task_id]["last_run"] = time.time()
    _save(state)
    return result


# ============================================================
# ФОНОВЫЙ ПЛАНЩИРОВЩИК
# ============================================================
_thread = None
_stop = threading.Event()
_last_fired: dict = {}
_events: list = []   # последние срабатывания для UI


def _fire(task_id: str, result: dict):
    state = _load()
    state[task_id]["last_run"] = time.time()
    _save(state)

    if result.get("ok"):
        _failed_streak[task_id] = 0
    else:
        _failed_streak[task_id] = _failed_streak.get(task_id, 0) + 1

    _events.insert(0, {
        "task": task_id,
        "label": state[task_id]["label"],
        "ok": result.get("ok", False),
        "msg": result.get("msg", ""),
        "time": time.time(),
    })
    del _events[30:]

    try:
        from . import logger
        logger.get_logger().info(
            f"[scheduler] {state[task_id]['label']}: {result.get('msg')}"
        )
    except Exception:
        pass


_failed_streak: dict = {}


def _should_run(task_id: str, spec: dict) -> bool:
    """Порог достигнут и пора повторить?"""
    now = time.time()
    last = _last_fired.get(task_id, 0)

    # Если задача падает 5 раз подряд — отключаем, чтобы не спамить
    if _failed_streak.get(task_id, 0) >= 5:
        state = _load()
        if task_id in state and state[task_id]["enabled"]:
            state[task_id]["enabled"] = False
            _save(state)
            _events.insert(0, {
                "task": task_id,
                "label": state[task_id]["label"],
                "ok": False,
                "msg": "авто-отключена после 5 неудач",
                "time": now,
            })
            del _events[30:]
        return False

    # не чаще чем раз в interval секунд между срабатываниями
    if now - last < spec["interval"]:
        return False

    action = spec["action"]

    # ⚠ Ветки clear_standby больше нет — задача удалена из
    # каталога вместе с функцией и из ACTIONS.

    if action == "flush_dns":
        return True   # чистим по расписанию

    if action == "cooldown":
        temp = get_cpu_temp()
        return temp > 0 and temp >= spec["threshold"]

    if action == "clean_temp":
        return True

    return False


def _loop():
    while not _stop.wait(30):
        try:
            state = _load()
            for tid, spec in state.items():
                if not spec["enabled"]:
                    continue

                if _should_run(tid, spec):
                    action = ACTIONS.get(spec["action"])
                    if not action:
                        continue
                    try:
                        result = action()
                        _last_fired[tid] = time.time()
                        _fire(tid, result)
                    except Exception as e:
                        print(f"[scheduler] {tid}: {e}")
        except Exception as e:
            print(f"[scheduler] цикл: {e}")


def start() -> bool:
    global _thread
    if _thread and _thread.is_alive():
        return False

    _stop.clear()
    _thread = threading.Thread(target=_loop, daemon=True)
    _thread.start()
    return True


def stop():
    _stop.set()


def is_running() -> bool:
    return bool(_thread and _thread.is_alive())


def start_on_boot() -> bool:
    """Поднимает планировщик при старте приложения."""
    if any(t["enabled"] for t in _load().values()):
        return start()
    return False


def recent_events(limit: int = 10) -> list:
    return _events[:limit]


def get_all_status() -> dict:
    enabled = sum(1 for t in _load().values() if t["enabled"])
    return {
        "running": is_running(),
        "enabled_tasks": enabled,
        "total_tasks": len(TASKS),
    }


def apply_all() -> dict:
    """Для кнопки «Применить ВСЁ» — запускает планировщик."""
    start()
    return {"ok": True, "msg": "Планировщик запущен"}


def revert_all() -> dict:
    stop()
    for tid in _load():
        set_task(tid, enabled=False)
    return {"ok": True, "msg": "Планировщик остановлен, все задачи выключены"}
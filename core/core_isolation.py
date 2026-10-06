"""
core/core_isolation.py  🌟 ULTIMATE
Изоляция ядра 0 — режим «игра получает своё ядро».

Что делает:
  Windows раскидывает фоновые задачи ( Defender, Discord, браузер,
  индексатор, звук) по ВСЕМ ядрам, включая ядро 0. Игра тоже
  работает на всех ядрах. В итоге ядро 0 постоянно прерывается
  фоновыми задачами, и кадры проседают — особенно 1% Low.

  Этот модуль забирает ядро 0 под управление игры:
    • Игра получает ВСЕ ядра, включая 0
    • Фоновые процессы уводятся на ядра 1..N

Как работает (реально, без магии):
  1. Находим процессы, которые можно увести — самые нагруженные
     фоновые (по числу потоков/IO)
  2. Через NtSetInformationThread ставим им маску ядер 1..N
  3. Ядро 0 остаётся доступным в основном для игры и системы

⚠ Не магия и не «+30% FPS». Это убирает конкуренцию за ядро 0
   в 1% Low. Эффект виден на 6/12-ядровых CPU с включённым SMT.

Автоматически включается только на время работы игры (см.
game_profiles) и снимается после закрытия.
"""

import ctypes
import subprocess  # noqa

from . import shell

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


# NT-константы для маски потоков
_THREAD_SET_INFORMATION = 0x0002
_THREAD_INFORMATION_CLASS_THREAD_AFFINITY = 0
_MASK_ALL_CORES = 0xFFFF


def get_cpu_info() -> dict:
    if HAS_PSUTIL:
        logical = psutil.cpu_count(logical=True) or 1
        physical = psutil.cpu_count(logical=False) or logical
    else:
        logical = physical = 4
    return {
        "logical": logical,
        "physical": physical,
        "has_smt": logical > physical,
    }


# ============================================================
# АФФИНИТИ ЧЕРЕЗ WINDOWS API
# ============================================================
_ntdll = None


def _get_ntdll():
    global _ntdll
    if _ntdll is None:
        try:
            _ntdll = ctypes.windll.ntdll
        except Exception:
            return None
    return _ntdll


def _set_thread_affinity(pid: int, mask: int) -> bool:
    """
    Ставит маску ядер для ВСЕХ потоков процесса.
    mask — битовая маска: бит 0 = ядро 0, бит 1 = ядро 1...
    """
    ntdll = _get_ntdll()
    if ntdll is None:
        return False

    try:
        kernel32 = ctypes.windll.kernel32
        THREAD_ALL_ACCESS = 0x1F0FFF

        handles = kernel32.OpenProcess(0x0400 | 0x0010, False, pid)  # QUERY_INF|VM_READ
        if not handles:
            return False
        kernel32.CloseHandle(handles)

        success_count = 0
        total = 0
        for tid in _thread_ids(pid):
            total += 1
            h = kernel32.OpenThread(THREAD_ALL_ACCESS, False, tid)
            if not h:
                continue
            aff = ctypes.c_ulonglong(mask)
            status = ntdll.NtSetInformationThread(
                ctypes.c_void_p(h),
                _THREAD_INFORMATION_CLASS_THREAD_AFFINITY,
                ctypes.byref(aff),
                ctypes.sizeof(aff),
            )
            kernel32.CloseHandle(h)
            if status == 0:
                success_count += 1

        return success_count > 0 if total else False
    except Exception as e:
        print(f"[core_isolation] affinity pid {pid}: {e}")
        return False


def _thread_ids(pid: int):
    if not HAS_PSUTIL:
        return []
    ids = []
    try:
        proc = psutil.Process(pid)
        for t in proc.threads():
            ids.append(t.id)
    except Exception:
        pass
    return ids


# ============================================================
# МАСКИ
# ============================================================
def mask_all_cores() -> int:
    """Маска всех ядер (по умолчанию система так и работает)."""
    n = get_cpu_info()["logical"]
    return (1 << n) - 1


def mask_without_core0() -> int:
    """Все ядра КРОМЕ нулевого — для фоновых процессов."""
    n = get_cpu_info()["logical"]
    if n <= 1:
        return 1
    return ((1 << n) - 1) & ~1


def core0_mask() -> int:
    """Только ядро 0."""
    return 1


def describe_plan() -> dict:
    """
    Что именно будет сделано — для интерфейса.
    """
    info = get_cpu_info()
    n = info["logical"]
    return {
        "logical": n,
        "physical": info["physical"],
        "has_smt": info["has_smt"],
        "background_mask": mask_without_core0(),
        "background_cores": f"1-{n - 1}" if n > 1 else "1",
        "reserved_core": "0",
        "psutil": HAS_PSUTIL,
    }


# ============================================================
# КАКИЕ ПРОЦЕССЫ УВОДИТЬ
# ============================================================
# Точечный список: известные фоновые потребители ресурсов.
KNOWN_BACKGROUND = {
    "discord.exe": "Discord",
    "discordhelper.exe": "Discord Helper",
    "chrome.exe": "Chrome",
    "msedge.exe": "Edge",
    "firefox.exe": "Firefox",
    "brave.exe": "Brave",
    "opera.exe": "Opera",
    "steam.exe": "Steam",
    "steamwebhelper.exe": "Steam Web Helper",
    "onedrive.exe": "OneDrive",
    "searchindexer.exe": "Проводник Windows",
    "searchprotocolhost.exe": "Поиск Windows",
    "searchfilterhost.exe": "Поиск Windows",
    "spotify.exe": "Spotify",
    "telegram.exe": "Telegram",
    "slack.exe": "Slack",
    "notion.exe": "Notion",
    "obs64.exe": "OBS",
    "epicgameslauncher.exe": "Epic Games",
    "battlenet.exe": "Battle.net",
    "javaw.exe": "Java (Minecraft и др.)",
}

# Эти НЕ трогаем: без них система работает хуже
NEVER_TOUCH = {
    "system", "system idle process", "registry", "memory compression",
    "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe",
    "lsass.exe", "svchost.exe", "smss.exe", "audiodg.exe",
    "dwm.exe", "explorer.exe", "taskhostw.exe", "runtimebroker.exe",
    "wudfhost.exe", "fontdrvhost.exe",
}


def find_background_processes(min_threads: int = 2, limit: int = 12) -> list:
    """
    Находит фоновые процессы, которые стоит увести с ядра 0.

    Приоритет: известные приложения + процессы с заметной нагрузкой.
    """
    if not HAS_PSUTIL:
        return []

    found = []
    for proc in psutil.process_iter(["pid", "name", "num_threads",
                                     "cpu_percent"]):
        try:
            name = (proc.info.get("name") or "").strip()
            pid = proc.info.get("pid")
            threads = proc.info.get("num_threads") or 0

            if not name or not pid:
                continue

            low = name.lower()
            if low in NEVER_TOUCH:
                continue

            known = KNOWN_BACKGROUND.get(low)
            if known:
                found.append({
                    "pid": pid,
                    "name": name,
                    "label": known,
                    "threads": threads,
                    "known": True,
                })
            elif threads >= max(4, min_threads * 2):
                # неизвестный, но многопоточный — тоже кандидат
                found.append({
                    "pid": pid,
                    "name": name,
                    "label": name,
                    "threads": threads,
                    "known": False,
                })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        except Exception:
            continue

    # известные вперёд, потом по числу потоков
    found.sort(key=lambda x: (not x["known"], -x["threads"]))
    return found[:limit]


# ============================================================
# ПРИМЕНЕНИЕ / ОТКАТ
# ============================================================
_isolated = False
_touched = []


def isolate(apply_to_background: bool = True, limit: int = 12) -> dict:
    """
    Уводит фоновые процессы с ядра 0.

    apply_to_background=False — только отчёт что будет сделано
    (dry run, ничего не меняет).
    """
    global _isolated, _touched

    info = get_cpu_info()
    if info["logical"] <= 1:
        return {"ok": False, "msg": "Одно ядро — изоляция бессмысленна"}

    bg = find_background_processes(limit=limit)
    mask = mask_without_core0()

    if not apply_to_background:
        return {
            "ok": True,
            "dry_run": True,
            "plan": describe_plan(),
            "would_affect": bg,
            "msg": f"Будет уведено с ядра 0: {len(bg)} процессов",
        }

    done = []
    for proc in bg:
        if _set_thread_affinity(proc["pid"], mask):
            done.append(proc["label"])

    _touched = [p["pid"] for p in bg if p["label"] in done]
    _isolated = True

    return {
        "ok": True,
        "affected": done,
        "count": len(done),
        "mask": mask,
        "msg": f"Ядро 0 изолировано: {len(done)} фоновых процессов уведено",
    }


def release() -> dict:
    """
    Возвращает всем процессам все ядра.
    Вызывается после закрытия игры.
    """
    global _isolated, _touched

    if not _isolated:
        return {"ok": True, "msg": "Изоляция не была активна"}

    allmask = mask_all_cores()
    for pid in _touched:
        _set_thread_affinity(pid, allmask)

    count = len(_touched)
    _touched = []
    _isolated = False

    return {
        "ok": True,
        "restored": count,
        "msg": f"Ядро 0 возвращено системе ({count} процессов)",
    }


def is_isolated() -> bool:
    return _isolated


def preview() -> dict:
    """Что будет сделано — для показа в интерфейсе до нажатия."""
    return {
        "plan": describe_plan(),
        "processes": find_background_processes(),
    }


# ============================================================
# ИНТЕГРАЦИЯ С ИГРОВЫМИ ПРОФИЛЯМИ
# ============================================================
def on_game_started():
    """Вызывается когда игра обнаружена."""
    return isolate(apply_to_background=True)


def on_game_stopped():
    """Вызывается когда игра закрыта — всё возвращается."""
    return release()


def get_all_status() -> dict:
    return {"isolated": _isolated}


def apply_all() -> dict:
    return isolate(apply_to_background=True)


def revert_all() -> dict:
    return release()
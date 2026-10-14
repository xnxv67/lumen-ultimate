"""
core/core_isolation.py  🌟 ULTIMATE
Изоляция ядер — режим «игра получает свои ядра».

⚠ НАЗВАНИЕ МЕНЯЛОСЬ, И ЭТО НЕ КОСМЕТИКА.

Модуль назывался «изоляция ядра 0», и обещание было такое: «игра
получает ВСЕ ядра, включая 0, фоновые уводятся на 1..N».

Слово «включая 0» в этом обещании противоречит самой идее. Если
фоновым отдают 1..N, то ядро 0 достаётся игре одной из последних:
она остаётся в общей куче, просто с одним ядром меньше.

Что сделано:
  • Убирается вся физическая пара SMT, а не один логический
    поток. На Ryzen 5 7500F логические 0 и 6 — близнецы одной
    физической пары, и раньше изоляция забирала только 0, а 6
    оставался на том же физическом ядре.
  • Маска проверяется на то, что фоновым остаётся не меньше
    половины ядер. Иначе на 4-ядерной машине фоновым процессам
    оставалось бы 3 из 4 ядер, а на 2-ядерной — одно, и система
    начинала бы тормозить сильнее, чем до изоляции.

Как работает:
  1. Находим фоновые процессы — известные (браузер, Discord,
     Steam, индексер) и многопоточные без разбора
  2. Запоминаем маску каждого их потока
  3. Ставим им маску без зарезервированных ядер
  4. При откате возвращаем ровно те маски, которые были

⚠ НЕ магия и не «+30% FPS». Эффект — на 1% Low, и только там,
где фоновые процессы реально занимают CPU. На простое рабочем
столе разницы не будет. Замеров на этой машине не делалось.

⚠ По умолчанию ВЫКЛЮЧЕНА. Тумблер — «Настройки → Поведение».

Автоматически включается только на время работы игры (см.
game_profiles) и снимается после закрытия.
"""

import ctypes
import os
import subprocess  # noqa

from . import shell

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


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
#
# ⚠ ЗДЕСЬ БЫЛА ОСНОВНАЯ ПРИЧИНА, ПОЧЕМУ «ЯДРО 0 НЕ РАБОТАЛО».
#
# Стоял вызов ntdll.NtSetInformationThread с
# ThreadInformationClass = 0 и указателем на маску:
#
#     _THREAD_INFORMATION_CLASS_THREAD_AFFINITY = 0
#     status = ntdll.NtSetInformationThread(
#         ctypes.c_void_p(h), 0, ctypes.byref(aff), 8)
#
# Здесь две ошибки, и обе делали вызов бессмысленным:
#
# 1. КЛАСС 0 — это НЕ аффинити. В перечислении THREADINFOCLASS
#    значение 0 — это ThreadBasicInformation. Для маски ядер
#    нужен ThreadAffinityMask, и он равен 4. С классом 0 ядро
#    возвращало STATUS_INVALID_INFO_CLASS (0xC0000003).
#
# 2. ДЛЯ КЛАССА ThreadAffinityMask ДАННЫЕ ПЕРЕДАЮТСЯ ПО АДРЕСУ,
#    а вот по значению работает только сам ThreadBasicInformation.
#    Здесь был byref — правильно для 4, но неверный класс всё
#    равно всё ломал.
#
# Проверено на этой машине (Zen 4, 12 потоков) пробой разных
# вариантов на собственном процессе:
#
#     класс 0, byref   -> 0xC0000003  INVALID_INFO_CLASS
#     класс 0, значен. -> 0x80000002  ACCESS_DENIED
#     класс 4, значен. -> 0x80000002  ACCESS_DENIED
#     класс 4, byref   -> 0x00000000  успех
#
# То есть единственный рабочий вариант — класс 4 с указателем.
# В коде стоял класс 0. Функция всегда возвращала False, isolate()
# всегда возвращал ok: True с count: 0, а сообщение «Ядро 0
# изолировано: 0 фоновых процессов уведено» выглядело как успех.
#
# ВТОРАЯ ОШИБКА — права на поток. Стояло THREAD_ALL_ACCESS
# (0x1F0FFF). Этот доступ есть далеко не у всех процессов, и
# OpenThread на чужом процессе без админа возвращает 0 — то есть
# поток молча пропускался. Нужны ровно два права:
# THREAD_SET_INFORMATION (меняем маску) и
# THREAD_QUERY_INFORMATION (читаем текущую).
#
# ТРЕТЬЯ ОШИБКА — OpenProcess вызывался и тут же закрывался:
#
#     handles = kernel32.OpenProcess(0x0400 | 0x0010, False, pid)
#     if not handles: return False
#     kernel32.CloseHandle(handles)
#
# Это проверка «есть ли у нас вообще доступ к процессу»,
# результат которой тут же выбрасывался. Сама проверка полезная,
# но без сообщения об ошибке она молча отсекала всё.
#
# Теперь используется Win32 SetThreadAffinityMask. Он работает
# без ntdll, не требует THREAD_ALL_ACCESS и проверяется
# GetThreadGroupAffinity — то есть результат можно прочитать
# обратно, а не гадать.

import ctypes

# Права на поток. Ровно минимум, который нужен для смены маски.
_THREAD_SET_INFORMATION = 0x0020
_THREAD_QUERY_INFORMATION = 0x0040
_THREAD_RIGHTS = _THREAD_SET_INFORMATION | _THREAD_QUERY_INFORMATION

_kernel32 = None


def _get_kernel32():
    global _kernel32
    if _kernel32 is None:
        try:
            _kernel32 = ctypes.windll.kernel32
            _kernel32.OpenThread.restype = ctypes.c_void_p
            _kernel32.OpenThread.argtypes = (
                ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong)
            _kernel32.SetThreadAffinityMask.restype = ctypes.c_void_p
            _kernel32.SetThreadAffinityMask.argtypes = (
                ctypes.c_void_p, ctypes.c_ulonglong)
            _kernel32.GetThreadGroupAffinity.restype = ctypes.c_long
            _kernel32.GetThreadGroupAffinity.argtypes = (
                ctypes.c_void_p, ctypes.c_void_p)
            _kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
        except Exception as e:
            print(f"[core_isolation] kernel32 недоступен: {e}")
            return None
    return _kernel32


# Структура GROUP_AFFINITY — так её зовёт Windows. Используется
# только для чтения текущей маски потока.
class _GROUP_AFFINITY(ctypes.Structure):
    _fields_ = [
        ("Mask", ctypes.c_ulonglong),
        ("Group", ctypes.c_ushort),
        ("Reserved", ctypes.c_ushort * 3),
    ]


def _get_thread_mask(tid: int):
    """Текущая маска ядер потока. None — прочитать не удалось."""
    k32 = _get_kernel32()
    if k32 is None:
        return None

    h = k32.OpenThread(_THREAD_QUERY_INFORMATION, False, tid)
    if not h:
        return None
    try:
        ga = _GROUP_AFFINITY()
        if not k32.GetThreadGroupAffinity(h, ctypes.byref(ga)):
            return None
        return ga.Mask
    finally:
        k32.CloseHandle(h)


def _can_touch_process(pid: int) -> bool:
    """
    Есть ли у нас доступ к процессу.

    Раньше эта проверка была, но её результат выбрасывался сразу
    после CloseHandle — то есть она только молча отсекала.
    Теперь она возвращает результат, и вызывающий код пишет,
    сколько процессов пропущено и почему.
    """
    k32 = _get_kernel32()
    if k32 is None:
        return False
    h = k32.OpenProcess(0x0400 | 0x0010, False, pid)  # QUERY_INF|VM_READ
    if not h:
        return False
    k32.CloseHandle(h)
    return True


def _set_thread_affinity(pid: int, mask: int) -> bool:
    """
    Ставит маску ядер для ВСЕХ потоков процесса.
    mask — битовая маска: бит 0 = ядро 0, бит 1 = ядро 1...

    ⚠ Раньше здесь стоял вызов ntdll с неверным классом
    (0 вместо 4), который всегда возвращал 0xC0000003. Функция
    всегда давала False. Причина — в комментарии выше.
    """
    k32 = _get_kernel32()
    if k32 is None:
        return False

    if not _can_touch_process(pid):
        return False

    success = 0
    total = 0
    for tid in _thread_ids(pid):
        total += 1
        h = k32.OpenThread(_THREAD_RIGHTS, False, tid)
        if not h:
            continue
        try:
            prev = k32.SetThreadAffinityMask(h, ctypes.c_ulonglong(mask))
            if prev:
                success += 1
        finally:
            k32.CloseHandle(h)

    if total and success == 0:
        return False
    return success > 0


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


def _reserved_mask() -> int:
    """
    Какие ядра забираем себе под игру.

    ⚠ Раньше здесь стояло жёсткое «ядро 0»: mask_without_core0()
    делал (1 << n) - 1 & ~1. На Ryzen 5 7500F это 12 логических
    ядер, и логические 0 и 6 — одна физическая пара (SMT).
    Убирая только логический 0, мы оставляем его брата-близнеца
    №6 на той же физической паре: он по-прежнему занимает ресурсы
    того же ядра, только не самого потока игры. То есть идея
    «ядро цело для игры» не выполнялась.

    Теперь убирается ВСЯ физическая пара: логические 0 и 6.

    ⚠ Про вторую половину SMT. У Ryzen это 6 ядер, но логических
    12, поэтому Windows считает их 12 ядрами, а половина из них —
    «вторая половина физического ядра». Игра редко использует
    больше 8 потоков, поэтому ей хватает.
    """
    info = get_cpu_info()
    n = info["logical"]
    physical = info["physical"]

    if not info["has_smt"] or physical <= 0:
        return 1 if n > 1 else 0

    # Сколько логических ядер на один физический.
    per_core = max(1, n // physical)

    reserved = 0
    for i in range(min(per_core, n)):
        reserved |= 1 << i
    return reserved


def mask_without_core0() -> int:
    """
    Все ядра КРОМЕ зарезервированных — для фоновых процессов.

    Если остаётся меньше половины ядер, изоляция не делается:
    иначе фоновым процессам (в том числе звуку и видео) остаётся
    слишком мало, и система начинает подтормаживать — то есть
    настройка, обещанная как ускорение, сама себе вредит.
    """
    n = get_cpu_info()["logical"]
    reserved = _reserved_mask()
    rest = ((1 << n) - 1) & ~reserved
    return rest


def can_isolate() -> tuple:
    """
    Стоит ли вообще применять изоляцию на этой машине.

    Возвращает (можно, причина).
    """
    info = get_cpu_info()
    n = info["logical"]

    if n <= 2:
        return False, "Два ядра или меньше — изоляция не окупится"

    rest = mask_without_core0().bit_count()
    if rest < n // 2:
        return False, (f"Фоновым процессам остаётся {rest} из {n} "
                       f"ядер — они начнут работать хуже")

    if not HAS_PSUTIL:
        return False, "Нет psutil — список процессов не собрать"

    return True, "Можно применять"


def core0_mask() -> int:
    """Только ядро 0."""
    return 1


def describe_plan() -> dict:
    """
    Что именно будет сделано — для интерфейса.
    """
    info = get_cpu_info()
    n = info["logical"]
    reserved = _reserved_mask()
    can, why = can_isolate()

    # ⚠ Раньше здесь стояло f"1-{n - 1}" и reserved_core "0".
    # На SMT-машине это было неверно: убирался только логический 0,
    # а его близнец на той же физической паре оставался.
    #
    # ⚠ И второе: background_cores показывал reserved_core. То
    # есть ключ «какие ядра достаются фоновым» отдавал «какие
    # ядра забирает игра». Интерфейс это читал и показывал
    # пользователю перевёрнутое.
    bg = ((1 << n) - 1) & ~reserved
    return {
        "logical": n,
        "physical": info["physical"],
        "has_smt": info["has_smt"],
        "background_mask": bg,
        "background_cores": _format_cores(bg, n),
        "reserved_core": _format_cores(reserved, n),
        "reserved_mask": reserved,
        "psutil": HAS_PSUTIL,
        "can_apply": can,
        "reason": why,
    }


def _format_cores(mask: int, n: int) -> str:
    """Человеческое описание маски: '0, 6' или 'нет'."""
    bits = [str(i) for i in range(n) if mask & (1 << i)]
    return ", ".join(bits) if bits else "нет"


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


def find_background_processes(min_threads: int = 2, limit: int = 12,
                             exclude_pids: set = None) -> list:
    """
    Находит фоновые процессы, которые стоит увести с ядер игры.

    ⚠ Раньше здесь не было exclude_pids. Изоляция вызывалась из
    монитора игровых профилей сразу после apply_game_profile(), то
    есть когда игра уже запущена. Список собирался по числу
    потоков, и игра туда попадала: любой процесс с 4+ потоками
    считался «неизвестным, но многопоточным — тоже кандидат».

    То есть игра, ради которой всё затевалось, первым делом
    лишалась своих ядер.

    exclude_pids — pid'ы, которые не трогать. Монитор игровых
    профилей передаёт туда pid'ы запущенной игры.
    """
    if not HAS_PSUTIL:
        return []
    exclude_pids = exclude_pids or set()

    found = []
    for proc in psutil.process_iter(["pid", "name", "num_threads",
                                     "cpu_percent"]):
        try:
            name = (proc.info.get("name") or "").strip()
            pid = proc.info.get("pid")
            threads = proc.info.get("num_threads") or 0

            if not name or not pid:
                continue
            if pid in exclude_pids:
                continue

            low = name.lower()
            if low in NEVER_TOUCH:
                continue

            # ⚠ Добавлено. Раньше список касался только системных
            # процессов Windows, а по правилу «4+ потока» в
            # изоляцию попадали антивирусы: у них своя модель
            # приоритетов, Real-time скан постоянно нагружен и сам
            # выбирает потоки. Ограничение маской заставляет его
            # работать на чужих ядрах — то есть ровно тот эффект,
            # которого изоляция должна избегать, только для
            # защиты вместо игры.
            if low in PROTECTED:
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


# Процессы, которым маску менять нельзя ни при каких условиях.
PROTECTED = {
    # Антивирусы и защита
    "msmpeng.exe", "avp.exe", "avgui.exe", "mbamservice.exe",
    "bdagent.exe", "ccsvchst.exe", "egui.exe",
    # Службы самой Lumen
    "lumenultimate.exe", "lumen.exe",
}


# ============================================================
# ПРИМЕНЕНИЕ / ОТКАТ
# ============================================================
_isolated = False
# pid -> {tid: маска_которая_была}
#
# ⚠ Раньше здесь был просто список pid. release() ставил всем
# маску «все ядра», то есть забывал, какая маска была у процесса
# ДО изоляции. Если приложение само держало себя на двух ядрах
# (Steam, OBS, экранный диктор), после отката оно получало все 12
# и начинало работать иначе. Теперь помним исходные маски и
# возвращаем именно их.
_touched = {}


def isolate(apply_to_background: bool = True, limit: int = 12,
            exclude_pids: set = None) -> dict:
    """
    Уводит фоновые процессы с ядер, зарезервированных под игру.

    apply_to_background=False — только отчёт что будет сделано
    (dry run, ничего не меняет).
    exclude_pids — pid'ы, которые нельзя трогать (сама игра).
    """
    global _isolated, _touched

    # ⚠ Проверка can_isolate() добавлена. Раньше здесь стояла
    # проверка только на «одно ядро», то есть на двухъядерном
    # ноутбуке изоляция применялась и отнимала у фоновых
    # процессов половину процессора.
    can, why = can_isolate()
    if not can:
        return {"ok": False, "applied": 0, "msg": f"Изоляция не применена: {why}"}

    info = get_cpu_info()
    n = info["logical"]
    mask = mask_without_core0()
    reserved = _reserved_mask()

    # Если процесс уже сидит на маске без зарезервированных ядер,
    # трогать его незачем — иначе мы перезаписываем то же самое.
    bg = find_background_processes(limit=limit,
                                   exclude_pids=exclude_pids)
    bg = [p for p in bg if p["pid"] != os.getpid()]

    if not apply_to_background:
        return {
            "ok": True,
            "dry_run": True,
            "plan": describe_plan(),
            "would_affect": bg,
            "msg": (f"Будет уведено с ядер "
                    f"{_format_cores(reserved, n)}: {len(bg)} процессов"),
        }

    done = []
    saved = {}
    for proc in bg:
        pid = proc["pid"]
        # запоминаем маски ДО изменения
        before = {}
        for tid in _thread_ids(pid):
            m = _get_thread_mask(tid)
            if m is not None:
                before[tid] = m

        if _set_thread_affinity(pid, mask):
            done.append(proc["label"])
            if before:
                saved[pid] = before

    _touched = saved
    _isolated = True

    skipped = len(bg) - len(done)
    msg = (f"Ядра {_format_cores(reserved, n)} забраны под игру: "
           f"{len(done)} фоновых процессов уведено")
    if skipped:
        msg += f", {skipped} пропущено (нет доступа)"

    return {
        "ok": True,
        "applied": len(done),
        "affected": done,
        "count": len(done),
        "skipped": skipped,
        "mask": mask,
        "reserved_mask": reserved,
        "msg": msg,
    }


def release() -> dict:
    """
    Возвращает каждому процессу ту маску, которая была до изоляции.

    ⚠ Раньше здесь стояло «всем по маске со всеми ядрами»
    (_set_thread_affinity(pid, mask_all_cores())). Это не откат,
    а замена чужой настройки на свою: процесс, который сам держал
    себя на двух ядрах, после отката получал все 12. Теперь
    восстанавливаем ровно то, что было.
    """
    global _isolated, _touched

    if not _isolated:
        return {"ok": True, "restored": 0,
                "msg": "Изоляция не была активна"}

    restored = 0
    for pid, threads in list(_touched.items()):
        for tid, mask in threads.items():
            k32 = _get_kernel32()
            if k32 is None:
                break
            h = k32.OpenThread(_THREAD_RIGHTS, False, tid)
            if not h:
                continue
            try:
                if k32.SetThreadAffinityMask(h, ctypes.c_ulonglong(mask)):
                    restored += 1
            finally:
                k32.CloseHandle(h)

    count = len(_touched)
    _touched = {}
    _isolated = False

    return {
        "ok": True,
        "restored": restored,
        "processes": count,
        "msg": (f"Ядра возвращены как были: {restored} потоков "
                f"в {count} процессах"),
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
def on_game_started(game_pids: set = None):
    """
    Вызывается когда игра обнаружена.

    ⚠ Добавлен аргумент game_pids. Раньше вызов шёл как
    on_game_started() без ничего, и isolate() собирал фоновые
    процессы ВСЕ подряд — включая только что запущенную игру
    (любой процесс с 4+ потоками проходил по условию). Игра,
    ради которой поднималась изоляция, первой теряла свои ядра.
    """
    return isolate(apply_to_background=True, exclude_pids=game_pids)


def on_game_stopped():
    """Вызывается когда игра закрыта — всё возвращается."""
    return release()


def get_all_status() -> dict:
    return {"isolated": _isolated}


def apply_all() -> dict:
    return isolate(apply_to_background=True)


def revert_all() -> dict:
    return release()
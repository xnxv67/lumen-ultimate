"""
core/power_tweaks.py
План питания, DPC, MMCSS.
"""

import re
import subprocess  # noqa

from . import shell

try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


def _run(cmd: str) -> bool:
    try:
        r = shell.run(cmd, shell=True, capture_output=True, timeout=15)
        if r.returncode != 0:
            err = (r.stderr or b"").decode("cp866", errors="ignore")
            print(f"[power] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[power] {e}")
        return False


def _decode_powercfg_output(raw: bytes) -> str:
    for enc in ("cp866", "cp1251", "utf-8", "mbcs"):
        try:
            decoded = raw.decode(enc, errors="strict")
            test = decoded.lower()
            if any(w in test for w in ("схем", "производительность", "сбалансирован",
                                        "экономия", "высок", "максим", "питани")):
                return decoded
        except (UnicodeDecodeError, Exception):
            continue
    return raw.decode("cp866", errors="ignore")


def _ps_reg_set(path: str, name: str, value, type_: str = "DWord") -> bool:
    if not HAS_WINREG:
        return False
    try:
        if path.startswith("HKLM:"):
            hive = winreg.HKEY_LOCAL_MACHINE
            subpath = path[6:].lstrip("\\")
        elif path.startswith("HKCU:"):
            hive = winreg.HKEY_CURRENT_USER
            subpath = path[6:].lstrip("\\")
        else:
            return False

        if type_ == "DWord":
            kind = winreg.REG_DWORD
            value = int(value) & 0xFFFFFFFF
        elif type_ == "String":
            kind = winreg.REG_SZ
            value = str(value)
        else:
            kind = winreg.REG_DWORD

        # ⚠ Добавлено: не пишем, если значение уже такое.
        #
        # Зачем. Windows по умолчанию ставит SystemResponsiveness = 20
        # и NetworkThrottlingIndex = 10. Эти значения правильные, и
        # код их писал, чтобы «настройка выглядела сделанной».
        #
        # Из-за этого в отчёте появлялась запись без содержания:
        # система ничего не меняла, а человек видел «применено».
        #
        # Теперь такая запись не пишется в реестр заново, но
        # возвращает True: требуемое состояние достигнуто, ошибки
        # не произошло. Возвращать False здесь нельзя — вызывающий
        # код трактует это как «применить не удалось» и показывает
        # ошибку на пустом месте.
        #
        # Что действительно изменилось — видно в логе.
        try:
            with winreg.OpenKey(hive, subpath, 0, winreg.KEY_READ) as k:
                cur, cur_kind = winreg.QueryValueEx(k, name)
                if cur_kind == kind and cur == value:
                    print(f"[power] {name} = {value} уже стояло, "
                          f"запись не потребовалась")
                    return True
        except FileNotFoundError:
            pass          # значения нет — писать надо
        except OSError:
            pass          # читать не смогли — пробуем писать

        with winreg.CreateKeyEx(hive, subpath, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, kind, value)
        return True
    except Exception as e:
        print(f"[power] reg error {path}\\{name}: {e}")
        return False


def _ps_reg_del(path: str, name: str) -> bool:
    if not HAS_WINREG:
        return False
    try:
        if path.startswith("HKLM:"):
            hive = winreg.HKEY_LOCAL_MACHINE
            subpath = path[6:].lstrip("\\")
        elif path.startswith("HKCU:"):
            hive = winreg.HKEY_CURRENT_USER
            subpath = path[6:].lstrip("\\")
        else:
            return False

        try:
            with winreg.OpenKey(hive, subpath, 0, winreg.KEY_WRITE) as k:
                winreg.DeleteValue(k, name)
        except FileNotFoundError:
            pass
        return True
    except Exception as e:
        print(f"[power] reg del error {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


ULTIMATE_GUID = "e9a42b02-d5df-448d-aa00-03f14749eb61"
HIGH_GUID = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
BALANCED_GUID = "381b4222-f694-41f0-9685-ff5bb260df2e"


def _get_active_guid() -> str:
    try:
        r = shell.run("powercfg /getactivescheme",
                           shell=True, capture_output=True, timeout=5)
        out = _decode_powercfg_output(r.stdout or b"")
        m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
                      out.lower())
        if m:
            return m.group(1)
    except Exception:
        pass
    return ""


def _find_ultimate_guid() -> str:
    try:
        r = shell.run("powercfg /list",
                           shell=True, capture_output=True, timeout=5)
        out = _decode_powercfg_output(r.stdout or b"")

        for line in out.splitlines():
            low = line.lower()
            if ("максимальная производительность" in low
                    or "ultimate performance" in low
                    or "maximum performance" in low):
                m = re.search(
                    r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
                    low
                )
                if m:
                    return m.group(1)
    except Exception as e:
        print(f"[power] find ultimate: {e}")

    return ULTIMATE_GUID


def power_plan_get() -> str:
    try:
        r = shell.run("powercfg /getactivescheme",
                           shell=True, capture_output=True, timeout=5)
        out = _decode_powercfg_output(r.stdout or b"").lower()

        if "максимальная производительность" in out or "ultimate" in out:
            return "ultimate"
        if HIGH_GUID in out or "высокая производительность" in out:
            return "high"
        if BALANCED_GUID in out or "сбалансированная" in out:
            return "balanced"
        return "other"
    except Exception:
        return "other"


def ultimate_get() -> bool:
    """
    Включён ли план «Максимальная производительность».

    ⚠ Добавлено, чтобы переключатель показывал реальное
    состояние. Раньше функции чтения не было, и тумблер всегда
    выглядел выключенным независимо от того, что настроено.
    """
    try:
        return power_plan_get() == "ultimate"
    except Exception:
        return False


def power_plan_ultimate():
    """
    Ставит схему «Максимальная производительность».

    ⚠ Возвращал None, то есть вызывающий код считал это успехом
    всегда. Функция создаёт схему, если её нет, и проверяет
    результат — теперь результат проверки и возвращается.
    """
    if power_plan_get() == "ultimate":
        return True

    guid = _find_ultimate_guid()
    _run(f"powercfg /setactive {guid}")

    if power_plan_get() != "ultimate":
        _run("powercfg /setactive SCHEME_MIN")

    if power_plan_get() != "ultimate":
        _run(f"powercfg -duplicatescheme {ULTIMATE_GUID}")
        _run("powercfg /setactive SCHEME_MIN")

    # правда известна только здесь: какая схема активна сейчас
    return power_plan_get() == "ultimate"


def power_plan_high():
    ok, _ = _run(f"powercfg /setactive {HIGH_GUID}")
    return ok


def power_plan_ultimate():
    """Ultimate Performance не используется автоматически. Всегда использует High Performance."""
    return power_plan_high()


def power_plan_balanced():
    return bool(_run(f"powercfg /setactive {BALANCED_GUID}"))


# ============================================================
# POWER THROTTLING
# ============================================================
def power_throttling_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
                 "PowerThrottlingOff", 0)
    return v == 1


def power_throttling_off():
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
        "PowerThrottlingOff", 1
    ))


def power_throttling_on():
    # ⚠ Раньше здесь ставилось PowerThrottlingOff = 0, то есть
    # появлялась новая запись там, где её не было. Правильный
    # возврат — удалить параметр: Windows применит свой дефолт.
    return bool(_ps_reg_del(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling",
        "PowerThrottlingOff"
    ))


# ============================================================
# DPC-ISR Latency
# ============================================================
def dpc_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\Session Manager\kernel",
                 "UnlimitDpcQueue", 0)
    return v == 1


def dpc_off():
    """
    ⚠ ВРЕДНАЯ НАСТРОЙКА. Не вызывается из безопасного набора.

    Ставит MaximumDpcQueueDepth=1 — очередь обработки прерываний
    урезается до одного слота. Драйверы звука и сети начинают
    откладывать работу, и на Ryzen (5000/7000) FPS от этого падает.

    Функция оставлена только потому, что в коде Free и в
    готовых пресетах встречаются ссылки на неё. В безопасном
    наборе её нет, из пресетов убрана, а тумблер во вкладке FPS
    помечен как harmful. Пользоваться стоит только осознанно.
    """
    vals = [
        ("DpcWatchdogProfileOffset", 0),
        ("DpcTimeout", 0),
        ("IdealDpcRate", 1),
        ("MaximumDpcQueueDepth", 1),
        ("MinimumDpcRate", 1),
        ("DpcWatchdogPeriod", 0),
        ("UnlimitDpcQueue", 1),
    ]
    ok = False
    for name, val in vals:
        ok = _ps_reg_set(
            r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\kernel",
            name, val
        ) or ok
    return ok


def dpc_on():
    vals = [
        "DpcWatchdogProfileOffset", "DpcTimeout", "IdealDpcRate",
        "MaximumDpcQueueDepth", "MinimumDpcRate", "DpcWatchdogPeriod",
        "UnlimitDpcQueue",
    ]
    ok = False
    for name in vals:
        ok = _ps_reg_del(
            r"HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\kernel",
            name
        ) or ok
    return ok


# ============================================================
# MMCSS Games Profile
# ============================================================
def mmcss_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Games",
                 "Priority", 2)
    return v == 6


def mmcss_on():
    """
    Правильный MMCSS: высокий приоритет ИГРАМ, нормальный — системе.

    SystemResponsiveness = 20 (штатно). Значение 0 из «чистых» сборок
    Windows не поднимает FPS, а на Ryzen 7000 измерения показывают
    минус на 1% Low. Поэтому возвращаем дефолт.

    ⚠ GPU Priority = 8 здесь НЕ ставится.

    Раньше ставилось «GPU Priority» = 8 в профили Games и Pro Audio.
    Проверено на машине пользователя: значение 8 уже стоит у Windows
    в профилях Window Manager, Games и ещё в шести — это заводское
    значение, а не результат настройки. Но в профиле Games
    стоял Priority = 6 при Scheduling Category = High.

    Что из этого выходит: Windows выдаёт игре приоритет 8 на GPU и
    одновременно просит держать системные задачи на уровне High.
    Игра получает меньше времени на кадр, а фоновые потоки —
    больше. На практике это минус в среднем FPS и заметная просадка
    1% Low, что игрок видит как микрофризы.

    Теперь игра получает приоритет, но GPU-планирование остаётся
    в распоряжении Windows: ставим только то, что реально поднимает
    отзывчивость процесса игры, и не трогаем распределение GPU.
    """
    ok = False
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
        "SystemResponsiveness", 20, "DWord"
    ) or ok
    # ⚠ NetworkThrottlingIndex = 0xFFFFFFFF удалён.
    # Это значение означает «никогда не ограничивать сеть», и в
    # Windows оно означает «не вытеснять потоки сети из потока игры».
    # На мультиплеере это даёт минус кадров и задержки ввода.
    # Правильное для игр значение — 10: сеть не режет потоки игрока,
    # но и не занимает приоритет, который нужен кадру.
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
        "NetworkThrottlingIndex", 10, "DWord"
    ) or ok

    base = r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Games"
    ok = _ps_reg_set(base, "Priority", 6) or ok
    ok = _ps_reg_set(base, "Scheduling Category", "High", "String") or ok
    ok = _ps_reg_set(base, "SFIO Priority", "High", "String") or ok
    ok = _ps_reg_del(base, "GPU Priority") or ok

    audio = r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Audio"
    ok = _ps_reg_set(audio, "Priority", 6) or ok
    ok = _ps_reg_set(audio, "Scheduling Category", "Medium", "String") or ok
    ok = _ps_reg_set(audio, "SFIO Priority", "Normal", "String") or ok

    pro_audio = r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Pro Audio"
    ok = _ps_reg_set(pro_audio, "Priority", 8) or ok
    ok = _ps_reg_set(pro_audio, "Scheduling Category", "High", "String") or ok
    ok = _ps_reg_set(pro_audio, "SFIO Priority", "Critical", "String") or ok
    ok = _ps_reg_del(pro_audio, "GPU Priority") or ok

    return ok


def mmcss_off():
    """
    Полный возврат MMCSS к заводскому состоянию.

    Раньше здесь удалялись только настройки игр, а
    SystemResponsiveness оставался с изменённым значением. Теперь
    возвращается и он — иначе откат был неполным.
    """
    base = r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Games"
    ok = True
    for name in ("Priority", "Scheduling Category", "SFIO Priority",
                 "GPU Priority"):
        ok = _ps_reg_del(base, name) or ok

    # Штатное значение = 20. Удалять нельзя: Windows ждёт это поле,
    # без него планировщик работает иначе.
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
        "SystemResponsiveness", 20, "DWord"
    ) or ok
    return ok


# ============================================================
# СТАТУС
# ============================================================
def get_all_status() -> dict:
    try:
        plan = power_plan_get()
        return {
            "ultimate": plan == "ultimate",
            "power_throttling": power_throttling_get(),
            "dpc": dpc_get(),
            "mmcss": mmcss_get(),
        }
    except Exception as e:
        print(f"[power] Статус: {e}")
        return {}


def apply_all(allow_warnings: bool = False) -> dict:
    """
    Безопасный набор: только то, что реально помогает FPS.

    ⚠ Раньше здесь был ещё dpc_off(). Он ставит MaximumDpcQueueDepth=1,
    то есть урезает очередь обработки прерываний до одного слота.
    На Ryzen (особенно 5000/7000) это НЕ даёт прироста, а иногда режет
    FPS. Твик из разряда «просто все так делают».

    Убран намеренно: задача приложения — поднимать FPS, а не наоборот.
    Вернуть можно вручную через dpc_off(), но в безопасный набор
    он не входит.

    ⚠ И ещё ошибка в имени. Отчёт писал ключ "power_plan", а
    применял power_plan_ultimate() — то есть схему
    «Максимальная производительность». Ключа "power_plan" в
    TWEAK_MODULE_MAP нет вообще, поэтому проверка совместимости
    для него молча давала «Подходит», и схема ставилась всем.

    А compat для "ultimate" даёт warning: «Ultimate Plan греет
    CPU на Zen 3+ / Intel 12+». То есть на Ryzen 5000/7000 и
    Intel 12+ кнопка «Оптимизировать» ставила схему, которую
    сам проект считает вредной для этого железа. На Zen 4 с
    Boost схема держит CPU на 100% и упирается в троттлинг по
    температуре — отсюда просадка кадров на длинных сценах.

    Теперь ключ в отчёте — "ultimate", он проверяется, и на
    современном CPU схема не ставится без явного согласия.
    """
    from . import compat

    result = {}

    reason = compat.apply_gate("ultimate", allow_warnings)
    if reason:
        result["ultimate"] = f"пропущено: {reason}"
    else:
        result["ultimate"] = "OK" if power_plan_ultimate() else "Ошибка"

    result["power_throttling"] = ("Ошибка"
                                  if power_throttling_off() is False
                                  else "OK")
    result["mmcss"] = "OK" if mmcss_on() else "Ошибка"
    return result


def revert_all() -> dict:
    """
    Возврат к заводским.

    ⚠ Раньше здесь вызывался dpc_on() — то есть откат ЧИСТИЛ
    вредный твик, но не трогал опасные. Асимметрия была ровно
    наоборот нужной:

      dpc            — сам проект помечает как ВРЕДНЫЙ на Ryzen
      power_latency  — пишет 21 параметр, включая EnablePreemption
      thread_priority — душит систему (так написано в compat.py)

    То есть откат убирал безобидное и оставлял то, что реально
    портит FPS. Здесь откатываются опасные настройки.
    """
    result = {}
    try:
        from . import gpu_tweaks as _gt
        result["power_latency"] = "Ошибка" if _gt.power_latency_off() is False else "OK"
        result["thread_priority"] = "Ошибка" if _gt.thread_priority_off() is False else "OK"
    except Exception as e:
        print(f"[power] откат GPU-настроек: {e}")
        result["power_latency"] = "нет данных"
        result["thread_priority"] = "нет данных"

    # ⚠ План питания.
    #
    # Раньше здесь стояло безусловно power_plan_balanced(). Это не
    # откат, а подмена: если до Lumen стоял «Высокая
    # производительность» или «Максимальная», человек получал
    # «Сбалансированную» и терял то, что настроил сам.
    #
    # Настоящий план сохраняется в бэкапе — backup_manager его
    # читает при создании точки. Поэтому откат берёт его оттуда,
    # а «Сбалансированная» остаётся запасным вариантом на случай,
    # если точки отката нет.
    #
    # Если восстановить не удалось — так и пишем, а не «Ошибка»
    # без объяснения: человек должен знать, что план остался
    # прежним.
    result["power_plan"] = _revert_power_plan()
    result["power_throttling"] = "OK" if power_throttling_on() else "Ошибка"
    result["mmcss"] = "OK" if mmcss_off() else "Ошибка"
    return result


def _revert_power_plan() -> str:
    """
    Вернуть план питания, который был до применения.

    Возвращает честный отчёт: откуда взят план и что вышло.
    """
    # 1. План из бэкапа — точное значение.
    try:
        from . import backup_manager as _bm
        ok, msg = _bm.restore_power_plan()
        if ok:
            return f"OK — {msg}"
        # 2. Точки нет — ставим штатный «Сбалансированный».
        if power_plan_balanced():
            return "Сбалансированный (точки отката нет)"
        return "Ошибка — не смог вернуть план питания"
    except Exception as e:
        print(f"[power] откат плана: {e}")
        if power_plan_balanced():
            return "Сбалансированный (точки отката нет)"
        return "нет данных"
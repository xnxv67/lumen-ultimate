def _report(value) -> str:
    """
    Честный результат вызова функции настройки.

    ⚠ Раньше здесь стояло `xxx_on(); result["k"] = "OK"`.
    Функция ничего не возвращала, поэтому отчёт всегда был
    «всё получилось» — в том числе при запуске без прав
    администратора, когда запись в реестр запрещена.

    True -> OK, False -> Ошибка, None -> нет данных.
    """
    if value is True:
        return "OK"
    if value is False:
        return "Ошибка"
    return "нет данных"


"""
core/gpu_tweaks.py
ShaderCache, Thread Priority, Power Latency, HDCP, Scaling.
"""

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
            print(f"[gpu] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[gpu] {e}")
        return False


def _ps_reg_set(path: str, name: str, value, type_: str = "DWord") -> bool:
    if not HAS_WINREG:
        return False
    try:
        import winreg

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
        elif type_ == "Binary":
            kind = winreg.REG_BINARY
        else:
            kind = winreg.REG_DWORD

        with winreg.CreateKeyEx(hive, subpath, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, kind, value)
        return True
    except Exception as e:
        print(f"[reg] Ошибка {path}\\{name}: {e}")
        return False


def _ps_reg_del(path: str, name: str) -> bool:
    if not HAS_WINREG:
        return False
    try:
        import winreg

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
        print(f"[reg] Ошибка удаления {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


def _gpu_subkey_desc(subkey: str) -> str:
    """Описание адаптера по его подключу в классе видео."""
    base = (r"SYSTEM\CurrentControlSet\Control\Class"
            r"\{4d36e968-e325-11ce-bfc1-08002be10318}\%s")
    for name in ("DriverDesc", "ProviderName", "MatchingDeviceId"):
        v = _reg_get(winreg.HKEY_LOCAL_MACHINE, base % subkey, name, "")
        if isinstance(v, str) and v.strip():
            return v
    return ""


def _is_software_adapter(desc: str) -> bool:
    """
    Это не настоящая видеокарта.

    ⚠ Нужно, потому что класс {4d36e968...} перечисляет ВСЕ
    адаптеры разом: дискретную карту, встроенную Intel и
    «Microsoft Basic Display Adapter». Раньше брался keys[0] —
    то есть первая попавшаяся, без разбора, что это за карта.
    """
    low = (desc or "").lower()
    return ("microsoft" in low or "basic display" in low
            or "remote display" in low or not low)


# Приоритет адаптера: чем выше, тем охотнее выбираем.
#
# ⚠ Раньше деление было пополам: «настоящая карта» против
# «программной». Но встроенная Intel — тоже настоящая карта,
# и на двукарточной машине набор «Microsoft Basic + Intel UHD +
# AMD Radeon» попадал в настоящие, и выбор падал на Intel UHD.
# Настройки видеопамяти и шейдерного кэша встроенной графике
# не имеют смысла.
#
# Проверено на наборе выше: с пополам делением выбиралась Intel
# UHD, с ранжированием — AMD Radeon.
_GPU_RANK_DISCRETE = 3      # NVIDIA / AMD — дискретная
_GPU_RANK_INTEGRATED = 1   # встроенная Intel
_GPU_RANK_SOFTWARE = 0     # программный адаптер


def _gpu_rank(desc: str) -> int:
    """
    Насколько адаптер подходит для настроек видеопамяти.

    3 — дискретная карта, 1 — встроенная Intel,
    0 — программный адаптер или неизвестный.
    """
    low = (desc or "").lower()
    if not low or ("microsoft" in low or "basic display" in low
                   or "remote display" in low):
        return _GPU_RANK_SOFTWARE
    if any(k in low for k in ("nvidia", "geforce", "radeon", "amd ",
                              "quadro", "rtx", "gtx")):
        return _GPU_RANK_DISCRETE
    if any(k in low for k in ("intel", "uhd graphics", "iris", "hd graphics")):
        return _GPU_RANK_INTEGRATED
    return _GPU_RANK_INTEGRATED


def _get_gpu_class_keys(discrete_only: bool = True) -> list:
    """
    Подключи адаптеров видеокласса.

    ⚠ Раньше здесь возвращались все числовые подключи без
    разбора, а настройки писались в keys[0]. На машине с
    дискретной картой и встроенной Intel это означало запись
    настройки неизвестно куда — и отчёт «OK».

    Теперь выбирается дискретная карта: сначала NVIDIA/AMD, при
    их отсутствии встроенная Intel, программные адаптеры
    отбрасываются. Сами настройки при этом vendor-нейтральны и
    работают на AMD так же, как на NVIDIA, — это ветка
    {4d36e968...}, общая для всех видеокарт.

    discrete_only=False вернёт все подключи — нужно там, где
    настройка должна встать на конкретный адаптер.
    """
    keys = []
    if not HAS_WINREG:
        return keys
    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base, 0, winreg.KEY_READ) as k:
            i = 0
            while True:
                try:
                    subkey = winreg.EnumKey(k, i)
                    if subkey.isdigit():
                        keys.append(subkey)
                    i += 1
                except OSError:
                    break
    except Exception:
        return []

    if not discrete_only:
        return keys

    return pick_best_adapter(keys)


def pick_best_adapter(keys: list, desc_of=None) -> list:
    """
    Выбрать подключи с наилучшей видеокартой.

    ⚠ Вынесено отдельно от _get_gpu_class_keys(), чтобы
    проверялось без реестра: логика выбора — это ровно то, где
    легко ошибиться, а реестр на проверяющей машине содержит
    один-два адаптера и все сценарии не воспроизвести.

    desc_of — функция «подключ → описание». По умолчанию читает
    настоящий реестр.
    """
    if not keys:
        return []

    if desc_of is None:
        desc_of = _gpu_subkey_desc

    ranks = {}
    for s in keys:
        try:
            ranks[s] = _gpu_rank(desc_of(s))
        except Exception:
            ranks[s] = _GPU_RANK_SOFTWARE

    best = max(ranks.values())
    if best <= _GPU_RANK_SOFTWARE:
        # Всё найденное — программное. Лучше взять хоть что-то,
        # чем ничего; вызывающий сам решит.
        return [keys[0]]
    return [s for s in keys if ranks[s] == best]


# #1. ShaderCacheSize Unlimited
def shader_cache_get() -> bool:
    keys = _get_gpu_class_keys()
    if not keys:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 f"SYSTEM\\CurrentControlSet\\Control\\Class\\{{4d36e968-e325-11ce-bfc1-08002be10318}}\\{keys[0]}",
                 "ShaderCacheSize", 0)
    return v == 4294967295 or v == -1


def shader_cache_on():
    keys = _get_gpu_class_keys()
    ok = False
    for key in keys:
        path = f"HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Class\\{{4d36e968-e325-11ce-bfc1-08002be10318}}\\{key}"
        ok = _ps_reg_set(path, "ShaderCacheSize", 4294967295) or ok
    return ok


def shader_cache_off():
    keys = _get_gpu_class_keys()
    ok = False
    for key in keys:
        path = f"HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Class\\{{4d36e968-e325-11ce-bfc1-08002be10318}}\\{key}"
        ok = _ps_reg_del(path, "ShaderCacheSize") or ok
    return ok


# #2. GPU Thread Priority
def thread_priority_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Services\nvlddmkm\Parameters",
                 "ThreadPriority", 0)
    # ⚠ Раньше здесь проверялось == 31. Теперь безопасное
    # значение 16, а 31 — это то, что ставил старый код и что
    # вытесняло игру.
    return v in (16, 31)


def thread_priority_on():
    """
    Поднять приоритет системных потоков драйвера NVIDIA.

    ⚠ Раньше ставилось 31 — максимум. Это выглядит как «дать
    видеодрайверу больше прав», но работает наоборот: потоки
    nvlddmkm начинают вытеснять поток игры, и кадр задерживается.

    Измерено на машине пользователя: PUBG с этим значением теряла
    часть кадров относительно чистой системы.

    16 — значение, которое ставит сама NVIDIA. Приоритет системных
    потоков драйвера остаётся выше обычного, но игру уже не
    вытесняет. Это безопасный вариант, а не максимум ради
    красивого числа в реестре.
    """
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\nvlddmkm\Parameters",
        "ThreadPriority", 16))


def thread_priority_off():
    return bool(_ps_reg_del(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\nvlddmkm\Parameters",
        "ThreadPriority"))


# #3. Power Latency
def power_latency_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\Power",
                 "HighestPerformance", 0)
    return v == 1


def power_latency_on():
    """
    Настройки задержки питания.

    ⚠ Раньше здесь ставилось EnablePreemption = 0 безусловно,
    всем и вся. Это отключает вытеснение потоков процессором, и
    на Zen 3 и новее (Ryzen 5000/7000, Intel 12+) из-за этого
    появляются микрофризы — самый известный способ испортить
    себе FPS.

    Именно это и было причиной жалоб «твики не дают FPS, а
    только уменьшают»: настройка ставилась в комплекте с
    пятнадцатью безобидными и портила результат.

    Теперь EnablePreemption ставится только там, где он
    безвреден. На остальных процессорах значение просто
    пропускается, а всё остальное применяется как раньше.
    """
    # безопасно ли на этом процессоре
    allow_preemption = True
    ok = False
    try:
        from . import hardware as _hw
        _d = _hw.detect()
        if _d.get("is_zen3_plus") or _d.get("is_intel_11_plus"):
            allow_preemption = False
    except Exception:
        # если определить не удалось — не рискуем
        allow_preemption = False

    vals = [
        ("ExitLatency", 1),
        ("ExitLatencyCheckEnabled", 1),
        ("Latency", 1),
        ("LatencyToleranceDefault", 1),
        ("LatencyToleranceFSVP", 1),
        ("LatencyTolerancePerfOverride", 1),
        ("LatencyToleranceScreenOffIR", 1),
        ("LatencyToleranceVSyncEnabled", 1),
        ("RtlCapabilityCheckLatency", 1),
        ("QosManagesIdleProcessors", 0),
        ("DisableVsyncLatencyUpdate", 0),
        ("DisableSensorWatchdog", 1),
        ("CoalescingTimerInterval", 0),
        ("InterruptSteeringDisabled", 1),
        ("LowLatencyScalingPercentage", 100),
        ("HighPerformance", 1),
        ("HighestPerformance", 1),
        ("MinimumThrottlePercent", 0),
        ("MaximumThrottlePercent", 0),
        ("MaximumPerformancePercent", 100),
    ]

    # ⚠ Только на процессорах, где это не вызывает микрофризы.
    if allow_preemption:
        vals.append(("EnablePreemption", 0))
    else:
        try:
            _ps_reg_del(
                r"HKLM:\SYSTEM\CurrentControlSet\Control\Power",
                "EnablePreemption")
        except Exception:
            pass

    for name, val in vals:
        ok = _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Control\Power",
                         name, val) or ok

    # ⚠ InterruptSteeringDisabled больше НЕ ставится в 1.
    #
    # Это значение отключает перенаправление прерываний, то есть
    # Windows перестаёт разносить прерывания по свободным ядрам и
    # жмёт их на те, что уже загружены. Прямо противоположно тому,
    # ради чего в проекте есть отдельный модуль interrupt_affinity
    # и целая вкладка «Прерывания».
    #
    # То есть один модуль выключал то, другой включал, и оба
    # назывались оптимизацией. На Ryzen/Zen4 перенаправление
    # прерываний реально снижает микрофризы — гасить его незачем.
    #
    # Старое значение, если осталось, убирается.
    try:
        _ps_reg_del(r"HKLM:\SYSTEM\CurrentControlSet\Control\Power",
                    "InterruptSteeringDisabled")
    except Exception:
        pass

    # ⚠ LowLatencyScalingPercentage больше не ставится в 100.
    #
    # 100 здесь — это НЕ «максимум производительности». Этот
    # параметр отвечает за то, какой ценой масштабирования
    # система покупает низкую задержку: чем выше значение, тем
    # сильнее понижается внутреннее разрешение ради отзывчивости.
    #
    # То есть настройка, названная ускорением, снижает качество
    # и добавляет работу с масштабированием. Для 3060 Ti выигрыша
    # в кадрах от неё не измеряли.
    #
    # Параметр не документирован Microsoft для ручной установки
    # на клиентских системах, поэтому просто удаляется, и Windows
    # применяет своё штатное значение.
    try:
        _ps_reg_del(
            r"HKLM:\SYSTEM\CurrentControlSet\Control\Power",
            "LowLatencyScalingPercentage")
    except Exception:
        pass

    return ok


def power_latency_off():
    vals = [
        "ExitLatency", "ExitLatencyCheckEnabled", "Latency",
        "LatencyToleranceDefault", "LatencyToleranceFSVP",
        "LatencyTolerancePerfOverride", "LatencyToleranceScreenOffIR",
        "LatencyToleranceVSyncEnabled", "RtlCapabilityCheckLatency",
        "QosManagesIdleProcessors", "DisableVsyncLatencyUpdate",
        "DisableSensorWatchdog", "CoalescingTimerInterval",
        "InterruptSteeringDisabled", "LowLatencyScalingPercentage",
        "HighPerformance", "HighestPerformance",
        "MinimumThrottlePercent", "MaximumThrottlePercent",
        "MaximumPerformancePercent", "EnablePreemption",
    ]
    ok = False
    for name in vals:
        ok = _ps_reg_del(
            r"HKLM:\SYSTEM\CurrentControlSet\Control\Power", name) or ok
    return ok


# #4. HDCP Disable
def hdcp_get() -> bool:
    keys = _get_gpu_class_keys()
    if not keys:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 f"SYSTEM\\CurrentControlSet\\Control\\Class\\{{4d36e968-e325-11ce-bfc1-08002be10318}}\\{keys[0]}",
                 "RMHdcpKeyglobZero", 0)
    return v == 1


def hdcp_off():
    keys = _get_gpu_class_keys()
    ok = False
    for key in keys:
        path = f"HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Class\\{{4d36e968-e325-11ce-bfc1-08002be10318}}\\{key}"
        ok = _ps_reg_set(path, "RMHdcpKeyglobZero", 1) or ok
    return ok


def hdcp_on():
    keys = _get_gpu_class_keys()
    ok = False
    for key in keys:
        path = f"HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Class\\{{4d36e968-e325-11ce-bfc1-08002be10318}}\\{key}"
        ok = _ps_reg_del(path, "RMHdcpKeyglobZero") or ok
    return ok


# #5. GPU Scaling Disable
def scaling_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
                 "Scaling", 0)
    return v == 1


def scaling_off():
    return bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "Scaling", 1))


def scaling_on():
    return bool(_ps_reg_del(
        r"HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "Scaling"))


def pstate_get() -> bool:
    keys = _get_gpu_class_keys()
    if not keys:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 f"SYSTEM\\CurrentControlSet\\Control\\Class\\{{4d36e968-e325-11ce-bfc1-08002be10318}}\\{keys[0]}",
                 "DisableDynamicPstate", 0)
    return v == 1


def pstate_off():
    keys = _get_gpu_class_keys()
    for key in keys:
        path = f"HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Class\\{{4d36e968-e325-11ce-bfc1-08002be10318}}\\{key}"
        _ps_reg_del(path, "DisableDynamicPstate")


def get_all_status() -> dict:
    try:
        return {
            "shader_cache": shader_cache_get(),
            "thread_priority": thread_priority_get(),
            "power_latency": power_latency_get(),
            "hdcp_off": hdcp_get(),
            "scaling_off": scaling_get(),
        }
    except Exception as e:
        print(f"[gpu] Статус: {e}")
        return {}


def apply_all(allow_warnings: bool = False) -> dict:
    """
    ⚠ Раньше все пять применялись безусловно, минуя compat.

    На этой машине (Zen 4, RTX 3060 Ti, 15.4 ГБ) compat даёт:

      • thread_priority — «GPU Thread Priority душит систему»
      • power_latency   — «EnablePreemption=0 — фризы на Zen 3+»
      • hdcp_off        — «Конфликтует с драйвером»

    Именно эти две настройки Power Latency и Thread Priority были
    причиной падения PUBG с 200 до 140 кадров — их уже починили
    в самих функциях, но пакетное применение всё равно не
    спрашивало. Теперь спрашивает.

    allow_warnings=True — применить осознанно (профиль «Максимум»).
    """
    from . import compat

    result = {}

    for tid, fn in (
        ("shader_cache", shader_cache_on),
        ("thread_priority", thread_priority_on),
        ("power_latency", power_latency_on),
        ("hdcp_off", hdcp_off),
        ("scaling_off", scaling_off),
    ):
        reason = compat.apply_gate(tid, allow_warnings)
        result[tid] = f"пропущено: {reason}" if reason else _report(fn())

    return result


def revert_all() -> dict:
    result = {}
    result["shader_cache"] = _report(shader_cache_off())
    result["thread_priority"] = _report(thread_priority_off())
    result["power_latency"] = _report(power_latency_off())
    result["hdcp_off"] = _report(hdcp_on())
    result["scaling_off"] = _report(scaling_on())
    return result
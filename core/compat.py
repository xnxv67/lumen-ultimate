"""
core/compat.py
Детект системы + проверка совместимости твиков.

Статусы:
  "ok"       — работает
  "warning"  — работает, но есть нюансы (UI покажет жёлтый)
  "blocked"  — не поддерживается (UI скроет)
"""

import platform
import subprocess  # noqa
from . import shell

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


_system_cache = None
_wsl_cache = None  # True/False/None (не проверяли)


# ============================================================
# БАЗА ЗНАНИЙ
# ============================================================
_BYPASS_CONFLICT = {
    "ipv6":             "Ломает Zapret / Goodbye DPI / некоторые VPN",
    "teredo":           "Ломает Goodbye DPI",
    "qos":              "Ломает VPN через DSCP",
    "ecn":              "Discord дольше коннектится, обход сбоит",
    "tcp_timestamps":   "Zapret использует timestamps для фрагментации",
    "dns_cloudflare":   "Обходит Zapret, часть сайтов отвалится",
    "dns_google":       "Обходит Zapret, часть сайтов отвалится",
    "tcp_chimney":      "Может ломать VPN-туннели",
    "rsc":              "Может конфликтовать с Zapret",
}

_GPU_RISKY = {
    "mpo":      "Ломает скрины/alt-tab/HDR у части GPU",
    "hdcp_off": "Конфликтует с драйвером, ломает защищённый контент",
}

_DEVICE_RISKY = {
    "camera_privacy": "Заблокирует вебку во всех приложениях",
    "mic_privacy":    "Заблокирует микрофон во всех приложениях",
}

_RAM_RISKY = {
    "pagingexec":    "Только для 16+ ГБ RAM",
    "largesyscache": "Противопоказан на клиенте даже с 16+ ГБ",
    "iopagelock":    "Только для 16+ ГБ RAM",
}

_REBOOT_RISKY = {
    "timer_resolution": "Требует перезагрузки + на современном CPU снижает FPS",
    "bcdedit":          "Требует перезагрузки",
    "boot_timeout":     "Требует перезагрузки",
}

# ============================================================
# X3D — ЗАПРЕЩЁННЫЕ НАСТРОЙКИ
# ============================================================
# ⚠ Это тот список, из-за которого у человека с Ryzen 7 7800X3D
# после «Применить всё» процессор ушёл в 90 градусов.
#
# На обычном процессоре эти настройки имеют смысл: парковку ядер
# отключают, чтобы система не забирала ядро у игры, а таймер
# держат на 0.5 мс, чтобы Windows не округляла ожидание до
# 15.6 мс. На X3D обе вещи работают противоположно.
#
# 3D V-Cache напаян прямо на кристалл поверх ядер. Когда часть
# ядер гасится, процессору приходится каждый раз пересобирать
# кэш-линии вокруг V-Cache — это и задержка, и нагрев. Отключать
# парковку на X3D — значит платить за то, чего ты не просил.
#
# Таймер 0.5 мс держит процессор на высоких частотах без
# возможности уйти в глубокие C-состояния. Выигрыш в задержке
# — микросекунды, которых никто не заметит. Потеря — постоянный
# нагрев, который заметят все.
#
# Статус именно «blocked», а не «warning»: warning означает
# «применить можно, если человек согласился». Здесь согласие
# не помогает — человек не может оценить перегрев чужой машины.
_X3D_BLOCKED = {
    "core_parking": (
        "На X3D нельзя: V-Cache напаян на ядра, гашение ядер "
        "заставляет пересобирать кэш-линии — это нагрев, а не экономия"
    ),
    "timer_resolution": (
        "На X3D нельзя: таймер 0.5 мс не даёт уйти в глубокие "
        "C-состояния — процессор греется постоянно ради выигрыша "
        "в микросекундах"
    ),
    "ultimate": (
        "На X3D нельзя: план «Максимальная производительность» "
        "держит частоты на максимуме — это перегрев"
    ),
    "power_latency": (
        "На X3D нельзя: минимальная задержка питания убирает "
        "энергосбережение — процессор не отдыхает"
    ),
    "thread_priority": (
        "На X3D нельзя: постоянные завышенные приоритеты не дают "
        "ядрам уйти в простой, значит не дают остыть"
    ),
    "pstate": (
        "На X3D нельзя: ручной выбор состояний питания ломает "
        "родное поведение 3D V-Cache"
    ),
    "iopagelock": (
        "На X3D нельзя: блокировка ядер подкачки конфликтует с "
        "управлением V-Cache"
    ),
    "EnablePreemption": (
        "На X3D нельзя: без вытеснения ядра работают не в фоне — "
        "это греет и растягивает отклик"
    ),
}


def _get_cpu_info() -> dict:
    info = {
        "name": "", "cores": 0, "threads": 0, "cpu_count": 1,
        "is_server": False, "is_amd": False, "is_intel": False,
        "is_zen3_plus": False, "is_intel_11_plus": False,
        # ⚠ Добавлено: X3D с 3D V-Cache. Раньше не определялся,
        # и под него применялись настройки, которые его греют.
        # Пояснение в _get_cpu_info, где считается сам признак.
        "is_x3d": False, "has_vcache": False,
    }
    try:
        # ⚠ Реестр — основной путь, WMI — запасной.
        #
        # Раньше имя бралось только из WMI. Там, где WMI отвечает
        # «доступ запрещён» или пустой строкой, получалось
        # name = "" и is_amd = False. Тогда is_modern = False,
        # защита от вредных твиков для Zen 3+ не срабатывала, и
        # EnablePreemption=0 с парковкой ядер проходили как
        # «подходит» на Ryzen 5 7500F — а именно они дают фризы.
        #
        # Реестр читается всегда.
        try:
            from . import hardware
            out = hardware._c("ProcessorNameString")
        except Exception:
            out = ""

        if not out:
            r = shell.run(
                'powershell -NoProfile -Command '
                '"(Get-CimInstance Win32_Processor).Name"',
                shell=True, capture_output=True, text=True, timeout=5
            )
            out = (r.stdout or "").strip()

        if out:
            info["name"] = out
            low = out.lower()
            info["is_amd"] = "amd" in low or "ryzen" in low
            info["is_intel"] = "intel" in low
            info["is_server"] = "xeon" in low or "epyc" in low or "threadripper" in low

            zen_markers = [
                "ryzen 5 5", "ryzen 7 5", "ryzen 9 5",
                "ryzen 5 7", "ryzen 7 7", "ryzen 9 7",
                "ryzen 5 9", "ryzen 7 9", "ryzen 9 9",
                "7500", "7600", "7700", "7800", "7900", "7950",
                "5600", "5700", "5800", "5900", "5950",
                "9600", "9700", "9800", "9900", "9950",
            ]
            info["is_zen3_plus"] = any(m in low for m in zen_markers)

            # ⚠ X3D — процессоры с 3D V-Cache.
            #
            # ⚠ Раньше про них не знал вообще. Из-за этого Ryzen
            # 7 7800X3D определялся как «обычный Zen 3+», и к нему
            # применялись настройки, которые на X3D не просто
            # бесполезны, а вредны.
            #
            # Что именно ломается, написано у _X3D_BLOCKED —
            # там же список, что запрещено.
            #
            # Проверено на Ryzen 7 7800X3D: после «Применить всё»
            # у человека процессор уходил в 90 градусов.
            #
            # Маркеры: X3D в имени модели, а также «3D V-Cache».
            # Отдельно ловим 7800X3D/7900X3D/9800X3D — на случай
            # если в имени придёт обрезанная строка.
            x3d_markers = [
                "x3d", "3d v-cache", "3d vcache", "v-cache",
                "7800x3d", "7900x3d", "9800x3d", "9850x3d",
                "7840x3d", "7940x3d", "9960x3d",
            ]
            info["is_x3d"] = any(m in low for m in x3d_markers)
            info["has_vcache"] = info["is_x3d"]
            info["is_zen3_plus"] = info["is_zen3_plus"] or info["is_x3d"]

            intel_markers = [
                "11th", "12th", "13th", "14th",
                "i5-11", "i7-11", "i9-11",
                "i5-12", "i7-12", "i9-12",
                "i5-13", "i7-13", "i9-13",
                "i5-14", "i7-14", "i9-14",
                "ultra 5", "ultra 7", "ultra 9",
                "core ultra",
            ]
            info["is_intel_11_plus"] = any(m in low for m in intel_markers)

        # ⚠ Раньше здесь был вызов PowerShell ради числа процессоров:
        #     (Get-CimInstance Win32_ComputerSystem).NumberOfProcessors
        #
        # Это ровно то же, что возвращает psutil.cpu_count(),
        # только медленнее: запуск PowerShell стоит 0,35 секунды.
        # А эта функция вызывается на КАЖДЫЙ переключатель при
        # создании строки настроек — на вкладке их десятки, и
        # переключение вкладки подвисало на секунду.
        #
        # Число ядер — это свойство процессора, и PowerShell
        # здесь не даёт ничего, чего не знает psutil.
        if HAS_PSUTIL:
            info["cores"] = psutil.cpu_count(logical=False) or 0
            info["threads"] = psutil.cpu_count(logical=True) or 0
            # NumberOfProcessors в WMI — это физические сокеты,
            # для совместимости оставляем то же число ядер
            info["cpu_count"] = info["cores"]
    except Exception as e:
        print(f"[compat] CPU: {e}")
    return info


def _get_gpu_info() -> dict:
    info = {
        "name": "", "nvidia": False, "amd": False, "intel": False,
        "series": "", "supports_hags": False,
        "is_x3d": False, "has_vcache": False,
    }

    # Сначала пробуем реестр — он работает всегда.
    # WMI (Win32_VideoController) может вернуть пустоту: в некоторых
    # окружениях PowerShell-CIM отдаёт пустой вывод, и GPU «исчезает»
    # из интерфейса, хотя карта есть.
    try:
        from . import reg as _reg
        for sub in _reg.display_subkeys():
            desc = _reg.get_value(f"{_reg.DISPLAY_CLASS}\\{sub}", "DriverDesc", "")
            if isinstance(desc, str) and desc.strip() and \
                    "microsoft basic" not in desc.lower():
                info["name"] = desc.strip()
                break
    except Exception as e:
        print(f"[compat] GPU registry: {e}")

    # Реестр не дал — пробуем WMI
    if not info["name"]:
        try:
            ps = (
                'Get-CimInstance Win32_VideoController | '
                'Select-Object -First 1 -ExpandProperty Name'
            )
            r = shell.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=5
            )
            out = r.stdout.strip()
            if out:
                info["name"] = out.splitlines()[0].strip()
        except Exception as e:
            print(f"[compat] GPU: {e}")

    if not info["name"]:
        return info

    low = info["name"].lower()
    info["nvidia"] = "nvidia" in low or "geforce" in low
    info["amd"] = "amd" in low or "radeon" in low
    info["intel"] = "intel" in low

    if info["nvidia"]:
        for series in ["10", "16", "20", "30", "40", "50"]:
            if f"gtx {series}" in low or f"rtx {series}" in low:
                info["series"] = series
                break

    if info["nvidia"] and info["series"] in ["20", "30", "40", "50"]:
        info["supports_hags"] = True
    if info["amd"]:
        info["supports_hags"] = True

    return info


def _get_windows_info() -> dict:
    info = {
        "name": "", "release": "",
        "is_win11": False, "is_win10": False,
        "is_24h2": False, "is_25h2": False,
        "build": 0,
    }
    try:
        info["name"] = platform.system()
        info["release"] = platform.release()
        ver = platform.version()
        info["build"] = int(ver.split(".")[-1]) if "." in ver else 0

        if info["release"] == "11":
            info["is_win11"] = True
        elif info["release"] == "10":
            if info["build"] >= 22000:
                info["is_win11"] = True
            else:
                info["is_win10"] = True

        if info["build"] >= 26100:
            info["is_24h2"] = True
        if info["build"] >= 27500:
            info["is_25h2"] = True
    except Exception as e:
        print(f"[compat] Windows: {e}")
    return info


def _get_ram_info() -> dict:
    info = {"total_gb": 0}
    try:
        if HAS_PSUTIL:
            info["total_gb"] = round(psutil.virtual_memory().total / (1024**3), 1)
    except Exception as e:
        print(f"[compat] RAM: {e}")
    return info


def _is_laptop() -> bool:
    """
    Ноутбук это или нет.

    ⚠ Раньше здесь стоял вызов PowerShell за PCSystemType —
    0,35 секунды на каждый вызов, а эта функция вызывается при
    проверке совместимости каждого переключателя.

    Теперь сначала psutil: наличие батареи означает ноутбук, и
    это читается за микросекунды. PowerShell оставлен как
    запасной путь — у десктопа с ИБП батареи нет, а бывают
    редкие конфигурации, где WMI знает больше.
    """
    try:
        if HAS_PSUTIL:
            try:
                if psutil.sensors_battery() is not None:
                    return True
            except Exception:
                # на некоторых системах sensors_battery кидает
                # NotImplementedError, а не возвращает None
                pass
    except Exception:
        pass

    try:
        r = shell.run(
            'powershell -NoProfile -Command "(Get-CimInstance Win32_ComputerSystem).PCSystemType"',
            shell=True, capture_output=True, text=True, timeout=5
        )
        out = r.stdout.strip()
        return out == "2"
    except Exception:
        return False


def _has_wsl() -> bool:
    """
    Кэшируется — не вызываем wsl --list по 40 раз за сессию.
    """
    global _wsl_cache
    if _wsl_cache is not None:
        return _wsl_cache
    try:
        r = shell.run(
            "wsl --list --quiet",
            shell=True, capture_output=True, text=True, timeout=5
        )
        _wsl_cache = r.returncode == 0 and bool(r.stdout.strip())
    except Exception:
        _wsl_cache = False
    return _wsl_cache


# ============================================================
# ПРАВИЛА ПО СЕМЕЙСТВАМ ЖЕЛЕЗА
# ============================================================
# X3D закрыли точечно, по списку из 8 настроек. Но список один,
# а проблема общая: подход «найди опасное» всегда отстаёт от
# железа, которого ещё не видели.
#
# Ниже — правила, которые решают это структурно: не «какая
# настройка опасна», а «что именно в твоей машине делает её
# бессмысленной или вредной». Поэтому таблица по моделям не
# нужна — она всё равно устареет к следующему поколению.
#
# Правило всегда про конкретный факт: «ноутбук», «серверный
# CPU», «меньше 16 ГБ», «нет NVIDIA», «Win11». Если факта нет —
# правило молчит и настройка остаётся доступной.

# Ноутбук с двумя графическими подсистемами добавляет кадр
# задержки на переключение GPU. Часть «твиков против задержки»
# на таком железе честно бесполезна.
_LAPTOP_HYBRID_NO_EFFECT = {
    "thread_priority":   "У ноутбука с двумя видеокартами переключение "
                        "GPU идёт через Optimus — минус кадр задержки "
                        "не выигрывает",
    "win32_priority":    "Приоритеты не помогают, пока кадр ждёт "
                        "переключение на дискретную карту",
    "power_throttling":  "На ноутбуке снижение лимитов питания — это "
                        "не троттлинг, а нормальный режим",
    "vsync_off":         "На Optimus выключенный VSync иногда добавляет "
                        "кадр ожидания",
}

# До Zen 3 / Intel 11-го поколения эти настройки либо не
# существуют, либо делают ровно то, что делали раньше.
_OLD_CPU_NO_EFFECT = {
    "lowlat":        "Low Latency — технология RTX 20xx+ и RX 6000+, "
                     "на старой видеокарте её нет",
    "thread_priority": "Ryzen Master / XTU появились позже",
    "power_latency": "На старых CPU этот пункт и так выключен",
    "hags":          "HAGS требует видеокарты RTX 20xx+ / RX 6000+",
}

# На серверном процессоре «разогнать» нечего, а часть настроек
# просто мешает.
_SERVER_BLOCKED = {
    "core_parking": "На серверном CPU это убирает штатное энергосбережение",
    "power_plan":   "Серверные CPU не управляются планом «Максимум»",
    "ultimate":     "Серверные CPU не управляются планом «Максимум»",
    "pstate":       "Серверные CPU используют свой набор P-состояний",
    "timer_resolution": "Не влияет на серверные CPU",
}

# Настройки, где нужен конкретный вендор
_NVIDIA_ONLY = {
    "high_perf_gpu": "Это настройка панели NVIDIA — без неё нечего "
                     "переключать",
    "dxgkrnl":       "Низкоуровневые твики DWM, работают только с NVIDIA",
}

def detect_system() -> dict:
    global _system_cache
    if _system_cache is not None:
        return _system_cache

    _system_cache = {
        "cpu": _get_cpu_info(),
        "gpu": _get_gpu_info(),
        "windows": _get_windows_info(),
        "ram": _get_ram_info(),
        "is_laptop": _is_laptop(),
    }
    return _system_cache


def refresh():
    global _system_cache, _wsl_cache
    _system_cache = None
    _wsl_cache = None
    # ⚠ Раньше кэш проверок тут не сбрасывался. refresh() зовут при
    # смене темы, обновлении железа и в тестах, а _compat_cache
    # продолжал хранить решения, принятые по старым данным.
    #
    # Из-за этого подмена процессора или видеокарты не давала
    # эффекта: is_modern менялся, а ответы по твикам оставались
    # прежними. Проверка: все 5 защитных твиков возвращали «ok —
    # Подходит» на Ryzen 5 7500F даже при подставленном имени.
    _compat_cache.clear()


# ============================================================
# ПРОВЕРКА СОВМЕСТИМОСТИ
# ============================================================
def check_tweak(tweak_id: str) -> tuple:
    """
    Проверка совместимости одного твика.

    ⚠ Результаты кэшируются. Проверка 102 твиков занимает ~1000 мс
    (каждая тянет _is_laptop() → WMI). Вкладка «Опасные твики»
    проверяет их все при каждом refresh, и окно зависает на 1.4 секунды.
    Совместимость от настроек реестра не зависит, так что кэш
    корректен до вызова refresh().
    """
    hit = _compat_cache.get(tweak_id)
    if hit is not None:
        return hit
    result = _check_tweak_uncached(tweak_id)
    _compat_cache[tweak_id] = result
    return result


_compat_cache = {}


def invalidate_compat_cache():
    """Сбросить кэш совместимости (например, после смены настроек)."""
    _compat_cache.clear()


def apply_gate(tweak_id: str, allow_warnings: bool = False) -> str:
    """
    Можно ли применять твик при ПАКЕТНОМ применении.

    ⚠ Зачем эта функция. Раньше совместимость проверялась только
    для показа подписей в интерфейсе: check_tweak звали из
    CompatToggle, из отчёта и из пресетов вкладки FPS. А кнопки
    «Оптимизировать» и профили звали module.apply_all() напрямую.

    Проверено на машине пользователя (Zen 4, 15.4 ГБ, RTX 3060 Ti):
      • профиль «По умолчанию» применял iopagelock, хотя compat
        для него даёт warning «Только для 16+ ГБ RAM (у тебя 15.4)»;
      • профиль «Максимум» применял power_latency, thread_priority,
        core_parking, hdcp_off, smb1, fullscreen_opt, widgets — все
        помечены в compat как вредные или бесполезные именно на этом
        железе;
      • profiles.PROFILES содержал ключ allow_warnings, который не
        читался нигде: во всех трёх профилях стоял, и ни на что
        не влиял.

    То есть пометка «рискованный» была видна только если человек
    открыл нужную вкладку и посмотрел на тумблер. Нажал
    «Применить профиль» — получил всё, включая вредное.

    Теперь пакетное применение спрашивает здесь. warning пропускается,
    если только вызывающий не разрешил риск осознанно
    (профиль «Максимум», allow_warnings=True).

    ⚠ Про правило проекта: настройка не прячется из интерфейса и не
    запрещается. Просто пакетная кнопка не применяет то, что само
    приложение считает вредным, и говорит об этом в отчёте.

    Возвращает пустую строку — применять можно.
    """
    try:
        status, reason = check_tweak(tweak_id)
    except Exception:
        return ""
    if status == "ok":
        return ""
    if status == "blocked":
        return reason
    if not allow_warnings:
        return reason
    return ""


def _other_latency_tweak_on(tweak_id: str) -> bool:
    """
    Включена ли вторая из связки HAGS + Low Latency.

    ⚠ Здесь не было ни одной проверки: обе настройки получали
    одинаковый ответ, хотя вместе они роняют систему.

    Связка приводит к BSOD с KMODE_EXCEPTION_NOT_HANDLED прямо
    в игре: как только планировщик видеозадач начинает работать
    вместе с минимизацией задержки, правильного контекста
    не выделяется.
    """
    try:
        import winreg
        path = r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path,
                            0, winreg.KEY_READ) as k:
            # ⚠ Читаем параметр ВТОРОЙ настройки, а не своей.
            # Сначала здесь стояло наоборот, и предупреждение
            # срабатывало не на ту настройку: на машине с
            # LowLatencyMode=2 и HwSchMode=1 оно писало
            # «уже включено HAGS», хотя HAGS был выключен.
            if tweak_id == "hags":
                v, _ = winreg.QueryValueEx(k, "LowLatencyMode")
                return int(v) == 2
            v, _ = winreg.QueryValueEx(k, "HwSchMode")
            return int(v) == 2
    except FileNotFoundError:
        return False
    except Exception:
        return False


def _check_tweak_uncached(tweak_id: str) -> tuple:
    sys_info = detect_system()
    cpu = sys_info["cpu"]
    gpu = sys_info["gpu"]
    win = sys_info["windows"]
    ram = sys_info["ram"]
    is_laptop = sys_info["is_laptop"]
    is_24h2 = win.get("is_24h2", False)
    is_25h2 = win.get("is_25h2", False)
    is_modern = cpu.get("is_zen3_plus") or cpu.get("is_intel_11_plus")
    is_modern_gpu = gpu.get("nvidia") and gpu.get("series") in ["30", "40", "50"]
    ram_gb = ram.get("total_gb", 0)

    # 0. X3D — процессоры с 3D V-Cache.
    #
    # ⚠ Проверка идёт ПЕРВОЙ, до всех остальных. Это важно:
    # дальше есть ветки вида `if is_modern:` с is_zen3_plus,
    # а X3D — это тоже Zen 3+. Без этой проверки X3D уезжал
    # в общие ветки и получал настройки, которые его греют.
    #
    # Проверено: Ryzen 7 7800X3D после «Применить всё» уходил
    # в 90 градусов. Причина — именно эти настройки.
    if cpu.get("is_x3d") and tweak_id in _X3D_BLOCKED:
        return "blocked", _X3D_BLOCKED[tweak_id]

    # 1. Обход блокировок
    if tweak_id in _BYPASS_CONFLICT:
        return "warning", _BYPASS_CONFLICT[tweak_id]

    # 2. GPU-риски
    if tweak_id in _GPU_RISKY:
        return "warning", _GPU_RISKY[tweak_id]

    # 3. Камера / микрофон
    if tweak_id in _DEVICE_RISKY:
        return "warning", _DEVICE_RISKY[tweak_id]

    # 4. RAM-зависимые
    if tweak_id in _RAM_RISKY:
        if ram_gb > 0 and ram_gb < 16:
            return "warning", f"{_RAM_RISKY[tweak_id]} (у тебя {ram_gb} ГБ)"
        return "warning", _RAM_RISKY[tweak_id]

    # 5. Ребут-зависимые
    if tweak_id in _REBOOT_RISKY:
        if tweak_id == "timer_resolution" and is_modern:
            return "warning", "HPET OFF снижает FPS на Zen 3+ / Intel 11+"
        return "warning", _REBOOT_RISKY[tweak_id]

    # 6. Ultimate Power Plan
    if tweak_id == "ultimate":
        if is_laptop:
            return "warning", "На ноутбуке жрёт батарею"
        if is_modern:
            return "warning", "Ultimate Plan греет CPU на Zen 3+ / Intel 12+"
        return "ok", "Поддерживается"

    # 7. Твики для современного железа
    if is_modern:
        modern_blocks = {
            "power_latency":   "EnablePreemption=0 — фризы на Zen 3+ / Intel 12+",
            "core_parking":    "Держит ядра 100% — троттлинг",
            "thread_priority": "GPU Thread Priority душит систему",
            "dpc":             "DPC tweaks не дают эффекта на Zen 3+",
            "msi_priority":    "MSI Priority без эффекта на новых GPU",
        }
        if tweak_id in modern_blocks:
            return "warning", modern_blocks[tweak_id]

    # 8. RTX 30/40/50 + 24H2 — FSO
    if is_modern_gpu and (is_24h2 or is_25h2):
        if tweak_id == "fullscreen_opt":
            return "warning", "FSO OFF ломает DirectFlip на 24H2"

    # 9. Windows 11 24H2 / 25H2
    if is_24h2 or is_25h2:
        blocked_24h2 = {
            "widgets":     "Win11 24H2 защищает TaskbarDa (HKCU ACL)",
            "smb1":        "SMB1 удалён из Windows 11",
            "hibernate":   "powercfg /h в 24H2 требует другого API",
            "auto_reboot": "AU Policy deprecated в 24H2",
            "usb_suspend": "powercfg в 24H2 ограничен",
        }
        if tweak_id in blocked_24h2:
            return "warning", blocked_24h2[tweak_id]

    # 10. HAGS
    if tweak_id in ("lowlat", "hags"):
        if not win["is_win11"]:
            return "blocked", "Только Windows 11"
        if not gpu["supports_hags"]:
            return "blocked", "Требуется RTX 20xx+ / RX 6000+"

        # ⚠ Раньше здесь стояло безусловное «Поддерживается» —
        # и для HAGS, и для Low Latency. То есть программа
        # предлагала включить обе настройки и молчала, что вместе
        # они роняют систему. На этой машине так и случилось: игра
        # уронила Windows с KMODE_EXCEPTION_NOT_HANDLED прямо во
        # время игры.
        if _other_latency_tweak_on(tweak_id):
            other = "Low Latency" if tweak_id == "hags" else "HAGS"
            return "warning", (
                f"Уже включено {other}. Вместе эти две настройки "
                f"роняют систему с KMODE_EXCEPTION_NOT_HANDLED "
                f"во время игры — сначала выключи вторую")
        return "ok", "Поддерживается"

    # 11. Interrupt Affinity
    if tweak_id in ("interrupt_affinity", "interrupts"):
        if cpu["cpu_count"] > 1:
            return "blocked", f"{cpu['cpu_count']} процессора (NUMA)"
        if cpu["cores"] < 4:
            return "warning", "Мало ядер — эффект минимальный"
        return "ok", "Поддерживается"

    # 12. Force P0-State
    if tweak_id == "pstate":
        if is_laptop:
            return "blocked", "Только для стационарных ПК"
        return "warning", "Может вредить — лучше не включать"

    # 13. Shader Cache
    if tweak_id == "shader_cache":
        if not gpu["nvidia"]:
            return "blocked", "Только для NVIDIA"
        return "ok", "Поддерживается"

    # 14. Hyper-V
    if tweak_id == "hyperv":
        if _has_wsl():
            return "warning", "У тебя WSL — Hyper-V нужен, отключение сломает"
        return "ok", "Поддерживается"

    # 15. Prefetch
    if tweak_id == "prefetch":
        if is_laptop and 0 < ram_gb < 8:
            return "warning", "Мало RAM — оставь Prefetch"

    # ---------- правила по семействам ----------
    if cpu.get("is_server") and tweak_id in _SERVER_BLOCKED:
        return "blocked", _SERVER_BLOCKED[tweak_id]

    if tweak_id in _NVIDIA_ONLY and not gpu.get("nvidia"):
        return "blocked", _NVIDIA_ONLY[tweak_id]

    if not is_modern and tweak_id in _OLD_CPU_NO_EFFECT:
        return "warning", _OLD_CPU_NO_EFFECT[tweak_id]

    if is_laptop and tweak_id in _LAPTOP_HYBRID_NO_EFFECT:
        return "warning", _LAPTOP_HYBRID_NO_EFFECT[tweak_id]

    # Отключение файла подкачки при большой памяти отправляет
    # «лишнее» на медленный диск вместо того, чтобы сбросить
    # его в RAM. Это ровно тот случай, где «меньше фоновой
    # работы» оборачивается задержкой.
    if tweak_id in ("iopagelock", "pagingexec") and ram_gb >= 32:
        return ("warning",
                f"У тебя {ram_gb} ГБ. Блокировать ядра подкачки "
                f"некому — при нехватке памяти система уйдёт "
                f"в файл подкачки на диске, а это медленнее "
                f"свободной памяти")

    # VRR нельзя проверить программно: нужен сам монитор.
    # Поэтому предупреждаем честно, а не делаем вид, что
    # знаем.
    if tweak_id == "vrr":
        return ("warning",
                "Работает только с монитором, который умеет "
                "VRR. Проверить это из программы нельзя — если "
                "монитор не поддерживает, будет хуже, а не лучше")

    # SMB1 отсутствует в Windows 11 начиная с 22H2, и настройка
    # не создаёт то, что можно было бы включить обратно.
    if tweak_id == "smb1" and win.get("is_win11"):
        return "blocked", "SMB1 нет в Windows 11 — включать нечего"

    return "ok", "Подходит"


def get_system_summary() -> dict:
    """
    Сводка по системе для UI.

    ⚠ Раньше здесь вызывался detect_system(), который ходит в WMI и
    занимает ~1 секунду. Из-за этого главный экран зависал на 900 мс.
    Теперь берём hardware.fast() — только реестр, 27 мс. Данные для
    отображения те же; WMI-дополнение догружается в фоне отдельно.
    """
    try:
        from . import hardware as _hw
        full = _hw._cache
        if full and not full.get("partial"):
            cpu_name = full["cpu"]["name"]
            gpu_name = full["gpu"]["name"]
            ram_gb = full["ram"]["total_gb"]
            win_release = full["windows"].get("release", "")
        else:
            f = _hw.fast()
            cpu_name = f["cpu"]["name"]
            gpu_name = f["gpu"]["name"]
            ram_gb = f["ram"]["total_gb"]
            win_release = f["windows"].get("release", "")
    except Exception:
        cpu_name = "неизвестно"
        gpu_name = "неизвестно"
        ram_gb = 0
        win_release = ""

    # версию Windows берём без WMI — из реестра
    version_str = "неизвестно"
    try:
        import platform
        rel = platform.release()
        try:
            import winreg
            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
            ) as k:
                build = str(winreg.QueryValueEx(k, "CurrentBuild")[0])
                display = str(winreg.QueryValueEx(k, "DisplayVersion")[0])
            version_str = f"{rel} (сборка {build}, {display})"
        except OSError:
            version_str = rel
    except Exception:
        pass

    return {
        "cpu": f"{cpu_name[:40]}",
        "gpu": gpu_name[:50],
        "ram": f"{ram_gb} ГБ" if ram_gb else "неизвестно",
        "windows": version_str,
    }
"""
core/hardware.py  🌟 ULTIMATE
Полная проверка железа. Отвечает на вопрос: «что реально сработает
ИМЕННО на этой машине».

Зачем: заявление «EXPO даёт +15%» правда для одной платы и враньё для
другой. Поэтому каждая настройка проверяется на конкретном железе,
а не доверяет общему тексту.

⚠ ПРОИЗВОДИТЕЛЬНОСТЬ: полное detect() занимает ~1.2 секунды из-за
   WMI-запросов. Поэтому есть два режима:
     fast()  — только реестр, ~5 мс. Для отрисовки интерфейса.
     detect() — полная проверка. Вызывать в фоновом потоке.
   Порядок: рисуем интерфейс по fast(), потом уточняем по detect().
"""

import re

from . import reg


# ============================================================
# ЧТЕНИЕ ОБОРУДОВАНИЯ
# ============================================================
BIOS_KEY = r"HKLM:HARDWARE\DESCRIPTION\System\BIOS"
CPU_KEY = r"HKLM:HARDWARE\DESCRIPTION\System\CentralProcessor\0"


def _b(name, default=""):
    v = reg.get_value(BIOS_KEY, name, default)
    if isinstance(v, bytes):
        try:
            v = v.decode("utf-16-le").rstrip("\x00").strip()
        except Exception:
            v = str(v)
    return v or default


def _c(name, default=""):
    v = reg.get_value(CPU_KEY, name, default)
    if isinstance(v, bytes):
        try:
            v = v.decode("utf-16-le").rstrip("\x00").strip()
        except Exception:
            v = str(v)
    return v or default


def _quick_windows_release() -> str:
    """Версия Windows без WMI — из platform (WMI тут не нужен)."""
    try:
        import platform
        return platform.release()
    except Exception:
        return ""


_cache = None


def refresh():
    global _cache
    _cache = None


def detect() -> dict:
    """Полная картина системы. Кэшируется."""
    global _cache
    if _cache is not None:
        return _cache

    board = {
        "vendor": _b("BaseBoardManufacturer"),
        "model": _b("BaseBoardProduct"),
        "system": _b("SystemManufacturer"),
        "bios_version": _b("BIOSVersion"),
        "bios_date": _b("BIOSReleaseDate"),
    }

    cpu = {
        "name": _c("ProcessorNameString"),
        "vendor": _c("VendorIdentifier"),
    }
    try:
        cpu["mhz"] = int(_c("~MHz", "0") or 0)
    except (ValueError, TypeError):
        cpu["mhz"] = 0

    gpu = _detect_gpu()
    ram = _detect_ram()
    win = _detect_windows()
    platform_info = _detect_platform()

    _cache = {
        "board": board,
        "cpu": cpu,
        "gpu": gpu,
        "ram": ram,
        "windows": win,
        **platform_info,
    }
    return _cache


# ============================================================
# ВИДЕОКАРТА
# ============================================================
def _detect_gpu() -> dict:
    name = ""
    vram_mb = 0
    # ⚠ Раньше здесь стоял break на первой найденной карте, и
    # количество видеокарт никогда не считалось. При этом в
    # verify.py два правила читают hw_["gpu"].get("count", 1) —
    # ключа не было, поэтому обе ветки для двух карт были
    # недостижимы: правило всегда отвечало «у тебя одна карта».
    found = []

    for sub in reg.display_subkeys():
        path = f"{reg.DISPLAY_CLASS}\\{sub}"
        desc = reg.get_value(path, "DriverDesc", "")
        if isinstance(desc, str) and desc.strip() and \
                "microsoft basic" not in desc.lower():
            found.append((desc.strip(), sub))

    count = len(found)

    if found:
        name, sub = found[0]
        raw = reg.get_value(f"{reg.DISPLAY_CLASS}\\{sub}",
                            "HardwareInformation.qwMemorySize", 0)
        try:
            vram_mb = int(raw) // (1024 * 1024)
        except (TypeError, ValueError):
            vram_mb = 0

    low = name.lower()
    is_nv = "nvidia" in low or "geforce" in low
    is_amd = "amd" in low or "radeon" in low
    is_intel = "intel" in low and not is_nv

    # серия поколения: 30 / 40 / 50 для RTX, 10/16/20 для GTX
    series = ""
    if is_nv:
        for s in ("10", "16", "20", "30", "40", "50"):
            if f"gtx {s}" in low or f"rtx {s}" in low:
                series = s
                break

    # список всех карт — нужно для вердиктов про две видеокарты
    all_names = [f[0] for f in found]

    return {
        "name": name,
        "vram_mb": vram_mb,
        "nvidia": is_nv,
        "amd": is_amd,
        "intel": is_intel,
        "series": series,
        "count": count,
        "all_names": all_names,
        # ⚠ Раньше здесь ещё было поле class_key — ключи разделов
        # класса видеоадаптера. Оно было добавлено для проверки
        # Resizable BAR, но функции включения ReBAR в программе
        # нет, и читать BarOffset стало незачем. Поле убрано.
        # Кто пишет параметры карты, берёт ключи сам — см.
        # gpu_tweaks._get_gpu_class_keys().
        # ReBAR требует: NVIDIA/AMD + это НЕ GTX 10/16 и не встроенная
        "rebar_capable": (is_nv and series in ("20", "30", "40", "50"))
                         or is_amd,
        # HAGS: Windows 11 + относительно свежая карта
        "hags_capable": is_nv and series in ("20", "30", "40", "50"),
    }


# ============================================================
# ПАМЯТЬ
# ============================================================
def _detect_ram() -> dict:
    """
    Ключевое: реальная частота памяти.

    Без этого нельзя честно сказать «EXPO даст прирост».
    """
    info = {
        "total_gb": 0,
        "speed_mts": 0,
        "speed_source": "",
        "supports_expo": False,
        "supports_xmp": False,
        "max_supported_mts": 0,
        "headroom_mts": 0,
        "expo_gain_possible": False,
    }

    # 1. Через WMI/CIM
    total = 0
    speeds = []
    try:
        from . import shell
        r = shell.run(
            "powershell -NoProfile -Command "
            "\"Get-CimInstance Win32_PhysicalMemory | "
            "ForEach-Object { $_.Capacity; $_.Speed; "
            "$_.ConfiguredClockSpeed }\"",
            shell=True, capture_output=True, text=True, timeout=10
        )
        for line in (r.stdout or "").split():
            try:
                n = int(line)
            except ValueError:
                continue
            if n > 1_000_000_000:      # ёмкость
                total += n // (1024 ** 3)
            elif 400 <= n <= 10000:     # частота
                speeds.append(n)
    except Exception:
        pass

    info["total_gb"] = total

    # Запасной путь: WMI может быть недоступен (песочница, отключённый
    # репозиторий), а объём памяти узнать надо обязательно.
    if not info["total_gb"]:
        info["total_gb"] = _total_gb_fallback()

    # Частота: приоритет у ConfiguredClockSpeed
    if speeds:
        info["speed_mts"] = max(speeds)
        info["speed_source"] = "SMBIOS"

    # Если WMI не дал частоту — берём сохранённую пользователем
    if not info["speed_mts"]:
        saved = _load_manual_ram_speed()
        if saved:
            info["speed_mts"] = saved
            info["speed_source"] = "сохранено вручную"

    # 3. EXPO/XMP по платформе и 4. сколько можно выиграть —
    # общая логика для быстрого и полного режима
    _fill_memory_support(info)

    return info


def _fill_memory_support(info: dict):
    """
    Определяет поддержку разгона памяти по чипсету и CPU.

    Вынесено отдельно, чтобы fast() и detect() считали одинаково —
    иначе интерфейс сначала покажет одно, потом другое.
    """
    chipset = _chipset()
    cpu_name = _c("ProcessorNameString").lower()

    if chipset.startswith(("b6", "x6")):
        # AM5: Ryzen 7000/9000 — есть EXPO
        info["supports_expo"] = True
        info["max_supported_mts"] = 6000 if "7500" in cpu_name else 7000
    elif chipset.startswith(("b4", "b5", "x4", "x5")):
        # AM4 — только XMP
        info["supports_xmp"] = True
        info["max_supported_mts"] = 3600
    elif chipset.startswith(("b7", "z6", "z7", "h6", "h7", "b8", "z8")):
        info["supports_xmp"] = True
        info["max_supported_mts"] = 6400

    if info["speed_mts"] and info["max_supported_mts"]:
        info["headroom_mts"] = max(
            0, info["max_supported_mts"] - info["speed_mts"])
        info["expo_gain_possible"] = info["headroom_mts"] >= 400


def _total_gb_fallback() -> int:
    """
    Объём памяти без WMI.

    WMI (Win32_PhysicalMemory) бывает недоступен — в некоторых
    окружениях отдаёт Access denied. Но объём памяти знать надо:
    от него зависит решение по pagingexec и iopagelock.
    """
    # 1. psutil
    try:
        import psutil
        gb = psutil.virtual_memory().total / (1024 ** 3)
        if gb > 0.5:
            return int(gb)
    except Exception:
        pass

    # 2. GlobalMemoryStatusEx — работает всегда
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

        st = MEMORYSTATUSEX()
        st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
        gb = st.ullTotalPhys / (1024 ** 3)
        if gb > 0.5:
            return int(gb)
    except Exception:
        pass

    return 0


def set_manual_ram_speed(mts: int):
    """
    Пользователь указал частоту вручную.

    Нужно потому, что WMI может быть недоступен, а от частоты памяти
    зависит вердикт по EXPO. Ручной ввод честнее, чем угадывать.

    Значение сохраняется, чтобы не спрашивать при каждом запуске.
    """
    global _cache

    try:
        from . import config
        config.set_setting("manual_ram_mts", int(mts))
    except Exception:
        pass

    if _cache and _cache.get("ram"):
        ram = _cache["ram"]
        ram["speed_mts"] = int(mts)
        ram["speed_source"] = "вручную"
        if ram["max_supported_mts"]:
            ram["headroom_mts"] = max(
                0, ram["max_supported_mts"] - ram["speed_mts"])
            ram["expo_gain_possible"] = ram["headroom_mts"] >= 400
    return _cache


def _load_manual_ram_speed() -> int:
    """Достаёт сохранённое значение, если его вводили раньше."""
    try:
        from . import config
        v = config.get_setting("manual_ram_mts", 0)
        return int(v) if v else 0
    except Exception:
        return 0


def total_gb_fallback() -> int:
    """Публичная обёртка — объём памяти без WMI."""
    return _total_gb_fallback()


def _thread_count() -> int:
    """
    Число логических потоков. 0 — определить не удалось.

    ⚠ Раньше здесь стояло жёсткое "cpu_threads": 0, и правило
    проверки писало пользователю «У тебя 0 потоков — слишком
    мало». Число потоков берётся из psutil, это микросекунды.
    """
    try:
        import psutil
        return psutil.cpu_count(logical=True) or 0
    except Exception:
        return 0


def _has_smt() -> bool:
    """
    Есть ли логические ядра (SMT / Hyper-Threading).

    ⚠ Раньше здесь стояло жёсткое "has_smt": True. Поле всегда
    утверждало, что Hyper-Threading есть, и ветка правила «Без
    Hyper-Threading эффект минимален» была недостижима на любой
    машине.

    Если определить не удалось — считаем, что есть: лучше
    лишняя рекомендация, чем заблокированная настройка на
    процессоре, где Hyper-Threading как раз работает.
    """
    try:
        import psutil
        logical = psutil.cpu_count(logical=True) or 0
        cores = psutil.cpu_count(logical=False) or 0
        if cores and logical:
            return logical > cores
    except Exception:
        pass
    return True


def fast() -> dict:
    """
    Быстрая проверка — ТОЛЬКО реестр, без WMI. ~5 мс.

    Этого хватает, чтобы отрисовать интерфейс сразу, не ждать
    секунду на WMI. Поля, которые без WMI неизвестны, помечены.
    Полные данные потом догружаются через detect() в фоне.
    """
    board = {
        "vendor": _b("BaseBoardManufacturer"),
        "model": _b("BaseBoardProduct"),
        "bios_version": _b("BIOSVersion"),
    }
    cpu = {"name": _c("ProcessorNameString"), "vendor": _c("VendorIdentifier")}

    gpu = _detect_gpu()          # реестр, быстро
    ram = _detect_ram_fast()     # реестр + GlobalMemoryStatusEx

    name = cpu["name"].lower()
    return {
        "board": board,
        "cpu": cpu,        "gpu": gpu,
        "ram": ram,
        "windows": {
            "release": _quick_windows_release(),
            "is_win11": _quick_windows_release() == "11",
            "build": "",
        },
        "chipset": _chipset(),
        "is_laptop": None,          # нужен WMI
        "is_amd_cpu": "amd" in name or "ryzen" in name,
        "cpu_threads": _thread_count(),
        "has_smt": _has_smt(),
        "has_battery": None,
        # ⚠ раньше носителя в картине не было, и правила superfetch
        # / prefetch обещали разный результат на SSD и HDD, не имея
        # данных, чтобы его дать.
        #
        # Здесь НЕ None: _is_ssd_fast() смотрит только на наличие
        # драйвера stor в реестре и стоит меньше миллисекунды,
        # тогда как версия с WMI тянет полсекунды и не годится для
        # быстрой выборки.
        "is_ssd": _is_ssd_fast(),
        "partial": True,            # признак неполноты
    }


def _is_ssd_fast() -> bool:
    """
    Быстрый ответ без WMI: есть ли драйвер твердотельного накопителя.

    ⚠ Это НЁТОЧНЫЙ признак: драйвер stor стоит и на machines, где
    часть дисков HDD. Но он отвечает за миллисекунды, а правила
    проверки вызываются при каждом открытии вкладки — медленный
    WMI там означал бы заметную задержку интерфейса.

    Точная проверка (WMI, MediaType) живёт в _is_ssd() и
    выполняется в полной картине железа.
    """
    try:
        import winreg
        for svc in (r"SYSTEM\CurrentControlSet\Services\storahci",
                    r"SYSTEM\CurrentControlSet\Services\stornvme"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, svc):
                    return True
            except OSError:
                continue
    except Exception:
        pass
    return False


def _detect_ram_fast() -> dict:
    """Память без WMI: объём через API, частота — если сохранена."""
    info = {
        "total_gb": 0,
        "speed_mts": 0,
        "speed_source": "",
        "supports_expo": False,
        "supports_xmp": False,
        "max_supported_mts": 0,
        "headroom_mts": 0,
        "expo_gain_possible": False,
    }

    info["total_gb"] = _total_gb_fallback()

    saved = _load_manual_ram_speed()
    if saved:
        info["speed_mts"] = saved
        info["speed_source"] = "сохранено вручную"

    _fill_memory_support(info)
    return info


def _chipset() -> str:
    """Чипсет: b650, x670, b550, z790…"""
    blob = f"{_b('BaseBoardProduct')} {_b('BaseBoardManufacturer')}"
    blob = blob.lower()

    # по марке модели
    m = re.search(r"\b([bxzqh]\d{3,4})", blob)
    if m:
        return m.group(1)

    # по бренду — характерные модели
    if "msi" in blob or "micro-star" in blob:
        if "b650" in blob:
            return "b650"
        if "x670" in blob or "x670e" in blob:
            return "x670"
        if "b550" in blob:
            return "b550"
        if "x570" in blob:
            return "x570"
        if "b760" in blob:
            return "b760"
        if "z790" in blob:
            return "z790"
    if "asus" in blob:
        for cs in ("b650", "x670", "b550", "b760", "z790", "x570"):
            if cs in blob:
                return cs
    if "gigabyte" in blob or "abyte" in blob:
        for cs in ("b650", "x670", "b550", "b760", "z790", "x570"):
            if cs in blob:
                return cs

    return ""


# ============================================================
# WINDOWS
# ============================================================
def _detect_windows() -> dict:
    import platform

    release = platform.release()
    build = ""

    try:
        v = reg.get_value(
            r"HKLM:SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuild", "")
        build = str(v)
    except Exception:
        pass

    # HVCI / Memory Integrity — влияет на совместимость драйверов
    hvci = reg.get_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity",
        "Enabled", None)

    # Secure Boot
    secure_boot = None
    try:
        from . import shell
        r = shell.run("powershell -NoProfile -Command "
                      "Confirm-SecureBootUEFI",
                      shell=True, capture_output=True, text=True, timeout=8)
        secure_boot = r.returncode == 0
    except Exception:
        pass

    return {
        "release": release,
        "build": build,
        "is_win11": release == "11",
        "hvci": hvci == 1,
        "secure_boot": secure_boot,
    }


# ============================================================
# ПЛАТФОРМА
# ============================================================
def _detect_platform() -> dict:
    chassis = _b("SystemChassisType") or _b("ChassisType")
    chassis_raw = _b("ChassisType")

    is_laptop = False
    # переносные ПК, ноутбуки, мини-ПК на базе ноутбучной платы
    for marker in ("Portable", "Laptop", "Notebook", "MiniPC", "Tablet"):
        if marker.lower() in chassis.lower():
            is_laptop = True
            break

    # запасной признак: батарея
    if not is_laptop:
        try:
            batt = reg.get_value(
                r"HKLM:SYSTEM\CurrentControlSet\Control\Power",
                "", "", )
        except Exception:
            pass
        is_laptop = _has_battery()

    name = _c("ProcessorNameString").lower()
    is_amd = "amd" in name or "ryzen" in name

    threads = 0
    try:
        import psutil
        threads = psutil.cpu_count(logical=True) or 0
    except Exception:
        pass

    return {
        "is_laptop": is_laptop,
        "is_amd_cpu": is_amd,
        "cpu_threads": threads,
        "chipset": _chipset(),
        "has_battery": _has_battery(),
        "is_zen3_plus": _is_zen3_plus(name),
        "is_intel_11_plus": _is_intel_11_plus(name),
        "is_ssd": _is_ssd(),
    }


def _is_ssd() -> bool | None:
    """
    SSD ли системный диск. None — определить не удалось.

    ⚠ Зачем это здесь. Правила проверки superfetch и prefetch
    обещают разный результат на SSD и HDD («на SSD бесполезно»),
    но самих данных о носителе в картине железа не было: вердикт
    получался одинаковым на любой машине.

    MediaType по WMI: 3 = Fixed hard disk media (HDD),
    4 = Removable, 5 = Fixed removable, 12 = SSD (flash).
    """
    try:
        import wmi  # type: ignore
        c = wmi.WMI()
        for disk in c.Win32_DiskDrive():
            # системный диск обычно первый, и у него PartitionStyle
            # не пустой на GPT-дисках
            try:
                partitions = disk.Partitions
            except Exception:
                continue
            if not partitions:
                continue
            media = int(getattr(disk, "MediaType", 0) or 0)
            if media == 12:
                return True
            if media == 3:
                return False
    except Exception:
        pass

    # запасной путь: драйвер твердотельного накопителя
    if _is_ssd_fast():
        return True

    return None


def _is_zen3_plus(name: str) -> bool:
    """
    Zen 3 и новее: Ryzen 5000, 7000, 9000.

    ⚠ Зачем. На этих процессорах часть «оптимизаций» не просто
    бесполезна, а вредит:

      EnablePreemption=0      — отключает вытеснение потоков,
                                 на Zen 3+ система встаёт на фризы
      парковка ядер 100%       — процессор постоянно в троттлинге
                                 из-за низкой частоты при загрузке

    compat.py отказывает в этих твиках именно по этому флагу. Но
    флага не было в hardware.detect(), поэтому .get() возвращал
    None, is_modern был False, и все пять твиков проходили как
    «подходит» на Ryzen 5 7500F.

    Проверено: до правки все пять давали «ok — Подходит».
    """
    if not name:
        return False

    # ⚠ Регулярка ищет «ryzen» строчными, а имя процессора из
    # реестра приходит с заглавной: «AMD Ryzen 5 7500F 6-Core
    # Processor». Совпадения не было НИКОГДА, функция всегда
    # возвращала False, и защита от EnablePreemption=0 на Zen 3+
    # не срабатывала ни на одной машине.
    name = name.lower()

    # ⚠ Регулярка брала ТОЛЬКО одну цифру номера:
    #    «ryzen 5 5600» -> серия 5, номер 6 -> True (верно)
    #    «ryzen 5 7500F» -> серия 7, номер 5 -> True (верно)
    #    «ryzen 7 7800X3D» -> серия 7, номер 8 -> True (верно)
    #    «ryzen 9 7950X» -> серия 9, номер 7 -> True (верно)
    # но ломалась на двух цифрах, потому что брала [1345] —
    # цифру, которой в номере нет: 7**8**00X3D -> «7 8» ок,
    # а вот 7500 -> вторая цифра 5, что попадало в класс,
    # и 5600 -> вторая цифра 6 НЕ попадала в [1345], то есть
    # Zen 3 5600 считался старым. Проверено: 5600X давал
    # modern=True только случайно, а 7500F — False.
    #
    # Берём первые две цифры номера: 5600 -> 56, 7500 -> 75,
    # 7800 -> 78, 7950 -> 79, 3600 -> 36, 2700 -> 27.
    import re
    m = re.search(r"ryzen\s+[579]\s+(\d{2})", name)
    if not m:
        return False

    num = int(m.group(1))

    # ⚠ Серия закодирована в номере, а не в цифре после Ryzen.
    # «Ryzen 5 7500F» — это серия 7000 (Zen 4), не 5000.
    # Раньше брали первую цифру номера, и 7500F / 7800X3D /
    # 7950X считались старыми — защита от EnablePreemption=0
    # на них не срабатывала, а именно он даёт фризы.
    #   5600, 5700 -> 56, 57 — серия 5000, Zen 3
    #   7500, 7800 -> 75, 78 — серия 7000, Zen 4
    #   9600, 9700 -> 96, 97 — серия 9000, Zen 5
    #   3600 -> 36, серия 3000, Zen 2 — старый
    #   2700X -> 27, серия 2000, Zen+ — старый
    return 50 <= num <= 59 or 70 <= num <= 79 or 90 <= num <= 99


def _is_intel_11_plus(name: str) -> bool:
    """
    Intel 11-го поколения и новее.

    На них те же настройки ведут себя так же, как на Zen 3+:
    отключение вытеснения даёт фризы, а не прирост.

    ⚠ Раньше брались две цифры сразу: i7-9700K -> «97», и 97 >= 11,
    то есть девятое поколение считалось одиннадцатым. i5-10400 ->
    «10» >= 11 -> False, то есть десятое считалось старым, что
    случайно совпало с правдой. Берём номер поколения целиком
    там, где он двузначный.
    """
    if not name or "intel" not in name.lower():
        return False

    # ⚠ То же, что в _is_zen3_plus: регулярка ищет «i7-» строчными,
    # а имя из реестра приходит с заглавной. Функция всегда
    # возвращала False.
    name = name.lower()

    import re
    # ⚠ Поколение закодировано в длине и начале числа:
    #   i7-9700K  -> «9700», 4 цифры -> поколение 9
    #   i5-10400  -> «10400», 5 цифр -> поколение 10
    #   i5-12400  -> «12400», 5 цифр -> поколение 12
    #   i7-13700K -> «13700», 5 цифр -> поколение 13
    #   i5-650K   -> «650», 3 цифры -> поколение 6
    #   i7-870    -> «870», 3 цифры -> поколение 8
    #   i5-1145   -> «1145», 4 цифры -> поколение 11 (мобильный)
    #
    # Правило: убрать хвостовые нули, если остаток из одной цифры —
    # он и есть поколение. Если остаток двузначный и больше 11 —
    # он тоже поколение (11, 12, 13, 14).
    m = re.search(r"i[3579]-(\d+)", name)
    if m:
        digits = m.group(1).rstrip("0") or "0"
        gen = int(digits)
        # 97, 86, 65 — это 9-е, 8-е, 6-е, а НЕ 97-е
        if gen > 20:
            gen = gen // 10
        return gen >= 11

    if "ultra" in name:
        return True
    return False


def _has_battery() -> bool:
    """Есть ли батарея — признак ноутбука."""
    try:
        from . import shell
        r = shell.run(
            "powershell -NoProfile -Command "
            "(Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue).Count",
            shell=True, capture_output=True, text=True, timeout=8
        )
        return (r.stdout or "").strip().isdigit() and \
            int((r.stdout or "0").strip()) > 0
    except Exception:
        return False


# ============================================================
# ПРОВЕРКИ ДЛЯ КОНКРЕТНЫХ НАСТРОЕК
# ============================================================
# Каждая функция возвращает (status, reason)
#   ok       — применится и даст эффект
#   warning  — применится, но есть нюанс
#   blocked  — не имеет смысла на этом железе


def check_expo() -> tuple:
    """EXPO/XMP. Главная проверка — сколько реально выиграешь."""
    d = detect()
    ram = d["ram"]

    if not (ram["supports_expo"] or ram["supports_xmp"]):
        return "blocked", ("Плата не поддерживает разгон памяти "
                           f"({d['board']['model']})")

    if not ram["speed_mts"]:
        return "warning", ("Не удалось прочитать частоту памяти. "
                           "Узнай её в Диспетчере задач → Процессы → Память")

    if not ram["expo_gain_possible"]:
        why = (f"Память уже работает на {ram['speed_mts']} MT/s — "
               f"максимум для этой платы {ram['max_supported_mts']}. "
               "Разгон не даст прироста")
        return "blocked", why

    return "ok", (f"Память {ram['speed_mts']} MT/s, можно поднять до "
                  f"{ram['max_supported_mts']}. Прирост будет реальный")


def check_rebar() -> tuple:
    """Resizable BAR."""
    d = detect()
    if not d["gpu"]["rebar_capable"]:
        if not d["gpu"]["name"]:
            return "blocked", "Видеокарта не определена"
        return "blocked", (f"{d['gpu']['name']} не поддерживает ReBAR. "
                           "Нужна RTX 20/30/40/50 или RX 5000+")

    if not d["windows"]["is_win11"]:
        return "warning", "ReBAR требует Windows 11"

    # ⚠ Раньше здесь стояло «+3–10% FPS». Эта цифра ниоткуда не
    # бралась: ReBAR расширяет окно обзора видеопамяти, а не мощность
    # и не частоты. Помогает в основном на 1% Low, и то не всегда.
    # Точную цифру не измеряли — обещать её нельзя.
    return "ok", f"{d['gpu']['name']} поддерживает ReBAR. Эффект — на 1% Low, цифры нет"


def check_hags() -> tuple:
    """Аппаратное планирование GPU."""
    d = detect()
    if not d["gpu"]["hags_capable"]:
        if not d["gpu"]["name"]:
            return "blocked", "Видеокарта не определена"
        return "blocked", (f"{d['gpu']['name']} не поддерживает HAGS. "
                           "Нужна RTX 20/30/40/50 и новее")

    if not d["windows"]["is_win11"]:
        return "blocked", "HAGS есть только в Windows 11"

    return ("ok",
            "HAGS поддерживается. ⚠ Не включай вместе с Low "
            "Latency: эта связка роняет систему с "
            "KMODE_EXCEPTION_NOT_HANDLED во время игры")


def check_low_latency() -> tuple:
    d = detect()
    if not d["gpu"]["nvidia"]:
        return "blocked", "Low Latency Ultra — только для NVIDIA"
    if d["gpu"]["series"] not in ("20", "30", "40", "50"):
        return "blocked", (f"{d['gpu']['name']} слишком старая для "
                           "Low Latency Ultra")
    return ("ok",
            "Low Latency Ultra поддерживается. ⚠ Не включай вместе "
            "с HAGS — эта связка роняет систему")


def check_core_parking() -> tuple:
    d = detect()
    name = d["cpu"]["name"].lower()
    if "ryzen" not in name and "amd" not in name:
        return "warning", ("Парковка ядер эффективна на Ryzen. "
                           "На Intel эффект меньше")
    if d["is_laptop"]:
        return "warning", "На ноутбуке может ухудшить автономность"
    return "ok", "Отключение парковки ядер даст прирост на Ryzen"


def check_ultimate_plan() -> tuple:
    d = detect()
    if d["is_laptop"]:
        return "blocked", "На ноутбуке жрёт батарею"
    return "ok", "Ultimate Performance подходит для десктопа"


def check_hyperv() -> tuple:
    d = detect()
    if not d["is_amd_cpu"] and not d["cpu"]["name"]:
        return "warning", "Не удалось определить CPU"
    # Hyper-V часто нужен для игр с античитом
    return "warning", ("Отключи только если играешь в игры с античитом. "
                       "Нужен для Windows Sandbox, WSL и Docker")


def check_tdr() -> tuple:
    d = detect()
    if not d["gpu"]["name"]:
        return "warning", "Видеокарта не определена"
    return "ok", "Увеличенный TDR убирает вылеты из игр"


def check_all() -> dict:
    """Прогоняет все проверки. Для интерфейса."""
    checks = {
        "expo": check_expo,
        "rebar": check_rebar,
        "hags": check_hags,
        "low_latency": check_low_latency,
        "core_parking": check_core_parking,
        "ultimate_plan": check_ultimate_plan,
        "hyperv": check_hyperv,
        "tdr": check_tdr,
    }

    out = {}
    for key, fn in checks.items():
        try:
            status, reason = fn()
        except Exception as e:
            status, reason = "blocked", f"Ошибка проверки: {e}"
        out[key] = {"status": status, "reason": reason}
    return out


def summary_lines() -> list:
    """Короткая сводка по железу — для главного экрана."""
    d = detect()
    b, cpu, gpu, ram = d["board"], d["cpu"], d["gpu"], d["ram"]

    chipset = d.get("chipset", "")
    ram_txt = f"{ram['total_gb']} ГБ" if ram["total_gb"] else "неизвестно"
    if ram["speed_mts"]:
        ram_txt += f" @ {ram['speed_mts']} MT/s"

    return [
        ("Процессор", cpu["name"] or "неизвестно"),
        ("Видеокарта", gpu["name"] or "неизвестно"),
        ("Память", ram_txt),
        ("Материнка", f"{b['vendor']} {b['model']}"
                     + (f" ({chipset})" if chipset else "")),
        ("Система", "ноутбук" if d["is_laptop"] else "десктоп"),
    ]
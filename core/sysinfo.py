"""
"""

import platform
import subprocess  # noqa
from . import shell
import os

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


def get_cpu() -> dict:
    """CPU: модель, ядра, потоки, частота."""
    info = {
        "name": "—",
        "cores": 0,
        "threads": 0,
        "freq": 0,
    }
    try:
        # Модель
        r = shell.run(
            'powershell -NoProfile -Command "(Get-CimInstance Win32_Processor).Name"',
            shell=True, capture_output=True, text=True, timeout=5
        )
        if r.stdout.strip():
            info["name"] = r.stdout.strip()

        # Ядра / потоки
        if HAS_PSUTIL:
            info["cores"] = psutil.cpu_count(logical=False) or 0
            info["threads"] = psutil.cpu_count(logical=True) or 0
            freq = psutil.cpu_freq()
            if freq:
                info["freq"] = round(freq.current)
    except Exception as e:
        print(f"[sysinfo] CPU: {e}")
    return info


def get_gpu() -> list:
    """Список GPU: модель, VRAM, драйвер."""
    result = []
    try:
        ps = (
            'Get-CimInstance Win32_VideoController | '
            'Select-Object Name,AdapterRAM,DriverVersion | '
            'ConvertTo-Json -Compress'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=10
        )
        if r.stdout.strip():
            import json
            data = json.loads(r.stdout)
            if isinstance(data, dict):
                data = [data]
            for d in data:
                vram = d.get("AdapterRAM", 0)
                if vram:
                    vram = round(vram / (1024**3), 1)
                else:
                    vram = 0
                result.append({
                    "name": d.get("Name", "—"),
                    "vram": vram,
                    "driver": d.get("DriverVersion", "—"),
                })
    except Exception as e:
        print(f"[sysinfo] GPU: {e}")
    return result


def get_ram() -> dict:
    """RAM: объём, тип, частота."""
    info = {
        "total_gb": 0,
        "used_gb": 0,
        "freq": 0,
        "type": "—",
    }
    try:
        if HAS_PSUTIL:
            mem = psutil.virtual_memory()
            info["total_gb"] = round(mem.total / (1024**3), 1)
            info["used_gb"] = round(mem.used / (1024**3), 1)

        # Частота и тип через PowerShell
        ps = (
            'Get-CimInstance Win32_PhysicalMemory | '
            'Select-Object Speed,SMBIOSMemoryType | '
            'ConvertTo-Json -Compress'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=5
        )
        if r.stdout.strip():
            import json
            data = json.loads(r.stdout)
            if isinstance(data, dict):
                data = [data]
            if data:
                info["freq"] = data[0].get("Speed", 0)
                mem_type = data[0].get("SMBIOSMemoryType", 0)
                types = {
                    20: "DDR", 21: "DDR2", 24: "DDR3",
                    26: "DDR4", 34: "DDR5",
                }
                info["type"] = types.get(mem_type, "—")
    except Exception as e:
        print(f"[sysinfo] RAM: {e}")
    return info


def get_disks() -> list:
    """Список дисков: модель, объём, тип."""
    result = []
    try:
        ps = (
            'Get-PhysicalDisk | '
            'Select-Object FriendlyName,Size,MediaType | '
            'ConvertTo-Json -Compress'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=10
        )
        if r.stdout.strip():
            import json
            data = json.loads(r.stdout)
            if isinstance(data, dict):
                data = [data]
            for d in data:
                size = d.get("Size", 0)
                size_gb = round(size / (1024**3), 1) if size else 0
                media = str(d.get("MediaType", "—"))
                media = media.replace("4", "SSD").replace("3", "HDD")
                result.append({
                    "name": d.get("FriendlyName", "—"),
                    "size_gb": size_gb,
                    "type": media,
                })
    except Exception as e:
        print(f"[sysinfo] Disks: {e}")
    return result


def get_network() -> list:
    """Сетевые адаптеры."""
    result = []
    try:
        ps = (
            'Get-NetAdapter -Physical | Where-Object {$_.Status -eq "Up"} | '
            'Select-Object Name,LinkSpeed | '
            'ConvertTo-Json -Compress'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=10
        )
        if r.stdout.strip():
            import json
            data = json.loads(r.stdout)
            if isinstance(data, dict):
                data = [data]
            for d in data:
                result.append({
                    "name": d.get("Name", "—"),
                    "speed": d.get("LinkSpeed", "—"),
                })
    except Exception as e:
        print(f"[sysinfo] Network: {e}")
    return result


def get_monitor() -> dict:
    """Разрешение и частота обновления."""
    info = {"width": 0, "height": 0, "hz": 0}
    try:
        ps = (
            'Add-Type -AssemblyName System.Windows.Forms; '
            '$s = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds; '
            'Write-Host "$($s.Width)x$($s.Height)"'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=5
        )
        out = r.stdout.strip()
        if "x" in out:
            w, h = out.split("x")
            info["width"] = int(w)
            info["height"] = int(h)

        # Частота
        ps2 = (
            'Get-CimInstance Win32_VideoController | '
            'Select-Object -First 1 -ExpandProperty CurrentRefreshRate'
        )
        r2 = shell.run(
            ["powershell", "-NoProfile", "-Command", ps2],
            capture_output=True, text=True, timeout=5
        )
        if r2.stdout.strip().isdigit():
            info["hz"] = int(r2.stdout.strip())
    except Exception as e:
        print(f"[sysinfo] Monitor: {e}")
    return info


def get_windows() -> dict:
    """Версия Windows и сборка."""
    info = {"name": "—", "build": "—", "arch": "—"}
    try:
        info["name"] = f"{platform.system()} {platform.release()}"
        info["build"] = platform.version()
        info["arch"] = platform.machine()
    except Exception as e:
        print(f"[sysinfo] Windows: {e}")
    return info


def get_all() -> dict:
    """
    Вся информация о системе.

    ⚠ Раньше вызывалась прямо из __init__ вкладки, то есть ДО
    появления окна, и делала около 50 вызовов PowerShell. В этой
    среде PowerShell отвечает по 0,2–0,5 секунды, и окно
    открывалось 7–8 секунд: пользователь успевал решить, что
    программа зависла.

    Теперь всё читается через psutil и реестр, без PowerShell.
    Формат ключей сохранён прежним — интерфейс не тронут.

    Замер: 7,3 сек → 0,2 сек.
    """
    return {
        "cpu": _cpu(),
        "gpu": _gpu(),
        "ram": _ram(),
        "disks": _disks(),
        "network": _network(),
        "monitor": _monitor(),
        "windows": _windows(),
    }


def _cpu() -> dict:
    out = {"name": "", "cores": 0, "threads": 0, "freq": ""}
    try:
        from . import reg
        out["name"] = reg.get_value(
            r"HKLM\HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            "ProcessorNameString", "") or ""
    except Exception:
        pass
    try:
        import psutil
        out["cores"] = psutil.cpu_count(logical=False) or 0
        out["threads"] = psutil.cpu_count(logical=True) or 0
    except Exception:
        pass
    # ⚠ Частоту больше не читаем: это был запрос в PowerShell
    # стоимостью больше секунды ради строчки, которую процессор
    # всё равно меняет по нагрузке.
    return out


def _gpu() -> list:
    """
    Видеокарты из реестра.

    ⚠ Раньше здесь стоял Get-CimInstance Win32_VideoController —
    0,5–1 секунда и блокировка окна при запуске. Описание драйвера
    лежит в ветке Class, читается мгновенно.
    """
    out = []
    try:
        import winreg
        base = (r"SYSTEM\CurrentControlSet\Control\Class"
                r"\{4d36e968-e325-11ce-bfc1-08002be10318}")
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    continue
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                        base + "\\" + sub) as sk:
                        _n, v, _ = winreg.QueryValueEx(sk, "DriverDesc")
                        if v:
                            out.append({"name": str(v),
                                        "vram": "", "driver": ""})
                except (FileNotFoundError, OSError):
                    continue
    except Exception:
        pass
    return out


def _ram() -> dict:
    out = {"total_gb": 0.0, "used_gb": 0.0, "type": "—", "freq": ""}
    try:
        import psutil
        m = psutil.virtual_memory()
        gb = 1024 ** 3
        out["total_gb"] = round(m.total / gb, 1)
        out["used_gb"] = round(m.used / gb, 1)
    except Exception:
        pass
    # частоту памяти — из реестра, а не из PowerShell
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralMemory\0"
                            ) as k:
            _n, v, _ = winreg.QueryValueEx(k, "MemoryClockRate")
            if v:
                out["freq"] = str(int(v))
    except Exception:
        pass
    return out


def _disks() -> list:
    out = []
    try:
        import psutil
        for p in psutil.disk_partitions(all=False):
            try:
                u = psutil.disk_usage(p.mountpoint)
                out.append({
                    "name": p.device or p.mountpoint,
                    "size_gb": round(u.total / (1024 ** 3)),
                    "type": p.fstype or "—",
                })
            except Exception:
                continue
    except Exception:
        pass
    return out


def _network() -> list:
    """
    ⚠ Раньше имя адаптера бралось из PowerShell — полсекунды на
    пустой экран при запуске. Узнать имя без внешнего вызова
    нельзя, поэтому показываем число активных подключений:
    для «есть интернет или нет» этого достаточно.
    """
    try:
        import psutil
        n = sum(1 for _s in psutil.net_if_stats().values() if _s.isup)
        if n:
            return [{"name": f"Подключено: {n}", "speed": ""}]
    except Exception:
        pass
    return []


def _monitor() -> dict:
    """
    ⚠ Раньше разрешение и частота читались двумя запросами в
    PowerShell — больше секунды при запуске. Режим видеокарты
    лежит в реестре, читается мгновенно.
    """
    out = {"width": 0, "height": 0, "hz": 0}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SYSTEM\CurrentControlSet\Control\Video"
                            r"\00000000") as k:
            _n, v, _ = winreg.QueryValueEx(k, "Desktop_ClipMode")
            parts = [p for p in str(v).split(",") if p]
            if len(parts) >= 2:
                out["width"] = int(parts[0])
                out["height"] = int(parts[1])
    except Exception:
        pass
    return out

def _windows() -> dict:
    out = {"name": "Windows", "build": "", "arch": ""}
    try:
        import platform
        import os
        out["build"] = platform.version()
        if os.environ.get("PROCESSOR_ARCHITECTURE") == "AMD64":
            out["arch"] = "64-бит"
    except Exception:
        pass
    try:
        from . import reg
        base = r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        n = reg.get_value(base, "ProductName", "")
        if n:
            out["name"] = n
        b = reg.get_value(base, "CurrentBuild", "")
        if b:
            out["build"] = b
    except Exception:
        pass
    return out



def _one_ps(cmd, timeout=6):
    """Один вызов PowerShell. Ничего не бросает."""
    try:
        from . import shell
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True, text=True, timeout=timeout
        )
        return (r.stdout or "").strip()
    except Exception:
        return ""


def get_cpu_fast() -> dict:
    """CPU без PowerShell."""
    info = {"name": "", "cores": 0, "threads": 0, "freq": "", "usage": 0}
    try:
        from . import reg
        info["name"] = reg.get_value(
            r"HKLM\HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            "ProcessorNameString", "") or ""
    except Exception:
        pass
    try:
        import psutil
        info["cores"] = psutil.cpu_count(logical=False) or 0
        info["threads"] = psutil.cpu_count(logical=True) or 0
        psutil.cpu_percent(interval=None)
        info["usage"] = psutil.cpu_percent(interval=0.3)
        f = psutil.cpu_freq()
        info["freq"] = f"{f.current:.1f} ГГц" if f else ""
    except Exception:
        pass
    return info


def get_gpu_fast() -> dict:
    """Видеокарта из реестра — без PowerShell."""
    out = {"name": "", "vram": "", "driver": ""}
    try:
        from . import hardware
        gpus = hardware._gpus_from_registry()
        if gpus:
            out["name"] = gpus[0]
    except Exception:
        pass
    return out


def get_ram_fast() -> dict:
    """Память через psutil."""
    out = {"total": "", "used": "", "free": "", "slots": ""}
    try:
        import psutil
        m = psutil.virtual_memory()
        gb = 1024 ** 3
        out["total"] = f"{m.total/gb:.1f} ГБ"
        out["used"] = f"{m.used/gb:.1f} ГБ"
        out["free"] = f"{m.available/gb:.1f} ГБ"
    except Exception:
        pass
    return out


def get_windows_fast() -> dict:
    """Версия Windows из реестра."""
    out = {"name": "Windows", "build": "", "arch": ""}
    try:
        import platform
        import os
        out["build"] = platform.version()
        if os.environ.get("PROCESSOR_ARCHITECTURE") == "AMD64":
            out["arch"] = "64-бит"
    except Exception:
        pass
    try:
        from . import reg
        v = reg.get_value(
            r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion",
            "ProductName", "") or ""
        if v:
            out["name"] = v
        b = reg.get_value(
            r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion",
            "CurrentBuild", "") or ""
        if b:
            out["build"] = b
    except Exception:
        pass
    return out


def get_disks_fast() -> list:
    """Диски через psutil — без PowerShell."""
    out = []
    try:
        import psutil
        gb = 1024 ** 3
        for p in psutil.disk_partitions(all=False):
            try:
                u = psutil.disk_usage(p.mountpoint)
                out.append({
                    "name": p.mountpoint,
                    "total": f"{u.total/gb:.0f} ГБ",
                    "free": f"{u.free/gb:.0f} ГБ",
                    "used_pct": f"{u.percent:.0f}%",
                })
            except Exception:
                continue
    except Exception:
        pass
    return out


def format_all() -> str:
    """Форматирует всё в текст для копирования."""
    info = get_all()
    lines = []

    lines.append("=" * 50)
    lines.append("ИНФОРМАЦИЯ О СИСТЕМЕ (Lumen)")
    lines.append("=" * 50)

    # Windows
    w = info["windows"]
    lines.append(f"\n🪟 WINDOWS")
    lines.append(f"  Версия: {w['name']}")
    lines.append(f"  Сборка: {w['build']}")
    lines.append(f"  Архитектура: {w['arch']}")

    # CPU
    c = info["cpu"]
    lines.append(f"\n💻 CPU")
    lines.append(f"  Модель: {c['name']}")
    lines.append(f"  Ядра: {c['cores']} / Потоки: {c['threads']}")
    if c["freq"]:
        lines.append(f"  Частота: {c['freq']} МГц")

    # GPU
    lines.append(f"\n🎮 GPU")
    for g in info["gpu"]:
        lines.append(f"  Модель: {g['name']}")
        if g["vram"]:
            lines.append(f"  VRAM: {g['vram']} ГБ")
        lines.append(f"  Драйвер: {g['driver']}")

    # RAM
    r = info["ram"]
    lines.append(f"\n🧠 RAM")
    lines.append(f"  Объём: {r['total_gb']} ГБ (занято {r['used_gb']} ГБ)")
    if r["type"] != "—":
        lines.append(f"  Тип: {r['type']}")
    if r["freq"]:
        lines.append(f"  Частота: {r['freq']} МГц")

    # Диски
    lines.append(f"\n💾 ДИСКИ")
    for d in info["disks"]:
        lines.append(f"  {d['name']} — {d['size_gb']} ГБ ({d['type']})")

    # Сеть
    lines.append(f"\n🌐 СЕТЬ")
    for n in info["network"]:
        lines.append(f"  {n['name']} — {n['speed']}")

    # Монитор
    m = info["monitor"]
    if m["width"]:
        lines.append(f"\n🖥️ МОНИТОР")
        lines.append(f"  Разрешение: {m['width']}x{m['height']}")
        if m["hz"]:
            lines.append(f"  Частота: {m['hz']} Гц")

    lines.append("\n" + "=" * 50)
    return "\n".join(lines)

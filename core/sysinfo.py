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
    """Возвращает всю информацию о системе."""
    return {
        "cpu": get_cpu(),
        "gpu": get_gpu(),
        "ram": get_ram(),
        "disks": get_disks(),
        "network": get_network(),
        "monitor": get_monitor(),
        "windows": get_windows(),
    }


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

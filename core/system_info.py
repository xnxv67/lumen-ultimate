"""
# - CPU (загрузка в %)
# - RAM (использовано / всего)
# - Диск (использовано / всего)
# - Батарея (заряд, зарядка)
# - Сеть (онлайн/оффлайн)
"""

import socket

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False
    print("[system_info] psutil не установлен. Выполни: pip install psutil")


def get_cpu() -> float:
    if not HAS_PSUTIL:
        return 0.0
    try:
        return psutil.cpu_percent(interval=None)
    except Exception:
        return 0.0


def get_ram() -> dict:
    """Возвращает {'percent': int, 'used_gb': float, 'total_gb': float}."""
    if not HAS_PSUTIL:
        return {"percent": 0, "used_gb": 0.0, "total_gb": 0.0}
    try:
        mem = psutil.virtual_memory()
        return {
            "percent": int(mem.percent),
            "used_gb": round(mem.used / (1024 ** 3), 1),
            "total_gb": round(mem.total / (1024 ** 3), 1),
        }
    except Exception:
        return {"percent": 0, "used_gb": 0.0, "total_gb": 0.0}


def get_disk() -> dict:
    """Возвращает {'percent': int, 'used_gb': float, 'total_gb': float}."""
    if not HAS_PSUTIL:
        return {"percent": 0, "used_gb": 0.0, "total_gb": 0.0}
    try:
        # Системный диск — где стоит Windows (обычно C:)
        disk = psutil.disk_usage("C:\\")
        return {
            "percent": int(disk.percent),
            "used_gb": round(disk.used / (1024 ** 3), 1),
            "total_gb": round(disk.total / (1024 ** 3), 1),
        }
    except Exception:
        return {"percent": 0, "used_gb": 0.0, "total_gb": 0.0}


def get_battery() -> dict:
    """
    Возвращает:
      {'present': bool, 'percent': int, 'charging': bool, 'time_left': str}
    Если батареи нет (ПК) — present=False.
    """
    if not HAS_PSUTIL:
        return {"present": False, "percent": 0, "charging": False, "time_left": ""}
    try:
        bat = psutil.sensors_battery()
        if bat is None:
            return {"present": False, "percent": 0, "charging": False, "time_left": ""}

        # Время до полной разрядки / зарядки
        time_left = ""
        if bat.secsleft and bat.secsleft > 0 and bat.secsleft != psutil.POWER_TIME_UNLIMITED:
            h = bat.secsleft // 3600
            m = (bat.secsleft % 3600) // 60
            time_left = f"{h}ч {m}м"

        return {
            "present": True,
            "percent": int(bat.percent),
            "charging": bool(bat.power_plugged),
            "time_left": time_left,
        }
    except Exception:
        return {"present": False, "percent": 0, "charging": False, "time_left": ""}


def is_online(timeout: float = 1.0) -> bool:
    """Проверяет, есть ли интернет — пингует DNS Google."""
    try:
        socket.setdefaulttimeout(timeout)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("8.8.8.8", 53))
        return True
    except Exception:
        return False


def get_all() -> dict:
    """Удобно: собрать всю информацию одним вызовом."""
    return {
        "cpu": get_cpu(),
        "ram": get_ram(),
        "disk": get_disk(),
        "battery": get_battery(),
        "online": is_online(),
    }

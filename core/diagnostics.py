"""
# - Температура CPU/GPU (если доступно)
# - Здоровье диска (SMART)
# - Загрузка драйверов
# - Статус служб
# - Общая оценка здоровья
"""

import subprocess  # noqa
from . import shell
import platform
from datetime import datetime

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


def get_system_info() -> dict:
    """Возвращает основную инфу о системе."""
    info = {
        "os": "",
        "build": "",
        "cpu": "",
        "cores": 0,
        "ram_gb": 0.0,
        "uptime": "",
        "boot_time": "",
    }
    try:
        info["os"] = f"{platform.system()} {platform.release()}"
        info["build"] = platform.version()

        if HAS_PSUTIL:
            info["cpu"] = platform.processor() or "Unknown"
            info["cores"] = psutil.cpu_count(logical=False) or 0
            info["ram_gb"] = round(psutil.virtual_memory().total / (1024**3), 1)

            bt = datetime.fromtimestamp(psutil.boot_time())
            info["boot_time"] = bt.strftime("%d.%m.%Y %H:%M")

            up = datetime.now() - bt
            hours = up.seconds // 3600
            mins = (up.seconds % 3600) // 60
            info["uptime"] = f"{up.days}д {hours}ч {mins}м"
    except Exception as e:
        print(f"[diagnostics] system_info: {e}")
    return info


def get_temperatures() -> dict:
    """
    Возвращает температуры, если датчики доступны.
    На Windows чаще всего не работает без доп. софта (OpenHardwareMonitor).
    """
    result = {
        "available": False,
        "cpu": None,
        "gpu": None,
        "note": "Температуры требуют доп. ПО",
    }

    if not HAS_PSUTIL:
        return result

    try:
        # Пытаемся получить температуры
        if hasattr(psutil, "sensors_temperatures"):
            temps = psutil.sensors_temperatures()
            if temps:
                # CPU
                for key in ("coretemp", "k10temp", "cpu_thermal", "acpitz"):
                    if key in temps and temps[key]:
                        result["cpu"] = round(temps[key][0].current, 1)
                        break
                if not result["cpu"]:
                    for entries in temps.values():
                        if entries:
                            result["cpu"] = round(entries[0].current, 1)
                            break

                result["available"] = result["cpu"] is not None
    except Exception as e:
        print(f"[diagnostics] temp: {e}")

    return result


def get_disk_health() -> list[dict]:
    """Возвращает статус дисков (SMART)."""
    result = []

    try:
        cmd = (
            'powershell -NoProfile -Command "'
            'Get-PhysicalDisk | Select-Object FriendlyName,MediaType,'
            'HealthStatus,OperationalStatus,Size | ConvertTo-Json"'
        )
        r = shell.run(cmd, shell=True, capture_output=True,
                           text=True, timeout=10)

        if r.returncode == 0 and r.stdout.strip():
            import json
            data = json.loads(r.stdout)
            if isinstance(data, dict):
                data = [data]

            for d in data:
                size_gb = round(d.get("Size", 0) / (1024**3), 1)
                result.append({
                    "name": d.get("FriendlyName", "Disk"),
                    "type": str(d.get("MediaType", "Unknown")).replace("4", ""),
                    "health": d.get("HealthStatus", "Unknown"),
                    "status": d.get("OperationalStatus", "Unknown"),
                    "size_gb": size_gb,
                })
    except Exception as e:
        print(f"[diagnostics] disks: {e}")

    return result


SERVICES_TO_CHECK = [
    ("SysMain", "Superfetch — может тормозить SSD"),
    ("WSearch", "Windows Search — индексация"),
    ("DiagTrack", "Телеметрия Windows"),
    ("Spooler", "Печать (не нужна без принтера)"),
    ("XblAuthManager", "Xbox Live Auth"),
    ("XblGameSave", "Xbox Game Save"),
    ("XboxNetApiSvc", "Xbox Network"),
    ("WpnService", "Push-уведомления"),
]


def get_services_status() -> list[dict]:
    """Возвращает статус ключевых служб."""
    result = []
    for name, desc in SERVICES_TO_CHECK:
        try:
            cmd = f'sc query {name}'
            r = shell.run(cmd, shell=True, capture_output=True,
                               text=True, timeout=5)
            out = r.stdout.lower()

            if "running" in out or "работает" in out:
                state = "running"
            elif "stopped" in out or "остановлена" in out:
                state = "stopped"
            else:
                state = "unknown"

            result.append({
                "name": name,
                "desc": desc,
                "state": state,
            })
        except Exception:
            continue
    return result


def get_problem_drivers() -> list[dict]:
    """Драйверы с ошибками (код ошибки != 0)."""
    result = []
    try:
        cmd = (
            'powershell -NoProfile -Command "'
            'Get-WmiObject Win32_PnPEntity | '
            'Where-Object { $_.ConfigManagerErrorCode -ne 0 } | '
            'Select-Object Name,DeviceID,ConfigManagerErrorCode | '
            'ConvertTo-Json"'
        )
        r = shell.run(cmd, shell=True, capture_output=True,
                           text=True, timeout=15)

        if r.returncode == 0 and r.stdout.strip():
            import json
            data = json.loads(r.stdout)
            if isinstance(data, dict):
                data = [data]

            for d in data:
                result.append({
                    "name": d.get("Name", "Unknown"),
                    "error_code": d.get("ConfigManagerErrorCode", 0),
                })
    except Exception as e:
        print(f"[diagnostics] drivers: {e}")
    return result


def get_health_score() -> dict:
    """
    Оценка здоровья ПК от 0 до 100.
    Учитывает: CPU, RAM, диск, температуры, службы, драйверы.
    """
    score = 100
    issues = []

    # 1. RAM
    if HAS_PSUTIL:
        ram = psutil.virtual_memory()
        if ram.percent > 90:
            score -= 15
            issues.append(f"RAM загружена на {ram.percent}%")
        elif ram.percent > 75:
            score -= 5

    # 2. CPU
    if HAS_PSUTIL:
        cpu = psutil.cpu_percent(interval=0.5)
        if cpu > 85:
            score -= 15
            issues.append(f"CPU загружен на {cpu}%")
        elif cpu > 60:
            score -= 5

    # 3. Диск
    if HAS_PSUTIL:
        for part in psutil.disk_partitions():
            if "cdrom" in part.opts or not part.fstype:
                continue
            try:
                usage = psutil.disk_usage(part.mountpoint)
                if usage.percent > 95:
                    score -= 15
                    issues.append(f"Диск {part.device} заполнен ({usage.percent}%)")
                    break
                elif usage.percent > 85:
                    score -= 5
            except Exception:
                continue

    # 4. Диски нездоровые
    disks = get_disk_health()
    for d in disks:
        if d["health"] not in ("Healthy", "Здоров"):
            score -= 20
            issues.append(f"Диск {d['name']}: {d['health']}")

    # 5. Драйверы с ошибками
    drivers = get_problem_drivers()
    if drivers:
        score -= min(len(drivers) * 5, 20)
        issues.append(f"Проблемных драйверов: {len(drivers)}")

    # Ограничиваем
    score = max(0, min(100, score))

    # Уровень
    if score >= 85:
        level = "excellent"
        label = "Отлично"
    elif score >= 65:
        level = "good"
        label = "Хорошо"
    elif score >= 40:
        level = "warning"
        label = "Есть проблемы"
    else:
        level = "critical"
        label = "Критично"

    return {
        "score": score,
        "level": level,
        "label": label,
        "issues": issues,
    }


def get_full_report() -> dict:
    """Всё сразу."""
    return {
        "system": get_system_info(),
        "temperatures": get_temperatures(),
        "disks": get_disk_health(),
        "services": get_services_status(),
        "drivers": get_problem_drivers(),
        "health": get_health_score(),
    }

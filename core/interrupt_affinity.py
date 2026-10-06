"""
# - Автопоиск устройств (GPU, Network, USB)
# - Умный алгоритм выбора ядер
# - Применение / откат
"""

import subprocess  # noqa
from . import shell
import winreg
from typing import Optional


DEVICE_CATEGORIES = {
    "PCI\\VEN_10DE": "NVIDIA GPU",
    "PCI\\VEN_1002": "AMD GPU",
    "PCI\\VEN_8086&DEV_": "Intel GPU/iGPU",
    "PCI\\VEN_10EC": "Realtek (аудио/сеть)",
    "PCI\\VEN_8086&DEV_15": "Intel Ethernet",
    "PCI\\VEN_14E4": "Broadcom Ethernet",
    "USB\\": "USB Controller",
}


def get_cpu_info() -> dict:
    """
    Возвращает:
    {
        "logical": N,       # логических ядер
        "physical": M,      # физических ядер
        "has_ht": bool,     # Hyper-Threading
    }
    """
    try:
        import psutil
        logical = psutil.cpu_count(logical=True) or 1
        physical = psutil.cpu_count(logical=False) or logical
        return {
            "logical": logical,
            "physical": physical,
            "has_ht": logical > physical,
        }
    except ImportError:
        return {"logical": 4, "physical": 4, "has_ht": False}


def get_interrupt_devices() -> list[dict]:
    """
    Ищет устройства, которые можно привязать:
    GPU, сетевые карты, USB-контроллеры.

    Возвращает список словарей:
    {
        "name": "NVIDIA GeForce GTX 1660",
        "instance_id": "PCI\\VEN_10DE&DEV_2184...",
        "category": "gpu",  # gpu / network / usb / audio
        "current_mask": int,  # текущая маска прерываний
        "irq_priority": "High" | "Normal" | "Undefined",
    }
    """
    devices = []

    # ===== GPU =====
    try:
        ps = (
            'Get-PnpDevice -Class Display -Status OK | '
            'Select-Object FriendlyName,InstanceId | '
            'ConvertTo-Json -Compress'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=15
        )
        if r.stdout.strip():
            import json
            data = json.loads(r.stdout)
            if isinstance(data, dict):
                data = [data]
            for d in data:
                devices.append({
                    "name": d.get("FriendlyName", "GPU"),
                    "instance_id": d.get("InstanceId", ""),
                    "category": "gpu",
                })
    except Exception as e:
        print(f"[affinity] GPU: {e}")

    # ===== Сеть =====
    try:
        ps = (
            'Get-PnpDevice -Class Net -Status OK | '
            'Where-Object { $_.InstanceId -like "PCI\\*" } | '
            'Select-Object FriendlyName,InstanceId | '
            'ConvertTo-Json -Compress'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=15
        )
        if r.stdout.strip():
            import json
            data = json.loads(r.stdout)
            if isinstance(data, dict):
                data = [data]
            for d in data:
                devices.append({
                    "name": d.get("FriendlyName", "Network"),
                    "instance_id": d.get("InstanceId", ""),
                    "category": "network",
                })
    except Exception as e:
        print(f"[affinity] Network: {e}")

    # ===== USB-контроллеры =====
    try:
        ps = (
            'Get-PnpDevice -Class USB -Status OK | '
            'Where-Object { $_.FriendlyName -like "*Host Controller*" } | '
            'Select-Object FriendlyName,InstanceId | '
            'ConvertTo-Json -Compress'
        )
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=15
        )
        if r.stdout.strip():
            import json
            data = json.loads(r.stdout)
            if isinstance(data, dict):
                data = [data]
            for d in data[:2]:  # только первые 2 (главные)
                devices.append({
                    "name": d.get("FriendlyName", "USB Controller"),
                    "instance_id": d.get("InstanceId", ""),
                    "category": "usb",
                })
    except Exception as e:
        print(f"[affinity] USB: {e}")

    return devices


def smart_assign() -> dict:
    """
    Умно распределяет ядра между устройствами:
    - GPU → последнее ядро (меньше системных процессов)
    - Network → предпоследнее
    - USB → ещё одно свободное

    Возвращает:
    {
        "devices": [
            {"device": ..., "core": N, "mask": hex},
            ...
        ],
        "cpu": {...},
        "reasoning": "текст почему так",
    }
    """
    cpu = get_cpu_info()
    devices = get_interrupt_devices()

    if not devices:
        return {"devices": [], "cpu": cpu, "reasoning": "Устройства не найдены"}

    # Используем ФИЗИЧЕСКИЕ ядра (без HT)
    # Начинаем с последнего — там обычно меньше системных прерываний

    physical = cpu["physical"]
    if physical <= 1:
        return {
            "devices": [],
            "cpu": cpu,
            "reasoning": "Недостаточно ядер для распределения",
        }

    # Доступные ядра (в порядке приоритета)
    # Для HT-систем — берём физические (0, 1, 2...), но не их "братьев"
    if cpu["has_ht"]:
        # Логические: 0,1,2,3,4,5,6,7
        # Физические: 0, 2, 4, 6 (для 8-логических)
        available_cores = [i * 2 for i in range(physical)]
    else:
        available_cores = list(range(physical))

    # Начинаем с предпоследних — они обычно свободнее
    # GPU → самое последнее ядро
    # Network → чуть раньше
    # USB → ещё раньше

    used_cores = []
    assignments = []

    def pick_core(exclude: list[int]) -> Optional[int]:
        """Выбирает лучший свободный core."""
        # Идём с конца — там обычно меньше системных процессов
        for c in reversed(available_cores):
            if c not in exclude:
                return c
        return None

    # GPU → последнее ядро
    for d in devices:
        if d["category"] == "gpu":
            c = pick_core(used_cores)
            if c is not None:
                used_cores.append(c)
                assignments.append({
                    "device": d,
                    "core": c,
                    "mask": 1 << c,
                })
            break

    # Network → предпоследнее
    for d in devices:
        if d["category"] == "network":
            c = pick_core(used_cores)
            if c is not None:
                used_cores.append(c)
                assignments.append({
                    "device": d,
                    "core": c,
                    "mask": 1 << c,
                })
            break

    # USB → ещё одно свободное
    for d in devices:
        if d["category"] == "usb":
            c = pick_core(used_cores)
            if c is not None:
                used_cores.append(c)
                assignments.append({
                    "device": d,
                    "core": c,
                    "mask": 1 << c,
                })
            break

    reasoning = (
        f"CPU: {cpu['physical']} физических ядер "
        f"({cpu['logical']} логических). "
        f"Использованы ядра: {used_cores}. "
        f"GPU получает отдельное ядро для рендера. "
        f"Сеть — отдельное для минимизации пинга. "
        f"USB — отдельное для стабильности ввода."
    )

    return {
        "devices": assignments,
        "cpu": cpu,
        "reasoning": reasoning,
    }


def _build_reg_path(instance_id: str) -> str:
    """
    Формирует путь в реестре для Device Parameters.
    Пример: PCI\\VEN_10DE&DEV_2184\\4&2b8c...
    → HKLM\\SYSTEM\\CurrentControlSet\\Enum\\PCI\\VEN_10DE&DEV_2184\\4&2b8c...
    """
    return (
        f"SYSTEM\\CurrentControlSet\\Enum\\{instance_id}"
        f"\\Device Parameters\\Interrupt Management"
        f"\\Affinity Policy"
    )


def apply_affinity(assignments: list[dict]) -> tuple[int, int]:
    """
    Применяет привязку.
    Возвращает (успех, ошибок).
    """
    ok = 0
    err = 0

    for a in assignments:
        try:
            device = a["device"]
            instance_id = device["instance_id"]
            mask = a["mask"]

            path = _build_reg_path(instance_id)

            ps1 = (
                f'New-ItemProperty -Path "HKLM:\\{path}" '
                f'-Name "DevicePolicy" -Value 4 -PropertyType DWord -Force'
            )
            shell.run(
                ["powershell", "-NoProfile", "-Command", ps1],
                capture_output=True, text=True, timeout=10
            )

            ps2 = (
                f'New-ItemProperty -Path "HKLM:\\{path}" '
                f'-Name "AssignmentSetOverride" -Value {mask} -PropertyType DWord -Force'
            )
            r = shell.run(
                ["powershell", "-NoProfile", "-Command", ps2],
                capture_output=True, text=True, timeout=10
            )

            if r.returncode == 0:
                ok += 1
            else:
                err += 1
                print(f"[affinity] Ошибка {device['name']}: {r.stderr}")

        except Exception as e:
            err += 1
            print(f"[affinity] Ошибка: {e}")

    return ok, err


def reset_affinity() -> tuple[int, int]:
    """Сбрасывает настройки для всех найденных устройств."""
    devices = get_interrupt_devices()
    ok = 0
    err = 0

    for d in devices:
        try:
            path = _build_reg_path(d["instance_id"])
            ps = (
                f'Remove-ItemProperty -Path "HKLM:\\{path}" '
                f'-Name "DevicePolicy" -Force -ErrorAction SilentlyContinue; '
                f'Remove-ItemProperty -Path "HKLM:\\{path}" '
                f'-Name "AssignmentSetOverride" -Force -ErrorAction SilentlyContinue'
            )
            shell.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=10
            )
            ok += 1
        except Exception:
            err += 1

    return ok, err


def get_current_status() -> dict:
    """Проверяет текущее состояние привязки."""
    devices = get_interrupt_devices()
    result = {"assigned": 0, "total": len(devices), "devices": []}

    for d in devices:
        try:
            path = _build_reg_path(d["instance_id"])
            ps = (
                f'(Get-ItemProperty -Path "HKLM:\\{path}" '
                f'-Name "DevicePolicy" -ErrorAction SilentlyContinue).DevicePolicy'
            )
            r = shell.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=5
            )
            policy = r.stdout.strip()
            assigned = policy == "4"
            if assigned:
                result["assigned"] += 1
            result["devices"].append({
                "name": d["name"],
                "category": d["category"],
                "assigned": assigned,
            })
        except Exception:
            continue

    return result

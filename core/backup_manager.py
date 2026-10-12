"""
# - Создание ОРИГИНАЛА при первом запуске (никогда не удаляется)
# - Создание обычных точек перед каждым применением
# - Хранение последних N точек
# - Восстановление из любой точки
"""

import json
import subprocess  # noqa
from . import shell
from pathlib import Path
from datetime import datetime

from . import config


BACKUP_DIR = config.DATA_DIR / "backups"
ORIGINAL_FILE = BACKUP_DIR / "_ORIGINAL.json"
ORIGINAL_BACKUP = BACKUP_DIR / "_ORIGINAL_BACKUP.json"  # копия оригинала
MAX_BACKUPS = 10  # храним 10 обычных точек


def _ensure_dir():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def _timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def _pretty_date(filename: str) -> str:
    """Из '2025-01-15_14-32-00' → '15.01.2025 · 14:32'."""
    try:
        name = Path(filename).stem
        if name.startswith("_"):
            return "Оригинал"
        dt = datetime.strptime(name, "%Y-%m-%d_%H-%M-%S")
        return dt.strftime("%d.%m.%Y · %H:%M")
    except Exception:
        return filename


def _read_registry_snapshot() -> dict:
    """Читает все ключи, которые мы твикаем."""
    snapshot = {}
    try:
        import winreg
        keys_to_read = [
            # (hive, path, name)
            ("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled"),
            ("HKCU", r"Software\Microsoft\GameBar", "AllowAutoGameMode"),
            ("HKCU", r"System\GameConfigStore", "GameDVR_Enabled"),
            ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled"),
            ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\PushNotifications", "ToastEnabled"),
            ("HKCU", r"Control Panel\Desktop\WindowMetrics", "MinAnimate"),
            ("HKCU", r"Control Panel\Mouse", "MouseSpeed"),
            ("HKCU", r"Control Panel\Mouse", "MouseThreshold1"),
            ("HKCU", r"Control Panel\Mouse", "MouseThreshold2"),
            ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Serialize", "StartupDelayInMSec"),
            ("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile", "NetworkThrottlingIndex"),
            ("HKLM", r"SYSTEM\CurrentControlSet\Services\Mouclass\Parameters", "MouseDataQueueSize"),
            ("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode"),
        ]
        for hive_str, path, name in keys_to_read:
            hive = winreg.HKEY_CURRENT_USER if hive_str == "HKCU" else winreg.HKEY_LOCAL_MACHINE
            try:
                with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
                    value, _ = winreg.QueryValueEx(k, name)
                    # Байты конвертим в hex
                    if isinstance(value, bytes):
                        value = value.hex()
                    snapshot[f"{hive_str}\\{path}\\{name}"] = value
            except FileNotFoundError:
                snapshot[f"{hive_str}\\{path}\\{name}"] = None
            except Exception:
                continue
    except ImportError:
        pass
    return snapshot


def _read_power_plan() -> str:
    """Возвращает GUID активного плана питания."""
    try:
        r = shell.run("powercfg /getactivescheme",
                           shell=True, capture_output=True,
                           text=True, timeout=5)
        out = r.stdout or ""
        if "GUID:" in out:
            guid = out.split("GUID:")[1].strip().split()[0]
            return guid
    except Exception:
        pass
    return ""


def _collect_snapshot() -> dict:
    """Собирает полный снимок системы."""
    return {
        "timestamp": datetime.now().isoformat(),
        "windows_version": _get_win_version(),
        "registry": _read_registry_snapshot(),
        "power_plan": _read_power_plan(),
        "processes": _read_processes_snapshot(),
    }


def _get_win_version() -> str:
    import platform
    return f"{platform.system()} {platform.release()} {platform.version()}"


def _read_processes_snapshot() -> list:
    """Список имён процессов (без PID — они меняются)."""
    try:
        import psutil
        names = set()
        for p in psutil.process_iter(["name"]):
            if p.info["name"]:
                names.add(p.info["name"])
        return sorted(names)
    except Exception:
        return []


def create_original() -> bool:
    """
    Создаёт ОРИГИНАЛЬНУЮ точку. Вызывается при первом запуске.
    Если уже существует — не перезаписывает.
    """
    _ensure_dir()

    if ORIGINAL_FILE.exists():
        return False  # уже есть

    snapshot = _collect_snapshot()
    data = json.dumps(snapshot, ensure_ascii=False, indent=2)

    # Основной файл
    ORIGINAL_FILE.write_text(data, encoding="utf-8")
    # Резервная копия
    ORIGINAL_BACKUP.write_text(data, encoding="utf-8")

    return True


def has_original() -> bool:
    return ORIGINAL_FILE.exists()


def create_backup(name: str = "") -> str:
    """
    Создаёт обычную точку восстановления.
    name — опциональное название (например "Гейминг").
    Возвращает имя файла.
    """
    _ensure_dir()
    ts = _timestamp()
    filename = f"{ts}.json"
    path = BACKUP_DIR / filename

    snapshot = _collect_snapshot()
    snapshot["name"] = name  # добавляем название
    path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    # Чистим старые
    _cleanup_old()

    return filename


def create_windows_restore_point(description: str = "Lumen backup"):
    """
    Пытается создать точку восстановления Windows.

    ⚠ Раньше здесь стояло безусловное `return True`. Checkpoint-
    Computer требует включённой защиты системы и прав
    администратора; без них PowerShell завершается с ошибкой,
    а функция отдавала True. То есть интерфейс сообщал
    «точка отката создана», когда её не было.
    """
    try:
        ps = f'Checkpoint-Computer -Description "{description}" -RestorePointType "MODIFY_SETTINGS"'
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, timeout=60
        )
        code = getattr(r, "returncode", 0)
        if code != 0:
            err = (getattr(r, "stderr", b"") or b"")
            if isinstance(err, bytes):
                err = err.decode("cp866", errors="ignore")
            print(f"[backup] точка восстановления не создана: "
                  f"код {code}, {err.strip()[:70]}")
            return False
        return True
    except Exception as e:
        print(f"[backup] Windows restore point: {e}")
        return False


def list_backups() -> list[dict]:
    """
    Возвращает список точек.
    Первая — всегда ОРИГИНАЛ (если есть).
    """
    _ensure_dir()
    result = []

    # Оригинал
    if ORIGINAL_FILE.exists():
        try:
            data = json.loads(ORIGINAL_FILE.read_text(encoding="utf-8"))
            result.append({
                "file": "_ORIGINAL.json",
                "is_original": True,
                "name": "Оригинал",
                "date": _pretty_date("_ORIGINAL.json"),
                "timestamp": data.get("timestamp", ""),
                "windows_version": data.get("windows_version", ""),
            })
        except Exception:
            pass

    # Обычные точки
    files = sorted(BACKUP_DIR.glob("2*.json"), reverse=True)
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            result.append({
                "file": f.name,
                "is_original": False,
                "name": data.get("name", "") or "Точка",
                "date": _pretty_date(f.name),
                "timestamp": data.get("timestamp", ""),
                "windows_version": data.get("windows_version", ""),
            })
        except Exception:
            continue

    return result


def restore(filename: str) -> tuple[bool, str]:
    """
    Восстанавливает систему из точки.
    Возвращает (успех, сообщение).
    """
    path = BACKUP_DIR / filename
    if not path.exists():
        return False, "Файл точки не найден"

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return False, f"Не удалось прочитать: {e}"

    # Восстанавливаем реестр
    errors = []
    try:
        import winreg
        for key_path, value in data.get("registry", {}).items():
            try:
                _restore_registry_value(key_path, value)
            except Exception as e:
                errors.append(f"{key_path}: {e}")
    except ImportError:
        errors.append("winreg недоступен")

    # Восстанавливаем план питания
    plan = data.get("power_plan", "")
    if plan:
        try:
            r = shell.run(f"powercfg /setactive {plan}",
                          shell=True, capture_output=True, timeout=5)
            code = getattr(r, "returncode", 0)
            if code != 0:
                err = (getattr(r, "stderr", b"") or b"")
                if isinstance(err, bytes):
                    err = err.decode("cp866", errors="ignore")
                errors.append(f"План питания: код {code}"
                              f"{', ' + err.strip()[:50] if err.strip() else ''}")
        except Exception as e:
            errors.append(f"План питания: {e}")

    # ⚠ Раньше здесь стояло `return True` в обоих случаях, то
    # есть даже при списке ошибок отдавалось True, а сообщение
    # «Восстановлено с ошибками: N» — это «сработало». Проверка
    # в интерфейсе смотрела именно на первый элемент кортежа:
    # на экране появлялось «Точка восстановлена».
    if errors:
        return False, f"Восстановлено с ошибками: {len(errors)}"
    return True, "OK"


def _restore_registry_value(key_path: str, value):
    """Записывает значение обратно в реестр."""
    import winreg

    # Разбираем путь: "HKCU\Software\...\Name"
    parts = key_path.split("\\")
    hive_str = parts[0]
    name = parts[-1]
    path = "\\".join(parts[1:-1])

    hive = winreg.HKEY_CURRENT_USER if hive_str == "HKCU" else winreg.HKEY_LOCAL_MACHINE

    if value is None:
        # Удаляем значение
        try:
            with winreg.OpenKey(hive, path, 0, winreg.KEY_WRITE) as k:
                winreg.DeleteValue(k, name)
        except FileNotFoundError:
            pass
        return

    # Определяем тип значения
    if isinstance(value, int):
        kind = winreg.REG_DWORD
    elif isinstance(value, str):
        # Может быть hex-строка от bytes, или обычная строка
        kind = winreg.REG_SZ
    else:
        kind = winreg.REG_SZ

    # Hex → bytes (для бинарных значений)
    if isinstance(value, str) and len(value) > 0 and all(c in "0123456789abcdef" for c in value.lower()):
        try:
            # Пробуем декодировать как hex
            if len(value) % 2 == 0 and len(value) > 20:
                value = bytes.fromhex(value)
                kind = winreg.REG_BINARY
        except Exception:
            pass

    with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_WRITE) as k:
        winreg.SetValueEx(k, name, 0, kind, value)


def delete_backup(filename: str) -> bool:
    """Удаляет точку (кроме оригинала)."""
    if filename == "_ORIGINAL.json":
        return False  # Оригинал нельзя удалить!
    try:
        (BACKUP_DIR / filename).unlink()
        return True
    except Exception:
        return False


def _cleanup_old():
    """Удаляет старые точки, оставляя MAX_BACKUPS."""
    files = sorted(BACKUP_DIR.glob("2*.json"), reverse=True)
    for old in files[MAX_BACKUPS:]:
        try:
            old.unlink()
        except Exception:
            continue


def clear_old_backups():
    """Удаляет все обычные точки (оригинал остаётся)."""
    for f in BACKUP_DIR.glob("2*.json"):
        try:
            f.unlink()
        except Exception:
            continue

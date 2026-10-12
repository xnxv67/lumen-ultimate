"""
# кэша браузеров, миниатюр, DNS, Prefetch
"""

import os
import shutil
import subprocess  # noqa
from . import shell
from .config import _base_dir
from pathlib import Path

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False


BASE_DIR = _base_dir()
EMPTY_STANDBY = BASE_DIR / "assets" / "EmptyStandbyList.exe"


def get_ram_info() -> dict:
    """Текущее состояние RAM."""
    if not HAS_PSUTIL:
        return {"percent": 0, "used_gb": 0, "total_gb": 0, "free_gb": 0}
    try:
        mem = psutil.virtual_memory()
        return {
            "percent": int(mem.percent),
            "used_gb": round(mem.used / (1024 ** 3), 1),
            "total_gb": round(mem.total / (1024 ** 3), 1),
            "free_gb": round(mem.available / (1024 ** 3), 1),
        }
    except Exception:
        return {"percent": 0, "used_gb": 0, "total_gb": 0, "free_gb": 0}


def clean_temp() -> tuple:
    """
    Чистит %TEMP% и C:\\Windows\\Temp.
    Возвращает (успех, сообщение, освобождено_байт).
    """
    freed = 0
    errors = 0

    targets = []
    temp_env = os.environ.get("TEMP")
    if temp_env:
        targets.append(Path(temp_env))
    targets.append(Path("C:/Windows/Temp"))

    for target in targets:
        if not target.exists():
            continue
        try:
            for item in target.iterdir():
                try:
                    size = 0
                    if item.is_file():
                        size = item.stat().st_size
                        item.unlink()
                    elif item.is_dir():
                        size = _dir_size(item)
                        shutil.rmtree(item, ignore_errors=True)
                    freed += size
                except (OSError, PermissionError):
                    errors += 1
        except (OSError, PermissionError):
            errors += 1

    freed_mb = freed / (1024 ** 2)
    if freed_mb >= 1024:
        msg = f"Освобождено {freed_mb / 1024:.2f} ГБ (ошибок: {errors})"
    else:
        msg = f"Освобождено {freed_mb:.0f} МБ (ошибок: {errors})"

    return True, msg, freed


def _get_browser_caches() -> list:
    """Список папок кэша браузеров."""
    home = Path.home()
    local = home / "AppData" / "Local"
    dirs = []

    chrome = local / "Google" / "Chrome" / "User Data"
    if chrome.exists():
        for p in chrome.glob("*/Cache"):
            dirs.append(p)
        for p in chrome.glob("*/Code Cache"):
            dirs.append(p)

    edge = local / "Microsoft" / "Edge" / "User Data"
    if edge.exists():
        for p in edge.glob("*/Cache"):
            dirs.append(p)
        for p in edge.glob("*/Code Cache"):
            dirs.append(p)

    ff = local / "Mozilla" / "Firefox" / "Profiles"
    if ff.exists():
        for p in ff.glob("*/cache2"):
            dirs.append(p)

    opera = local / "Opera Software" / "Opera Stable"
    if opera.exists():
        for p in opera.glob("Cache"):
            dirs.append(p)

    yandex = local / "Yandex" / "YandexBrowser" / "User Data"
    if yandex.exists():
        for p in yandex.glob("*/Cache"):
            dirs.append(p)

    return [d for d in dirs if d.exists()]


def clean_browser_cache() -> tuple:
    """Чистит кэш всех найденных браузеров."""
    freed = 0
    errors = 0

    for d in _get_browser_caches():
        try:
            for item in d.iterdir():
                try:
                    if item.is_file():
                        freed += item.stat().st_size
                        item.unlink()
                    elif item.is_dir():
                        freed += _dir_size(item)
                        shutil.rmtree(item, ignore_errors=True)
                except (OSError, PermissionError):
                    errors += 1
        except (OSError, PermissionError):
            errors += 1

    freed_mb = freed / (1024 ** 2)
    if freed_mb >= 1024:
        msg = f"Освобождено {freed_mb / 1024:.2f} ГБ (ошибок: {errors})"
    else:
        msg = f"Освобождено {freed_mb:.0f} МБ (ошибок: {errors})"

    return True, msg, freed


def flush_dns() -> tuple:
    """
    Сбрасывает DNS-кэш.

    ⚠ Раньше здесь стояло безусловное `return True, "DNS-кэш
    сброшен"` — то есть сообщение об успехе появлялось даже
    тогда, когда команда завершалась с ошибкой. Проверено:
    без прав администратора ipconfig /flushdns отвечает кодом 1.
    """
    try:
        r = shell.run(
            "ipconfig /flushdns",
            shell=True,
            capture_output=True,
            timeout=15
        )
        if r.returncode != 0:
            err = (r.stderr or b"").decode("cp866", errors="ignore")
            if not err:
                err = (r.stdout or b"").decode("cp866", errors="ignore")
            return False, (f"Не сброшен: {err.strip()}"
                          if err.strip() else "нет прав администратора")
        return True, "DNS-кэш сброшен"
    except Exception as e:
        return False, f"Ошибка: {e}"


def clean_thumbnails() -> tuple:
    """Чистит кэш миниатюр Проводника."""
    home = Path.home()
    explorer = home / "AppData" / "Local" / "Microsoft" / "Windows" / "Explorer"

    if not explorer.exists():
        return False, "Папка Explorer не найдена", 0

    freed = 0
    errors = 0

    patterns = ["thumbcache_*.db", "iconcache_*.db"]

    for pattern in patterns:
        for f in explorer.glob(pattern):
            try:
                size = f.stat().st_size
                f.unlink()
                freed += size
            except (OSError, PermissionError):
                errors += 1

    freed_mb = freed / (1024 ** 2)
    msg = f"Освобождено {freed_mb:.1f} МБ (ошибок: {errors})"

    return True, msg, freed


def clean_prefetch() -> tuple:
    """Чистит Prefetch (только .pf файлы)."""
    prefetch = Path("C:/Windows/Prefetch")
    if not prefetch.exists():
        return False, "Папка Prefetch не найдена", 0

    freed = 0
    errors = 0

    try:
        for f in prefetch.glob("*.pf"):
            try:
                size = f.stat().st_size
                f.unlink()
                freed += size
            except (OSError, PermissionError):
                errors += 1
    except (OSError, PermissionError):
        errors += 1

    freed_mb = freed / (1024 ** 2)
    msg = f"Освобождено {freed_mb:.1f} МБ (ошибок: {errors})"

    return True, msg, freed


def empty_recycle_bin() -> tuple:
    """
    Очищает корзину.

    ⚠ Раньше здесь стояло безусловное `return True, "Корзина
    очищена"`. То же, что в disk_cleaner.empty_recycle_bin — там
    уже исправлено. Пустая корзина или недоступный PowerShell
    давали сообщение об успехе.
    """
    try:
        r = shell.run(
            'powershell -NoProfile -Command "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"',
            shell=True,
            capture_output=True,
            timeout=60
        )
        if getattr(r, "returncode", 0) != 0:
            return False, "Корзина не очищена: команда вернула ошибку"
        return True, "Корзина очищена"
    except Exception as e:
        return False, f"Ошибка: {e}"


def run_all(options: dict) -> dict:
    """
    Запускает все выбранные оптимизации.
    options = {
        "temp": True/False,
        "browser": True/False,
        "thumbnails": True/False,
        "dns": True/False,
        "prefetch": True/False,
        "recycle": True/False,
    }
    Возвращает {ключ: {"ok": bool, "msg": str}}
    """
    results = {}

    # ⚠ Опции "ram" больше нет. Принудительная чистка standby-кэша
    # вытесняет закэшированные страницы и заставляет систему
    # перечитывать файлы с диска. На 15 ГБ RAM, где порог
    # достигается в играх постоянно, это давало регулярные
    # микрофризы. Дефолтная очистка Windows Standby Cache
    # освобождает память сама и без вытеснения.

    if options.get("temp"):
        ok, msg, _ = clean_temp()
        results["temp"] = {"ok": ok, "msg": msg}

    if options.get("browser"):
        ok, msg, _ = clean_browser_cache()
        results["browser"] = {"ok": ok, "msg": msg}

    if options.get("thumbnails"):
        ok, msg, _ = clean_thumbnails()
        results["thumbnails"] = {"ok": ok, "msg": msg}

    if options.get("dns"):
        ok, msg = flush_dns()
        results["dns"] = {"ok": ok, "msg": msg}

    if options.get("prefetch"):
        ok, msg, _ = clean_prefetch()
        results["prefetch"] = {"ok": ok, "msg": msg}

    if options.get("recycle"):
        ok, msg = empty_recycle_bin()
        results["recycle"] = {"ok": ok, "msg": msg}

    return results


def _dir_size(path: Path) -> int:
    """Размер папки в байтах."""
    total = 0
    try:
        for p in path.rglob("*"):
            try:
                if p.is_file():
                    total += p.stat().st_size
            except (OSError, PermissionError):
                continue
    except (OSError, PermissionError):
        pass
    return total


def format_size(bytes_: int) -> str:
    """Красивый размер."""
    if bytes_ >= 1024 ** 3:
        return f"{bytes_ / (1024**3):.2f} ГБ"
    elif bytes_ >= 1024 ** 2:
        return f"{bytes_ / (1024**2):.1f} МБ"
    elif bytes_ >= 1024:
        return f"{bytes_ / 1024:.0f} КБ"
    return f"{bytes_} Б"

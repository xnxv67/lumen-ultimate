"""
# - Временные файлы Windows
# - Кэш браузеров (Edge, Chrome, Firefox)
# - Корзина
# - Логи Windows
# - Превью-кэш
"""

import os
import shutil
import subprocess  # noqa
from . import shell
from pathlib import Path


def get_temp_dirs() -> list[Path]:
    """Временные папки Windows."""
    dirs = []
    # TEMP пользователя
    temp = os.environ.get("TEMP")
    if temp:
        dirs.append(Path(temp))
    # TEMP системы
    dirs.append(Path("C:/Windows/Temp"))
    # Prefetch
    dirs.append(Path("C:/Windows/Prefetch"))
    return [d for d in dirs if d.exists()]


def get_browser_cache_dirs() -> list[Path]:
    """Кэш браузеров."""
    home = Path.home()
    local = home / "AppData" / "Local"
    roaming = home / "AppData" / "Roaming"

    dirs = []

    # Chrome
    chrome = local / "Google" / "Chrome" / "User Data"
    if chrome.exists():
        for p in chrome.glob("*/Cache"):
            dirs.append(p)
        for p in chrome.glob("*/Code Cache"):
            dirs.append(p)

    # Edge
    edge = local / "Microsoft" / "Edge" / "User Data"
    if edge.exists():
        for p in edge.glob("*/Cache"):
            dirs.append(p)
        for p in edge.glob("*/Code Cache"):
            dirs.append(p)

    # Firefox
    ff = local / "Mozilla" / "Firefox" / "Profiles"
    if ff.exists():
        for p in ff.glob("*/cache2"):
            dirs.append(p)

    return [d for d in dirs if d.exists()]


def get_thumbnail_cache() -> Path | None:
    """Кэш миниатюр Проводника."""
    home = Path.home()
    explorer = home / "AppData" / "Local" / "Microsoft" / "Windows" / "Explorer"
    if explorer.exists():
        return explorer
    return None


def dir_size(path: Path) -> int:
    """Возвращает размер папки в байтах."""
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
    """Красивый формат размера."""
    if bytes_ >= 1024 ** 3:
        return f"{bytes_ / (1024**3):.2f} ГБ"
    elif bytes_ >= 1024 ** 2:
        return f"{bytes_ / (1024**2):.1f} МБ"
    elif bytes_ >= 1024:
        return f"{bytes_ / 1024:.0f} КБ"
    return f"{bytes_} Б"


def analyze() -> dict:
    """
    Сканирует что можно почистить.
    Возвращает словарь:
    {
        "temp": {"size": int, "count": int, "path": str},
        "browser": {"size": int, "count": int},
        "thumbnails": {"size": int, "count": int, "path": str},
        "total_size": int,
    }
    """
    result = {
        "temp": {"size": 0, "count": 0, "paths": []},
        "browser": {"size": 0, "count": 0},
        "thumbnails": {"size": 0, "count": 0, "path": ""},
        "total_size": 0,
    }

    # Временные файлы
    for d in get_temp_dirs():
        size = dir_size(d)
        result["temp"]["size"] += size
        result["temp"]["paths"].append(str(d))
        try:
            result["temp"]["count"] += len(list(d.iterdir()))
        except (OSError, PermissionError):
            pass

    # Кэш браузеров
    for d in get_browser_cache_dirs():
        size = dir_size(d)
        result["browser"]["size"] += size

    # Миниатюры
    thumb = get_thumbnail_cache()
    if thumb:
        size = dir_size(thumb)
        result["thumbnails"]["size"] = size
        result["thumbnails"]["path"] = str(thumb)

    result["total_size"] = (
        result["temp"]["size"]
        + result["browser"]["size"]
        + result["thumbnails"]["size"]
    )

    return result


def _safe_clear_dir(path: Path) -> tuple[int, int]:
    """
    Удаляет содержимое папки (не саму папку).
    Возвращает (удалено, ошибок).
    """
    deleted = 0
    errors = 0
    try:
        for item in path.iterdir():
            try:
                if item.is_file() or item.is_symlink():
                    item.unlink()
                    deleted += 1
                elif item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                    deleted += 1
            except (OSError, PermissionError):
                errors += 1
    except (OSError, PermissionError):
        errors += 1
    return deleted, errors


def clean_temp() -> tuple[int, int]:
    """Очищает временные папки. Возвращает (удалено, ошибок)."""
    total_del = 0
    total_err = 0
    for d in get_temp_dirs():
        if "Prefetch" in str(d):
            # Prefetch — только файлы .pf
            try:
                for f in d.glob("*.pf"):
                    try:
                        f.unlink()
                        total_del += 1
                    except Exception:
                        total_err += 1
            except Exception:
                pass
        else:
            d_del, d_err = _safe_clear_dir(d)
            total_del += d_del
            total_err += d_err
    return total_del, total_err


def clean_browser_cache() -> tuple[int, int]:
    """Очищает кэш браузеров."""
    total_del = 0
    total_err = 0
    for d in get_browser_cache_dirs():
        d_del, d_err = _safe_clear_dir(d)
        total_del += d_del
        total_err += d_err
    return total_del, total_err


def clean_thumbnails() -> tuple[int, int]:
    """Очищает кэш миниатюр."""
    thumb = get_thumbnail_cache()
    if not thumb:
        return 0, 0
    total_del = 0
    total_err = 0
    try:
        for f in thumb.glob("thumbcache_*.db"):
            try:
                f.unlink()
                total_del += 1
            except Exception:
                total_err += 1
        # iconcache
        for f in thumb.glob("iconcache_*.db"):
            try:
                f.unlink()
                total_del += 1
            except Exception:
                total_err += 1
    except Exception:
        pass
    return total_del, total_err


def clean_all() -> dict:
    """Очищает всё. Возвращает отчёт."""
    result = {}

    # 1. Temp
    temp_del, temp_err = clean_temp()
    result["temp"] = {"deleted": temp_del, "errors": temp_err}

    # 2. Browser
    br_del, br_err = clean_browser_cache()
    result["browser"] = {"deleted": br_del, "errors": br_err}

    # 3. Thumbnails
    th_del, th_err = clean_thumbnails()
    result["thumbnails"] = {"deleted": th_del, "errors": th_err}

    return result


def empty_recycle_bin() -> bool:
    """
    Очищает корзину.

    ⚠ Раньше здесь стояло безусловное `return True`. Команда
    запускалась, её вывод отбрасывался, и интерфейс показывал
    «Корзина очищена» даже когда очистка не удалась —
    например, если корзина пуста или PowerShell недоступен.
    """
    try:
        r = shell.run(
            'powershell -NoProfile -Command "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"',
            shell=True, capture_output=True, timeout=30
        )
        return r.returncode == 0
    except Exception:
        return False

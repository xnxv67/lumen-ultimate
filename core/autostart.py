"""
# Добавляет ярлык в папку Startup:
# C:\\Users\\ИМЯ\\AppData\\Roaming\\Microsoft\\Windows\\Start Menu\\Programs\\Startup

# - enable()  — включить автозапуск
# - disable() — выключить
# - is_enabled() — проверить статус
"""

import os
import sys
from pathlib import Path


APP_NAME = "MyLauncher"
STARTUP_DIR = (
    Path(os.getenv("APPDATA", "")) /
    "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
)


def _get_launcher_path() -> Path:
    """
    Возвращает путь к файлу, который надо запускать.
    Если запущено как .exe — путь к .exe,
    иначе — путь к launcher.py (для запуска через pythonw).
    """
    if getattr(sys, "frozen", False):
        # Собрано в .exe (PyInstaller)
        return Path(sys.executable)
    # Запуск из Python — путь к launcher.py в корне
    root = Path(__file__).resolve().parent.parent
    return root / "launcher.py"


def _startup_file() -> Path:
    return STARTUP_DIR / f"{APP_NAME}.bat"


def enable() -> bool:
    """
    Создаёт .bat в папке Startup, который запускает наш лаунчер.
    Возвращает True если получилось.
    """
    try:
        STARTUP_DIR.mkdir(parents=True, exist_ok=True)

        target = _get_launcher_path()

        if target.suffix.lower() == ".exe":
            # Просто запускаем .exe
            content = f'@echo off\nstart "" "{target}"\n'
        else:
            # Запускаем pythonw (без окна консоли)
            content = (
                f'@echo off\n'
                f'start "" pythonw "{target}"\n'
            )

        _startup_file().write_text(content, encoding="utf-8")
        return True

    except Exception as e:
        print(f"[Autostart] Ошибка включения: {e}")
        return False


def disable() -> bool:
    """
    Удаляет .bat из папки Startup.
    Возвращает True если получилось (или файла уже нет).
    """
    try:
        f = _startup_file()
        if f.exists():
            f.unlink()
        return True
    except Exception as e:
        print(f"[Autostart] Ошибка отключения: {e}")
        return False


def is_enabled() -> bool:
    """Включён ли автозапуск сейчас."""
    return _startup_file().exists()

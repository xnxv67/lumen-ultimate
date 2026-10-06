"""
"""

import subprocess  # noqa
from . import shell


def _run(cmd: str) -> bool:
    try:
        shell.run(cmd, shell=True, capture_output=True, timeout=10)
        return True
    except Exception as e:
        print(f"[sysaction] {e}")
        return False


def restart(delay: int = 60):
    """Перезагрузка через N секунд."""
    _run(f"shutdown /r /t {delay}")


def shutdown(delay: int = 60):
    """Выключение через N секунд."""
    _run(f"shutdown /s /t {delay}")


def hibernate():
    """Гибернация (сон с сохранением в файл)."""
    _run("shutdown /h")


def sleep():
    """Спящий режим."""
    _run("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")


def cancel_shutdown():
    """Отменить запланированное выключение/перезагрузку."""
    _run("shutdown /a")


def lock():
    """Заблокировать ПК."""
    _run("rundll32.exe user32.dll,LockWorkStation")


def logoff():
    """Выйти из системы."""
    _run("shutdown /l")


def restart_explorer():
    """Перезапуск Проводника."""
    _run("taskkill /f /im explorer.exe")
    _run("start explorer.exe")


def clear_recycle_bin():
    """Очистить корзину."""
    _run('powershell -NoProfile -Command "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"')


def empty_temp():
    """Очистить временные файлы."""
    _run('powershell -NoProfile -Command "Remove-Item $env:TEMP\\* -Recurse -Force -ErrorAction SilentlyContinue"')

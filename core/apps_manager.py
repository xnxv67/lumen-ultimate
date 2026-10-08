"""
Управление списком программ:
- добавление / удаление
- запуск
- избранное
- история запусков
"""

import os
import subprocess
from datetime import datetime
from pathlib import Path

from PyQt6.QtWidgets import QMessageBox

from . import config
from . import shell


# СПИСОК ПРОГРАММ
def get_all() -> list[dict]:
    """Возвращает список всех программ."""
    return config.load_apps()


def get_favorites() -> list[dict]:
    """Возвращает только избранные программы."""
    return [a for a in config.load_apps() if a.get("favorite")]


def search(query: str) -> list[dict]:
    """
    Поиск программ по названию (регистр не важен).
    Пустая строка — возвращает все.
    """
    query = (query or "").strip().lower()
    apps = config.load_apps()
    if not query:
        return apps
    return [a for a in apps if query in a["name"].lower()]


# ДОБАВЛЕНИЕ / УДАЛЕНИЕ
def add_app(name: str, path: str, emoji: str = "📦") -> dict:
    """
    Добавляет программу в список.
    Возвращает добавленную запись.
    """
    apps = config.load_apps()

    new_app = {
        "name": name.strip(),
        "path": path.strip(),
        "emoji": emoji.strip() or "📦",
        "favorite": False,
    }

    apps.append(new_app)
    config.save_apps(apps)
    return new_app


def remove_app(index: int) -> bool:
    """
    Удаляет программу по индексу.
    Возвращает True если получилось.
    """
    apps = config.load_apps()
    if 0 <= index < len(apps):
        apps.pop(index)
        config.save_apps(apps)
        return True
    return False


def update_app(index: int, **kwargs) -> bool:
    """
    Обновляет поля программы по индексу.
    Например: update_app(0, name="Новое имя", favorite=True)
    """
    apps = config.load_apps()
    if 0 <= index < len(apps):
        for key, value in kwargs.items():
            apps[index][key] = value
        config.save_apps(apps)
        return True
    return False


def toggle_favorite(index: int) -> bool:
    """Переключает «избранное» и возвращает новое состояние."""
    apps = config.load_apps()
    if 0 <= index < len(apps):
        apps[index]["favorite"] = not apps[index].get("favorite", False)
        config.save_apps(apps)
        return apps[index]["favorite"]
    return False


def move_app(from_index: int, to_index: int) -> bool:
    """
    Меняет порядок программ (для drag & drop).
    """
    apps = config.load_apps()
    if not (0 <= from_index < len(apps) and 0 <= to_index < len(apps)):
        return False
    if from_index == to_index:
        return False

    app = apps.pop(from_index)
    apps.insert(to_index, app)
    config.save_apps(apps)
    return True


# ЗАПУСК ПРОГРАММЫ
def launch(index: int, args: list[str] | None = None) -> bool:
    """
    Запускает программу по индексу.
    Если args — запускает с аргументами (например, браузер с URL).

    Возвращает True если запуск успешен.
    """
    apps = config.load_apps()
    if not (0 <= index < len(apps)):
        return False

    app = apps[index]
    path = app["path"]

    try:
        if args:
            # С аргументами — через subprocess
            shell.Popen([path] + args)
        else:
            # Обычный запуск
            if path.lower().endswith((".exe", ".lnk", ".bat", ".cmd")):
                os.startfile(path)
            else:
                shell.Popen([path])

        # Пишем в историю
        _write_history(app["name"])
        return True

    except Exception as e:
        QMessageBox.critical(
            None,
            "Ошибка запуска",
            f"Не удалось запустить «{app['name']}»:\n\n{e}"
        )
        return False


def launch_path(path: str) -> bool:
    """Запускает по прямому пути (без индекса)."""
    try:
        if path.lower().endswith((".exe", ".lnk", ".bat", ".cmd")):
            os.startfile(path)
        else:
            shell.Popen([path])
        return True
    except Exception as e:
        QMessageBox.critical(None, "Ошибка", f"Не удалось запустить:\n{e}")
        return False


# ИСТОРИЯ
def _write_history(name: str):
    """Внутренний вызов — добавить в историю."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    config.add_to_history(name, timestamp)


def get_history(limit: int = 20) -> list[dict]:
    """Возвращает последние N записей истории."""
    return config.load_history()[:limit]


def clear_history():
    """Очищает историю запусков."""
    config.clear_history()


# ДИАЛОГИ (диалоговые окна)
def ask_add_app(parent=None):
    """
    Диалог «Добавить программу»:
    1. Выбор файла
    2. Ввод названия
    3. Ввод эмодзи (опционально)

    Возвращает созданную запись или None, если отменили.
    """
    from PyQt6.QtWidgets import QFileDialog, QInputDialog

    # Шаг 1 — выбрать файл
    path, _ = QFileDialog.getOpenFileName(
        parent,
        "Выбери программу",
        "C:\\",
        "Программы (*.exe *.lnk *.bat *.cmd);;Все файлы (*.*)"
    )
    if not path:
        return None

    # Шаг 2 — имя
    default_name = Path(path).stem
    name, ok = QInputDialog.getText(
        parent, "Название",
        "Как назвать в списке?",
        text=default_name
    )
    if not ok or not name.strip():
        return None

    # Шаг 3 — эмодзи
    emoji, ok2 = QInputDialog.getText(
        parent, "Иконка (эмодзи)",
        "Вставь эмодзи или оставь пустым:",
        text="📦"
    )
    if not ok2:
        emoji = "📦"

    # Добавляем
    return add_app(name, path, emoji)


def ask_remove_app(index: int, parent=None) -> bool:
    """
    Диалог «Удалить программу?»
    Возвращает True, если удалили.
    """
    apps = config.load_apps()
    if not (0 <= index < len(apps)):
        return False

    name = apps[index]["name"]
    answer = QMessageBox.question(
        parent,
        "Удалить?",
        f"Убрать «{name}» из списка?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    )

    if answer == QMessageBox.StandardButton.Yes:
        return remove_app(index)
    return False

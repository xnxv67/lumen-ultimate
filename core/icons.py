"""
Получение иконок программ.
- Для .exe — достаём настоящую иконку из файла (как в Windows)
- Если не получилось — берём системную иконку Windows

Работает через Qt (QFileIconProvider) — это надёжнее чем win32api,
и не требует установки лишних библиотек.
"""

import os
from pathlib import Path

from PyQt6.QtWidgets import QFileIconProvider
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtCore import QFileInfo, QSize


# Кэш иконок — чтобы не читать файл каждый раз
_icon_cache: dict[str, QIcon] = {}
_provider = None


def _get_provider() -> QFileIconProvider:
    """Ленивая инициализация провайдера иконок."""
    global _provider
    if _provider is None:
        _provider = QFileIconProvider()
    return _provider


def get_icon(path: str) -> QIcon:
    """
    Возвращает иконку для файла.
    Сначала ищет в кэше, потом читает настоящую иконку из файла.

    Аргументы:
        path — путь к .exe/.lnk/.bat и т.д.

    Возвращает QIcon. Если иконку получить не удалось —
    вернёт иконку файла по умолчанию от Windows.
    """
    # Нормализуем путь (единый вид)
    try:
        key = str(Path(path).resolve()).lower()
    except Exception:
        key = path.lower()

    # Из кэша?
    if key in _icon_cache:
        return _icon_cache[key]

    icon = None

    # Пробуем достать настоящую иконку
    if os.path.exists(path):
        try:
            provider = _get_provider()
            fi = QFileInfo(path)
            icon = provider.icon(fi)
        except Exception:
            icon = None

    # Не получилось — берём системную иконку Windows
    if icon is None or icon.isNull():
        try:
            provider = _get_provider()
            icon = provider.icon(QFileIconProvider.IconType.File)
        except Exception:
            icon = QIcon()

    # Сохраняем в кэш
    _icon_cache[key] = icon
    return icon


def get_pixmap(path: str, size: int = 32) -> QPixmap:
    """
    Возвращает иконку в виде QPixmap нужного размера.
    Удобно вставлять в QLabel или в качестве украшения.

    Аргументы:
        path — путь к файлу
        size — размер в пикселях (по умолчанию 32)
    """
    icon = get_icon(path)
    pixmap = icon.pixmap(QSize(size, size))
    return pixmap


def clear_cache():
    """Очищает кэш иконок. На случай если файлы переместили."""
    _icon_cache.clear()


def has_real_icon(path: str) -> bool:
    """
    Проверяет, есть ли у файла НАСТОЯЩАЯ иконка (не стандартная).
    Полезно если хочешь понять — стоит ли рисовать эмодзи вместо иконки.
    """
    if not os.path.exists(path):
        return False

    try:
        provider = _get_provider()
        real = provider.icon(QFileInfo(path))
        default = provider.icon(QFileIconProvider.IconType.File)

        # Если иконки отличаются — значит настоящая
        if real.isNull() or default.isNull():
            return False

        # Сравниваем pixmap'ы — если одинаковые, значит стандартная
        p1 = real.pixmap(QSize(32, 32)).toImage()
        p2 = default.pixmap(QSize(32, 32)).toImage()
        return p1 != p2
    except Exception:
        return False

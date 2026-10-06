"""
core/version.py
Версия Lumen ULTIMATE. Синхронизируется с тегом релиза на GitHub.

Формат: MAJOR.MINOR.PATCH (SemVer)
При релизе: обнови __version__, создай тег v{__version__} на GitHub.
"""

__version__ = "1.0.0"

# Кодовое имя релиза
__codename__ = "Ultimate"

# Полное название для UI
__title__ = "Lumen Ultimate"
__author__ = "xnxv67"
__telegram__ = "https://t.me/lumen_tgk"
__github__ = "https://github.com/xnxv67/lumen"
__slogan__ = "Меньше лагов, больше FPS"

# Разделение редакций: Free и Ultimate — два независимых приложения.
# Этот флаг только для UI (бейдж в топбаре/сайдбаре).
EDITION = "ultimate"
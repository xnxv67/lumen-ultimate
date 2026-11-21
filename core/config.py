"""
core/config.py — Lumen ULTIMATE.

⚠ Это НЕ общий код с Free. У Ultimate своя копия всего проекта,
   свои настройки и свои точки восстановления.
   Папка данных намеренно называется «данные_Ultimate», чтобы
   настройки Free и Ultimate не смешивались.
"""

import json
import sys
from pathlib import Path
from typing import Any


def _base_dir() -> Path:
    """
    Корень, от которого считаем пути.

    ⚠ В собранном .exe файлы лежат во временной папке _MEIxxxx,
       которая удаляется при закрытии. Если считать пути от неё,
       настройки, логи и точки восстановления исчезают при выходе.

    Поэтому в собранной версии берём папку рядом с .exe.
    В исходниках — папку проекта, как раньше.
    """
    if getattr(sys, "frozen", False):
        # PyInstaller: executable лежит в sys.executable
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = _base_dir()
DATA_DIR = BASE_DIR / "данные_Ultimate"

APPS_FILE     = DATA_DIR / "apps.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
NOTES_FILE    = DATA_DIR / "notes.json"
HISTORY_FILE  = DATA_DIR / "history.json"


DEFAULT_SETTINGS = {
    "hotkey": "ctrl+alt+l",
    "autostart": False,
    "minimize_to_tray": True,
    "close_to_tray": True,
    "window_width": 1000,
    "window_height": 640,
    "theme": "dark",
    "compact_mode": True,
    "star_background": False,
    "sounds": False,
    # ⚠ Отсюда убраны city, show_weather и show_currency.
    # Модули core/weather.py и core/currency.py нигде не
    # вызывались — поиск по всему проекту давал только сами эти
    # файлы и эти три строки. То есть переключателей в интерфейсе
    # не было: настройку нельзя было включить, а код не работал.
    # Модули удалены.
    #
    # show_system оставлен: он читается в ui/main_window.py.
    "show_system": True,
    # ============================================================
    # ЭТАП 3: что бэкапить и что показывать
    # ============================================================
    # ⚠ Восстановление точки Windows и дамп BIOS выключены по
    # умолчанию: первое Windows делает не чаще раза в сутки и это
    # долго, второе зависит от наличия SCEWIN и модели платы.
    # Остальные снимки дешёвые, поэтому включены.
    "backup_windows_restore": False,
    "backup_updates": True,
    "backup_drivers": True,
    "backup_processes": True,
    "backup_memory": True,
    "backup_services": True,
    "backup_autostart": True,
    "backup_bios": False,
    # Продвинутые разделы. «Инструменты» скрываются из боковой
    # панели, но вкладки остаются в стеке — индексы не съезжают.
    # По умолчанию включено: иначе у существующих пользователей
    # пропали бы четыре раздела, которыми они пользуются.
    "advanced_mode": True,
    # Интерфейс
    "low_end_ui": False,
    "show_hardware_home": True,
    "skip_intro": False,
    # Lumen
    "discord_rpc": True,
    "auto_update": True,
    "send_errors": False,
    "pin_hash": "",
}


def _ensure_data_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def _save_json(path: Path, data: Any):
    _ensure_data_dir()
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def load_apps() -> list:
    apps = _load_json(APPS_FILE, [])
    for a in apps:
        a.setdefault("favorite", False)
        a.setdefault("emoji", "📦")
    return apps


def save_apps(apps: list):
    _save_json(APPS_FILE, apps)


def load_settings() -> dict:
    saved = _load_json(SETTINGS_FILE, {})
    settings = DEFAULT_SETTINGS.copy()
    settings.update(saved)
    return settings


def save_settings(settings: dict):
    _save_json(SETTINGS_FILE, settings)


def get_setting(key: str, default=None):
    return load_settings().get(key, default)


def set_setting(key: str, value):
    s = load_settings()
    s[key] = value
    save_settings(s)


def load_notes() -> list:
    return _load_json(NOTES_FILE, [])


def save_notes(notes: list):
    _save_json(NOTES_FILE, notes)


def load_history() -> list:
    return _load_json(HISTORY_FILE, [])


def add_to_history(name: str, timestamp: str):
    history = load_history()
    history.insert(0, {"name": name, "time": timestamp})
    history = history[:100]
    _save_json(HISTORY_FILE, history)


def save_history(history: list):
    _save_json(HISTORY_FILE, history)


def clear_history():
    _save_json(HISTORY_FILE, [])


def init():
    _ensure_data_dir()
    if not SETTINGS_FILE.exists():
        save_settings(DEFAULT_SETTINGS)

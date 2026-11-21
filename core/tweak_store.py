"""
core/tweak_store.py
Память о том, что именно изменил каждый твик.

⚠ Зачем отдельный файл. Бэкап снимает состояние системы целиком,
но он не помнит, какой твик что поменял. Для реестра этого хватает:
снимок знает прежнее значение каждого ключа. А для служб,
задач планировщика, автозагрузки и команд PowerShell — нет:
там «вернуть как было» нельзя вывести из одного лишь id.

Поэтому перед применением движок кладёт сюда точные прежние
значения, а откат берёт их отсюда. Файл небольшой, обычный JSON.
Он НЕ заменяет бэкап: бэкап — это общая точка восстановления,
а здесь — точечная память конкретного твика.
"""

import json
from datetime import datetime

from . import config


STORE_FILE = config.DATA_DIR / "tweak_state.json"


def _load() -> dict:
    try:
        return json.loads(STORE_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def _save(data: dict) -> None:
    try:
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        STORE_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8")
    except OSError as e:
        print(f"[tweak_store] save: {e}")


def remember(tweak_id: str, data: dict) -> None:
    """Запомнить прежнее состояние перед изменением."""
    store = _load()
    data = dict(data)
    data["at"] = datetime.now().isoformat(timespec="seconds")
    store[tweak_id] = data
    _save(store)


def recall(tweak_id: str) -> dict:
    """Что было до применения. Пустой dict — памяти нет."""
    return dict(_load().get(tweak_id) or {})


def forget(tweak_id: str) -> None:
    store = _load()
    if store.pop(tweak_id, None) is not None:
        _save(store)


def is_applied(tweak_id: str) -> bool:
    """
    Применён ли твик по памяти движка.

    ⚠ None здесь нет намеренно: для командных твиков это
    единственный источник состояния, и «нет записи» значит
    «движок его не применял», а не «точно выключен».
    """
    return bool(recall(tweak_id).get("applied"))


def list_applied() -> list:
    return sorted(t for t, v in _load().items() if v.get("applied"))


def clear() -> None:
    _save({})

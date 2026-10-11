"""
core/winver.py
Определение версии Windows.

⚠ Зачем отдельный модуль. На машине пользователя реестр отдаёт
ProductName = «Windows 10 Pro», а CurrentBuild = 28000. Это
Windows 11. Поле ProductName в реестре не обновляли с времён
Windows 10 — на Windows 11 оно так и осталось «Windows 10 Pro»,
чтобы старые программы не ломались.

Поэтому определять версию по ProductName нельзя: на любой
Windows 11 скажут «Windows 10». Единственный надёжный признак —
номер сборки:

    22000 и выше — Windows 11
    19045 и выше — Windows 10 (22H2), последняя десятка
    ниже 19045   — Windows 10 постарше

Польза для твиков: часть настроек, которые работают на десятке,
на одиннадцатой бесполезны — их механизм изменили или отключили.
И наоборот. Определять версию надо честно, иначе приложение
обещает то, что на этой системе не сработает.
"""

from __future__ import annotations

import os
import platform

# Границы сборок
WIN11_MIN_BUILD = 22000
WIN10_22H2_BUILD = 19045

_cache: dict | None = None


def get_info(refresh: bool = False) -> dict:
    """
    Информация о версии Windows.

    Возвращает:
        build       — номер сборки (например 28000)
        ubr         — номер обновления (например 2704)
        major       — 10 или 11
        name        — «Windows 11 Pro» или «Windows 10 Pro»
        display     — версия из реестра, например 26H1
        is_win11    — True для Windows 11
        is_win10    — True для Windows 10
        source      — откуда взяли версию, для диагностики
    """
    global _cache
    if _cache is not None and not refresh:
        return _cache

    info = {
        "build": 0,
        "ubr": 0,
        "major": 0,
        "name": "Windows",
        "display": "",
        "is_win11": False,
        "is_win10": False,
        "source": "",
    }

    # --- сборка ---
    build = 0
    ubr = 0

    try:
        v = platform.version()
        parts = str(v).split(".")
        build = int(parts[2]) if len(parts) > 2 else 0
        ubr = int(parts[3]) if len(parts) > 3 else 0
        if build:
            info["source"] = "platform"
    except Exception:
        pass

    # --- из реестра: DisplayVersion и уточнение сборки ---
    display = ""
    edition = ""
    try:
        from . import reg
        base = r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion"
        d = reg.get_value(base, "DisplayVersion", "")
        if d:
            display = str(d)
        b = reg.get_value(base, "CurrentBuild", "")
        if b:
            try:
                rb = int(str(b))
                # platform иногда отдаёт старее — реестр точнее
                if rb > build:
                    build = rb
                if not info["source"]:
                    info["source"] = "registry"
            except ValueError:
                pass
        u = reg.get_value(base, "UBR", "")
        if u:
            try:
                ubr = int(str(u))
            except ValueError:
                pass
        # ⚠ EditionName, а НЕ ProductName. ProductName на
        # Windows 11 всё ещё говорит «Windows 10 Pro».
        e = reg.get_value(base, "EditionName", "") or \
            reg.get_value(base, "EditionID", "")
        if e:
            edition = str(e)
    except Exception:
        pass

    info["build"] = build
    info["ubr"] = ubr
    info["display"] = display

    # --- главное: 10 или 11 по сборке, а не по имени ---
    if build >= WIN11_MIN_BUILD:
        info["major"] = 11
        info["is_win11"] = True
        info["name"] = f"Windows 11 {edition}".strip()
    elif build >= 1900:
        info["major"] = 10
        info["is_win10"] = True
        info["name"] = f"Windows 10 {edition}".strip()
    else:
        info["major"] = 0
        info["name"] = edition or "Windows"

    _cache = info
    return info


def is_win11() -> bool:
    return get_info()["is_win11"]


def is_win10() -> bool:
    return get_info()["is_win10"]


def short() -> str:
    """«Windows 11» или «Windows 10» — для показа в интерфейсе."""
    i = get_info()
    if i["is_win11"]:
        return "Windows 11"
    if i["is_win10"]:
        return "Windows 10"
    return "Windows"


def describe() -> str:
    """Полное описание версии — для логов и отчётов."""
    i = get_info()
    parts = [i["name"]]
    if i["display"]:
        parts.append(i["display"])
    if i["build"]:
        s = f"сборка {i['build']}"
        if i["ubr"]:
            s += f".{i['ubr']}"
        parts.append(s)
    return ", ".join(parts)
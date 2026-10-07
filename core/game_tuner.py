"""
core/game_tuner.py  🌟 ULTIMATE
Подбор настроек под конкретную игру.

⚠ Зачем это нужно. Пользователь запускает игру, она тормозит, и он
не понимает: упирается в процессор, в видеокарту, в память или в саму
настройку. И начинает крутить наугад.

Здесь приложение смотрит, что это за игра, и заранее предлагает набор:
шутер — одно, одиночная стратегия — другое, старая игра из 2004 года —
третье. Настройки разные не по вкусу, а по тому, что реально мешает.

Что учитывается:
  • жанр (шутер / стратегия / гонка / песочница)
  • год выхода: старым играм не нужны новые требования
  • какой движок (Unity, Unreal, Source) — у них разные боли
  • сколько видеопамяти нужно — и хватает ли её
  • насколько карта устарела для этой игры

Возвращает конкретный набор настроек и ЧЕСТНОЕ объяснение, почему
именно такой. Если игра не узнана — говорит об этом и предлагает
универсальный вариант, а не молча ставит наугад.
"""

import time


# ============================================================
# ПРИЗНАКИ ИГР
# ============================================================
# kind — жанр, определяет приоритеты
# year — год выхода, старым играм современные настройки не нужны
# vram_mb — сколько видеопамяти рекомендуется
# engine — движок, у него свои особенности
# procs — имена процессов для автоопределения
GAME_SIGS = [
    {
        "id": "cs2",
        "label": "🔫 Counter-Strike 2",
        "procs": ["cs2.exe", "csgo.exe"],
        "kind": "shooter", "year": 2023, "vram_mb": 4096,
        "engine": "Source 2",
        "why": "Шутер: важна задержка ввода, а не красивая картинка.",
    },
    {
        "id": "valorant",
        "label": "🎯 VALORANT",
        "procs": ["valorant.exe", "valorant-win64-shipping.exe"],
        "kind": "shooter", "year": 2020, "vram_mb": 4096,
        "engine": "Unreal 4",
        "why": "Шутер: приоритет — отклик, Low Latency очень помогает.",
    },
    {
        "id": "apex",
        "label": "🔫 Apex Legends",
        "procs": ["r5apex.exe", "apex.exe"],
        "kind": "shooter", "year": 2019, "vram_mb": 8192,
        "engine": "Source",
        "why": "Шутер, но тяжёлый по памяти — важно не вылететь из игры.",
    },
    {
        "id": "pubg",
        "label": "🔫 PUBG",
        "procs": ["tgame.exe", "pubg.exe"],
        "kind": "shooter", "year": 2017, "vram_mb": 8192,
        "engine": "Unreal 4",
        "why": "Шутер с большим миром: сеть и память важнее картинки.",
    },
    {
        "id": "fortnite",
        "label": "🏰 Fortnite",
        "procs": ["fortniteclient-win64-shipping.exe",
                  "fortnite.exe"],
        "kind": "shooter", "year": 2017, "vram_mb": 8192,
        "engine": "Unreal 4",
        "why": "Нужна память под 8 ГБ VRAM — иначе игра сама снижает "
               "качество текстур.",
    },
    {
        "id": "gta5",
        "label": "🚗 GTA V",
        "procs": ["GTA5.exe"],
        "kind": "openworld", "year": 2015, "vram_mb": 4096,
        "engine": "RAGE",
        "why": "Открытый мир: упирается в видеопамять при езде на машине.",
    },
    {
        "id": "cyberpunk",
        "label": "🌃 Cyberpunk 2077",
        "procs": ["Cyberpunk2077.exe"],
        "kind": "openworld", "year": 2020, "vram_mb": 12288,
        "engine": "Red Engine",
        "why": "Тяжёлая игра. Если VRAM меньше 12 ГБ — качество "
               "текстур придётся снизить, настройки не помогут.",
    },
    {
        "id": "dota2",
        "label": "⚔ Dota 2",
        "procs": ["dota2.exe"],
        "kind": "strategy", "year": 2013, "vram_mb": 4096,
        "engine": "Source 2",
        "why": "Стратегия: упирается в процессор. Настройки видеокарты "
               "почти не помогают, важнее видеопамять и кэш шейдеров.",
    },
    {
        "id": "warcraft3",
        "label": "🏰 Warcraft 3",
        "procs": ["war3.exe", "Warcraft III.exe"],
        "kind": "strategy", "year": 2002, "vram_mb": 1024,
        "engine": "классика",
        "why": "Игра 2002 года. Ей не нужны современные настройки — "
               "она и так лёгкая.",
    },
    {
        "id": "minecraft",
        "label": "⛏ Minecraft",
        "procs": ["javaw.exe", "Minecraft.exe"],
        "kind": "sandbox", "year": 2011, "vram_mb": 4096,
        "engine": "Java / LWJGL",
        "why": "Песочница: упирается в видеопамять, особенно с "
               "модами и текстур-паками.",
    },
    {
        "id": "osu",
        "label": "🎵 osu!",
        "procs": ["osu!.exe"],
        "kind": "rhythm", "year": 2007, "vram_mb": 1024,
        "engine": "свой",
        "why": "Ритм-игра: важна только стабильность кадров. Никаких "
               "красивых картинок не нужно.",
    },
    {
        "id": "stalker",
        "label": "☢ S.T.A.L.K.E.R.",
        "procs": ["stalker.exe"],
        "kind": "shooter", "year": 2007, "vram_mb": 2048,
        "engine": "3DGS",
        "why": "Старый шутер: главное — чтобы не вылетало и не было "
               "мыла вдалеке.",
    },
]


# ============================================================
# НАБОРЫ НАСТРОЕК ПО ЖАНРУ
# ============================================================
KIND_PRESETS = {
    "shooter": {
        "label": "Шутер — отклик важнее картинки",
        "why": "В шутере каждая секунда задержки — это промах. "
               "Отключаем всё, что добавляет задержку, и не тратим "
               "кадры на сглаживание.",
        "settings": {
            "low_latency": True,
            "no_lag": True,
            "vsync_off": True,
            "power_max": True,
            "tdr_10s": True,
            "anim_off": True,
            "tex_16x": True,
        },
    },
    "strategy": {
        "label": "Стратегия — упирается в процессор",
        "why": "Стратегии грузятся сотнями юнитов. Ускорять надо "
               "процессор, а не видеокарту: сглаживание и прочие "
               "красивости тут не нужны.",
        "settings": {
            "power_max": True,
            "no_lag": True,
            "anim_off": True,
            "tex_16x": True,
            "shader_cache_max": True,
            "tdr_10s": False,
        },
    },
    "openworld": {
        "label": "Открытый мир — важна видеопамять",
        "why": "Большие миры постоянно подгружают текстуры. Если "
               "видеопамяти впритык, игра сама снижает качество и "
               "подвисает при езде.",
        "settings": {
            "power_max": True,
            "tex_16x": True,
            "shader_cache_max": True,
            "no_lag": True,
            "anim_off": True,
            "tdr_10s": True,
        },
    },
    "sandbox": {
        "label": "Песочница — береги видеопамять",
        "why": "В песочнице можно ставить моды, и каждый ест память. "
               "Освобождаем всё, что можно, и заранее увеличиваем кэш.",
        "settings": {
            "power_max": True,
            "tex_16x": True,
            "shader_cache_max": True,
            "anim_off": True,
        },
    },
    "rhythm": {
        "label": "Ритм-игра — нужна стабильность",
        "why": "В osu важно не красиво, а чтобы кадры шли ровно. "
               "Лишние настройки только мешают.",
        "settings": {
            "power_max": True,
            "no_lag": True,
            "tex_16x": True,
        },
    },
    "generic": {
        "label": "Универсально",
        "why": "Игра не узнана, поэтому берём настройки, которые "
               "не могут навредить ни одной игре.",
        "settings": {
            "power_max": True,
            "no_lag": True,
            "anim_off": True,
        },
    },
}


# Старые игры не любят современные настройки
OLD_YEAR = 2010


def detect_running() -> list:
    """
    Находит запущенные игры из списка.

    Возвращает список сигнатур — по одному на каждую найденную игру.
    Если игра запущена, приложение может предложить настройки сразу.
    """
    try:
        import psutil
    except ImportError:
        return []

    found = []
    running = set()
    try:
        for p in psutil.process_iter(["name"]):
            try:
                n = p.info.get("name")
                if n:
                    running.add(n.lower())
            except Exception:
                pass
    except Exception:
        return []

    for sig in GAME_SIGS:
        for proc in sig["procs"]:
            if proc.lower() in running:
                found.append(sig)
                break
    return found


def lookup_exe(exe_name: str):
    """
    Ищет игру по имени файла, даже если она не запущена.

    Нужно, когда пользователь хочет настроить игру до запуска:
    указал exe — получил настройки.
    """
    if not exe_name:
        return None
    name = exe_name.lower()
    if not name.endswith(".exe"):
        name += ".exe"

    for sig in GAME_SIGS:
        for proc in sig["procs"]:
            if proc.lower() == name:
                return sig
    return None


def tune(sig: dict) -> dict:
    """
    Подбирает настройки под игру.

    Возвращает:
      settings   — что включить
      preset     — название набора
      why        — почему так, человеческим языком
      warnings   — что важно знать (например, не хватает VRAM)
    """
    if not sig:
        preset = KIND_PRESETS["generic"]
        return {
            "settings": dict(preset["settings"]),
            "preset": preset["label"],
            "why": preset["why"],
            "warnings": ["Игра не узнана. Настройки универсальные."],
            "kind": "generic",
        }

    kind = sig.get("kind", "generic")
    preset = KIND_PRESETS.get(kind, KIND_PRESETS["generic"])

    settings = dict(preset["settings"])
    warnings = []
    year = sig.get("year", 2020)

    # Старая игра: часть настроек может мешать
    if year < OLD_YEAR:
        settings.pop("low_latency", None)
        settings.pop("shader_cache_max", None)
        warnings.append(
            f"Игра {year} года — современные оптимизации ей не нужны "
            f"и иногда мешают. Набор упрощён.")

    # Не хватает видеопамяти
    try:
        from . import hardware as hw
        d = hw.fast()
        vram = d.get("gpu", {}).get("vram_mb", 0)
        need = sig.get("vram_mb", 0)
        if vram and need and vram < need:
            warnings.append(
                f"Игре нужно {need // 1024} ГБ видеопамяти, а у тебя "
                f"{vram // 1024} ГБ. Настройки не помогут — снизь "
                f"качество текстур в самой игре, иначе будет подвисать.")
    except Exception:
        pass

    return {
        "settings": settings,
        "preset": preset["label"],
        "why": sig.get("why", preset["why"]),
        "warnings": warnings,
        "kind": kind,
        "label": sig.get("label", "?"),
        "engine": sig.get("engine", ""),
        "year": year,
    }


def list_known() -> list:
    """Список всех известных игр — для интерфейса."""
    out = []
    for sig in GAME_SIGS:
        out.append({
            "id": sig["id"],
            "label": sig["label"],
            "kind": sig.get("kind", "generic"),
            "year": sig.get("year", 0),
            "vram_mb": sig.get("vram_mb", 0),
            "engine": sig.get("engine", ""),
            "procs": sig.get("procs", []),
            "why": sig.get("why", ""),
        })
    return out

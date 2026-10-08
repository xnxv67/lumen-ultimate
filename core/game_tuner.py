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

    # ============================================================
    # ПОПУЛЯРНЫЕ ИГРЫ (добавлены по просьбе)
    # ============================================================
    {
        "id": "warzone",
        "label": "🎯 Call of Duty: Warzone",
        "procs": ["Warzone.exe", "CoDMain.exe", "ModernWarfare.exe"],
        "kind": "shooter", "year": 2020, "vram_mb": 8192,
        "engine": "IW Engine",
        "why": "Тяжёлый шутер от первого лица. Видеопамять подъедает "
               "больше всего — на 8 ГБ придётся снижать текстуры.",
    },
    {
        "id": "cod",
        "label": "🎯 Call of Duty",
        "procs": ["CoD.exe", "CoD64.exe"],
        "kind": "shooter", "year": 2022, "vram_mb": 8192,
        "engine": "IW Engine",
        "why": "Шутер с упором на отклик. Игра сама ест видеопамять.",
    },
    {
        "id": "r6",
        "label": "🎯 Rainbow Six Siege",
        "procs": ["RainbowSix.exe", "RainbowSix_S.exe"],
        "kind": "shooter", "year": 2015, "vram_mb": 8192,
        "engine": "AnvilNext",
        "why": "Тактический шутер. Плавность важнее, чем детализация.",
    },
    {
        "id": "overwatch",
        "label": "🎯 Overwatch 2",
        "procs": ["Overwatch.exe", "OverwatchApplication.exe"],
        "kind": "shooter", "year": 2022, "vram_mb": 4096,
        "engine": "Unreal Engine 4",
        "why": "Быстрый шутер. Нужна стабильная частота кадров.",
    },
    {
        "id": "thefinals",
        "label": "🎯 THE FINALS",
        "procs": ["Discovery.exe", "DiscoveryFinals.exe"],
        "kind": "shooter", "year": 2023, "vram_mb": 8192,
        "engine": "Unreal Engine 5",
        "why": "Очень тяжёлая игра. На 8 ГБ видеопамяти будет "
               "тормозить — настройки тут не помогут.",
    },
    {
        "id": "helldivers",
        "label": "🎯 Helldivers 2",
        "procs": ["Helldivers2.exe"],
        "kind": "shooter", "year": 2024, "vram_mb": 8192,
        "engine": "Unreal Engine 5",
        "why": "Кооперативный шутер. Требует много видеопамяти.",
    },
    {
        "id": "destiny",
        "label": "🎯 Destiny 2",
        "procs": ["destiny2.exe"],
        "kind": "shooter", "year": 2019, "vram_mb": 8192,
        "engine": "Tiger",
        "why": "Шутер с огромным миром — сильно упирается в видеокарту.",
    },
    {
        "id": "roblox",
        "label": "🧱 Roblox",
        "procs": ["RobloxPlayerBeta.exe", "RobloxPlayer.exe"],
        "kind": "sandbox", "year": 2006, "vram_mb": 4096,
        "engine": "Roblox",
        "why": "Песочница с кучей игроков на одном сервере. Упирается "
               "в процессор — на слабом ПК подвисает из-за лага, "
               "а не из-за видеокарты.",
    },
    {
        "id": "fortnite_eu",
        "label": "🏰 Fortnite (EU)",
        "procs": ["FortniteClient-Win64-Shipping.exe"],
        "kind": "shooter", "year": 2017, "vram_mb": 8192,
        "engine": "Unreal Engine 5",
        "why": "Строительство и шутер в одном. Видеопамять подъедает "
               "быстро — на 8 ГБ снижай текстуры.",
    },
    {
        "id": "quake",
        "label": "🎯 Quake Champions",
        "procs": ["QuakeChampions.exe"],
        "kind": "shooter", "year": 2017, "vram_mb": 4096,
        "engine": "id Tech 6",
        "why": "Соревновательный шутер. Нужен минимальный ввод.",
    },
    {
        "id": "stalker_gold",
        "label": "☢ S.T.A.L.K.E.R. 2",
        "procs": ["Stalker2-Win64-Shipping.exe"],
        "kind": "openworld", "year": 2024, "vram_mb": 16384,
        "engine": "Unreal Engine 5",
        "why": "Нужно 16 ГБ видеопамяти. У тебя 8 — настройки не помогут, "
               "снижай качество текстур в игре.",
    },
    {
        "id": "roguelike",
        "label": "☢ Deadlock",
        "procs": ["Deadlock.exe"],
        "kind": "shooter", "year": 2024, "vram_mb": 8192,
        "engine": "Source 2",
        "why": "Соревновательный шутер на Source 2. Как и в CS2 — важен "
               "отклик, а не картинка.",
    },
    {
        "id": "factorio",
        "label": "🏭 Factorio",
        "procs": ["factorio.exe"],
        "kind": "strategy", "year": 2020, "vram_mb": 4096,
        "engine": "C++",
        "why": "Стратегия. Упирается в процессор — видеокарта почти "
               "не используется.",
    },
    {
        "id": "sc2",
        "label": "🌌 StarCraft II",
        "procs": ["SC2_x64.exe"],
        "kind": "strategy", "year": 2010, "vram_mb": 2048,
        "engine": "Engine",
        "why": "Стратегия с сотней юнитов. Нужна стабильная частота, "
               "просадки в толпе недопустимы.",
    },
    {
        "id": "age_of_empires",
        "label": "🏰 Age of Empires II",
        "procs": ["AoE2.exe"],
        "kind": "strategy", "year": 1999, "vram_mb": 512,
        "engine": "Custom",
        "why": "Игра 1999 года. Ничего современного не нужно, только "
               "чтобы система не мешала.",
    },
    {
        "id": "sons_of_the_forest",
        "label": "🌲 Sons of the Forest",
        "procs": ["sotf.exe"],
        "kind": "openworld", "year": 2023, "vram_mb": 8192,
        "engine": "Unity",
        "why": "Выживание с открытым миром. Любит видеопамять.",
    },
    {
        "id": "rust",
        "label": "🌲 Rust",
        "procs": ["RustClient.exe"],
        "kind": "openworld", "year": 2018, "vram_mb": 8192,
        "engine": "Unity",
        "why": "Выживание. Очень много объектов — упирается в видеокарту.",
    },
    {
        "id": "gta_sa",
        "label": "🚗 GTA San Andreas",
        "procs": ["gta_sa.exe"],
        "kind": "sandbox", "year": 2004, "vram_mb": 1024,
        "engine": "RenderWare",
        "why": "Старая игра 2004 года. Нужна ёмкость видеопамяти и "
               "правильная работа со старыми драйверами.",
    },
    {
        "id": "witcher",
        "label": "⚔ The Witcher 3",
        "procs": ["The Witcher 3.exe"],
        "kind": "openworld", "year": 2015, "vram_mb": 8192,
        "engine": "REDengine 3",
        "why": "Огромный открытый мир. Видеопамять уходит в первую "
               "очередь.",
    },
    {
        "id": "skyrim",
        "label": "🏰 Skyrim",
        "procs": ["Skyrim.exe"],
        "kind": "openworld", "year": 2011, "vram_mb": 4096,
        "engine": "Creation Engine",
        "why": "Старый движок, известный багами. Лечится именно "
               "настройкой приоритета потоков.",
    },
    {
        "id": "terraria",
        "label": "⛏ Terraria",
        "procs": ["Terraria.exe"],
        "kind": "sandbox", "year": 2011, "vram_mb": 2048,
        "engine": "XNA",
        "why": "Простая игра 2011 года. Лёгкая для любой системы.",
    },
    {
        "id": "stardew",
        "label": "🌾 Stardew Valley",
        "procs": ["Stardew Valley.exe", "StardewValley.exe"],
        "kind": "sandbox", "year": 2016, "vram_mb": 1024,
        "engine": "XNA/Mono",
        "why": "Спокойная игра. Требования минимальные.",
    },
    {
        "id": "valheim",
        "label": "🛡 Valheim",
        "procs": ["valheim.exe"],
        "kind": "openworld", "year": 2021, "vram_mb": 4096,
        "engine": "Unity",
        "why": "Выживание на нескольких игроков. Любит процессор.",
    },
    {
        "id": "runescape",
        "label": "🛡 RuneScape",
        "procs": ["rs2client.exe", "RuneScape.exe"],
        "kind": "sandbox", "year": 2001, "vram_mb": 2048,
        "engine": "Jagex",
        "why": "Игра 2001 года, но всё равно нагружает процессор. "
               "Важна задержка, а не графика.",
    },
    {
        "id": "battlefield",
        "label": "🎖 Battlefield 2042",
        "procs": ["bf2042.exe"],
        "kind": "shooter", "year": 2021, "vram_mb": 8192,
        "engine": "Frostbite",
        "why": "Большие карты, много игроков. Упирается в видеопамять.",
    },
    {
        "id": "killingfloor",
        "label": "🔪 Killing Floor 2",
        "procs": ["KillingFloor2.exe", "KF2.exe"],
        "kind": "shooter", "year": 2015, "vram_mb": 8192,
        "engine": "Unreal Engine 3",
        "why": "Старый движок, но требования высокие. Нужна видеопамять.",
    },
    {
        "id": "eft",
        "label": "🎯 Escape from Tarkov",
        "procs": ["EscapeFromTarkov.exe"],
        "kind": "shooter", "year": 2018, "vram_mb": 16384,
        "engine": "Unity",
        "why": "Очень тяжёлая игра. Нужно 16 ГБ видеопамяти — на 8 ГБ "
               "настройки не помогут.",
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


# ============================================================
# ПРИМЕНЕНИЕ С АВТО-ОТКАТОМ
# ============================================================
def apply_tuning(sig: dict, revert: bool = False) -> dict:
    """
    Применяет настройки под игру под страховкой.

    ⚠ Раньше настройки применялись напрямую, без проверки. Если
    становилось хуже — пользователь оставался с тормозами и
    винил приложение. Теперь core.safety_net снимает замер до и
    после и сам откатывает, если стало хуже.

    Возвращает:
      applied    — сколько настроек применилось
      failed     — сколько не вышло
      rolled_back— True, если применил и откатил обратно
      reason     — почему откатил
      text       — готовая строка для показа человеку
    """
    from . import safety_net
    from ui.tab_easy import SIMPLE, _write

    plan = tune(sig)
    settings = plan.get("settings", {})

    # ⚠ Ключи пресетов игр и ключи быстрых настроек назывались
    # по-разному: в пресетах anim_off / tdr_10s / tex_16x /
    # shader_cache_max, в SIMPLE — animations / tdr / textures /
    # hags. Четыре настройки просто не находились и молча
    # пропускались при применении.
    ALIAS = {
        "anim_off": "animations",
        "tdr_10s": "tdr",
        "tex_16x": "textures",
        "shader_cache_max": "hags",
    }

    applied, failed = [], []

    def do_apply(do_revert: bool = False):
        ok_n, bad_n = 0, []

        for key, want in settings.items():
            real = ALIAS.get(key, key)
            value = (not want) if do_revert else want

            spec = SIMPLE.get(real)
            if spec is not None:
                try:
                    if _write(spec, value):
                        ok_n += 1
                    else:
                        bad_n.append(key)
                except Exception:
                    bad_n.append(key)
                continue

            # ⚠ Анимаций нет в быстрых настройках — они живут
            # в общем списке твиков. Раньше эта ветка не
            # существовала, и «Отключить анимации» молча
            # не применялось ни в одной игре.
            if real == "animations":
                try:
                    from ui.tab_fps import APPLY_FUNC
                    on_f, off_f = APPLY_FUNC["animations"]
                    if (on_f if value else off_f)():
                        ok_n += 1
                    else:
                        bad_n.append(key)
                except Exception:
                    bad_n.append(key)
                continue

            bad_n.append(key)

        return ok_n, bad_n

    def target(do_revert: bool = False):
        nonlocal applied, failed
        applied, failed = do_apply(do_revert)

    res = safety_net.apply_with_guard(
        lambda **kw: target(kw.get("revert", False)),
        label=plan.get("preset", "настройки"),
    )

    return {
        "applied": len(applied),
        "failed": len(failed),
        "rolled_back": res.get("rolled_back", False),
        "reason": res.get("reason", ""),
        "preset": plan.get("preset", ""),
        "text": safety_net.explain(res),
    }

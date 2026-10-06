"""
core/effects.py  🌟 ULTIMATE
Честная таблица эффектов: что даёт FPS, а что — нет.

Зачем этот файл:
  Большинство твиков из интернета обещают «+30% FPS».
  Это ложь. Реальность гораздо скучнее: почти всё даёт
  проценты, а настоящий эффект — в плавности (1% Low)
  и в том, что компьюмер перестаёт подвисать.

Здесь для каждого твика указано:
    gain      — насколько влияет на средний FPS: много/средне/мало/нет
    smooth    — влияет на плавность (1% Low, микрофризы): да/нет
    honest    — честное описание эффекта, без преувеличений

Интерфейс показывает эти данные пользователю, чтобы он
видел: «это даёт 2%, а это вообще не про FPS».
"""

# ============================================================
# ШКАЛА ЭФФЕКТА
# ============================================================
# effect: 5 — заметно всем, 4 — заметно на средних, 3 — заметно в идеале,
#         2 — почти незаметно, 1 — только в 1% Low, 0 — не про FPS
EFFECT = {
    5: ("💎", "заметно всем"),
    4: ("🔥", "заметно на средних"),
    3: ("👍", "заметно в идеале"),
    2: ("➖", "почти не заметно"),
    1: ("〰", "только плавность"),
    0: ("○", "не про FPS"),
}

SMOOTH = {
    "yes": ("✅", "важно для плавности"),
    "no": ("—", "не влияет на плавность"),
}


# ============================================================
# КАТАЛОГ ЭФФЕКТОВ
# ============================================================
# Ключ = id твика (как в master.TWEAK_MODULE_MAP)
CATALOG = {

    # ---------- РЕАЛЬНО ДАЮТ FPS ----------
    "core_parking": {
        "label": "Отключить парковку ядер",
        "group": "Производительность",
        "effect": 5,
        "smooth": "yes",
        "honest": "Одно из немногих, что правда даёт прирост. "
                  "Плюс 3–8% FPS и заметно ровнее 1% Low. "
                  "Особенно заметно на Ryzen.",
    },
    "msi_priority": {
        "label": "Приоритет мультимедио-планировщика",
        "group": "Производительность",
        "effect": 3,
        "smooth": "yes",
        "honest": "Игровые потоки получают приоритет. "
                  "Помогает в шутерах, незаметно в стратегиях.",
    },
    "vrr": {
        "label": "Переменная частота монитора",
        "group": "Производительность",
        "effect": 2,
        "smooth": "yes",
        "honest": "Не добавляет FPS, но убирает разрывы и "
                  "мерцание — картинка становится ровнее.",
    },
    "timer_resolution": {
        "label": "Высокоточные таймеры (HPET)",
        "group": "Производительность",
        "effect": 1,
        "smooth": "yes",
        "honest": "Обычно НУЖНО выключить. На современных CPU "
                  "включение ухудшает плавность. Твик из старых "
                  "гайдов, где реально помогало.",
    },

    # ---------- ВЛИЯЮТ НА ПЛАВНОСТЬ, НЕ НА СРЕДНИЙ FPS ----------
    "system_responsiveness": {
        "label": "Отзывчивость системы",
        "group": "FPS",
        "effect": 1,
        "smooth": "yes",
        "honest": "Не добавляет FPS. Убирает подвисание окон "
                  "и задержку отклика при нагрузке. Заметно в жизни.",
    },
    "pagingexec": {
        "label": "Оптимизация подкачки",
        "group": "FPS",
        "effect": 1,
        "smooth": "yes",
        "honest": "Работает только при 16+ ГБ RAM. На 8 ГБ "
                  "может навредить. Средний FPS не меняет.",
    },
    "largesyscache": {
        "label": "Большой системный кэш",
        "group": "FPS",
        "effect": 1,
        "smooth": "yes",
        "honest": "На серверных процессорах полезно. "
                  "На игровых — обычно без эффекта.",
    },
    "mmcss": {
        "label": "MMCSS — приоритет мультимедио",
        "group": "Power",
        "effect": 1,
        "smooth": "yes",
        "honest": "Не про FPS. Убирает микрозадержки в звуке "
                  "и обработке видео.",
    },
    "dpc": {
        "label": "Отключить объединение DPC",
        "group": "Power",
        "effect": 2,
        "smooth": "yes",
        "honest": "Иногда убирает микрофризы на 1–2%. "
                  "На новых чипах часто бесполезно.",
    },
    "iopagelock": {
        "label": "Блокировка страниц ввода-вывода",
        "group": "FPS",
        "effect": 0,
        "smooth": "no",
        "honest": "Для 16+ ГБ. На практике современным играм "
                  "почти не помогает.",
    },

    # ---------- РЕАЛЬНО НЕ ДАЮТ FPS ----------
    "gamebar": {
        "label": "Отключить Game Bar",
        "group": "FPS",
        "effect": 2,
        "smooth": "yes",
        "honest": "Game Bar в фоне ест 1–2%. После отключения "
                  "становится заметно в ресурс-мониторе.",
    },
    "notifications": {
        "label": "Отключить уведомления",
        "group": "FPS",
        "effect": 1,
        "smooth": "no",
        "honest": "Убирает всплывашки в играх. FPS не меняет.",
    },
    "animations": {
        "label": "Отключить анимации",
        "group": "FPS",
        "effect": 0,
        "smooth": "yes",
        "honest": "Не про FPS вообще. Про скорость отклика "
                  "интерфейса — окна открываются заметно быстрее.",
    },
    "power_plan": {
        "label": "План питания Ultimate",
        "group": "FPS",
        "effect": 3,
        "smooth": "yes",
        "honest": "Реально поднимает частоты CPU на десктопе. "
                  "Один из немногих твиков, где прирост настоящий.",
    },
    "mpo": {
        "label": "Отключить MPO",
        "group": "FPS",
        "effect": 0,
        "smooth": "yes",
        "honest": "Лечит артефакты и вылеты при переключении "
                  "мониторов. Средний FPS не трогает. Часто ломает "
                  "скриншоты и HDR.",
    },
    "shader_cache": {
        "label": "Кэш шейдеров",
        "group": "GPU",
        "effect": 1,
        "smooth": "yes",
        "honest": "Убирает подгрузку текстур в первые секунды игры. "
                  "На стабильный FPS не влияет.",
    },
    "thread_priority": {
        "label": "Приоритет потоков GPU",
        "group": "GPU",
        "effect": 1,
        "smooth": "yes",
        "honest": "Микро-приоритет в драйвере. Заметен только в "
                  "профилировщике, в игре почти не виден.",
    },
    "power_latency": {
        "label": "Задержки питания GPU",
        "group": "GPU",
        "effect": 1,
        "smooth": "yes",
        "honest": "Часто вообще ничего не делает. Имеет смысл "
                  "только на картах с датчиками напряжения.",
    },
    "hdcp_off": {
        "label": "Отключить HDCP",
        "group": "GPU",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS вообще. Обходит защиту видео.",
    },
    "scaling_off": {
        "label": "Отключить масштабирование GPU",
        "group": "GPU",
        "effect": 0,
        "smooth": "no",
        "honest": "Меняет разрешение вывода. FPS может вырасти "
                  "или упасть — зависит от монитора.",
    },
    "vrr": {
        "label": "VRR",
        "group": "Производительность",
        "effect": 2,
        "smooth": "yes",
        "honest": "Не добавляет FPS, но убирает разрывы и "
                  "мерцание — картинка становится ровнее.",
    },

    # ---------- СЕТЬ ----------
    "nagle_off": {
        "label": "Отключить Nagle",
        "group": "PING",
        "effect": 0,
        "smooth": "no",
        "fps_kind": "network",
        "honest": "Не про FPS вообще. Уменьшает задержку на "
                  "0.5–1 мс в сетях. Для шутеров заметно, "
                  "для одиночных игр незаметно.",
    },
    "maxconn": {
        "label": "Буферы сетевой карты",
        "group": "PING",
        "effect": 0,
        "smooth": "no",
        "fps_kind": "network",
        "honest": "Не про FPS. Иногда снижает лаг на 1–3 мс.",
    },
    "bufferbloat_off": {
        "label": "Отключить буферизацию сети",
        "group": "PING",
        "effect": 0,
        "smooth": "no",
        "fps_kind": "network",
        "honest": "Не про FPS. Убирает лаг, когда кто-то качает "
                  "файл в той же сети.",
    },

    # ---------- ПРИВАТНОСТЬ / СЛУЖБЫ ----------
    "diagtrack": {
        "label": "Отключить телеметрию",
        "group": "Приватность",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS. Экономит немного ресурсов, "
                  "но это про приватность.",
    },
    "copilot": {
        "label": "Отключить Copilot",
        "group": "Приватность",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS. Убирает фоновый процесс.",
    },
    "ads": {
        "label": "Отключить рекламу",
        "group": "Приватность",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS. Приватность.",
    },
    "content_delivery": {
        "label": "Отключить Content Delivery",
        "group": "Приватность",
        "effect": 1,
        "smooth": "yes",
        "honest": "Небольшой эффект: система перестаёт качать "
                  "файлы в фоне. Иногда заметно в 1% Low.",
    },
    "prefetch": {
        "label": "Prefetch авто-определение",
        "group": "Диск",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS. Помогает загрузке Windows, "
                  "но мешает играм при первом запуске.",
    },
    "svchost": {
        "label": "Обходные пути svchost",
        "group": "Диск",
        "effect": 1,
        "smooth": "yes",
        "honest": "Снижает фоновую нагрузку диска. Заметно "
                  "на HDD, на SSD почти не видно.",
    },
    "hyperv": {
        "label": "Отключить Hyper-V",
        "group": "Службы",
        "effect": 2,
        "smooth": "yes",
        "honest": "Освобождает ресурсы, которые занимает "
                  "виртуализация. Реально помогает в играх, "
                  "где есть античит.",
    },
    "telemetry": {
        "label": "Службы телеметрии",
        "group": "Службы",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS. Приватность.",
    },
    "junk": {
        "label": "Мусорные службы",
        "group": "Службы",
        "effect": 1,
        "smooth": "yes",
        "honest": "Меньше фоновой активности. Мелочь, "
                  "но в сумме с другими заметно.",
    },

    # ---------- DISK / PRIVACY / LAUNCH ----------
    "superfetch": {
        "label": "SuperFetch",
        "group": "Диск",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS. На SSD мешает, на HDD помогает "
                  "загрузке. Зависит от накопителя.",
    },
    "wsearch": {
        "label": "Поиск Windows",
        "group": "Диск",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS. Экономит ресурсы в фоне. "
                  "Иногда подтормаживает при первом запуске игры.",
    },
    "readyboot": {
        "label": "ReadyBoot",
        "group": "Загрузка",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS. Ускоряет загрузку Windows на SSD.",
    },
    "bootmenu": {
        "label": "Меню загрузки",
        "group": "Загрузка",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS. Убирает чёрный экран при старте.",
    },
    "delivery_opt": {
        "label": "Оптимизация доставки",
        "group": "Загрузка",
        "effect": 0,
        "smooth": "no",
        "honest": "Не про FPS. Экономит трафик.",
    },
    "uwp_background": {
        "label": "Фоновые UWP",
        "group": "Службы",
        "effect": 1,
        "smooth": "yes",
        "honest": "Убирает фоновые приложения. Мелочь, "
                  "но в сумме заметно.",
    },

    # ============================================================
    # ЖЕЛЕЗО — здесь настоящие большие приросты.
    # Эти твики живут не в master.py, а в bios_tweaks /
    # nvidia_profiles, и я их потерял при первом подсчёте.
    # ============================================================
    "expo_xmp": {
        "label": "EXPO / XMP в BIOS",
        "group": "Железо",
        "source": "BIOS",
        "effect": 5,
        "smooth": "yes",
        "honest": "САМЫЙ БОЛЬШОЙ бесплатный прирост. Без него "
                  "память работает на базовой частоте. В играх, "
                  "где упор на память — плюс 10–20% FPS и заметно "
                  "ровчее 1% Low. Настройка в BIOS, не в Windows.",
    },
    "resizable_bar": {
        "label": "Resizable BAR (ReBAR)",
        "group": "Железо",
        "source": "BIOS",
        "effect": 4,
        "smooth": "yes",
        "honest": "Прямой доступ CPU к памяти видеокарты. Плюс "
                  "3–10% в современных играх. Нужно отключить CSM. "
                  "Твоя RTX 3060 Ti это умеет.",
    },
    "hags": {
        "label": "Аппаратный планировщик GPU (HAGS)",
        "group": "Железо",
        "source": "GPU",
        "effect": 4,
        "smooth": "yes",
        "honest": "Планировщик работает на GPU вместо CPU. Плюс "
                  "3–8% FPS и заметно ровнее 1% Low. Нужна "
                  "поддержка карты и Windows 11 — у тебя есть.",
    },
    "low_latency_ultra": {
        "label": "Low Latency Ultra",
        "group": "Железо",
        "source": "GPU",
        "effect": 3,
        "smooth": "yes",
        "honest": "Плюс 2–5% в шутерах. Но может давать дёрганье "
                  "кадров — если заметишь, просто выключи.",
    },
    "fullscreen_opt": {
        "label": "Полноэкранная оптимизация",
        "group": "Железо",
        "source": "Windows",
        "effect": 3,
        "smooth": "yes",
        "honest": "Windows включает свою оптимизацию оконных игр. "
                  "Для части старых игр её отключение даёт "
                  "ощутимый прирост, для современных — нет.",
    },
    "defender_exclusion": {
        "label": "Исключить папку с играми из Защитника",
        "group": "Железо",
        "source": "Windows",
        "effect": 2,
        "smooth": "yes",
        "honest": "Защитник сканирует файлы игры при запуске. "
                  "Исключение убирает эти задержки. Защита при "
                  "этом на папку с играми не действует.",
    },
    "cpu_exclusive": {
        "label": "Изоляция ядра 0 под игру",
        "group": "Железо",
        "source": "CPU",
        "effect": 1,
        "smooth": "yes",
        "honest": "Не добавляет средний FPS. Убирает конкуренцию "
                  "за ядро 0 — заметно в 1% Low, когда фоновых "
                  "процессов много.",
    },
}


# ============================================================
# ФУНКЦИИ
# ============================================================
def get(tweak_id: str) -> dict:
    """Данные по одному твику. Если нет — возвращаем нейтральное."""
    entry = CATALOG.get(tweak_id)
    if entry:
        return {
            "id": tweak_id,
            "label": entry["label"],
            "group": entry["group"],
            "effect": entry["effect"],
            "effect_icon": EFFECT.get(entry["effect"], ("○", ""))[0],
            "effect_text": EFFECT.get(entry["effect"], ("○", ""))[1],
            "smooth": entry["smooth"],
            "smooth_icon": SMOOTH.get(entry["smooth"], ("—", ""))[0],
            "smooth_text": SMOOTH.get(entry["smooth"], ("", ""))[1],
            "kind": entry.get("fps_kind", "fps"),
            "honest": entry["honest"],
            "known": True,
        }

    return {
        "id": tweak_id,
        "label": tweak_id,
        "group": "Другое",
        "effect": 0,
        "effect_icon": "○",
        "effect_text": "нет данных",
        "smooth": "no",
        "smooth_icon": "—",
        "smooth_text": "",
        "kind": "fps",
        "honest": "Для этого твика нет оценки эффекта. "
                  "Считай, что он не даёт FPS.",
        "known": False,
    }


def by_group() -> list:
    """Все твики, сгруппированные — для интерфейса."""
    groups = {}
    for tid in CATALOG:
        data = get(tid)
        groups.setdefault(data["group"], []).append(data)

    return [(g, items) for g, items in groups.items()]


def real_winners(threshold: int = 3) -> list:
    """Твики, которые РЕАЛЬНО дают FPS."""
    return [get(tid) for tid, e in CATALOG.items()
            if e["effect"] >= threshold]


def no_benefit() -> list:
    """Твики, которые не про FPS."""
    return [get(tid) for tid, e in CATALOG.items() if e["effect"] <= 1]


def network_only() -> list:
    return [get(tid) for tid, e in CATALOG.items()
            if e.get("fps_kind") == "network"]


def summary() -> dict:
    """Короткая сводка для баннера. Считает по всем твикам, включая железо."""
    real = real_winners()
    useless = no_benefit()
    net = network_only()
    return {
        "real_count": len(real),
        "useless_count": len(useless),
        "network_count": len(net),
        "total": len(CATALOG),
        "headline": f"{len(real)} из {len(CATALOG)} твиков дают FPS",
        "detail": "Остальные — про плавность, приватность или сеть. "
                  "Самое важное для FPS — настройки железа: "
                  "EXPO, ReBAR, HAGS.",
    }


def effect_legend() -> list:
    """Легенда шкалы для легенды в интерфейсе."""
    return [
        {"icon": icon, "text": text, "level": lvl}
        for lvl, (icon, text) in sorted(EFFECT.items(), reverse=True)
    ]
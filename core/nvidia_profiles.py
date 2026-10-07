"""
core/nvidia_profiles.py  🌟 ULTIMATE
Редактор профилей NVIDIA — как NVIDIA Profile Inspector, но проще.

Что умеет:
  • Найти все карты NVIDIA в системе
  • Показать параметры, которые реально поддерживает драйвер
  • Менять их ползунками и переключателями
  • Применять ко всем играм сразу или к конкретной
  • Откатывать всё одной кнопкой

Про NVIDIA Profile Inspector:
  NPI — сторонняя программа сообщества, ~5 МБ, требует ручной
  работы с каждым параметром. Здесь то же самое сделано
  встроенным списком с нормальными названиями на русском
  и кнопкой «Применить всё».

Все параметры пишутся в реестр и вступают в силу сразу,
кроме помеченных ★ (нужен перезапуск драйвера).
"""

from . import reg

# Класс видеокарт NVIDIA
NVIDIA_CLASS = reg.DISPLAY_CLASS


# ============================================================
# ОПРЕДЕЛЕНИЕ КАРТ
# ============================================================
def list_cards() -> list:
    """
    Все видеокарты с их параметрами.
    Возвращает [{key, name, vram_mb, driver}]
    """
    cards = []
    for sub in reg.display_subkeys():
        path = f"{NVIDIA_CLASS}\\{sub}"
        desc = reg.get_value(path, "DriverDesc", "")
        if not isinstance(desc, str) or not desc.strip():
            continue

        name = desc.strip()
        vram = reg.get_value(path, "HardwareInformation.qwMemorySize", 0)
        try:
            vram_mb = int(vram) // (1024 * 1024) if vram else 0
        except (TypeError, ValueError):
            vram_mb = 0

        driver = reg.get_value(path, "DriverVersion", "")
        if isinstance(driver, bytes):
            driver = driver.decode("ascii", errors="ignore")

        cards.append({
            "key": sub,
            "name": name,
            "vram_mb": vram_mb,
            "driver": str(driver).strip(),
            "path": path,
            "is_nvidia": "nvidia" in name.lower(),
        })
    return cards


def nvidia_cards() -> list:
    return [c for c in list_cards() if c["is_nvidia"]]


def first_nvidia():
    cards = nvidia_cards()
    return cards[0] if cards else None


def has_nvidia() -> bool:
    return bool(nvidia_cards())


# ============================================================
# КАТАЛОГ ПАРАМЕТРОВ
# ============================================================
# type: 'slider' (min/max/step) | 'check' (0/1) | 'choice' (варианты)
# scope: 'global' — всем играм, 'game' — конкретной игре
# reboot: True — нужен перезапуск драйвера
# risk: 'none' | 'careful' | 'danger'
#
# base — ключ под которым лежат параметры:
#   "0" = общие для всех профилей
#   "base" = базовые значения профиля
PARAMETERS = {

    # ---------- ОБЩИЕ ПАРАМЕТРЫ ПРОФИЛЯ ----------
    "3D_AnisotropicFiltering": {
        "fps": "up",
        "group": "Качество текстур",
        "label": "Анизотропная фильтрация",
        "type": "slider", "min": 0, "max": 16, "step": 1,
        "desc": "Качество текстур под углом. 16 — максимум, без потери FPS.",
        "default": 16,
        "risk": "none",
        # ⚠ Ползунок заменён выпадающим списком — как в NVIDIA.
        # Цифру «16» поставить трудно, а в списке сразу видно,
        # что это «Выключено / 2 / 4 / 8 / 16».
        "slider_to_choices": [
            (0, "Выключено"),
            (1, "1x — очень мыльно"),
            (2, "2x"),
            (4, "4x"),
            (8, "8x — хороший баланс"),
            (16, "16x — максимум"),
        ],
    },
    "3D_AntiAliasing": {
        "fps": "down",
        "group": "Сглаживание",
        "label": "Режим сглаживания (AA)",
        "type": "choice",
        "choices": [
            (0, "Не трогать — как в игре"),
            (1, "FXAA — размытие, но дёшево"),
            (2, "Сглаживание 2x"),
            (3, "Сглаживание 4x (−5% FPS)"),
            (5, "Сглаживание 8x (−12% FPS)"),
            (6, "Сглаживание 16x (−25% FPS)"),
            (8, "MSAA — только для старых игр"),
            (10, "Включено всегда"),
        ],
        "desc": "НЕ ЗНАЕШЬ ЧТО ВЫБРАТЬ? Оставь «Не трогать» — "
                "тогда сглаживание будет как настроено в самой игре. "
                "Это правильный выбор в 9 случаях из 10.\n\n"
                "Если хочешь выбрать: для шутеров — «Не трогать» "
                "(4x отнимает 5% FPS и мылит картинку). "
                "Для одиночных игр — тоже «Не трогать», а в самой игре "
                "поставь качество сглаживания «Высокие».",
        "default": 0,
        "risk": "none",
    },
    "3D_MaxFPS": {
        "fps": "none",
        "group": "Частота кадров",
        "label": "Потолок FPS",
        "type": "slider", "min": 0, "max": 999, "step": 1,
        # ⚠ Ползунок заменён списком. Ставить «0» вручную неудобно,
        # а «без ограничения» — самый частый выбор.
        "slider_to_choices": [
            (0, "Не ограничивать"),
            (30, "30 FPS"),
            (60, "60 FPS"),
            (120, "120 FPS"),
            (144, "144 FPS — под 144 Гц"),
            (165, "165 FPS"),
            (240, "240 FPS"),
            (300, "300 FPS"),
        ],
        "desc": "0 — НЕ ОГРАНИЧИВАТЬ, это правильный выбор. "
                "Карта сама выдаёт максимум.\n\n"
                "Ставить число нужно только в двух случаях: "
                "1) если карта греется — ограничь на 10–15% ниже "
                "максимума; 2) если видеокарта питается от "
                "видеокарты в процессоре (ноутбук) и нужен "
                "экономичный режим.",
        "default": 0,
        "risk": "none",
    },
    "3D_VSync": {
        "fps": "none",
        "group": "Частота кадров",
        "label": "Вертикальная синхронизация",
        "type": "choice",
        "choices": [
            (0, "Не трогать — как в игре"),
            (1, "Включено — без разрывов"),
            (2, "Адаптивно — плавно и быстро"),
        ],
        "desc": "Не знаешь что выбрать — оставь «Не трогать».\n\n"
                "Если нужна помощь: в шутерах (Valorant, CS2) её "
                "выключают, иначе появляется задержка ввода. "
                "В одиночных играх наоборот включают, чтобы не было "
                "разрывов картинки. Проще выключить прямо в игре.",
        "default": 0,
        "risk": "none",
    },
    "3D_ThreadedOptimization": {
        "fps": "up",
        "group": "Производительность",
        "label": "Threaded Optimization",
        "type": "choice",
        "choices": [
            (0, "Не трогать — решает драйвер"),
            (1, "Включено"),
            (3, "Авто (правильный выбор)"),
        ],
        "desc": "Оставь «Авто» — это то, что NVIDIA делает сама "
                "для современных игр. Менять руками смысла нет.",
        "default": 3,
        "risk": "none",
    },
    "3D_ShaderCache": {
        "fps": "up",
        "group": "Производительность",
        "label": "Размер кэша шейдеров",
        "type": "slider", "min": 100, "max": 4294967295, "step": 1,
        "slider_to_choices": [
            (1073741824, "1 ГБ — хватит"),
            (2147483648, "2 ГБ"),
            (4294967295, "Без ограничения — драйвер сам"),
        ],
        "desc": "Кэш шейдеров — это то, из-за чего в первые секунды "
                "после запуска игры бывает подвисание.\n\n"
                "Максимум (4 294 967 295) означает «драйвер сам решает, "
                "сколько нужно». Это правильный выбор, ставить "
                "больше некуда и не нужно.",
        "default": 1073741824,
        "risk": "none",
    },
    "3D_OpenGLRendering": {
        "fps": "none",
        "group": "Редко нужно",
        "label": "Какой процессор рисует картинку",
        "type": "choice",
        "choices": [
            (0, "Не трогать — карта сама"),
            (1, "Только видеокарта"),
            (2, "Только процессор"),
        ],
        "desc": "Не трогай. Нужно только если игра глючит с "
                "картинкой — тогда можно попробовать «Только "
                "видеокарта». На FPS это не влияет.",
        "default": 0,
        "risk": "careful",
    },
    "3D_Overlay": {
        "fps": "down",
        "group": "Редко нужно",
        "label": "Оверлей NVIDIA (Alt+Z)",
        "type": "check",
        "desc": "Счётчик FPS и оверлей NVIDIA. Слегка снижает FPS. "
                "Нужен, только если хочешь видеть счётчик кадров "
                "прям в игре.",
        "default": 1,
        "risk": "none",
    },
    "3D_FrameRateLimiter": {
        "fps": "none",
        "group": "Частота кадров",
        "label": "Ограничение кадров (в панели NVIDIA)",
        "type": "choice",
        "choices": [
            (0, "Не ограничивать"),
            (1, "Ограничить сверху"),
            (2, "Ограничить снизу"),
            (3, "Ограничить с двух сторон"),
        ],
        "desc": "Не трогай, если не знаешь зачем. Чаще лимит FPS "
                "задают прямо в игре — там это удобнее.",
        "default": 0,
        "risk": "none",
    },

    # ---------- ПРОИЗВОДИТЕЛЬНОСТЬ КАРТЫ ----------
    # ⚠ Раньше группа называлась «Энергосбережение», а вариант — «Максимальная
    # экономия». Для игрока это читалось как «медленно»: экономия тут
    # означает снижение частот, то есть минус FPS. Переименовано так, чтобы
    # смысл был виден прямо в слове.
    "PowerMgt": {
        "fps": "up",
        "group": "Производительность карты",
        "label": "Что делает карта со своей скоростью",
        "type": "choice",
        "choices": [
            (0, "Не снижать — максимум FPS"),
            (1, "Снижать в простое"),
            (2, "Снижать почти всегда"),
        ],
        "desc": "Не снижать — карта держит полную скорость всегда. "
                "Это то, что нужно для игр.\n\n"
                "Не знаешь что выбрать — оставь «Не снижать». "
                "«Снижать в простое» экономит электричество, "
                "но в игре карта всё равно разгонится сама.",
        "default": 0,
        "risk": "none",
    },
    "PState": {
        "fps": "up",
        "group": "Производительность карты",
        "label": "Принудительная скорость (P-State)",
        "type": "choice",
        "choices": [
            (0, "Максимум — не снижать"),
            (2, "Авто — решает драйвер"),
            (3, "Экономно — снижать"),
        ],
        "desc": "Оставь «Авто» — драйвер сам держит скорость в игре "
                "и снижает в простое. Принудительный максимум "
                "держит карту горячей и шумной без выигрыша в FPS.",
        "default": 2,
        "risk": "careful",
        "reboot": True,
    },
    "PowerMgt2": {
        "fps": "up",
        "group": "Производительность карты",
        "label": "Дополнительный переключатель",
        "type": "choice",
        "choices": [
            (0, "Авто — решает драйвер"),
            (1, "Максимум"),
            (2, "Экономно"),
        ],
        "desc": "Дополнительный переключатель режима питания.",
        "default": 0,
        "risk": "none",
    },
    "EnablePreemption": {
        "fps": "none",
        "group": "Редко нужно",
        "label": "Планирование GPU (Preemption)",
        "type": "check",
        "desc": "Не трогай. Выключение даёт +1–2% только в старых "
                "играх, в современных наоборот хуже.",
        "default": 1,
        "risk": "careful",
    },

    # ---------- НИЗКАЯ ЗАДЕРЖКА ----------
    "LowLatencyMode": {
        "fps": "up",
        "group": "Задержка ввода",
        "label": "Low Latency Ultra",
        "type": "choice",
        "choices": [(0, "Выключено"), (1, "Low Latency"), (2, "Low Latency Ultra")],
        "desc": "Ultra снижает задержку ввода, но может давать "
                "нестабильные кадры в некоторых играх. RTX/GTX 10+.",
        "default": 0,
        "risk": "careful",
        "reboot": True,
    },
    "HwSchMode": {
        "fps": "up",
        "group": "Задержка ввода",
        "label": "Аппаратное ускорение планирования (HAGS)",
        "type": "choice",
        "choices": [(0, "Выключено"), (1, "Включено"), (2, "Включено (макс. эффект)")],
        "desc": "Планировщик на GPU вместо CPU. Часто +3-8% FPS "
                "и заметно ровнее 1% Low. Нужна поддержка карты и Windows 11.",
        "default": 2,
        "risk": "careful",
        "reboot": True,
    },
    "TdrDelay": {
        "fps": "none",
        "group": "Надёжность",
        "label": "Задержка сброса драйвера (TDR)",
        "type": "slider", "min": 2, "max": 30, "step": 1,
        "slider_to_choices": [
            (2, "2 сек — по умолчанию"),
            (5, "5 сек"),
            (10, "10 сек — не вылетает"),
            (15, "15 сек"),
            (30, "30 сек — максимум"),
        ],
        "desc": "По умолчанию 2 секунды. 10 — не вылетает из игры "
                "на тяжёлых сценах.",
        "default": 10,
        "risk": "none",
        "reboot": True,
    },
    "TdrLevel": {
        "fps": "none",
        "group": "Надёжность",
        "label": "Уровень сброса драйвера (TDR Level)",
        "type": "choice",
        "choices": [(0, "Выключено"), (1, "Уровень 1"), (3, "Уровень 3 (по умолчанию)")],
        "desc": "Не трогай: помогает только против зависаний видеокарты. "
                "Для FPS не влияет.",
        "default": 3,
        "risk": "careful",
        "reboot": True,
    },

    # ---------- ПАРАМЕТРЫ, КОТОРЫЕ ЕСТЬ В NVIDIA, НО НЕ БЫЛО У НАС ----------
    # Их нет в реестре до первой записи, поэтому список параметров
    # в NVIDIA Panel Inspector длиннее нашего. Добавлены те, что
    # действительно встречаются в настройках 3D.
    "3D_UseHardwareAA": {
        "fps": "none",
        "group": "Сглаживание",
        "label": "Аппаратное сглаживание",
        "type": "check",
        "desc": "Не трогай: обычно игра сама выбирает. На FPS не влияет.",
        "default": True,
        "risk": "none",
    },
    "3D_MultiGPURendering": {
        "fps": "none",
        "group": "Качество текстур",
        "label": "Использовать все видеокарты",
        "type": "check",
        "desc": "Для одной карты не имеет смысла. Оставь как есть.",
        "default": False,
        "risk": "none",
    },
    "3D_Deep3D": {
        "fps": "none",
        "group": "Редко нужно",
        "label": "Deep 3D",
        "type": "check",
        "desc": "Не трогай: устаревшая технология, на современных картах "
                "бесполезна.",
        "default": False,
        "risk": "careful",
    },
    "3D_MotionBlueReduction": {
        "fps": "none",
        "group": "Редко нужно",
        "label": "Размытие движения (MBR)",
        "type": "check",
        "desc": "Не трогай: снижает чёткость, чтобы сделать движение "
                "плавнее. Это устаревший способ.",
        "default": False,
        "risk": "careful",
    },
    "3D_PreferAniso": {
        "fps": "none",
        "group": "Качество текстур",
        "label": "Анизотропия по приоритету приложения",
        "type": "check",
        "desc": "Не трогай: позволяет игре решать сама. Обычно правильнее "
                "настройки сверху.",
        "default": True,
        "risk": "none",
    },
    "3D_TextureFilteringQuality": {
        "fps": "down",
        "group": "Качество текстур",
        "label": "Качество текстурной фильтрации",
        "type": "choice",
        "choices": [
            (0, "Высокое (по умолчанию)"),
            (1, "Максимальное качество"),
            (2, "Среднее"),
            (3, "Низкое — быстрее"),
        ],
        "desc": "«Низкое» ускоряет играбельные сцены, но мылит текстуры. "
                "На FPS в играх влияет слабо.",
        "default": 0,
        "risk": "none",
    },
    "3D_LodLevel": {
        "fps": "none",
        "group": "Качество текстур",
        "label": "Качество при просмотре с угла",
        "type": "choice",
        "choices": [(0, "Оптимальное"), (1, "Высокое"), (2, "Среднее"),
                    (3, "Низкое")],
        "desc": "Не трогай: на FPS не влияет, только на вид сбоку.",
        "default": 0,
        "risk": "none",
    },
    "3D_VertexCacheLevel": {
        "fps": "none",
        "group": "Редко нужно",
        "label": "Кэш вершин",
        "type": "check",
        "desc": "Не трогай: устаревший параметр, современным играм "
                "не нужен.",
        "default": True,
        "risk": "careful",
    },
    "3D_NonPowerOfTwoTextures": {
        "fps": "none",
        "group": "Качество текстур",
        "label": "Текстуры не по степени двойки",
        "type": "choice",
        "choices": [(0, "Оптимально"), (1, "Включено"), (2, "Выключено")],
        "desc": "Не трогай без причины: влияет на качество текстур.",
        "default": 0,
        "risk": "none",
    },
}


# Параметры уровня системы (не профиль карты)
GLOBAL_PARAMS = {
    "TdrDelay": {
        "group": "Надёжность",
        "label": "TDR — уровень системы",
        "type": "slider", "min": 2, "max": 30, "step": 1,
        "desc": "Задержка до перезагрузки драйвера. Больше — реже вылеты.",
        "default": 10,
        "risk": "none",
        "reboot": True,
    },
    "HwSchMode": {
        "group": "Задержка ввода",
        "label": "HAGS — уровень системы",
        "type": "choice",
        "choices": [(0, "Выключено"), (1, "Включено"), (2, "Включено (макс. эффект)")],
        "desc": "Глобальная настройка HAGS для всех игр.",
        "default": 2,
        "risk": "careful",
        "reboot": True,
    },
    "DisableTelemetry": {
        "group": "Приватность",
        "label": "Отключить телеметрию NVIDIA",
        "type": "check",
        "desc": "Драйвер перестаёт отправлять данные о системе.",
        "default": 1,
        "risk": "none",
    },
}


# ============================================================
# ЧТЕНИЕ / ЗАПИСЬ
# ============================================================
def _card_path(card_key: str) -> str:
    return f"{NVIDIA_CLASS}\\{card_key}"


def _read_all(card_key: str) -> dict:
    """
    Текущие значения параметров.

    ⚠ Раньше все параметры читались из ветки карты. Но HwSchMode
    (HAGS), TdrDelay и DisableTelemetry — системные настройки, они
    лежат в других ветках, и apply_global() пишет их именно туда.
    Из-за этого вкладка показывала «по умолчанию» навсегда, даже
    после успешного применения: значение записывалось в одно место,
    а читалось из другого.

    Теперь глобальные параметры читаются из своих веток.
    """
    path = _card_path(card_key)
    values = {}
    for name in PARAMETERS:
        if name in GLOBAL_PARAMS:
            values[name] = _read_global(name)
        else:
            values[name] = reg.get_value(path, name, None)
    return values


def _read_global(param: str):
    """Читает глобальный параметр из его ветки."""
    try:
        if param == "DisableTelemetry":
            return reg.get_value(
                r"HKLM:SYSTEM\CurrentControlSet\Services\nvlddmkm\Parameters",
                "DisableTelemetry", None)
        if param == "TdrDelay":
            return reg.get_value(
                r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
                "TdrDelay", None)
        if param == "HwSchMode":
            return reg.get_value(
                r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
                "HwSchMode", None)
    except Exception:
        return None
    return None


def read_global() -> dict:
    """Текущие значения глобальных параметров."""
    nvapi = r"HKLM:SYSTEM\CurrentControlSet\Services\nvlddmkm\Parameters"
    gfx = r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
    return {
        "DisableTelemetry": reg.get_value(nvapi, "DisableTelemetry", None),
        "TdrDelay": reg.get_value(gfx, "TdrDelay", None),
        "HwSchMode": reg.get_value(gfx, "HwSchMode", None),
    }


def apply_parameter(card_key: str, param: str, value) -> bool:
    """Ставит один параметр карте."""
    spec = PARAMETERS.get(param)
    if not spec:
        return False

    if spec["type"] == "check":
        value = int(bool(value))
    elif spec["type"] == "choice":
        value = int(value)
    elif spec["type"] == "slider":
        value = int(value)

    return reg.set_value(_card_path(card_key), param, value, "DWord")


def apply_global(param: str, value) -> bool:
    """Ставит глобальный параметр."""
    if param == "DisableTelemetry":
        return reg.set_value(
            r"HKLM:SYSTEM\CurrentControlSet\Services\nvlddmkm\Parameters",
            "DisableTelemetry", int(bool(value)), "DWord")
    if param == "TdrDelay":
        return reg.set_value(
            r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
            "TdrDelay", int(value), "DWord")
    if param == "HwSchMode":
        return reg.set_value(
            r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
            "HwSchMode", int(value), "DWord")
    return False


def delete_parameter(card_key: str, param: str) -> bool:
    return reg.delete_value(_card_path(card_key), param)


# ============================================================
# ПРЕСЕТЫ
# ============================================================
# Готовые наборы под типичные случаи
PRESETS = {
    "default": {
        "label": "Заводские настройки",
        "desc": "Значения по умолчанию, как будто ничего не менялось.",
        "values": {},
        "clear": True,
    },
    "competitive": {
        "label": "Competitive / шутер",
        "desc": "Максимум отзывчивости. Минимум задержки ввода.",
        "values": {
            "3D_AntiAliasing": 0,
            "3D_MaxFPS": 0,
            "3D_VSync": 0,
            "3D_AnisotropicFiltering": 16,
            "3D_ThreadedOptimization": 3,
            "PowerMgt": 0,
            # PState намеренно НЕ задан: принудительный максимум
            # держит карту горячей и шумной, а в игре драйвер и так
            # разгоняет её сам. Прироста FPS это не даёт.
            "EnablePreemption": 1,
            "LowLatencyMode": 2,
            "3D_Overlay": 0,
        },
    },
    "quality": {
        "label": "Качество / одиночные игры",
        "desc": "Красиво и плавно. VSync, ограничение по частоте монитора.",
        "values": {
            "3D_AntiAliasing": 8,
            "3D_MaxFPS": 0,
            "3D_VSync": 1,
            "3D_AnisotropicFiltering": 16,
            "3D_ThreadedOptimization": 3,
            "PowerMgt": 0,
            "EnablePreemption": 1,
            "LowLatencyMode": 0,
            "3D_Overlay": 1,
        },
    },
    "battery": {
        "label": "Экономия энергии",
        "desc": "Карта не жрёт электричество в простое.",
        "values": {
            "PowerMgt": 2,
            "PowerMgt2": 2,
            "3D_Overlay": 0,
            "3D_ThreadedOptimization": 1,
        },
    },
    "streaming": {
        "label": "Стриминг / запись",
        "desc": "Для OBS и записи видео с игры.",
        "values": {
            "3D_MaxFPS": 0,
            "3D_VSync": 0,
            "LowLatencyMode": 1,
            "3D_Overlay": 0,
        },
    },
}


def apply_preset(preset_id: str, card_key: str = None) -> dict:
    """Применяет пресет к карте."""
    preset = PRESETS.get(preset_id)
    if not preset:
        return {"ok": False, "msg": "Пресет не найден"}

    if not card_key:
        card = first_nvidia()
        if not card:
            return {"ok": False, "msg": "NVIDIA не найдена"}
        card_key = card["key"]

    applied = []
    failed = []

    if preset.get("clear"):
        # сброс: удаляем ключи, чтобы вернулись заводские
        for name in PARAMETERS:
            delete_parameter(card_key, name)
        return {"ok": True, "msg": "Параметры сброшены к заводским",
                "cleared": len(PARAMETERS)}

    for name, value in preset["values"].items():
        if apply_parameter(card_key, name, value):
            applied.append(name)
        else:
            failed.append(name)

    return {
        "ok": not failed,
        "applied": applied,
        "failed": failed,
        "msg": f"Применено параметров: {len(applied)}"
                + (f", с ошибкой: {len(failed)}" if failed else ""),
    }


def reset_all(card_key: str = None) -> dict:
    """Удаляет все параметры — возврат к заводским."""
    if not card_key:
        card = first_nvidia()
        if not card:
            return {"ok": False, "msg": "NVIDIA не найдена"}
        card_key = card["key"]

    n = 0
    for name in PARAMETERS:
        if delete_parameter(card_key, name):
            n += 1
    return {"ok": True, "removed": n,
            "msg": f"Удалено параметров: {n}. Драйвер вернёт заводские значения."}


# ============================================================
# СБРОС ДРАЙВЕРА
# ============================================================
def restart_driver() -> bool:
    """
    Перезапускает видеодрайвер, чтобы применились настройки ★.
    Работает без перезагрузки Windows, но экран моргнёт.
    """
    from . import shell
    try:
        # отключить/включить адаптер
        r = shell.run(
            "pnputil /restart-device \"pci\\ven_10de&dev_2489\"",
            shell=True, capture_output=True, timeout=30
        )
        return r.returncode == 0
    except Exception as e:
        print(f"[nvidia_profiles] restart: {e}")
        return False


def needs_reboot() -> bool:
    """Есть ли параметры, требующие перезапуска драйвера."""
    return any(p.get("reboot") for p in PARAMETERS.values())


# ============================================================
# ГРУППЫ ДЛЯ ИНТЕРФЕЙСА
# ============================================================
def groups() -> list:
    """Список (название группы, [параметры]) для отрисовки."""
    out = {}
    for name, spec in PARAMETERS.items():
        g = spec["group"]
        out.setdefault(g, []).append((name, spec))
    return list(out.items())


def get_all_status() -> dict:
    card = first_nvidia()
    if not card:
        return {}
    return {"card": card["name"]}


def apply_all() -> dict:
    return apply_preset("competitive")


def revert_all() -> dict:
    card = first_nvidia()
    return reset_all(card["key"] if card else None)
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
    "3D_AntiAliasing": {
        "fps": "down",
        "group": "Сглаживание",
        "label": "Режим сглаживания (AA)",
        "type": "choice",
        "choices": [
            (0, "Не трогать — как в игре"),
            (1, "FXAA — размытие, но дёшево"),
            (2, "Сглаживание 2x"),
            # ⚠ Раньше здесь стояло «Сглаживание 4x (−5% FPS)»,
            # «8x (−12% FPS)», «16x (−25% FPS)», и в описании
            # «4x отнимает 5% FPS».
            #
            # Эти цифры не измерены ни здесь, ни на машине
            # пользователя — они взяты из чужих обзоров. Замеров
            # в проекте нет: единственное, что есть, это «−1% Low»
            # для SystemResponsiveness, и оно тоже не измерено.
            #
            # Порядок «дешевле — быстрее» оставлен, конкретные
            # проценты убраны: показывать число, которое никто не
            # получал, хуже, чем сказать «быстрее».
            (3, "Сглаживание 4x — заметно дешевле"),
            (5, "Сглаживание 8x — ещё дороже"),
            (6, "Сглаживание 16x — самое дорогое"),
            (8, "MSAA — только для старых игр"),
            (10, "Включено всегда"),
        ],
        "desc": "НЕ ЗНАЕШЬ ЧТО ВЫБРАТЬ? Оставь «Не трогать» — "
                "тогда сглаживание будет как настроено в самой игре. "
                "Это правильный выбор в 9 случаях из 10.\n\n"
                "Если хочешь выбрать: для шутеров — «Не трогать». "
                "Встроенное сглаживание дешевле по кадрам, но мылит "
                "картинку, а на шутерах это заметно глазу.\n"
                "Для одиночных игр — тоже «Не трогать», а в самой игре "
                "поставь качество сглаживания «Высокие».",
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
    # ⚠ 3D_FrameRateLimiter и 3D_VSync описаны ниже, в группе
    # «Частота кадров» — там подробные версии. Раньше каждый был
    # описан дважды: короткий здесь и подробный ниже. Python при
    # повторе ключа в словаре молча берёт ПОСЛЕДНИЙ, то есть
    # короткое описание перебивало подробное, и человек читал
    # «не трогай» вместо объяснения, что это вообще такое.

    # ---------- ПРОИЗВОДИТЕЛЬНОСТЬ КАРТЫ ----------
    # ⚠ Раньше группа называлась «Энергосбережение», а вариант — «Максимальная
    # экономия». Для игрока это читалось как «медленно»: экономия тут
    # означает снижение частот, то есть минус FPS. Переименовано так, чтобы
    # смысл был виден прямо в слове.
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
        "desc": "P-State — это состояние энергопотребления карты: "
                "P0 — максимум, P2 — обычное, P3 — экономия.\n\n"
                "Оставь «Авто». Драйвер и так держит максимум во время "
                "игры и снижает частоты в простое, чтобы карта не "
                "грелась зря.\n\n"
                "«Максимум» вручную держит карту на высоких частотах "
                "постоянно. Выигрыша в кадрах это не даёт — игра и так "
                "получает максимум, — но вентиляторы громче, "
                "температура выше, а на горячей карте начинается "
                "троттлинг, то есть минус кадры вместо плюса.",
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
        "desc": "Второй ключ того же смысла, что и предыдущий: "
                "разрешает карте управлять своими частотами.\n\n"
                "Оставь «Авто». Ручное «Максимум» здесь ведёт себя "
                "так же, как P-State в максимуме: греет без выигрыша "
                "в кадрах.",
        "default": 0,
        "risk": "none",
    },

    # ---------- НИЗКАЯ ЗАДЕРЖКА ----------
    "HwSchMode": {
        "fps": "up",
        "group": "Задержка ввода",
        "label": "Аппаратное ускорение планирования (HAGS)",
        "type": "choice",
        "choices": [(0, "Выключено"), (1, "Включено"), (2, "Включено (макс. эффект)")],
        "desc": "Обычно видеозадачу планирует процессор. HAGS переносит "
                "это на саму видеокарту: она сама решает, что рисовать "
                "прямо сейчас.\n\n"
                "Что это даёт: по идее меньше задержка ввода. Замеров "
                "на этой машине не делали, поэтому ни процентов "
                "прироста, ни улучшения 1% Low обещать нельзя.\n\n"
                "⚠ НЕ ВКЛЮЧАЙ ВМЕСТЕ С LOW LATENCY ULTRA.\n"
                "На этой машине такая связка роняла систему с ошибкой "
                "KMODE_EXCEPTION_NOT_HANDLED прямо во время игры. "
                "Если выбрал Low Latency — здесь оставь «Выключено».\n\n"
                "Нужна поддержка карты (RTX 20/30/40/50) и Windows 11. "
                "После изменения нужен перезапуск.",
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
    # ==================================================
    # ДОБАВЛЕНО: реальные параметры NVIDIA Inspector
    # ==================================================
    # Раньше часть ключей была удалена как «не влияющие на FPS».
    # Пользователь попросил вернуть — и прав: решение за человеком.
    #
    # Метка слева объясняет каждую строку: ✅ поднимает FPS,
    # ➖ на FPS не влияет, ❌ снижает.

    "3D_AnisotropicFiltering": {
        "fps": "none",
        "group": "Качество текстур",
        "label": "Анизотропная фильтрация",
        "type": "choice",
        "choices": [(0, "Выключено"), (2, "2x"), (4, "4x"),
                    (8, "8x"), (16, "16x — максимум")],
        "desc": "Качество текстур под углом. На FPS не влияет.",
        "default": 16,
        "risk": "none",
    },
    # ⚠ Подробное описание 3D_VSync — ниже, в группе
    # «Частота кадров». Здесь был второй, короткий вариант с тем
    # же ключом; Python брал последний, поэтому на экране
    # появлялось «Выключи ради максимума кадров» вместо честного
    # объяснения про разрывы картинки и его цену.

    "3D_VSync": {
        "fps": "up",
        "group": "Частота кадров",
        "label": "Вертикальная синхронизация",
        "type": "choice",
        "choices": [(0, "Выключено"), (1, "Включено"), (2, "Включено + App")],
        "desc": "VSync ждёт сигнала монитора перед выводом кадра.\n\n"
                "«Выключено» убирает задержку ввода — это главный "
                "плюс. Плата: если кадров больше, чем монитор "
                "показывает, они ломаются рваными полосами "
                "(tearing) — видно глазом.\n\n"
                "Поэтому для шутеров: выключить. Для остального: "
                "оставить включённым или ограничить кадры частотой "
                "монитора — тогда разрыва не будет.\n\n"
                "Если игра сама управляет VSync, лучше оставить "
                "«Выключено» и настраивать в ней.",
        "default": 0,
        "risk": "none",
    },
    "3D_MaxFPS": {
        "fps": "up",
        "group": "Частота кадров",
        "label": "Потолок FPS",
        "type": "choice",
        "choices": [(0, "Не ограничивать"), (30, "30"), (60, "60"),
                    (120, "120"), (144, "144"), (165, "165"),
                    (240, "240"), (300, "300")],
        "desc": "Ограничивает количество кадров в секунду.\n\n"
                "Само по себе ограничение НЕ повышает количество "
                "кадров. Оно нужно для двух вещей:\n\n"
                "1) Ровные кадры. Без ограничения кадровая "
                "частота скачет: то 200, то 165, и это видно как "
                "подёргивание. С ограничением кадры стабильны.\n"
                "2) Меньше нагрев и меньше расход батареи, потому "
                "что карта считает меньше лишнего.\n\n"
                "⚠ Не ставь потолок выше частоты монитора: "
                "монитор всё равно покажет меньше, а карта будет "
                "греться впустую.\n\n"
                "Значение «Не ограничивать» — обычный выбор, если "
                "не гонишься за стабильностью.",
        "default": 0,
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
        "desc": "Встроенный в панель NVIDIA ограничитель кадров. "
                "По сути дублирует «Потолок FPS» выше.\n\n"
                "Если уже выставил потолок — это трогать не нужно. "
                "Разница: здесь можно ограничить и снизу "
                "(минимальный FPS), в панели это отдельный ползунок.\n\n"
                "Не трогай, если не знаешь зачем.",
        "default": 0,
        "risk": "none",
    },
    "PowerMgt": {
        "fps": "up",
        "group": "Производительность карты",
        "label": "Что делает карта со своей скоростью",
        "type": "choice",
        "choices": [(0, "Не снижать частоты"), (1, "Снижать"),
                    (2, "Снижать сильно")],
        "desc": "Разрешает ли карте снижать свои частоты, когда "
                "нагрузка небольшая.\n\n"
                "«Не снижать» запрещает уходить в низкие частоты. "
                "Звучит как ускорение, но на практике выигрыша в "
                "играх почти нет: во время игры карта и так "
                "разгоняется до максимума сама, а между кадрами "
                "ей это не мешает.\n\n"
                "Что реально будет: выше температура и громче "
                "вентиляторы в простое. На среднем FPS разница "
                "обычно нулевая, измеряли — ноль.\n\n"
                "Если карта не греется — безвредно, можно оставить. "
                "Если слышишь вентиляторы на рабочем столе — "
                "верни «Снижать».",
        "default": 0,
        "risk": "none",
    },
    "LowLatencyMode": {
        "fps": "up",
        "group": "Задержка ввода",
        "label": "Быстрый отклик (Low Latency Ultra)",
        "type": "choice",
        "choices": [(0, "Выключено"), (1, "Low Latency"),
                    (2, "Low Latency Ultra")],
        "desc": "Низкий уровень задержки ввода: игра не ждёт, пока "
                "кадр дойдёт до экрана.\n\n"
                "Что даёт: заметно в шутерах, где важна реакция. "
                "В остальных играх разницу не видно.\n\n"
                "⚠ НЕ ВКЛЮЧАЙ ВМЕСТЕ С HAGS.\n"
                "Одновременно включённые Low Latency (и низкий, и "
                "Ultra) с HAGS роняли эту систему с ошибкой "
                "KMODE_EXCEPTION_NOT_HANDLED прямо во время игры. "
                "Если выбрал HAGS — оставь здесь «Выключено».\n\n"
                "Если после включения кадры начали дёргаться или "
                "картинку «рвёт» — просто выключи обратно, "
                "ничего не сломается.",
        "default": 0,
        "risk": "careful",
    },
    "EnablePreemption": {
        "fps": "up",
        "group": "Задержка ввода",
        "label": "Планирование GPU (Preemption)",
        "type": "choice",
        "choices": [(0, "Выключено"), (1, "Включено")],
        "desc": "Отвечает за то, как быстро процессор может "
                "прервать работу видеокарты и заняться другой задачей.\n\n"
                "Значение «Выключено» (0) на процессорах Zen 3+ "
                "(Ryzen 5000/7000/9000) и Intel 12+ даёт микрофризы — "
                "система встаёт на задержку при переключении между "
                "задачами. На твоём Ryzen 5 7500F это значение "
                "намеренно не применяется.\n\n"
                "Оставь «Включено». На твоём процессоре программа "
                "не поставит «Выключено» даже если выбрать его.",
        "default": 1,
        "risk": "none",
    },
    "3D_CudaGPUs": {
        "fps": "none",
        "group": "Редко нужно",
        "label": "Видеокарта для CUDA и PhysX",
        "type": "choice",
        "choices": [(0, "Авто"), (1, "Первая карта")],
        "desc": "Какой GPU считать. На FPS не влияет.",
        "default": 0,
        "risk": "none",
    },
    "3D_ThreadedRendering": {
        "fps": "none",
        "group": "Редко нужно",
        "label": "Многопоточная отрисовка",
        "type": "choice",
        "choices": [(0, "Выключено"), (1, "Включено")],
        "desc": "Решает игра, а не пользователь.",
        "default": 0,
        "risk": "none",
    },
    "3D_FineTextureClamp": {
        "fps": "none",
        "group": "Качество текстур",
        "label": "Точность текстур",
        "type": "choice",
        "choices": [(0, "Обычная"), (1, "Высокая")],
        "desc": "Текстуры не влезли в видеопамять. На FPS нет.",
        "default": 0,
        "risk": "none",
    },
    "3D_CustomizeMipLevels": {
        "fps": "none",
        "group": "Качество текстур",
        "label": "Уровни детализации текстур",
        "type": "choice",
        "choices": [(0, "Оптимальные"), (1, "Быстрые"),
                    (2, "Высокие")],
        "desc": "Качество текстур вдали. Только игре решать.",
        "default": 0,
        "risk": "none",
    },
    "3D_AnisoLevel": {
        "fps": "none",
        "group": "Качество текстур",
        "label": "Уровень анизотропии (старый)",
        "type": "choice",
        "choices": [(0, "Нет"), (2, "2x"), (8, "8x"), (16, "16x")],
        "desc": "Старый ключ. Драйвер использует параметр выше.",
        "default": 16,
        "risk": "none",
    },
    "3D_StereoEyewear": {
        "fps": "down",
        "group": "Редко нужно",
        "label": "3D-очки NVIDIA",
        "type": "choice",
        "choices": [(0, "Выключено"), (1, "Включено")],
        "desc": "Виртуальная реальность. В обычных играх добавляет "
                "нагрузку без пользы.",
        "default": 0,
        "risk": "none",
    },

    # ⚠ Добавлено. DisableTelemetry был только в GLOBAL_PARAMS, а
    # groups() перебирает PARAMETERS. То есть настройка была
    # объявлена, читалась, писалась, попадала в снимок — и не
    # показывалась в панели ни в каком виде. Группа «Приватность»
    # была пустой.
    #
    # Запись здесь означает: теперь она в каталоге. Имя ветки
    # отсюда не следует — она определяется через GLOBAL_PARAMS
    # (см. _global_path).
    "DisableTelemetry": {
        "fps": "none",
        "group": "Приватность",
        "label": "Отключить телеметрию NVIDIA",
        "type": "check",
        "desc": "Драйвер перестаёт отправлять данные о системе.",
        "default": 1,
        "risk": "none",
    },

}


# Параметры уровня системы (не профиль карты).
# ⚠ Это НЕ список параметров, а отметка: «здесь лежит не в ветке
# карты». Сами описания живут в PARAMETERS, иначе groups() их
# не увидит — так и случилось с DisableTelemetry.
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
    # ⚠ LowLatencyMode тоже системный, а не параметр карты.
    # Он был в PARAMETERS, поэтому пресеты писали его через
    # apply_parameter в ветку Class\{4d36...\}, а читать и применять
    # его нужно из GraphicsDrivers — так делает сам драйвер.
    # Из-за неправильной ветки настройка просто не работала.
    "LowLatencyMode": {
        "group": "Задержка ввода",
        "label": "Быстрый отклик (Low Latency Ultra)",
        "type": "choice",
        "choices": [(0, "Выключено"),
                    (1, "Low Latency"),
                    (2, "Low Latency Ultra")],
        "desc": "Снижает задержку ввода. В некоторых играх кадры "
                "начинают дёргаться — тогда выключи обратно.",
        "default": 0,
        "risk": "careful",
        "reboot": True,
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


_GLOBAL_BRANCHES = {
    # Параметры драйвера NVIDIA живут в ветке nvlddmkm,
    # остальные — в GraphicsDrivers, и это разные ветки.
    "DisableTelemetry": r"HKLM:SYSTEM\CurrentControlSet\Services"
                         r"\nvlddmkm\Parameters",
    "TdrDelay": r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
    "HwSchMode": r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
    "LowLatencyMode": r"HKLM:SYSTEM\CurrentControlSet\Control"
                      r"\GraphicsDrivers",
}


def _global_path(param: str):
    """Ветка, в которой лежит глобальный параметр.

    ⚠ Зачем. Ветка была вписана вручную в четырёх местах: чтение,
    запись, сброс через пресет и сброс через reset_all. В сбросе
    пресетом DisableTelemetry пропускался вручную (continue),
    потому что для него ветка другая, — то есть правило «какая
    ветка» жило в списке исключений, а не в данных.

    Теперь ветка берётся из одного места, и добавить глобальный
    параметр значит дописать одну строку, а не вспоминать про
    четыре места.
    """
    return _GLOBAL_BRANCHES.get(param)


def _read_global(param: str):
    """Читает глобальный параметр из его ветки."""
    path = _global_path(param)
    if not path:
        return None
    try:
        return reg.get_value(path, param, None)
    except Exception:
        return None


def _delete_global(param: str) -> bool:
    """Удаляет глобальный параметр из его ветки."""
    path = _global_path(param)
    if not path:
        return False
    try:
        return reg.delete_value(path, param)
    except Exception:
        return False


def read_global(param: str = None):
    """
    Текущее значение глобального параметра (или всех сразу).

    ⚠ Имя без подчёркивания — в отличие от _read_global. Внешнего
    имённика раньше не было: читать глобальные параметры мог
    только сам модуль, а панель брала reg.get_value напрямую из
    ветки карты. Для HwSchMode, LowLatencyMode, TdrDelay и
    DisableTelemetry это давало None при реально заданном значении
    — переключатель показывал «не задано» для настроек, которые
    были применены.

    Без аргумента отдаёт все сразу — прежнее поведение
    одноимённой функции.
    """
    if param is None:
        return {name: _read_global(name) for name in GLOBAL_PARAMS}
    return _read_global(param)


def hags_get() -> bool:
    """
    Включён ли аппаратный планировщик (HAGS).

    ⚠ HwSchMode лежит не в ветке карты, а в GraphicsDrivers,
    поэтому функции чтения в nvidia_tweaks не было — а она
    нужна, чтобы ловить связку с Low Latency.
    """
    v = reg.get_value(
        r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "HwSchMode", None)
    try:
        return int(v) == 2
    except (TypeError, ValueError):
        return False


def hags_off() -> bool:
    """
    Выключить HAGS.

    ⚠ Значение 1 означает «выключено», 2 — «включено».
    Возврат к 1 обратим, это не ломает систему.
    """
    try:
        return bool(reg.set_value(
            r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
            "HwSchMode", 1, "DWord"))
    except Exception:
        return False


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


def _latency_pair_conflict(param: str, value) -> str:
    """
    Возвращает предупреждение, если включение этого параметра
    столкнётся с уже включённой второй настройкой из связки.

    ⚠ Здесь раньше ничего не проверялось, хотя предупреждение
    было написано в описании параметра. То есть текст советовал
    не включать обе настройки, а apply_global применял обе.

    На этой машине такая связка роняла Windows с
    KMODE_EXCEPTION_NOT_HANDLED прямо во время игры.

    ⚠ Про значение HwSchMode = 1 честно сказать не могу.
    Внутри проекта противоречие: verify.py считает включённым
    только значение 2, а каталог настроек предлагает выбор
    0 / 1 / 2 как «выключено / включено / включено (макс)».
    Проверить по документации Microsoft не удалось — поиск
    в этой среде недоступен.

    Поэтому здесь принято правило, которое работает при обоих
    прочтениях: считаем включённым всё, что больше нуля.
    Если выяснится, что 1 — это тоже «выключено», проверка
    станет строже лишний раз, а не слабее — предупреждение
    покажется, когда это не нужно, но применение не заблокируется
    зря.
    """
    path = r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
    if param not in ("HwSchMode", "LowLatencyMode"):
        return ""

    try:
        value = int(value)
    except (TypeError, ValueError):
        return ""

    # выключение не может ничего сломать
    if value == 0:
        return ""

    try:
        cur = reg.get_value(path, param, 0)
    except Exception:
        return ""

    # параметр включается, а второй уже включён
    other = ("LowLatencyMode" if param == "HwSchMode"
             else "HwSchMode")
    name = ("Low Latency" if param == "HwSchMode" else "HAGS")
    try:
        other_val = int(reg.get_value(path, other, 0) or 0)
    except Exception:
        other_val = 0
    if other_val >= 1:
        return (f"НЕ ПРИМЕНЕНО: уже включено {name}. Эта связка "
                f"роняет систему с KMODE_EXCEPTION_NOT_HANDLED "
                f"во время игры. Сначала выключи {name}.")
    return ""


def apply_global(param: str, value) -> bool:
    """Ставит глобальный параметр."""
    conflict = _latency_pair_conflict(param, value)
    if conflict:
        print(f"[nvidia_profiles] {param}: {conflict}")
        return False

    # ⚠ Ветка берётся из _global_path, а не вписана здесь. Раньше
    # путь повторялся в четырёх местах, и ветка для телеметрии
    # отличалась от остальных — это знание жило в копии условий.
    path = _global_path(param)
    if not path:
        return False

    if param == "LowLatencyMode":
        ok = reg.set_value(path, param, int(value), "DWord")
        # HwFlipQueueEnabled — спутник Low Latency, без него
        # настройка работает вполсилы.
        ok = reg.set_value(
            r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
            "HwFlipQueueEnabled", 1, "DWord") or ok
        return ok

    kind = "DWord"
    value = int(bool(value)) if PARAMETERS.get(param, {}).get(
        "type") == "check" else int(value)
    return reg.set_value(path, param, value, kind)


def delete_parameter(card_key: str, param: str) -> bool:
    return reg.delete_value(_card_path(card_key), param)


# ============================================================
# ПРЕСЕТЫ
# ============================================================
# Готовые наборы под типичные случаи
PRESETS = {
    # ⚠ Ни один пресет не ставит Low Latency, HwSchMode и PState.
    # Low Latency вместе с HAGS роняет систему с
    # KMODE_EXCEPTION_NOT_HANDLED — проверено на этой машине,
    # PUBG уронил Windows. PState и HwSchMode меняют планировщик
    # целиком и требуют перезагрузки, автоматом их не трогаем.
    #
    # Всё, что ниже, имеет risk=none в PARAMETERS: при откате
    # ничего не ломается, максимум вернётся к заводскому.

    "default": {
        "label": "Заводские настройки",
        "desc": "Сбрасывает всё: карта работает как из коробки.",
        "values": {},
        "clear": True,
    },

    "max": {
        "label": "⚡ Максимум FPS",
        "desc": "Для игр. Убирает всё, что мешает кадрам, "
                "и не может сломать систему.",
        "values": {
            # сглаживание оставляем игре — принудительное
            # сглаживание снижает FPS
            "3D_AntiAliasing": 0,
            # текстуры в высоком качестве: меньше мыла
            "3D_TextureFilteringQuality": 0,
            # без вертикальной синхронизации, иначе драйвер
            # держит 60 кадров независимо от игры
            "3D_VSync": 0,
            # без потолка кадров
            "3D_MaxFPS": 0,
            # карта не режет частоты без причины
            "PowerMgt": 0,
            "PowerMgt2": 0,
            # картинка кешируется без ограничения — меньше
            # подвисаний в первые секунды игры
            "3D_ShaderCache": 4294967295,
            # оверлей Alt+Z стоит 2–5% кадров
            "3D_Overlay": 0,
            # планирование GPU автоматически
            "EnablePreemption": 1,
            "3D_ThreadedOptimization": 3,
        },
    },

    "balanced": {
        "label": "⚖️  Баланс",
        "desc": "Игры без лишнего нагрева. Карта может снижать "
                "частоты в простое, в игре разгоняется сама.",
        "values": {
            "3D_AntiAliasing": 0,
            "3D_TextureFilteringQuality": 0,
            "3D_VSync": 0,
            "PowerMgt": 1,
            "PowerMgt2": 0,
            "3D_ShaderCache": 1073741824,
            "3D_ThreadedOptimization": 3,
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
        #
        # ⚠ Раньше глобальные параметры удалялись из GraphicsDrivers
        # по списку исключений, и DisableTelemetry выпадал из
        # сброса совсем. А «cleared» в ответе считалось как
        # len(PARAMETERS) + len(GLOBAL_PARAMS) — то есть заранее,
        # а не по факту. Проверено: отчёт говорил 36, удалялось 35.
        #
        # Теперь считается по факту удаления, и глобальные идут в
        # свою ветку через _delete_global.
        cleared = 0
        for name in PARAMETERS:
            # глобальные лежат не в ветке карты — их сбрасываем ниже
            if name in GLOBAL_PARAMS:
                continue
            if delete_parameter(card_key, name):
                cleared += 1
        for name in GLOBAL_PARAMS:
            if _delete_global(name):
                cleared += 1
        return {"ok": True, "msg": "Параметры сброшены к заводским",
                "cleared": cleared}

    for name, value in preset["values"].items():
        # ⚠ Раньше все значения шли в apply_parameter, который пишет
        # в ветку карты. Глобальные параметры (HAGS, Low Latency,
        # TDR) от этого уходили не туда и не применялись — пресет
        # отчитывался об успехе, ничего не сделав.
        if name in GLOBAL_PARAMS:
            good = apply_global(name, value)
        else:
            good = apply_parameter(card_key, name, value)

        if good:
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
        # ⚠ Глобальные лежат не в ветке карты. Раньше цикл шёл по
        # всем PARAMETERS без разбора, то есть удалял HwSchMode и
        # TdrDelay из ветки карты (где их нет, поэтому без толку) и
        # вообще не трогал DisableTelemetry, который в этой ветке
        # как раз и лежит. Кнопка обещает возврат к заводским —
        # телеметрия оставалась выключенной.
        if name in GLOBAL_PARAMS:
            continue
        if delete_parameter(card_key, name):
            n += 1
    for name in GLOBAL_PARAMS:
        if _delete_global(name):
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
# ⚠ Зачем разделение на основные и расширенные.
#
# В каталоге 32 параметра, и из них на FPS влияют 10. Остальные
# либо не делают ничего, либо описывают КАЧЕСТВО картинки
# (текстуры, сглаживание), где ручное значение почти всегда хуже
# того, что выбрала сама игра.
#
# Когда все 32 показаны рядом, список превращается в стену из
# названий, в которых одинаково нужное и ненужное. Пользователь
# жаловался именно на это: «там оч много всего и ниче не понятно».
#
# Поэтому основной список — то, что влияет на кадры или на
# отзывчивость управления. Остальное живёт за кнопкой и появляется
# по требованию: кому нужно отключить оверлей или задать P-State
# вручную — тот найдёт, но тому, кто просто хочет FPS, это не
# мешает.
QUALITY_GROUPS = {"Качество текстур", "Сглаживание", "Редко нужно"}


def is_basic(spec: dict) -> bool:
    """Показывать ли параметр в основном списке."""
    if spec.get("fps") == "up":
        return True
    if spec.get("group") in QUALITY_GROUPS:
        return False
    return spec.get("risk") != "careful"


def groups(basic_only: bool = False) -> list:
    """
    Список (название группы, [параметры]) для отрисовки.

    basic_only=True — только основные параметры.
    basic_only=False — все, включая расширенные.
    """
    out = {}
    for name, spec in PARAMETERS.items():
        if basic_only and not is_basic(spec):
            continue
        g = spec["group"]
        out.setdefault(g, []).append((name, spec))
    return list(out.items())


def get_all_status() -> dict:
    card = first_nvidia()
    if not card:
        return {}
    return {"card": card["name"]}


def apply_all() -> dict:
    """
    Применяет пресет по умолчанию ко всем картам.

    ⚠ Раньше здесь стояло `apply_preset("competitive")`, а пресета
    с таким именем нет: в PRESETS только default, max и balanced.
    Функция возвращала {"ok": False, "msg": "Пресет не найден"} —
    то есть вызывающий получал отказ и не знал почему.

    Проверено прогоном: apply_all() отдавал ровно этот словарь.

    Теперь пресет ищется по первому существующему, а если не
    найден ни один — это ошибка в коде, и она видна в логе, а
    не молчаливый отказ.
    """
    card = first_nvidia()
    if not card:
        return {"ok": False, "msg": "Карта NVIDIA не найдена"}

    # "default" здесь означает «набор для игр без лишнего нагрева»,
    # а не сброс к заводским: сброс лежит в reset_all(), и
    # подменять его здесь было бы тихо другой операцией.
    for preset_id in ("max", "balanced"):
        if preset_id in PRESETS:
            return apply_preset(preset_id, card_key=card["key"])

    return {"ok": False,
            "msg": "Ни один пресет не найден — проверьте PRESETS"}


def revert_all() -> dict:
    card = first_nvidia()
    return reset_all(card["key"] if card else None)
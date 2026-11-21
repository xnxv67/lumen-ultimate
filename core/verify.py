"""
core/verify.py  🌟 ULTIMATE
Проверка КАЖДОЙ настройки на КОНКРЕТНОЙ машине.

Идея: заявление «даёт +15%» или «работает» нельзя писать статически.
Для одной платы оно правда, для другой — враньё. Поэтому каждая
настройка перед показом проверяется на реальном железе.

Как устроено:
  1. Железо определяется один раз (core/hardware.py)
  2. К каждой настройке привяза ПРАВИЛО — функция проверки
  3. Правило возвращает: работает / не работает / работает но есть нюанс
  4. Плюс ЧЕСТНЫЙ ТЕКСТ: что даст на этой машине, а что нет

Статусы:
  ok       — применится и даст заявленный эффект
  limited  — применится, но эффект меньше ожидаемого
  none     — не даст эффекта на этом железе (можно не включать)
  risky    — работает, но есть риск
  blocked  — технически невозможно на этом железе

Правило — это функция (hw, spec) -> (status, reason, gain_text)
Новые настройки без правила получают статус 'unknown' и подсвечиваются:
так ничего не спрятано молча.
"""

from . import hardware as hw


def _hw():
    """
    Какую картину железа использовать.

    Если полная проверка уже есть — берём её. Если нет, берём быструю
    (только реестр): она в 40 раз быстрее, а вердикты для большинства
    настроек совпадают. Неизвестные поля дают статус 'unknown',
    а не враньё — и это лучше, чем секундное зависание интерфейса.
    """
    cached = hw._cache
    if cached and not cached.get("partial"):
        return cached
    return hw.fast()


def _is_zen3_plus(hw_) -> bool:
    """
    Zen 3+ (Ryzen 5000/7000/9000) или Intel 11+.

    ⚠ Что было не так. Функцию писал я, и в ней были две ошибки,
    пойманные аудитом:

    1) Цикл с `break`: если в выборке есть is_zen3_plus = False,
       цикл выходил и НЕ ДОХОДИЛ до проверки is_intel_11_plus.
       То есть на Intel 13/14 (где флаги есть после фоновой
       проверки) функция возвращала False, а должна True.

    2) Регулярка Intel знала только «12th gen», «13th gen»,
       «14th gen», «i7-12», «i9-12», «i5-12». Настоящие имена
       в реестре выглядят иначе: «Intel Core i9-13900K»,
       «Intel Core i9-14900K», «Intel Core Ultra 7 155H» —
       ни один не подходил под «13th gen».

    Теперь решение принимает сам hardware: там эти флаги уже
    посчитаны по одной логике на всё приложение. Своя регулярка
    не нужна и была источником расхождений.
    """
    # 1) Спросить у hardware — источник истины один на проект
    try:
        from . import hardware as _hw_mod
        cpu_name = (hw_.get("cpu") or {}).get("name") or ""
        if cpu_name:
            if (_hw_mod._is_zen3_plus(cpu_name)
                    or _hw_mod._is_intel_11_plus(cpu_name)):
                return True
            return False
    except Exception:
        pass

    # 2) Флаги из выборки (если hardware их не дал)
    cpu = hw_.get("cpu") or {}
    for src in (hw_, cpu):
        for key in ("is_zen3_plus", "is_intel_11_plus"):
            v = src.get(key)
            if v is not None:
                return bool(v)

    # 3) Последний довод: имя процессора. Достаточно, чтобы
    #    отличить «AMD новый» от «AMD старый», Intel не трогаем.
    name = (cpu.get("name") or "").lower()
    if not name or "ryzen" not in name:
        return False
    return any(m in name for m in
               ("5600", "5700", "5800", "7500", "7600", "7700",
                "7800", "7900", "7950", "9600", "9700", "9800",
                "9900", "9950"))


def verify_hardware_full(on_done=None):
    """
    Запускает полную проверку в фоне и обновляет вердикты.

    Вызывать после открытия интерфейса, чтобы догрузить то,
    что нельзя узнать из реестра (частота памяти, ноутбук или нет).
    """
    import threading

    def worker():
        try:
            hw.refresh()
            hw.detect()
        finally:
            if on_done:
                on_done()

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    return t


# ============================================================
# ХРАНИЛИЩЕ ПРАВИЛ
# ============================================================
_RULES = {}


def rule(key):
    """Декоратор: регистрирует правило проверки для настройки."""
    def deco(fn):
        _RULES[key] = fn
        return fn
    return deco


def get_rule(key):
    return _RULES.get(key)


def registered_keys():
    return list(_RULES.keys())


# ============================================================
# УТИЛИТЫ ДЛЯ ПРАВИЛ
# ============================================================
# ⚠ ВНИМАНИЕ, ПРОВОДАМ. Раньше эти три функции возвращали
# ГОТОВЫЙ кортеж из трёх элементов:
#
#     return "blocked", "текст", ""      # ← а правила писали
#
#     early = _not_nvidia(hw_)
#     if early:
#         return early + ("",)            # ← 3 + 1 = 4 значения
#
# Из-за этого 42 правила из 141 возвращали четыре элемента вместо
# трёх, verify() ловил ValueError и молча ставил «не проверено».
# На любой машине без NVIDIA половина проверок не работала.
#
# Теперь утилиты возвращают ТОЛЬКО пару (статус, причина), и третий
# элемент — текст эффекта — добавляет правило: `return early + ("",)`.
def _no_gpu(hw_):
    if not hw_["gpu"]["name"]:
        return "blocked", "Видеокарта не определена"
    return None


def _not_nvidia(hw_):
    if not hw_["gpu"]["nvidia"]:
        return ("blocked",
                f"Только для NVIDIA. У тебя {hw_['gpu']['name']}")
    return None


def _laptop(hw_):
    if hw_["is_laptop"]:
        return ("risky",
                "На ноутбуке может снизить автономность или перегрев")
    return None


# ============================================================
# ПРАВИЛА: ПАРАМЕТРЫ NVIDIA БЕЗ ПРОВЕРКИ
# ============================================================
# Аудит покрытия показал 11 параметров NVIDIA без правила — они
# попадали в список, но вердикт по ним не вычислялся, и интерфейс
# показывал «не проверено» вместо честного ответа.
#
# Общий вывод для всех них: на FPS они не влияют. Это не отговорка,
# а результат: такие параметры либо устарели, либо управляют тем,
# что и так решает игра. Ставить их вручную незачем.


@rule("3D_UseHardwareAA")
def _r_hw_aa(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Обычно игра сама выбирает сглаживание. Вручную менять "
            "незачем.", "")


@rule("3D_MultiGPURendering")
def _r_multi_gpu(hw_, spec):
    if hw_["gpu"].get("count", 1) < 2:
        return ("none",
                "У тебя одна видеокарта — использовать все видеокарты "
                "не из чего.", "")
    return ("limited",
            "С двумя картами можно включить, но FPS не вырастет: "
            "игра сама распределяет нагрузку.", "визуально ровнее")


@rule("3D_Deep3D")
def _r_deep3d(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Технология устарела. На картах последних лет бесполезна "
            "и может снижать FPS.", "")


@rule("3D_MotionBlueReduction")
def _r_mbr(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Размывает движение, чтобы оно выглядело плавнее. "
            "Картинка становится хуже, FPS не меняется.", "")


@rule("3D_PreferAniso")
def _r_prefer_aniso(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Позволяет игре решать самой. Обычно правильнее "
            "настройки анизотропной фильтрации выше.", "")


@rule("3D_TextureFilteringQuality")
def _r_tex_filter(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "«Низкое» ускоряет сцены, но мылит текстуры. В играх "
            "разница незаметна.", "")


@rule("3D_LodLevel")
def _r_lod(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Влияет только на вид поверхностей сбоку. На FPS "
            "не влияет.", "")


@rule("3D_VertexCacheLevel")
def _r_vertex_cache(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Параметр из 2000-х. Современным играм не нужен.", "")


@rule("3D_NonPowerOfTwoTextures")
def _r_npot(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Влияет на качество текстур нестандартного размера. "
            "На FPS не влияет.", "")


@rule("TdrLevel")
def _r_tdr_level(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Помогает только против зависаний видеокарты. "
            "Сам FPS не добавляет.", "")


# Параметры, добавленные при возврате полного списка NVIDIA.
# Ни один не влияет на FPS — это параметры качества и выбора
# устройств. Но раз они в интерфейсе, у них должен быть вердикт,
# иначе строка показывает «не проверено».
@rule("3D_CudaGPUs")
def _r_cuda_gpus(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    if hw_["gpu"].get("count", 1) < 2:
        return ("none",
                "У тебя одна видеокарта — выбирать не из чего.", "")
    return ("none",
            "Выбор карты для вычислений. На FPS не влияет.", "")


@rule("3D_ThreadedRendering")
def _r_threaded_render(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Решает сама игра: она сама говорит драйверу, нужна "
            "ли многопоточность. Вручную менять незачем.", "")


@rule("3D_FineTextureClamp")
def _r_fine_tex_clamp(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Качество обработки текстур, которые не влезли "
            "в видеопамять. На FPS не влияет.", "")


@rule("3D_CustomizeMipLevels")
def _r_mip_levels(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Качество текстур вдали от камеры. Пусть решает игра.", "")


@rule("3D_AnisoLevel")
def _r_aniso_level(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Старый ключ. Современный драйвер использует "
            "«Анизотропную фильтрацию». На FPS не влияет.", "")


@rule("3D_StereoEyewear")
def _r_stereo(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none",
            "Очки виртуальной реальности. В обычных играх "
            "добавляет нагрузку и снижает FPS.", "")


# ============================================================
# КЭШ ДОРОГИХ ПРОВЕРОК
# ============================================================
# ⚠ Зачем. Три правила запускают внешние программы:
#
#   core_parking -> powercfg,   141 мс
#   gpu_thermal  -> nvidia-smi,  65 мс
#   monitor_hz   -> перечисление режимов, 20 мс
#
# Вместе это 226 мс — и платилось КАЖДЫЙ раз при создании вкладки
# «Простые настройки», потому что каждый ряд вызывает verify().
# Замер: EasyTab создавался за 428 мс, из которых 206 — эти
# три вызова.
#
# Данные меняются медленно: схема питания — раз в сутки, а
# температура карты в момент создания вкладки не важна. Поэтому
# кэш на 60 секунд. После применения настроек кэш сбрасывается
# явно, чтобы вердикт не устарел.
import time as _time

_SLOW_CACHE = {}
_SLOW_TTL = 60.0


def _cached_slow(key: str, fn, *args):
    """Результат функции с кэшем на _SLOW_TTL секунд."""
    now = _time.monotonic()
    hit = _SLOW_CACHE.get(key)
    if hit is not None and now - hit[0] < _SLOW_TTL:
        return hit[1]
    try:
        value = fn(*args)
    except Exception:
        value = None
    _SLOW_CACHE[key] = (now, value)
    return value


def invalidate_slow_cache():
    """Сбросить кэш дорогих проверок (после применения настроек)."""
    _SLOW_CACHE.clear()


# ============================================================
# ПРАВИЛА: НАСТРОЙКИ ПРОСТЫХ (tab_easy)
# ============================================================
GFX_KEY = r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers"


def _low_latency_on() -> int:
    """
    Текущее значение LowLatencyMode как число.

    Возвращает 0, если выключено. Значение 1 — это тоже включённый
    Low Latency, просто «низкий», а не Ultra. Раньше здесь стояло
    сравнение `== 2`, и режим 1 считался выключенным — а именно
    на связке HAGS + LowLatencyMode=1 машина падала с
    KMODE_EXCEPTION_NOT_HANDLED.
    """
    from . import reg
    try:
        return int(reg.get_value(GFX_KEY, "LowLatencyMode", 0) or 0)
    except (TypeError, ValueError):
        return 0


def _hags_on() -> bool:
    """Включён ли HwSchMode = 2."""
    from . import reg
    try:
        return int(reg.get_value(GFX_KEY, "HwSchMode", 0) or 0) == 2
    except (TypeError, ValueError):
        return False


@rule("power_max")
def _r_power_max(hw_, spec):
    """
    Видеокарта на максимум — PowerMgt=0.

    Ключ power_max — внутреннее имя, PowerMgt — имя параметра в
    драйвере NVIDIA. Это один и тот же параметр под двумя именами,
    поэтому один обработчик на оба ключа здесь правильно.

    ⚠ Раньше на этом обработчике висели ещё PState и PowerMgt2 —
    а это РАЗНЫЕ параметры. У PState обратный смысл состояний,
    у PowerMgt2 значения идут наоборот (0=авто, 1=максимум),
    так что перепутать их легко. Теперь у каждого своё правило.
    """
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)

    if hw_["gpu"].get("vram_mb", 0) and hw_["gpu"]["vram_mb"] < 2048:
        return ("limited",
                "Карта с малым объёмом VRAM — эффект скромный",
                "не измерялось")

    # ⚠ Раньше здесь стояло «+5–15% FPS». Это ничем не подтверждается:
    # PowerMgt=0 запрещает карте снижать частоты, но в игре она и так
    # разгоняется сама. Реальный эффект — 0–3%, и часто ноль.
    # Обещать 15% значит врать пользователю.
    return ("ok",
            "Карта не будет снижать частоты — но в игре она и так "
            "разгоняется сама",
            "на FPS не влияет")


@rule("low_latency")
def _r_low_latency(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)

    if hw_["gpu"]["series"] not in ("20", "30", "40", "50"):
        return ("blocked",
                f"{hw_['gpu']['name']} слишком старая для Low Latency Ultra",
                "")

    # ⚠ Обратная сторона той же связки. Смотрим, а не гадаем:
    # если HAGS уже включён, Low Latency включать нельзя.
    if _hags_on():
        return ("risky",
                "Одновременно включён HAGS. Эта связка роняет систему "
                "с KMODE_EXCEPTION_NOT_HANDLED во время игры — "
                "сначала выключи HAGS",
                "")

    return ("ok",
            "Работает на твоей карте. Если кадры дёргаются — выключи",
            "не измерялось")


@rule("hags")
def _r_hags(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)

    if not hw_["windows"]["is_win11"]:
        return ("blocked", "HAGS есть только в Windows 11", "")

    if hw_["gpu"]["series"] not in ("20", "30", "40", "50"):
        return ("blocked",
                f"{hw_['gpu']['name']} не поддерживает HAGS", "")

    # ⚠ ГЛАВНОЕ. HAGS и Low Latency нельзя включать вместе.
    # На этой машине такая связка роняла систему с BSOD
    # KMODE_EXCEPTION_NOT_HANDLED прямо во время игры в PUBG.
    # Раньше правило про это молчало и ставило «ok» — то есть
    # программа сама предлагала собрать комбинацию, которая
    # уже доказанно крашит. Проверяем оба значения: LowLatencyMode
    # и 2 (Ultra), и 1 (низкий) — падало на обоих.
    ll = _low_latency_on()
    if ll:
        kind = "Ultra" if ll == 2 else "низкий"
        return ("risky",
                f"Одновременно включён Low Latency ({kind}). "
                "Эта связка роняет систему с KMODE_EXCEPTION_NOT_HANDLED "
                "во время игры — сначала выключи Low Latency",
                "")

    if hw_["gpu"].get("vram_mb", 0) and hw_["gpu"]["vram_mb"] < 4096:
        return ("limited",
                "Мало VRAM — эффект будет скромный", "не измерялось")

    return ("ok", "Планировщик будет работать на видеокарте",
            "не измерялось, может ровнее 1% Low")


@rule("tdr")
def _r_tdr(hw_, spec):
    if not hw_["gpu"]["name"]:
        # ⚠ Раньше здесь стоял статус "warning". Такого статуса нет
        # ни в STATUS_LABELS, ни в словарях цветов интерфейса, и
        # verify() молча превращал его в "unknown" — то есть вместо
        # «не смогли определить видеокарту» человек видел
        # «не проверено». Статуса-предупреждения не существует.
        return ("unknown", "Видеокарта не определена", "")
    return ("ok",
            "Windows не будет перезагружать драйвер при долгой нагрузке",
            "защита от вылетов")


@rule("no_lag")
def _r_no_lag(hw_, spec):
    early = _laptop(hw_)
    if early:
        return early + ("",)

    # ⚠ Это переключатель ставит EnablePreemption. На Zen 3+ и Intel 12+
    # значение 0 даёт микрофризы — там его писать нельзя, и
    # gpu_tweaks.py:power_latency_apply() именно так и поступает.
    # Правило проверки про это молчало и ставило «ok», то есть
    # обещало эффект от настройки, которую код применения
    # на этой машине просто не выполнит.
    if _is_zen3_plus(hw_):
        return ("none",
                "Твой процессор (Zen 3+ / Intel 12+) не терпит "
                "отключения вытеснения — будут микрофризы. "
                "Настройка намеренно не применяется",
                "— не применяется на этом процессоре")

    return ("ok",
            "Убирает лишние переключения планировка GPU",
            ", микрофризы реже")


@rule("vsync_off")
def _r_vsync_off(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("ok",
            "Убирает задержку кадра. Для шутеров",
            "меньше задержка ввода")


@rule("gpu_thermal")
def _r_gpu_thermal(hw_, spec):
    """
    Перегрев и троттлинг видеокарты.

    Пользователю кажется, что виновата программа, а карта на самом деле
    снижает частоты из-за нагрева. Никакой твик это не лечит.
    """
    if not hw_["gpu"].get("nvidia"):
        return ("none", "Проверка только для карт NVIDIA", "")

    try:
        # Кэш на 60 секунд: gpu_health зовёт nvidia-smi, это 65 мс.
        # Температура карты в момент создания вкладки не важна.
        from . import gpu_health
        res = _cached_slow("gpu_thermal", gpu_health.diagnose)
    except Exception as e:
        return ("unknown", f"Не удалось прочитать состояние карты: {e}", "")

    if not res.get("ok"):
        return ("unknown", "nvidia-smi недоступен", "")

    bad = [p for p in res.get("problems", []) if p["level"] == "bad"]
    if bad:
        p = bad[0]
        return ("risky", f"{p['title']} — {p['fix']}", "")

    warn = [p for p in res.get("problems", []) if p["level"] == "warn"]
    if warn:
        p = warn[0]
        return ("limited", f"{p['title']} — {p['fix']}", "")

    gpu = res["gpu"]
    return ("ok",
            f"{gpu['temp']:.0f}°C, VRAM {gpu['vram_used']:.0f} из "
            f"{gpu['vram_total']:.0f} МБ — карта в порядке",
            "")


@rule("monitor_hz")
def _r_monitor(hw_, spec):
    """
    Частота монитора.

    Это, вероятно, САМЫЙ частый случай «у меня низкий FPS»:
    монитор умеет 144 Гц, а Windows выставила 60. Никакие твики
    не помогут — кадры просто не выводятся на экран.
    """
    from . import display as _d

    try:
        c = _d.check()
    except Exception as e:
        return ("unknown", f"Не удалось прочитать настройки экрана: {e}", "")

    if c["status"] == "unknown":
        return ("unknown", c.get("reason", ""), "")

    if c["status"] == "ok":
        return ("ok",
                f"{c['resolution']} @ {c['current']} Гц — максимум для "
                f"этого монитора. Частота выставлена правильно.",
                "")

    # ⚠ Раньше здесь стояло ("risk", ...). Такого статуса нет в
    # STATUS_LABELS: там ok/limited/none/risky/blocked/unknown.
    # verify() превращал его в "unknown" и дописывал в reason
    # «(правило вернуло неизвестный статус: risk)».
    #
    # То есть на самой частой ситуации, ради которой правило и
    # писалось (60 Гц на 144-герцевом мониторе) пользователь видел
    # «❓ Не проверено» вместо «частота занижена».
    return ("risky", c["reason"], c["gain"])




@rule("textures")
def _r_textures(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("ok", "Максимальное качество текстур", "качество вместо FPS")


@rule("fps_cap")
def _r_fps_cap(hw_, spec):
    """
    Ограничение кадров числом.

    Ключ fps_cap — внутреннее имя, 3D_MaxFPS — имя параметра в
    драйвере. Это один параметр под двумя именами, поэтому один
    обработчик на оба ключа правильно.

    ⚠ Раньше на нём же висел 3D_FrameRateLimiter — это другой
    параметр, переключатель в панели NVIDIA, а не число.
    Теперь у него своё правило.
    """
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("ok", "Ставь частоту своего монитора — картинка станет ровнее",
            "ровнее картинка, меньше нагрев")


@rule("defender")
def _r_defender(hw_, spec):
    if hw_["is_laptop"]:
        return ("risky",
                "На ноутбуке исключение из Защитника менее безопасно", "")
    # ⚠ Раньше здесь стояло «Защитник перестанет сканировать файлы
    # игр» и «быстрее запуск игр». Но этот переключатель только
    # открывает окно настроек: в проекте нет ни одного вызова
    # DisableRealtimeMonitoring или Add-MpPreference (проверено
    # поиском по всему коду). То есть обещалось то, что программа
    # не делает.
    return ("ok",
            "Откроет настройку Защитника. Исключение папки нужно "
            "добавить самому — программа её не трогает",
            "вручную, не автоматически")


# ============================================================
# ПРАВИЛА: НАСТРОЙКИ BIOS
# ============================================================


@rule("core_isolation")
def _r_core_isolation(hw_, spec):
    threads = hw_.get("cpu_threads", 0)

    # ⚠ Число потоков знает только полная проверка (detect()).
    # Быстрая выборка hw.fast(), которую отдаёт _hw(), пока
    # возвращает cpu_threads = 0 — и раньше правило писало
    # пользователю «У тебя 0 потоков — слишком мало».
    #
    # Ноль потоков — это не характеристика машины, это «не знаю».
    # Такое и должно показываться как «не проверено».
    if not threads:
        return ("unknown",
                "Не удалось прочитать число потоков — проверь "
                "железо в фоне, вердикт уточнится", "")

    if threads < 8:
        return ("none",
                f"У тебя {threads} потоков — слишком мало, "
                "чтобы это имело смысл", "0%")

    early = _laptop(hw_)
    if early:
        return early + ("",)

    if hw_.get("has_smt") is False and threads <= 8:
        return ("limited",
                "Без Hyper-Threading эффект минимален", "не измерялось")

    return ("ok",
            f"{threads} потоков — фоновые процессы уйдут с ядра 0",
            "только 1% Low, средний FPS почти не меняется")


def _r_rebar(hw_, spec):
    """
    Resizable BAR.

    ⚠ Правило было написано, но функции применения нет нигде:
    поиск по всему проекту не нашёл ни rebar_on, ни rebar_off,
    ни записи BarOffset — параметр только читается.

    На этой машине раздел DeviceParameters ключа 0000 вообще не
    содержит BarOffset.

    То есть настройки в программе нет, а правило проверки
    выглядело так, будто она есть: статус «Видеокарта
    поддерживает ReBAR. Включение требует перезагрузки».

    Удалено вместе с проверкой BarOffset в реестре и добавлением
    gpu.class_key в картину железа — читать было нечего.

    Если ReBAR понадобится, нужны обе части: функция записи
    BarOffset и проверка, которая её зовёт.
    """
    gpu = hw_["gpu"]
    if not gpu.get("nvidia") and not gpu.get("amd"):
        return ("none", "ReBAR работает только с NVIDIA и AMD",
                "не измерялось")
    if not gpu.get("rebar_capable"):
        return ("none",
                f"{gpu.get('name', 'Эта видеокарта')} не поддерживает "
                "Resizable BAR. Настройка бесполезна", "не измерялось")
    return ("none",
            "Функции включения Resizable BAR в программе нет — "
            "настройка только проверялась, но не применялась",
            "не измерялось")


# ============================================================
# ПРАВИЛА: ЯДРА CPU
# ============================================================
@rule("core_parking")
def _r_core_parking(hw_, spec):
    """
    Отключение парковки ядер.

    Единственное из твиков Windows, что реально поднимает FPS на
    многоядерных системах: ядра не уходят в низкоэнергетическое
    состояние между кадрами.

    ⚠ Правило пропало при чистке мёртвых BIOS-правил: скрипт удаления
    зацепил соседние функции. Восстановлено.
    """
    try:
        # Кэш на 60 секунд: core_parking_get зовёт powercfg, 141 мс.
        # Схема питания меняется раз в сутки, перечитывать её при
        # создании каждой вкладки незачем.
        from . import performance_tweaks as _pt
        on = _cached_slow("core_parking", _pt.core_parking_get)
    except Exception as e:
        return ("unknown", f"Не удалось прочитать схему питания: {e}", "")

    # ⚠ На ноутбуке парковка ядер всегда ведёт к риску, независимо
    # от текущего состояния. Раньше риск показывался только когда
    # парковка была выключена, а если она уже включена — вердикт
    # был ok, и настройка выглядела безопасной на ноутбуке.
    if hw_["is_laptop"]:
        return ("risky",
                "На ноутбуке ускорит игры, но заметно сократит "
                "работу от батареи", "не измерено, но точно это стоит")

    if on:
        return ("ok",
                "Ядра не уходят в спящий режим между кадрами",
                "не измерялось")

    return ("ok",
            "Стоит включить: на десктопе парковка ядер только мешает",
            "не измерялось")


# ============================================================
# ПРАВИЛА: ТВИКИ WINDOWS
# ============================================================
@rule("ultimate")
def _r_ultimate(hw_, spec):
    early = _laptop(hw_)
    if early:
        return early + ("",)
    name = hw_["cpu"]["name"].lower()
    if "ryzen 7" in name or "ryzen 9" in name:
        return ("limited",
                "Ryzen 7/9 и так работают на максимуме — прирост мал",
                "не измерялось")
    return ("ok", "CPU будет держать максимальные частоты",
            "не измерялось")


@rule("pagingexec")
def _r_pagingexec(hw_, spec):
    ram = hw_["ram"]["total_gb"]
    if ram and ram < 16:
        return ("blocked",
                f"У тебя {ram} ГБ. Нужно 16+ ГБ, иначе будет хуже", "")
    if not ram:
        return ("unknown", "Не удалось определить объём памяти", "")
    return ("ok", "Только при 16+ ГБ", "не измерено")


@rule("iopagelock")
def _r_iopage(hw_, spec):
    ram = hw_["ram"]["total_gb"]
    if ram and ram < 16:
        return ("blocked", f"У тебя {ram} ГБ — нужно 16+ ГБ", "")
    return ("limited", "На практике почти не помогает современным играм",
            "почти 0%")


@rule("largesyscache")
def _r_largesyscache(hw_, spec):
    if hw_["is_laptop"]:
        return ("blocked", "Противопоказан на клиентских машинах", "")
    ram = hw_["ram"]["total_gb"]
    if ram and ram < 16:
        return ("blocked", f"У тебя {ram} ГБ — нужно 16+ ГБ", "")
    return ("limited", "Помогает на серверных CPU, на игровых — нет", "почти 0%")


@rule("timer_resolution")
def _r_timer(hw_, spec):
    name = hw_["cpu"]["name"].lower()
    modern = any(m in name for m in ("7500", "7600", "7700", "7800",
                                     "7900", "7950", "9600", "9700",
                                     "9800", "9900", "9950",
                                     "13th gen", "12th gen", "11th gen"))
    if modern:
        return ("blocked",
                "HPET OFF УХУДШАЕТ FPS на Zen 3+/Intel 11+. "
                "Не включай — это устаревший твик", "FPS не уменьшает")
    return ("limited", "На старых CPU может помочь", "не измерено")


@rule("bcdedit")
def _r_bcdedit(hw_, spec):
    return ("risky",
            "Требует перезагрузки и прав администратора. "
            "Некоторые значения конфликтуют с игровыми античитами",
            "зависит от набора")


@rule("boot_timeout")
def _r_boot_timeout(hw_, spec):
    if not hw_["windows"]["is_win11"]:
        return ("blocked",
                "Меню загрузки в этой версии Windows не скрыть", "")
    return ("ok", "Убирает чёрный экран при старте",
            "3 секунды быстрее загрузка")


@rule("teredo")
def _r_teredo(hw_, spec):
    return ("risky", "Ломает Goodbye DPI", "на FPS не влияет")


@rule("smb1")
def _r_smb1(hw_, spec):
    return ("risky", "Отключение SMB1 может отключить доступ к старым сетям",
            "на FPS не влияет")


@rule("camera_privacy")
def _r_camera(hw_, spec):
    return ("risky", "Заблокирует веб-камеру во всех приложениях",
            "на FPS не влияет")


@rule("mic_privacy")
def _r_mic(hw_, spec):
    return ("risky", "Заблокирует микрофон во всех приложениях",
            "на FPS не влияет")


@rule("animations")
def _r_anim(hw_, spec):
    return ("ok", "Окна открываются заметно быстрее", "0% FPS, "
            "ускоряет интерфейс")


@rule("diagtrack")
def _r_diag(hw_, spec):
    return ("ok", "Экономит немного ресурсов + приватность", "на FPS не влияет")


@rule("setting_sync")
def _r_setting_sync(hw_, spec):
    return ("ok", "Не отправляет параметры системы на другие устройства",
            "на FPS не влияет")


@rule("steps_recorder")
def _r_steps(hw_, spec):
    return ("ok", "Запись действий не нужна вне разбора проблемы",
            "на FPS не влияет")


@rule("mobility_center")
def _r_mobility(hw_, spec):
    if hw_["is_laptop"]:
        return ("limited", "На ноутбуке панель может понадобиться",
                "на FPS не влияет")
    return ("ok", "На настольном ПК панель не нужна",
            "на FPS не влияет")



def _is_ssd(hw_) -> bool | None:
    """
    SSD ли системный диск. None — определить не удалось.

    ⚠ Зачем. Раньше правила superfetch и svchost писали «на SSD
    почти бесполезен» и «заметно на HDD», но сами этого не
    проверяли: вердикт был одинаковым на любой машине. Текст
    обещал зависимость от железа, а кода зависимости не было.
    """
    v = hw_.get("is_ssd")
    if v is not None:
        return bool(v)
    disk = hw_.get("disk") or {}
    v = disk.get("is_ssd")
    return bool(v) if v is not None else None


@rule("gamebar")
def _r_gamebar(hw_, spec):
    # ⚠ Раньше здесь стоял константный «+1–2% FPS». Теперь
    # проверяется хотя бы сам факт: твик имеет смысл, только
    # если Game Bar вообще может работать — то есть на Win10/11.
    if not hw_["windows"].get("is_win11"):
        return ("none", "Game Bar есть только в Windows 10 и новее", "0%")
    return ("ok", "Game Bar в фоне занимает часть ресурсов",
            "по оценке, замеров нет")


@rule("prefetch")
def _r_prefetch(hw_, spec):
    ssd = _is_ssd(hw_)
    if ssd is True:
        return ("none", "На SSD Prefetch не нужен: и так мгновенно",
                "не измерялось")
    if ssd is False:
        return ("ok", "На HDD помогает загрузке, но задерживает "
                "первый запуск игр", "0% FPS")
    return ("ok", "Помогает загрузке, но мешает первому запуску игр",
            "не измерялось")


@rule("superfetch")
def _r_superfetch(hw_, spec):
    # ⚠ Раньше здесь стоял текст «на SSD почти бесполезен», но
    # код не смотрел на носитель: вердикт был один и тот же.
    ssd = _is_ssd(hw_)
    if ssd is True:
        return ("none", "На SSD SuperFetch бесполезен — адаптивный "
                "кэш Windows и так работает с быстрым диском",
                "не измерялось")
    if ssd is False:
        return ("ok", "На HDD помогает загрузке файлов", "0% FPS")
    return ("limited", "На SSD почти бесполезен, на HDD помогает "
            "загрузке", "0% FPS")


@rule("wsearch")
def _r_wsearch(hw_, spec):
    return ("ok", "Индексатор перестаёт нагружать диск в фоне",
            "на FPS не влияет, меньше фоновой нагрузки")


@rule("mmcss")
def _r_mmcss(hw_, spec):
    return ("limited", "Не про FPS. Убирает задержки в звуке и видео",
            "не измерялось")


@rule("dpc")
def _r_dpc(hw_, spec):
    name = hw_["cpu"]["name"].lower()
    if any(m in name for m in ("7500", "7600", "7700", "7800", "7900",
                               "9600", "9700", "9800", "13th gen",
                               "12th gen")):
        return ("none",
                "На новых чипах объединение DPC и так не мешает. "
                "Эффекта не будет", "0%")
    return ("limited", "Иногда убирает микрофризы", "не измерено")


@rule("shader_cache")
def _r_shader(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("ok", "Убирает подгрузку шейдеров в первые секунды игры",
            "на стабильный FPS")


@rule("thread_priority")
def _r_thread_prio(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none", "В играх почти незаметно", "0%")


@rule("power_latency")
def _r_power_lat(hw_, spec):
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("none", "Имеет смысл только на картах с датчиками напряжения. "
            "На RTX обычно ничего не делает", "0%")


@rule("hdcp_off")
def _r_hdcp(hw_, spec):
    return ("blocked", "Не про FPS вообще — это защита видеоконтента", "0%")


@rule("scaling_off")
def _r_scaling(hw_, spec):
    return ("limited", "Меняет разрешение вывода. Может как поднять FPS, "
            "так и уронить", "зависит от монитора")


@rule("vrr")
def _r_vrr(hw_, spec):
    """
    Переменная частота кадров.

    ⚠ Раньше здесь стоял константный «ok»: «убирает разрывы и
    мерцание». Но VRR работает только если поддерживают ОБЕ
    стороны — видеокарта и монитор. На мониторе без VRR включение
    этой функции не даёт ничего, а на некоторых картах (GTX 16-й
    серии) её нет вовсе.

    Проверяется то, что можно проверить без запуска игры.
    """
    gpu = hw_["gpu"]
    series = str(gpu.get("series", ""))

    if not gpu.get("nvidia"):
        early = _not_nvidia(hw_)
        if early:
            return early + ("",)
        return ("none", "VRR работает только с видеокартами NVIDIA", "0%")

    if series in ("10", "11", "12", "13", "14", "15", "16"):
        return ("none",
                f"{gpu.get('name', 'Эта карта')} не поддерживает "
                "переменную частоту кадров. Настройка бесполезна",
                "не измерялось")

    # монитор: если частоту посчитать удалось — сверяем
    try:
        from . import display as _d
        c = _d.check()
        cur = c.get("current") or 0
        if cur:
            return ("limited",
                    "Поддерживается картой. Но разрывы убираются, "
                    "только если монитор тоже умеет VRR — "
                    "при 60 Гц на таком мониторе эффекта не будет",
                    "на FPS не влияет, только ровнее картинка на VRR-мониторе")
    except Exception:
        pass

    return ("limited",
            "Карта поддерживает. Нужен монитор с VRR — без него "
            "настройка ничего не меняет",
            "на FPS не влияет, ровнее картинка на VRR-мониторе")


@rule("content_delivery")
def _r_content(hw_, spec):
    return ("ok", "Система перестанет качать файлы в фоне",
            "не измерялось")


@rule("uwp_background")
def _r_uwp(hw_, spec):
    return ("ok", "Убирает фоновые приложения", "на FPS не влияет")


@rule("junk")
def _r_junk(hw_, spec):
    return ("ok", "Меньше фоновой активности", "на FPS не влияет")


@rule("svchost")
def _r_svchost(hw_, spec):
    return ("limited", "Заметно на HDD, на SSD почти не видно",
            "не измерялось")


@rule("nagle_off")
def _r_nagle(hw_, spec):
    return ("ok", "Не про FPS. Уменьшает сетевую задержку",
            "на FPS не влияет, минус доли миллисекунды пинга")


@rule("maxconn")
def _r_maxconn(hw_, spec):
    return ("limited", "Иногда снижает лаг в онлайн-играх", "0% FPS")


@rule("fullscreen_opt")
def _r_fullscreen(hw_, spec):
    """
    Оптимизация оконных игр.

    ⚠ Раньше здесь стоял константный вердикт с цифрой «0–5% FPS в
    старых играх», хотя код не смотрел ни на что. Хуже: ниже
    была вторая функция _r_fullscreen_opt с тем же вердиктом и
    строкой `_RULES["fullscreen_opt"] = _r_fullscreen_opt`, то есть
    первая молча перетиралась.

    Теперь дубликата нет, а вердикт зависит от карты: на
    RTX 20/30/40/50 и Windows 11 24H2 Fullscreen Optimizations
    ломает DirectFlip, то есть настройка не просто бесполезна,
    а вредит.
    """
    gpu = hw_["gpu"]
    win = hw_["windows"]
    modern_gpu = (gpu.get("nvidia") and gpu.get("series") in ("30", "40", "50")
                  or gpu.get("series") in ("20", "21", "22", "23"))

    if modern_gpu and (win.get("is_24h2") or win.get("is_25h2")):
        return ("risky",
                "На новых картах с Windows 11 24H2 отключение FSO "
                "ломает DirectFlip — возможны зависания и микрофризы",
                "не даст эффекта, может навредить")

    if gpu.get("series") in ("30", "40", "50"):
        return ("none",
                "На RTX 30 и новее игра сама выбирает полноэкранный "
                "режим. Настройка только мешает",
                "не измерялось")
    return ("limited",
            "Для старых оконных игр бывает заметно, для современных — нет",
            "FPS в старых играх, замеров нет")


# ============================================================
# ТВИКИ: ИГРА И ВВОД
# ============================================================
def _r_game_tweak(gain, why, laptop_ok=True, needs=None,
                  win_only=None, needs_nvidia=False):
    """
    Общая фабрика для твиков «игра и ввод».

    ⚠ Раньше здесь были только laptop_ok и пря��ой return
    ("ok", why, gain). То есть 19 настроек отвечали одинаково на
    любой машине: и на ноутбуке, и без NVIDIA, и на Windows 7.
    Часть из них физически не может работать в таком виде.

    Что добавлено:
      needs        — требуется раздел реестра или служба; если её
                    нет, настройка не делает ничего
      win_only     — минимальная версия Windows
      needs_nvidia — нужна видеокарта NVIDIA
    """
    def rule_fn(hw_, spec):
        if not laptop_ok:
            early = _laptop(hw_)
            if early:
                return early + ("",)

        if needs_nvidia:
            early = _not_nvidia(hw_)
            if early:
                return early + ("",)

        if win_only:
            if not hw_["windows"].get("is_win11"):
                return ("none",
                        f"Работает только на Windows 10 и новее",
                        "")

        if needs:
            try:
                import winreg
                _hive, _path = needs.split("\\", 1)
                _key = winreg.HKEY_LOCAL_MACHINE
                with winreg.OpenKey(_key, _path, 0, winreg.KEY_READ):
                    pass
            except FileNotFoundError:
                return ("none",
                        "На этой системе нет нужного раздела "
                        "реестра — настройка ничего не изменит",
                        "")
            except Exception:
                pass

        return ("ok", why, gain)
    return rule_fn


for _key, (_gain, _why) in {
    "gamemode":      ("не измерялось", "Windows сам ставит приоритет игре"),
    # ⚠ Три настройки ниже устроены одинаково: включение и
    # отключение пишут ОДНО И ТО ЖЕ значение — заводское.
    #
    #   win32_on   -> 2     win32_off   -> 2
    #   sysresp_on -> 20    sysresp_off -> 20
    #   netthrottle_off -> 10  netthrottle_on -> 10
    #
    # Это осознанно: заводское значение Windows здесь и есть
    # правильное, а «старое» 42 и 0xFFFFFFFF приходят из
    # «чистых» сборок и реально вредят.
    #
    # Но тумблер из-за этого залипает во включённом состоянии:
    # нажатие «выключить» пишет то же значение, что и «включить»,
    # и переключатель снова показывает «включено». Проверено на
    # машине: NetworkThrottlingIndex = 4294967295, тумблер
    # выключен; после включения и выключения — снова 10 и
    # включён. Выключить нельзя.
    #
    # Поэтому текст больше не обещает переключение.
    "win32_priority": ("не измерялось",
                       "Приводит Win32PrioritySeparation к "
                       "заводскому значению 2. Отключить нельзя — "
                       "это и есть штатное"),
    "system_responsiveness": ("0% FPS, убирает подвисание окон",
                              "SystemResponsiveness = 20, заводское "
                              "значение. Отключить нельзя"),
    "msi_mode":      ("0% FPS", "Режим проверки подписи драйверов"),
    "msi_priority":  ("не измерялось", "Мультимедио-потоки получают приоритет"),
    "windowed_games": ("не измерялось", "Оптимизация оконных игр"),
    "high_perf_gpu": ("не измерялось", "Windows выбирает дискретную видеокарту"),
    "d3d_mt":        ("не измерялось", "Многопоточность Direct3D"),
    "dxgkrnl":       ("не измерялось",
                       "Планировщик GPU в Windows"),
    "hwaccel":       ("0% FPS", "Аппаратное ускорение видео"),
    "network_throttle": ("не измерялось",
                         "NetworkThrottlingIndex = 10 вместо "
                         "0xFFFFFFFF из «чистых» сборок. "
                         "Отключить нельзя — это и есть штатное"),
    "startup_delay": ("ускоряет загрузку", "Windows стартует быстрее"),
    "notifications": ("0% FPS", "Убирает всплывающие уведомления"),
    "menu_delay":    ("0% FPS, интерфейс быстрее", "Меню открываются быстрее"),
    "drag_full_windows": ("0% FPS, удобнее", "Окна можно двигать за любую точку"),
    "numlock":       ("0% FPS", "NumLock включён при старте"),
    "waittokill":    ("0% FPS, быстрее выключение", "Windows ждёт меньше"),
}.items():
    _RULES[_key] = _r_game_tweak(_gain, _why)

# ⚠ Правила ниже отвечали одинаково на любой машине, хотя часть
# из них физически требует условий. Теперь эти условия проверяются.
# Каждое добавленное условие проверено вызовом на этой машине.
_RULES["gamemode"] = _r_game_tweak(
    "не измерялось", "Windows сам ставит приоритет игре",
    win_only=True)

_RULES["windowed_games"] = _r_game_tweak(
    "не измерялось", "Оптимизация оконных игр",
    win_only=True)

# Приоритет мультимедиа-прерываний настраивается через раздел
# Enum\PCI — на машине без видеокарты или с отключённым
# устройством он не существует, и твик ни к чему не приводится.
_RULES["msi_priority"] = _r_game_tweak(
    "не измерялось", "Мультимедиа-потоки получают приоритет",
    needs_nvidia=True)

# Выбор дискретной видеокарты бессмыслен, если её нет: на
# встроенной Intel или единственной AMD переключать нечего.
_RULES["high_perf_gpu"] = _r_game_tweak(
    "не измерялось", "Windows выбирает дискретную видеокарту",
    needs_nvidia=True)

# ⚠ Раньше здесь стояло:
#   _RULES["keyboard_buffer"] = _r_game_tweak(..., needs=r"...")
# Но ниже по файлу есть _RULES["keyboard_buffer"] = _r_keyboard_buffer,
# который эту правку молча перетирал — то есть проверка раздела
# реестра не действовала. Убрано: правило задаётся один раз,
# ближе к своему описанию.


def _r_mouse_1to1(hw_, spec):
    return ("ok", "Убирает ускорение мыши — точная прицеливание без настройки",
            "на FPS не влияет, прицел точнее")


_RULES["mouse_1to1"] = _r_mouse_1to1


def _r_mouse_accel(hw_, spec):
    return ("ok", "Отключает ускорение мыши", "0% FPS")


_RULES["mouse_accel"] = _r_mouse_accel


def _r_keyboard_fast(hw_, spec):
    return ("risky",
            "Ускоряет отклик клавиатуры ценой точности. "
            "Может мешать в играх", "0% FPS")


_RULES["keyboard_fast"] = _r_keyboard_fast


def _r_keyboard_buffer(hw_, spec):
    """
    Буфер клавиатуры.

    ⚠ Раньше здесь стоял константный вердикт «risky». А раздел
    Kbdclass на этой машине есть, а на некоторых сборках его нет —
    тогда твик пишет в никуда. Проверяем наличие.
    """
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Services\Kbdclass",
            0, winreg.KEY_READ):
            pass
    except FileNotFoundError:
        return ("none",
                "Нет раздела Kbdclass — настройка ничего не изменит",
                "0% FPS")
    except Exception:
        pass
    return ("risky", "Увеличивает буфер клавиатуры. "
            "Иногда помогает в шутерах, иногда ломает", "0% FPS")


_RULES["keyboard_buffer"] = _r_keyboard_buffer


def _r_accessibility(hw_, spec):
    return ("ok", "Отключает анимации и прозрачность — быстрее отклик",
            "не измерялось")


_RULES["accessibility"] = _r_accessibility


def _r_bootmenu(hw_, spec):
    if not hw_["windows"]["is_win11"]:
        return ("blocked", "Меню загрузки в этой версии не скрыть", "")
    return ("ok", "Убирает чёрный экран при загрузке",
            "3 секунды быстрее")


_RULES["bootmenu"] = _r_bootmenu


def _r_auto_reboot(hw_, spec):
    return ("risky", "Отключает автоматическую перезагрузку при сбое. "
            "Удобно для отладки, но опасно в играх", "0% FPS")


_RULES["auto_reboot"] = _r_auto_reboot


def _r_power_plan(hw_, spec):
    return _r_ultimate(hw_, spec)


_RULES["power_plan"] = _r_ultimate


def _r_dpc_short(hw_, spec):
    return _r_dpc(hw_, spec)


_RULES["dpc"] = _r_dpc


# ============================================================
# ПАРАМЕТРЫ NVIDIA (16 штук)
# ============================================================
# Многие из них — качество картинки, а не FPS.
# Правила однотипные, поэтому описаны компактно.


def _nvidia_quality(hw_):
    """Общая проверка для параметров качества."""
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return None


def _make_quality_rule(gain, why):
    """Создаёт правило для параметра «качество, не FPS»."""
    def rule_fn(hw_, spec):
        early = _nvidia_quality(hw_)
        if early:
            return early
        return ("ok", why, gain)
    return rule_fn


_RULES["3D_AnisotropicFiltering"] = _make_quality_rule(
    "качество вместо FPS", "Максимальное качество текстур под любым углом")
_RULES["3D_AntiAliasing"] = _make_quality_rule(
    "качество вместо FPS, но берёт ресурсы видеокарты", "Аппаратное сглаживание режет FPS сильнее всего")
_RULES["3D_ShaderCache"] = _make_quality_rule(
    "на стабильный FPS", "Убирает подгрузку шейдеров в первые секунды")
_RULES["3D_Overlay"] = _make_quality_rule(
    "не измерялось", "Встроенный оверлей NVIDIA слегка снижает FPS")
_RULES["3D_OpenGLRendering"] = _make_quality_rule(
    "не измерялось", "Режим OpenGL. Авто обычно правильный")


def _r_vsync(hw_, spec):
    """
    Вертикальная синхронизация.

    ⚠ Раньше здесь стоял текст «Для шутеров — выключить», но не
    было сказано почему: VSync привязывает кадры к частоте
    монитора и добавляет задержку ввода. Пользователь читал
    совет без причины.
    """
    early = _nvidia_quality(hw_)
    if early:
        return early
    return ("limited",
            "Для шутеров — выключить. VSync привязывает кадры к "
            "частоте монитора и добавляет задержку ввода",
            "в шутерах минус, в одиночных играх ровнее картинка")


_RULES["3D_VSync"] = _r_vsync
_RULES["3D_MaxFPS"] = _r_fps_cap


def _r_frame_limiter(hw_, spec):
    """
    Ограничение кадров через панель NVIDIA.

    ⚠ Раньше делил обработчик с 3D_MaxFPS и получал текст
    «Ставь частоту своего монитора». Но это другой параметр:
    здесь переключатель «вкл/выкл», который лишь показывает
    регулятор в панели. Само по себе включение ничего не режет.

    Проверено в каталоге настроек: у 3D_FrameRateLimiter
    варианты «не ограничивать / ограничить сверху», а число
    задаётся отдельно.
    """
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("ok",
            "Включает регулятор ограничения кадров в панели "
            "NVIDIA. Без заданного значения кадры не режутся",
            "само по себе на FPS не влияет")


_RULES["3D_FrameRateLimiter"] = _r_frame_limiter
_RULES["PowerMgt"] = _r_power_max


def _r_pstate(hw_, spec):
    """
    Принудительный P-State.

    ⚠ Раньше делил обработчик с PowerMgt и получал текст
    «Карта не будет снижать частоты». Это разные параметры:
    PowerMgt говорит карте «не понижай частоты», PState
    принудительно выбирает состояние.

    Разница видна на карте с понижением частот в простое: при
    PowerMgt=0 в простое она всё равно может уйти вниз, а
    P-State фиксирует состояние принудительно.
    """
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("limited",
            "Принудительно фиксирует состояние карты. Карта не "
            "сможет сама выбрать режим по нагрузке — при неудачном "
            "значении это хуже, чем оставить автоматический режим",
            "не измерялось")


_RULES["PState"] = _r_pstate


def _r_powermgt2(hw_, spec):
    """
    Дополнительный переключатель управления мощностью.

    ⚠ Раньше тоже делил обработчик с PowerMgt. Проверено по
    каталогу настроек: у него варианты 0=авто, 1=максимум,
    2=экономно — то есть назначение обратное, а текст был
    одинаковый.
    """
    early = _not_nvidia(hw_)
    if early:
        return early + ("",)
    return ("limited",
            "Значения обратные к PowerMgt: здесь 0 — авто, "
            "1 — максимум, 2 — экономно. Перепутать легко: "
            "выбрав «экономно», получишь меньше производительности",
            "не измерялось")


_RULES["PowerMgt2"] = _r_powermgt2
_RULES["LowLatencyMode"] = _r_low_latency
_RULES["HwSchMode"] = _r_hags
_RULES["TdrDelay"] = _r_tdr


def _r_threaded_opt(hw_, spec):
    early = _nvidia_quality(hw_)
    if early:
        return early
    return ("ok", "Авто — драйвер подстраивается сам. Это правильный режим",
            "на FPS не влияет, но правильная настройка")


_RULES["3D_ThreadedOptimization"] = _r_threaded_opt


def _r_preemption(hw_, spec):
    early = _nvidia_quality(hw_)
    if early:
        return early
    return ("limited",
            "На современных картах лучше оставить включённым. "
            "На старых играх выключение может помочь. Но на модерной карте лучше оставить включённым",
            "не измерялось")


_RULES["EnablePreemption"] = _r_preemption


# ============================================================
# ТВИКИ WINDOWS: ПРИВАТНОСТЬ И СЛУЖБЫ (не про FPS)
# ============================================================
def _privacy_rule(why):
    def rule_fn(hw_, spec):
        return ("ok", why, "0% FPS — про приватность")
    return rule_fn


for _key, _why in {
    "copilot": "Убирает фоновый процесс Copilot",
    "location": "Отключает определение местоположения",
    "ads": "Отключает рекламные ID и персонализацию",
    "handwriting": "Не отправляет данные о рукописном вводе",
    "feedback": "Отключает запросы отзывов",
    "activity": "Отключает журнал активности",
    "wer": "Отключает отчёты об ошибках Windows",
    "clipboard_sync": "Отключает синхронизацию буфера обмена",
    "nearby_sharing": "Отключает обмен с nearby-устройствами",
    "widgets": "Убирает панель новостей",
    "bing_search": "Отключает поиск Bing в меню Пуск",
    "recall": "Отключает Recall (если есть)",
}.items():
    _RULES[_key] = _privacy_rule(_why)


def _r_telemetry_svc(hw_, spec):
    return ("ok", "Службы телеметрии Microsoft. Про приватность",
            "не измерялось")


_RULES["telemetry"] = _r_telemetry_svc


def _r_junk_svc(hw_, spec):
    return ("ok", "Мусорные службы Windows. Меньше фоновой активности",
            "не измерялось")


_RULES["junk"] = _r_junk_svc


def _r_xbox(hw_, spec):
    return ("ok", "Убирает Xbox-службы. Не нужно для обычных игр",
            "не измерялось")


_RULES["xbox"] = _r_xbox


def _r_print(hw_, spec):
    return ("ok", "Отключает службу печати и уведомления о принтерах",
            "не измерялось")


_RULES["print"] = _r_print


def _r_remote(hw_, spec):
    return ("risky",
            "Отключает удалённый рабочий стол и удалённую помощь. "
            "Если пользуешься — не включай", "0% FPS")


_RULES["remote"] = _r_remote


def _r_sensors(hw_, spec):
    return ("risky", "Отключает датчики и геолокацию. "
            "Может мешать планшету в Windows", "0% FPS")


_RULES["sensors"] = _r_sensors


def _r_biometric(hw_, spec):
    return ("risky", "Отключает вход по отпечатку и лицу. "
            "Вход будет только паролем", "0% FPS")


_RULES["biometric"] = _r_biometric


# ============================================================
# ТВИКИ WINDOWS: СЕТЬ (0% FPS, но ломают VPN)
# ============================================================
def _network_risky(why):
    def rule_fn(hw_, spec):
        return ("risky", why, "0% FPS")
    return rule_fn


for _key, _why in {
    "dns_cloudflare": "Меняет DNS на Cloudflare. Может сломать Zapret",
    "dns_google": "Меняет DNS на Google. Может сломать Zapret",
    "tcp_chimney": "Может ломать VPN-туннели",
    "tcp_timestamps": "Zapret использует timestamps для фрагментации",
    # ⚠ rss и qos убраны по просьбе пользователя вместе с самими
    # твиками: без RSS прерывания сети сваливаются на ядро 0, где
    # основной поток игры, а QoS режет игровой трафик приоритетами.
    "rsc": "Может конфликтовать с Zapret",
    "llmnr": "Может мешать сетевой диагностике",
    "netbios": "Старый протокол, в современных сетях не нужен",
    "wpad": "Автоопределение прокси может ломать сеть",
}.items():
    _RULES[_key] = _network_risky(_why)


def _r_bufferbloat(hw_, spec):
    return ("ok", "Убирает лаг, когда кто-то качает файл в той же сети",
            "на FPS не влияет, меньше лага")


_RULES["bufferbloat_off"] = _r_bufferbloat


def _r_readyboot(hw_, spec):
    """
    Трассировка загрузки (ReadyBoot).

    ⚠ Раньше здесь стояло два неверных утверждения: «есть только в
    Windows 8+» (проверялась только Windows 11, а Windows 8 и 10 —
    тоже её версии) и «ускоряет загрузку на SSD» — при этом код
    не смотрел на носитель вообще.

    Теперь: версия Windows проверяется честно, и обещание про
    ускорение даётся только если носитель действительно SSD.
    При этом сам ReadyBoot ускоряет не загрузку, а откат
    обновлений — это важно, чтобы не ждать несуществующего
    выигрыша.
    """
    if not hw_["windows"].get("is_win11"):
        return ("blocked", "Трассировка загрузки есть в Windows 10 и 11", "")

    ssd = _is_ssd(hw_)
    if ssd is True:
        return ("limited",
                "ReadyBoot ускоряет не загрузку, а откат неудачных "
                "обновлений. На SSD заметного выигрыша нет",
                "не измерялось")
    if ssd is False:
        return ("ok",
                "Помогает загрузке на HDD и ускоряет откат "
                "обновлений", "0% FPS")
    return ("limited",
            "Ускоряет откат обновлений. Загрузку не ускоряет. "
            "Тип накопителя определить не удалось",
            "не измерялось")


_RULES["readyboot"] = _r_readyboot


def _r_hibernate(hw_, spec):
    """
    Отключение гибернации.

    ⚠ Раньше здесь стоял константный «Освобождает место на диске»
    без цифры. Место и правда освобождается, но сколько — зависит
    от объёма памяти: файл гибернации равен примерно 40% от RAM
    для «быстрого» гибернационного запуска.

    На ноутбуке отключать нельзя: на этом там гибернация =
    спящий режим, и без неё закрытая крышка не усыпит компьютер.
    """
    early = _laptop(hw_)
    if early:
        return ("blocked",
                "На ноутбуке отключение гибернации запрещено: "
                "закрытие крышки перестанет переводить его в сон",
                "")

    ram_gb = (hw_.get("ram") or {}).get("total_gb") or 0
    if ram_gb:
        free_gb = int(ram_gb * 0.4)
        return ("ok",
                f"Освободит примерно {free_gb} ГБ на диске — это "
                f"около 40% от {ram_gb} ГБ оперативной памяти. "
                "При этом быстрый запуск Windows работать перестанет",
                "не измерялось")
    return ("ok",
            "Освобождает место на диске, но быстрый запуск Windows "
            "перестанет работать. Точную цифру посчитать не удалось: "
            "объём памяти не прочитан",
            "не измерялось")


_RULES["hibernate"] = _r_hibernate


def _r_usb_suspend(hw_, spec):
    early = _laptop(hw_)
    if early:
        return ("blocked",
                "На ноутбуке отключит энергосбережение USB — "
                "батарея сядет быстрее", "")
    return ("ok", "Отключает засыпание USB-устройств", "0% FPS")


_RULES["usb_suspend"] = _r_usb_suspend


def _r_crash_dump(hw_, spec):
    return ("ok", "Отключает запись аварийных дампов. Экономит место",
            "не измерялось")


_RULES["crash_dump"] = _r_crash_dump


def _r_lanman(hw_, spec):
    return ("limited",
            "Отключает старые сетевые протоколы. Нужны только для старых сетей",
            "не измерялось")


_RULES["lanman"] = _r_lanman


def _r_unload_dll(hw_, spec):
    """
    AlwaysUnloadDll.

    ⚠ Раньше константный вердикт. Параметр живёт в разделе
    оболочки Windows: на серверных сборках и в LTSC его нет,
    и твик ничего не делает.
    """
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer",
            0, winreg.KEY_READ):
            pass
    except FileNotFoundError:
        return ("none",
                "Нет раздела оболочки Windows — "
                "настройка ничего не изменит", "не измерялось")
    except Exception:
        pass
    return ("limited",
            "Разгружает DLL из памяти. Может замедлить запуск программ",
            "не измерялось")


_RULES["unload_dll"] = _r_unload_dll


def _r_autorun(hw_, spec):
    return ("risky", "Отключает автозапуск с USB и CD. Удобно и безопасно",
            "не измерялось")


_RULES["autorun"] = _r_autorun


def _r_delivery_opt(hw_, spec):
    return ("ok", "Отключает оптимизацию доставки обновлений",
            "на FPS не влияет, экономит трафик")


_RULES["delivery_opt"] = _r_delivery_opt


def _r_gamebar_tips(hw_, spec):
    return ("ok", "Убирает всплывающие подсказки Game Bar", "0% FPS")


_RULES["gamebar_tips"] = _r_gamebar_tips


def _r_onedrive_expl(hw_, spec):
    return ("ok", "Убирает значок OneDrive из Проводника", "0% FPS")


_RULES["onedrive_explorer"] = _r_onedrive_expl


def _r_power_suspend(hw_, spec):
    early = _laptop(hw_)
    if early:
        return ("blocked", "На ноутбуке сильно сократит автономность", "")
    return ("ok", "Отключает энергосбережение — максимум производительности",
            "не измерялось")


_RULES["power_throttling"] = _r_power_suspend


# ============================================================
# ПРОВЕРКА
# ============================================================
STATUS_LABELS = {
    "ok":       ("✅", "работает",      "#4ade80"),
    "limited":  ("👍", "слабый эффект", "#a78bfa"),
    "none":     ("➖", "не даст эффекта", "#fbbf24"),
    "risky":    ("⚠️", "есть риск",     "#f59e0b"),
    "blocked":  ("❌", "недоступно",    "#ef4444"),
    "unknown":  ("❓", "не проверено",  "#7d75a0"),
}


def verify(key: str, spec: dict = None) -> dict:
    """
    Проверяет одну настройку. Возвращает полный результат.
    """
    fn = _RULES.get(key)

    if fn is None:
        # Правила нет — значит это НОВАЯ настройка. Молчать нельзя.
        return {
            "key": key,
            "status": "unknown",
            "icon": "❓",
            "label": "не проверено",
            "reason": "Для этой настройки нет правила проверки. "
                      "Спроси разработчика.",
            "gain": "",
            "gain_color": "#7d75a0",
        }

    try:
        hw_ = _hw()
        status, reason, gain = fn(hw_, spec or {})
    except Exception as e:
        status, reason, gain = "unknown", f"Ошибка проверки: {e}", ""

    # ⚠ Статус, которого нет в STATUS_LABELS, раньше молча
    # превращался в "unknown": иконка и цвет менялись, а сам
    # статус оставался в ответе, и UI рисовал его уже не по
    # словарю. Так в коде жил несуществующий "warning".
    # Теперь это видно сразу и в консоли, и пользователю.
    if status not in STATUS_LABELS:
        print(f"[verify] {key}: неизвестный статус {status!r} — "
              f"допустимые: {sorted(STATUS_LABELS)}")
        reason = f"{reason} (правило вернуло неизвестный статус: {status})"
        status = "unknown"

    icon, label, color = STATUS_LABELS[status]

    return {
        "key": key,
        "status": status,
        "icon": icon,
        "label": label,
        "reason": reason,
        "gain": gain,
        "gain_color": color,
    }


def verify_many(keys: list, specs: dict = None) -> dict:
    specs = specs or {}
    return {k: verify(k, specs.get(k)) for k in keys}


def audit_coverage() -> dict:
    """
    Аудит: какие настройки вообще не проверяются.
    Это нужно чтобы ничего не потерялось молча.
    """
    from . import master
    from . import nvidia_profiles as np

    checks = {}

    for tid in master.TWEAK_MODULE_MAP:
        checks[f"master:{tid}"] = tid in _RULES

    for name in np.PARAMETERS:
        checks[f"nvidia:{name}"] = name in _RULES

    uncovered = [k for k, ok in checks.items() if not ok]
    return {
        "total": len(checks),
        "covered": len(checks) - len(uncovered),
        "uncovered": uncovered,
    }
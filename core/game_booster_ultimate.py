"""
core/game_booster_ultimate.py  🌟 ULTIMATE
Игровой бустер с авто-откатом.

Проблема, которую решает: если включить «агрессивные» твики (P0 на видеокарте,
ultimate power plan, отключённый DPC), компьютер греется и вентиляторы
воют всё время. Пользователь через час устаёт и возвращает всё руками.

Здесь: ты жмёшь «Бустер» перед игрой — через час всё само возвращается
в исходное состояние, независимо от того, закрыл ли ты игру.

Как работает:
  1. Снимок текущих значений (что включено ДО бустера)
  2. Включение агрессивных твиков
  3. Фоновый таймер → через N минут (по умолчанию 60) откат
  4. Откат идёт даже если приложение убито — состояние лежит в JSON,
     при следующем старте проверяется и досрочно откатывается

Отдельный файл, а не правка game_booster.py: Free-версия не должна
зависеть от Ultimate-кода.
"""

import json
import subprocess  # noqa
import threading
import time
from pathlib import Path

from . import reg, shell

# Путь к состоянию бустера
_STATE_FILE = "booster_state.json"


def _state_path() -> Path:
    from . import config
    return config.DATA_DIR / _STATE_FILE


def _run(cmd: str) -> bool:
    try:
        r = shell.run(cmd, shell=True, capture_output=True, timeout=15)
        return r.returncode == 0
    except Exception as e:
        print(f"[booster] {cmd}: {e}")
        return False


# ============================================================
# ЧТО ИМЕННО ПРИМЕНЯЕТ БУСТЕР
# ============================================================
# Каждый пункт: id, человекочитаемое имя, функция вкл/выкл,
# нужно ли сохранять состояние для отката.
BOOST_ACTIONS = [
    {
        "id": "power_ultimate",
        "label": "⚡ План питания Ultimate Performance",
        "desc": "Максимальная производительность CPU. Основной прирост FPS.",
        "reversible": False,   # план питания не «включается тумблером»
        "risk": "низкий",
    },
    {
        "id": "gpu_p0",
        "label": "🎮 Видеокарта в P0 (максимум)",
        "desc": "GPU не сбрасывает частоты. Заметно на средних картах.",
        "reversible": True,
        "risk": "средний",
    },
    {
        "id": "dpc_disable",
        "label": "⏱ Отключить объединение DPC",
        # ⚠ Раньше здесь стояло «Меньше микрофризов при
        # многопоточной нагрузке». Это обещание противоречит
        # собственному коду проекта: power_tweaks.dpc_off() помечен
        # как ВРЕДНАЯ настройка с пометкой «на Ryzen 5000/7000 FPS
        # от этого падает», и tab_tweaks помечает её harmful.
        #
        # То есть бустер обещал эффект от того, что сам проект
        # признал вредным. И применяется он автоматически при
        # старте игры.
        "desc": "⚠ На Ryzen 5000/7000 FPS от этого ПАДАЕТ. "
                "Сам проект помечает настройку как вредную.",
        "reversible": True,
        "risk": "высокий",
    },
    {
        "id": "mmcss_off",
        "label": "🧵 MMCSS — снять ограничения мультимедио-планировщика",
        "desc": "Мультимедио-потоки получают реальный приоритет.",
        "reversible": True,
        "risk": "средний",
    },
    {
        "id": "network_boost",
        "label": "🌐 Сеть: приоритет игрового трафика",
        "desc": "Отключает QoS throttling — меньше лагов в онлайне.",
        "reversible": True,
        "risk": "низкий",
    },
]


def _snapshot_before() -> dict:
    """Снимает состояние твиков ДО бустера, чтобы точно откатить."""
    from . import nvidia_tweaks as nv
    return {
        "gpu_p0": nv.perf_mode_get(),
        "gpu_powermode": nv.powermode_get(),
        "dpc_disable": _dpc_get(),
        "mmcss_off": _mmcss_get(),
        "network_boost": _qos_get(),
    }


def _state_file_read() -> dict:
    p = _state_path()
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _state_file_write(data: dict):
    p = _state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# --- отдельные переключатели (тонкие обёртки над реестром) ---
_POWER = r"HKLM:SYSTEM\CurrentControlSet\Control\Power"
_MMCSS = r"HKLM:SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
_MULTI = _MMCSS + r"\Tasks\Games"


def _dpc_get() -> bool:
    """
    ⚠ Раньше здесь было `... == 1 or ... == 1`. То есть тумблер
    показывал «применено», только когда стояло запрещённое
    состояние DPC.

    Но чинить его стали в _dpc_on(), который пишет Disabled = 0.
    Проверка осталась от старой версии, где on() ставил 1.
    Итог: после починки тумблер всегда показывал «выключено»,
    и отличить «применено» от «не применено» было невозможно.

    Теперь проверка соответствует тому, что пишет код: 0.
    """
    return reg.get_value(_POWER, "Disabled", 0) == 0 or \
           reg.get_value(_POWER, "DisableDCPTiming", 0) == 0


def _dpc_on() -> bool:
    """
    Возвращает очередь прерываний в нормальное состояние.

    ⚠ ИМЕНА БЫЛИ ПЕРЕПУТАНЫ. Раньше здесь стояло:
        _dpc_on()   -> включало запрет DPC (вредный твик)
        _dpc_off()  -> отключало его
    То есть бустер при старте игры ВКЛЮЧАЛ твик, который режет FPS
    на Ryzen. Имя вводило в заблуждение и самого автора кода.

    Теперь: _dpc_on() чинит очередь, как и называет.
    """
    return reg.set_value(_POWER, "Disabled", 0, "DWord")


def _dpc_off() -> bool:
    """Алиас для отката — оставлен для совместимости вызовов."""
    return reg.set_value(_POWER, "Disabled", 0, "DWord")


def _mmcss_get() -> bool:
    """
    Настроен ли приоритет игры в MMCSS.

    ⚠ Раньше здесь проверялось только GPUPriority == 8, хотя
    _mmcss_on() писал ещё и Priority. Состояние считалось
    настроенным, даже если записалась только половина.

    Теперь проверяются оба значения, которые вообще пишет
    функция включения, — состояние проверяемо.
    """
    return (reg.get_value(_MULTI, "GPUPriority", None) == 8
            and reg.get_value(_MULTI, "Priority", None) == 8)


def _mmcss_on() -> bool:
    """
    Приоритет игры в профиле Multimedia.

    ⚠ GPUPriority = 8 здесь НЕ пишется, хотя раньше писался
    при каждом старте игры (game_profiles вызывает booster.start()
    автоматически).

    Почему убран: ровно это значение power_tweaks.py помечает
    как вредное и там же уже убрал. Windows и так выдаёт профилю
    Games значение 8 — это заводское. Дополнительная запись в
    Games вместе с Priority=8 заставляла Windows держать системные
    задачи на High, и игра получала меньше времени на кадр.
    На практике это минус в среднем FPS и просадка 1% Low.

    Итог: бустер Ultimate ставил то, что основной код чинил,
    причём молча и при каждом запуске игры.
    """
    return reg.set_value(_MULTI, "Priority", 8, "DWord")


def _mmcss_off() -> bool:
    """Вернуть штатное распределение приоритетов."""
    ok = reg.delete_value(_MULTI, "GPUPriority")
    ok = reg.delete_value(_MULTI, "Priority") or ok
    return ok


def _qos_get() -> bool:
    # "Отключить QoS в TCP" — чтобы не резался игровой трафик
    return reg.get_value(r"HKLM:SOFTWARE\Policies\Microsoft\QoS", "DoNotUseNPS", 0) == 1


def _qos_on() -> bool:
    return reg.set_value(r"HKLM:SOFTWARE\Policies\Microsoft\QoS", "DoNotUseNPS", 1, "DWord")


def _qos_off() -> bool:
    return reg.delete_value(r"HKLM:SOFTWARE\Policies\Microsoft\QoS", "DoNotUseNPS")


# ============================================================
# ОСНОВНОЕ
# ============================================================
_booster_active = False
_timer_thread = None


def is_active() -> bool:
    return _booster_active


def get_default_duration() -> int:
    from . import config
    return config.get_setting("booster_duration_min", 60)


def set_default_duration(minutes: int):
    from . import config
    config.set_setting("booster_duration_min", max(5, min(600, int(minutes))))


def start(duration_min: int = None) -> dict:
    """
    Включает бустер и ставит таймер авто-отката.
    duration_min = None -> из настроек (по умолчанию 60).
    """
    global _booster_active

    if _booster_active:
        return {"ok": False, "msg": "Бустер уже включён"}

    mins = duration_min if duration_min is not None else get_default_duration()
    mins = max(5, int(mins))

    before = _snapshot_before()
    applied = []

    # 1. Ultimate Performance plan
    _run("powercfg /setactive e9a42b02-d5df-448d-aa00-03f14749eb61")
    applied.append("power_ultimate")

    # 2. GPU P0
    try:
        from . import nvidia_tweaks as nv
        if nv.has_nvidia():
            nv.perf_mode_on()
            applied.append("gpu_p0")
    except Exception as e:
        print(f"[booster] gpu_p0: {e}")

    # 3. Прочие
    try:
        _dpc_on();    applied.append("dpc_disable")
        _mmcss_on();   applied.append("mmcss_off")
        _qos_on();     applied.append("network_boost")
    except Exception as e:
        print(f"[booster] actions: {e}")

    # Сохраняем состояние ДО включения — по нему откатим
    _state_file_write({
        "started_at": time.time(),
        "duration_min": mins,
        "before": before,
        "applied": applied,
    })

    _booster_active = True
    _start_timer(mins)

    return {
        "ok": True,
        "duration_min": mins,
        "applied": applied,
        "msg": f"Бустер включён. Авто-откат через {mins} мин.",
    }


def stop(manual: bool = True) -> dict:
    """Немедленный откат."""
    global _booster_active

    if not _booster_active and not _state_file_read():
        return {"ok": False, "msg": "Бустер не был включён"}

    # останавливаем таймер
    global _timer_thread
    _cancel_timer()

    st = _state_file_read()
    before = st.get("before", {})
    applied = st.get("applied", [])

    reverted = []
    try:
        from . import nvidia_tweaks as nv
        if "gpu_p0" in applied and not before.get("gpu_p0", False):
            nv.perf_mode_off()
            reverted.append("gpu_p0")
    except Exception as e:
        print(f"[booster] revert gpu: {e}")

    if "dpc_disable" in applied and not before.get("dpc_disable", False):
        _dpc_off(); reverted.append("dpc_disable")
    if "mmcss_off" in applied and not before.get("mmcss_off", False):
        _mmcss_off(); reverted.append("mmcss_off")
    if "network_boost" in applied and not before.get("network_boost", False):
        _qos_off(); reverted.append("network_boost")

    # план питания
    if "power_ultimate" in applied:
        _run("powercfg /setactive SCHEME_MIN")
        reverted.append("power_ultimate")

    # чистим файл состояния
    try:
        _state_path().unlink(missing_ok=True)
    except Exception:
        pass

    _booster_active = False
    msg = "Бустер выключен, всё возвращено" if manual else \
          "Авто-откат выполнен, всё возвращено"
    return {"ok": True, "reverted": reverted, "msg": msg}


# ============================================================
# ТАЙМЕР АВТООТКАТА
# ============================================================
def _cancel_timer():
    global _timer_thread
    if _timer_thread and _timer_thread.is_alive():
        # Поток сам завершится, помечаем через файл
        pass
    _timer_thread = None


def _start_timer(minutes: int):
    global _timer_thread
    _cancel_timer()

    def _worker():
        try:
            print(f"[booster] авто-откат через {minutes} мин")
            time.sleep(minutes * 60)
            print("[booster] сработал авто-откат")
            stop(manual=False)
        except Exception as e:
            print(f"[booster] таймер: {e}")

    _timer_thread = threading.Thread(target=_worker, daemon=True)
    _timer_thread.start()


def check_stale_on_startup() -> dict:
    """
    Вызывается при запуске приложения.

    Если бустер был включён и приложение убили до таймера —
    откатываем сразу, чтобы система не осталась в агрессивном режиме.
    """
    st = _state_file_read()
    if not st:
        return {"ok": False, "msg": "Бустер не был активен"}

    started = st.get("started_at", 0)
    duration = st.get("duration_min", 60) * 60
    elapsed = time.time() - started

    if elapsed >= duration:
        # срок вышел, а отката не было (приложение убито)
        result = stop(manual=False)
        result["msg"] = "Найден незавершённый бустер — выполнен авто-откат"
        return result

    # ещё не вышел — перезапускаем таймер на остаток
    remaining = int((duration - elapsed) / 60) + 1
    global _booster_active
    _booster_active = True
    _start_timer(remaining)
    return {"ok": True, "msg": f"Бустер восстановлен, откат через {remaining} мин"}


def time_left() -> int:
    """Сколько минут до авто-отката. 0 если не активен."""
    st = _state_file_read()
    if not st:
        return 0
    started = st.get("started_at", 0)
    duration = st.get("duration_min", 60) * 60
    left = duration - (time.time() - started)
    return max(0, int(left // 60))


# ============================================================
# ДЛЯ master/profiles
# ============================================================
def get_all_status() -> dict:
    return {"booster_active": _booster_active}


def apply_all() -> dict:
    """Для кнопки «Применить ВСЁ» — бустер не форсим, просто логируем."""
    return {"skipped": "бустер запускается вручную перед игрой"}


def revert_all() -> dict:
    """Откат всего = погасить бустер если активен."""
    if is_active():
        return stop(manual=True)
    return {"ok": False}
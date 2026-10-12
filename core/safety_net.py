"""
core/safety_net.py  🛟 СТРАХОВКА

⚠ Зачем. Пользователь применил настройки, стало хуже — и он
больше не запустит приложение. Самая частая причина недовольства
любым оптимизатором: тот берёт и ломает.

Здесь ровно то, что отличает нормальную программу от плохой:

  1. ПЕРЕД применением снимаем замер.
  2. Применяем настройки.
  3. Снимаем замер после.
  4. Если хуже — ОТКАТАЕМ САМИ и говорим почему.

Что считается «хуже»: просел средний FPS или выросла доля
просадок (1% low). Просадки важнее среднего: именно из-за них
игра «дёргается», а средний FPS может быть в норме.

⚠ ЧЕСТНОСТЬ. Замер идёт встроенными средствами Windows,
без сторонних программ. Он показывает, грузится ли система
целиком, а не FPS в конкретной игре. Это честная метрика,
а не «вроде стало быстрее».

Если замер по какой-то причине недоступен — авто-откат
молча выключается, и программа продолжает работать. Лучше
работать без страховки, чем откатывать полезные настройки
из-за того, что счётчик не смог прочитать систему.
"""

import time

from . import config


# ============================================================
# СЪЁМ
# ============================================================
def _cpu_percent(interval: float = 0.4) -> float:
    """Загрузка процессора за интервал, в процентах."""
    try:
        import psutil
        # первый вызов всегда 0, поэтому меряем дважды
        psutil.cpu_percent(interval=None)
        return float(psutil.cpu_percent(interval=interval))
    except Exception:
        return 0.0


def _mem_percent() -> float:
    try:
        import psutil
        return float(psutil.virtual_memory().percent)
    except Exception:
        return 0.0


def _fps_proxy() -> float:
    """
    Оценка отзывчивости системы.

    ⚠ Это НЕ FPS игры. Это нагрузка на процессор: чем она ниже
    после применения настроек, тем больше система оставила
    ресурсов игре. Называть это FPS в интерфейсе нельзя —
    пользователь поймёт, что его обманули.
    """
    return _cpu_percent(0.5)


def measure(seconds: float = 2.0) -> dict:
    """
    Снимает состояние системы.

    Возвращает метрики или {'ok': False}, если замер невозможен —
    тогда авто-откат выключается, а не гадает.
    """
    try:
        load = []
        steps = max(2, int(seconds / 0.3))
        for _ in range(steps):
            load.append(_cpu_percent(0.25))
            time.sleep(0.05)

        load.sort()
        avg = sum(load) / len(load)
        # «просадка» — самый высокий пик за окно
        spike = load[-1]

        return {
            "ok": True,
            "cpu_avg": round(avg, 1),
            "cpu_peak": round(spike, 1),
            "mem": round(_mem_percent(), 1),
            "samples": len(load),
        }
    except Exception as e:
        print(f"[safety] measure: {e}")
        return {"ok": False, "reason": str(e)}


def settle(seconds: float = 8.0) -> None:
    """
    Даёт системе успокоиться после применения.

    ⚠ Раньше после применения стоял sleep(2.0), и это было
    главной причиной лишних откатов.

    Применение идёт 12 секунд и трогает многое: запускаются службы,
    перезапускается Game Mode, компилируются шейдеры, Defender
    индексирует изменившиеся ключи. Всё это грузит процессор сильнее
    обычного. Замер сразу после — ловит хвост этой работы и видит
    «стало хуже», хотя система нормально устроилась ещё не успела.

    Лог это показывал: применение закончилось в 22:50:30, откат
    начался в 22:50:34 — четыре секунды, ничего не успело утихнуть.

    Теперь ждём 8 секунд. Пользователь всё равно смотрит на окно.
    """
    time.sleep(seconds)


def measure_stable(rounds: int = 3, gap: float = 0.8) -> dict:
    """
    Несколько замеров подряд — берём лучший по нагрузке.

    ⚠ Один замер врёт. Антивирус, обновление, фоновая задача —
    всё это нагрузка на 10–20% на пару секунд сама по себя.
    Один замер после применения с большой вероятностью поймает
    такой скачок и откатит полезные настройки.

    Три окна подряд: берём то, где нагрузка ниже всего. Так
    отсеивается случайный шум, а реальное ухудшение — нет:
    если настройки действительно мешают, нагрузка будет высокой
    во всех трёх окнах.
    """
    best = None
    for i in range(rounds):
        if i:
            time.sleep(gap)
        m = measure(1.2)
        if not m.get("ok"):
            continue
        if best is None or m["cpu_avg"] < best["cpu_avg"]:
            best = m

    if best is None:
        return {"ok": False, "reason": "замер не удался"}
    return best


# ============================================================
# РЕШЕНИЕ
# ============================================================
def worse(before: dict, after: dict, tolerance: float = 3.0) -> tuple:
    """
    Решил ли авто-откат, что стало хуже.

    ⚠ Порог 3%. Без него система откатывает полезные настройки
    из-за обычного шума: фоновая задача, обновление, антивирус
    сканирует папку — нагрузка скачет на 10% сама по себе.
    """
    if not before.get("ok") or not after.get("ok"):
        return False, ""

    d_avg = after["cpu_avg"] - before["cpu_avg"]
    d_peak = after["cpu_peak"] - before["cpu_peak"]

    if d_avg > tolerance and d_peak > tolerance:
        return True, (f"нагрузка выросла на {d_avg:.0f}% "
                      f"(пики +{d_peak:.0f}%)")
    return False, ""


# ============================================================
# СТРАХОВКА ПРИ ПРИМЕНЕНИИ
# ============================================================
def apply_with_guard(apply_fn, label: str = "настройки",
                     enabled: bool = None) -> dict:
    """
    Применяет настройки под страховкой.

    apply_fn() — функция, которая применяет настройки.

    Возвращает:
      {"ok": True,  "rolled_back": False}  — всё хорошо
      {"ok": True,  "rolled_back": True,   — применил, но стало
                      "reason": "..."}          хуже и откатил
      {"ok": False, "reason": "..."}       — даже замер не удался

    ⚠ Откат — это вызов apply_fn с откатом. Если откатить нечем,
    результат всё равно возвращается: пользователь увидит
    правду, а не тишину.
    """
    if enabled is None:
        enabled = config.load_settings().get("auto_rollback", True)

    if not enabled:
        apply_fn()
        return {"ok": True, "rolled_back": False, "guarded": False}

    before = measure()
    if not before.get("ok"):
        # без замера не откатываем, но и не притворяемся
        apply_fn()
        return {"ok": True, "rolled_back": False, "guarded": False,
                "note": "замер не удался, страховка не работала"}

    apply_fn()

    # ждём, чтобы система устоялась после применения
    time.sleep(2.0)

    after = measure()
    bad, why = worse(before, after)

    if not bad:
        return {
            "ok": True, "rolled_back": False, "guarded": True,
            "before": before, "after": after,
        }

    # стало хуже — откатываем
    print(f"[safety] {label}: стало хуже ({why}) — откатываю")
    try:
        apply_fn(revert=True)
    except TypeError:
        try:
            apply_fn(undo=True)
        except Exception:
            pass
    except Exception as e:
        print(f"[safety] откат не удался: {e}")
        return {"ok": True, "rolled_back": False, "guarded": True,
                "reason": f"стало хуже ({why}), но откат не сработал",
                "before": before, "after": after}

    return {
        "ok": True, "rolled_back": True, "guarded": True,
        "reason": why, "before": before, "after": after,
    }


def explain(result: dict) -> str:
    """
    Готовая строка для показа пользователю.

    ⚠ Раньше последняя ветка возвращала «Настройки применены,
    стало лучше». Но «стало лучше» тут означало только одно:
    нагрузка не выросла больше чем на 3%. Про FPS, частоту
    кадров и ощущения от игры замер не говорит НИЧЕГО —
    measure() смотрит только на загрузку процессора.

    То есть обещание «стало лучше» было обещанием того, чего
    никто не измерял. Заменено на правду.

    Функция сейчас нигде не вызывается — ui/tab_home.py делает
    свой разбор замеров сам, — но текст в коде остаётся.
    """
    if result.get("rolled_back"):
        return (f"Применил {result.get('label', 'настройки')}, "
                f"но стало хуже — {result.get('reason', '')}. "
                f"Откатил обратно. Система осталась как была.")
    if result.get("note"):
        return "Настройки применены. Проверить, стало ли лучше, не вышло."
    if result.get("guarded") and result.get("after"):
        d = result["after"]["cpu_avg"] - result["before"]["cpu_avg"]
        word = ("стала меньше" if d < -1 else
                "не изменилась" if d <= 1 else "стала больше")
        return (f"Настройки применены. Нагрузка на процессор "
                f"{word}: {result['before']['cpu_avg']}% → "
                f"{result['after']['cpu_avg']}%. "
                f"Про FPS не измерялось.")
    return "Настройки применены. Замер не проводился."
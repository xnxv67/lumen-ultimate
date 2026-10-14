"""
core/game_profiles.py  🌟 ULTIMATE
Авто-профили под конкретные игры.

Идея: у CS2 и Valorant противоположные требования.
  • Шутер      → максимум FPS, низкий input lag, GPU на максимум
  • Стратегия → стабильные 60+ FPS, CPU на максимум, GPU в балансе

Пользователь один раз выбирает игру → профиль применяется сам при запуске.

Как работает:
  1. У каждой игры есть набор процессов (steam.exe, cs2.exe, ...)
  2. Фоновый монитор следит за процессами
  3. Игра появилась → профиль включается, всё уходит в бустер
  4. Игра закрылась → профиль снимается, бустер сам откатится по таймеру

Монитор работает отдельным потоком и не мешает UI.
"""

import json
import threading
import time
from pathlib import Path

from . import reg, shell


_STATE_FILE = "game_profiles.json"


def _state_path() -> Path:
    from . import config
    return config.DATA_DIR / _STATE_FILE


# ============================================================
# КАТАЛОГ ИГР
# ============================================================
# proc       — процессы игры (проверяются по имени)
# kind       — 'shooter' | 'strategy' | 'racing' | 'mmo'
# profile    — что применять
GAMES = {
    "cs2": {
        "label": "🔫 Counter-Strike 2",
        "procs": ["cs2.exe", "csgo.exe"],
        "kind": "shooter",
        "desc": "Максимум FPS и input lag. GPU P0, низкие тайминги.",
        "settings": {
            "gpu_p0": True,
            "tdr_10s": True,
            "power_ultimate": True,
            "network_boost": True,
        },
    },
    "valorant": {
        "label": "🎯 VALORANT",
        "procs": ["valorant.exe", "valorant-win64-shipping.exe"],
        "kind": "shooter",
        "desc": "То же что CS2 — шутер, приоритет input lag.",
        "settings": {
            "gpu_p0": True,
            "tdr_10s": True,
            "power_ultimate": True,
            "network_boost": True,
        },
    },
    "apex": {
        "label": "🔫 Apex Legends",
        "procs": ["r5apex.exe", "apex.exe"],
        "kind": "shooter",
        "desc": "Шутер + сильная нагрузка на GPU. Профиль шутера.",
        "settings": {
            "gpu_p0": True,
            "tdr_10s": True,
            "power_ultimate": True,
            "network_boost": True,
        },
    },
    "pubg": {
        "label": "🏝 PUBG",
        "procs": ["tgame.exe", "pubg.exe"],
        "kind": "shooter",
        "desc": "Шутер. Учитывается что PUBG грузит диск — нужен профиль с запасом.",
        "settings": {
            "gpu_p0": True,
            "power_ultimate": True,
            "network_boost": True,
        },
    },
    "dota2": {
        "label": "⚔ Dota 2",
        "procs": ["dota2.exe"],
        "kind": "strategy",
        "desc": "Стратегия: CPU важнее GPU, стабильный фреймрейт.",
        "settings": {
            "gpu_p0": False,
            "cpu_priority": True,
            "power_ultimate": True,
            "network_boost": True,
            "mmcss_games": True,
        },
    },
    "warcraft3": {
        "label": "🏰 Warcraft 3 / DotA",
        "procs": ["war3.exe", "warcraft3.exe"],
        "kind": "strategy",
        "desc": "Рекомпиляция. Стратегический профиль, GPU не трогаем.",
        "settings": {
            "power_ultimate": True,
            "mmcss_games": True,
            "network_boost": True,
        },
    },
    "gta5": {
        "label": "🚗 GTA V / Red Dead",
        "procs": ["gta5.exe", "GTA5.exe", "RDR2.exe"],
        "kind": "racing",
        "desc": "Открытый мир: стабильные 60+ FPS, CPU на максимум.",
        "settings": {
            "gpu_p0": True,
            "power_ultimate": True,
        },
    },
    "fortnite": {
        "label": "🎵 Fortnite",
        "procs": ["FortniteClient-Win64-Shipping.exe"],
        "kind": "shooter",
        "desc": "Шутер, профиль как у CS2.",
        "settings": {
            "gpu_p0": True,
            "power_ultimate": True,
        },
    },
    "minecraft": {
        "label": "⛏ Minecraft (Java)",
        "procs": ["javaw.exe", "java.exe"],
        "kind": "strategy",
        "desc": "Java-игра: CPU критичен, GPU почти не важен.",
        "settings": {
            "gpu_p0": False,
            "cpu_priority": True,
            "power_ultimate": True,
        },
    },
    "osu": {
        "label": "🥁 osu!",
        "procs": ["osu!.exe"],
        "kind": "rhythm",
        "desc": "Ритм-игра: input lag критичен, GPU на максимум.",
        "settings": {
            "gpu_p0": True,
            "power_ultimate": True,
        },
    },
}


def list_games() -> dict:
    return GAMES


def get_game(game_id: str):
    return GAMES.get(game_id)


# ============================================================
# ПРИМЕНЕНИЕ ПРОФИЛЯ ИГРЫ
# ============================================================
def apply_game_profile(game_id: str) -> dict:
    """Включает настройки под конкретную игру."""
    game = GAMES.get(game_id)
    if not game:
        return {"ok": False, "msg": "Игра не найдена"}

    from . import nvidia_tweaks as nv
    s = game["settings"]
    applied = []
    # ⚠ Добавлено: список того, что не применилось. Раньше
    # отчёт состоял только из applied, и «применённые»
    # показывались как полный успех даже когда часть настроек
    # упала из-за отсутствия прав администратора.
    failed = []

    if s.get("gpu_p0") and nv.has_nvidia():
        nv.perf_mode_on()
        applied.append("gpu_p0")
    elif s.get("gpu_p0") is False and nv.has_nvidia():
        nv.perf_mode_off()

    if s.get("low_latency"):
        nv.low_latency_on()
        applied.append("low_latency")
    if s.get("tdr_10s"):
        nv.tdr_on()
        applied.append("tdr_10s")

    if s.get("power_ultimate"):
        # ⚠ Раньше здесь стояло `shell.run(...)` без проверки, а
        # следом безусловно applied.append("power_ultimate") и
        # в конце `return {"ok": True}`. То есть профиль игры
        # отчитывался о применении максимального плана питания,
        # хотя без прав админа powercfg отвечает кодом 1.
        try:
            r = shell.run(
                "powercfg /setactive e9a42b02-d5df-448d-aa00-03f14749eb61",
                shell=True, capture_output=True, timeout=10
            )
            if getattr(r, "returncode", 0) == 0:
                applied.append("power_ultimate")
            else:
                failed.append("план питания — нет прав администратора")
        except Exception as e:
            failed.append(f"план питания: {e}")

    if s.get("network_boost"):
        reg.set_value(
            r"HKLM:SOFTWARE\Policies\Microsoft\QoS",
            "DoNotUseNPS", 1, "DWord"
        )
        applied.append("network_boost")

    # ⚠ Добавлено. Самое важное для задержки ввода — шаг
    # системного таймера и приоритет процесса — не делалось
    # вообще. Ни в одном модуле проекта не было ни
    # NtSetTimerResolution, ни SetPriorityClass.
    #
    # Что это даёт: по умолчанию Windows квантует таймер с шагом
    # 15,625 мс, то есть любая пауза округляется вверх до
    # границы 1/64 секунды. Отсюда «лестница» отклика. Таймер
    # 1 мс убирает эти ступени. Приоритет ABOVE_NORMAL поднимает
    # процесс над фоновыми приложениями, оставляя запас системе.
    #
    # Сделано именно здесь, а не в apply_all профилей Windows:
    # таймер и приоритет процесса имеют смысл только пока идёт
    # игра. Постоянно держать 1 мс значит тратить энергию впустую
    # и разряжать ноутбук.
    try:
        from . import timer_resolution as _tr
        res_t = _tr.apply_for_game(pids=_game_pids(game_id))
        if res_t.get("timer", {}).get("ok"):
            applied.append(
                f"таймер {res_t['timer'].get('resolution_ms', 0):.2f} мс")
        for _pid in res_t.get("boost", []):
            applied.append(f"приоритет игры (pid {_pid})")
        for _pid in res_t.get("ecoqos", []):
            applied.append(f"экономичный режим снят (pid {_pid})")
        for _pid in res_t.get("prio_boost", []):
            applied.append(f"буст приоритета (pid {_pid})")
        # ⚠ Сбой EcoQoS/буста — не повод писать «профиль не
        # применён». На старых сборках Windows этих полей может
        # не быть, и тогда это нормально. В failed их нет.
    except Exception as e:
        failed.append(f"таймер/приоритет: {e}")

    return {
        "ok": not failed,
        "game": game_id,
        "label": game["label"],
        "applied": applied,
        "failed": failed,
        "msg": (f"Профиль «{game['label']}» применён"
                if not failed else
                f"Профиль «{game['label']}» применён частично: "
                f"не получилось — " + ", ".join(failed)
                + ". Скорее всего, нет прав администратора."),
    }


def revert_game_profile() -> dict:
    """Снимает игровые настройки, возвращает к обычному режиму."""
    from . import nvidia_tweaks as nv
    if nv.has_nvidia():
        nv.perf_mode_off()

    # ⚠ Добавлено. Таймер 1 мс и приоритет процесса ставятся при
    # старте игры, значит обязаны сниматься при её закрытии. Без
    # этого система осталась бы с мелким шагом таймера и
    # повышенным приоритетом навсегда — то есть после одной
    # игры компьютер вёл бы себя как «настроенный», даже когда
    # игра давно закрыта.
    try:
        from . import timer_resolution as _tr
        _tr.release_for_game()
    except Exception as e:
        print(f"[profiles] снятие таймера: {e}")

    reg.delete_value(r"HKLM:SOFTWARE\Policies\Microsoft\QoS", "DoNotUseNPS")
    # ⚠ Раньше здесь стояло `shell.run("powercfg /setactive
    # SCHEME_BALANCED", ...)` без проверки, а следом
    # безусловно `return {"ok": True}`. То есть без прав
    # администратора powercfg отвечает кодом 1, а сообщение
    # всё равно было «Игровой профиль снят» — хотя система
    # осталась на игровом плане питания.
    try:
        r = shell.run("powercfg /setactive SCHEME_BALANCED",
                      shell=True, capture_output=True, timeout=10)
        code = getattr(r, "returncode", 0)
    except Exception as e:
        return {"ok": False, "msg": f"План питания: {e}"}

    if code != 0:
        err = (getattr(r, "stderr", b"") or b"")
        if isinstance(err, bytes):
            err = err.decode("cp866", errors="ignore")
        return {
            "ok": False,
            "msg": ("Профиль снят, но план питания остался "
                    "игровым: нет прав администратора"
                    if not err.strip() else
                    f"Профиль снят, план питания не вернулся: "
                    f"{err.strip()[:60]}"),
        }
    return {"ok": True, "msg": "Игровой профиль снят"}


# ============================================================
# АВТОМАТИЧЕСКИЙ МОНИТОРИНГ
# ============================================================
def _game_pids(game_id: str) -> set:
    """
    pid'ы процессов игры.

    ⚠ Добавлено. Изоляция ядер собирает список фоновых процессов
    сама, по правилу «4+ потока — кандидат». Игра под это правило
    попадает и первым делом теряет свои ядра — как раз те, ради
    которых всё затевалось. Поэтому монитор передаёт pid'ы игры
    явно, и они исключаются из списка.
    """
    pids = set()
    game = GAMES.get(game_id)
    if not game:
        return pids

    names = {n.lower() for n in game["procs"]}
    if not names:
        return pids

    try:
        import psutil
        for p in psutil.process_iter(["pid", "name"]):
            try:
                n = (p.info.get("name") or "").lower()
                if n in names:
                    pids.add(p.info.get("pid"))
            except Exception:
                continue
    except Exception:
        pass
    return pids


def _running_procs() -> set:
    """Имена запущенных процессов (без .exe)."""
    names = set()
    try:
        import psutil
        for p in psutil.process_iter(["name"]):
            try:
                n = p.info.get("name")
                if n:
                    names.add(n.lower())
            except Exception:
                continue
    except ImportError:
        try:
            out = shell.run("tasklist /fo csv /nh", shell=True,
                            capture_output=True, text=True, timeout=15)
            for line in (out.stdout or "").splitlines():
                parts = [p.strip('" ') for p in line.split('","')]
                if parts and parts[0]:
                    names.add(parts[0].lower())
        except Exception:
            pass
    return names


def _read_watched() -> dict:
    """{game_id: True} — за какими играми следим."""
    p = _state_path()
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data.get("watched", {}) if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _write_watched(data: dict):
    p = _state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def watch(game_id: str, enabled: bool = True) -> bool:
    """Включает/выключает авто-отслеживание за игрой."""
    watched = _read_watched()
    if enabled:
        watched[game_id] = True
    else:
        watched.pop(game_id, None)
    _write_watched({"watched": watched})
    return enabled


def watched_games() -> list:
    return list(_read_watched().keys())


_monitor_thread = None
_stop_flag = threading.Event()
_current_game = None


def current_game():
    return _current_game


def game_isolation_enabled() -> bool:
    """Включена ли изоляция ядра 0. По умолчанию ВЫКЛ — настройка."""
    try:
        from . import config
        return bool(config.get_setting("game_core_isolation", False))
    except Exception:
        return False


def set_game_isolation(enabled: bool):
    from . import config
    config.set_setting("game_core_isolation", bool(enabled))


def _monitor_loop(interval: int = 5):
    """Фоновый цикл: раз в interval секунд проверяет процессы."""
    global _current_game

    from . import game_booster_ultimate as booster
    from . import core_isolation as isolation

    while not _stop_flag.is_set():
        try:
            watched = _read_watched().get("watched", {})
            if watched:
                running = _running_procs()
                found = None

                for gid in watched:
                    game = GAMES.get(gid)
                    if not game:
                        continue
                    for proc in game["procs"]:
                        if proc.lower() in running:
                            found = gid
                            break
                    if found:
                        break

                # игра запустилась
                if found and found != _current_game:
                    if _current_game:
                        revert_game_profile()
                    _current_game = found
                    apply_game_profile(found)
                    # запускаем бустер с авто-откатом
                    try:
                        booster.start()
                    except Exception:
                        pass
                    print(f"[profiles] включён профиль: {GAMES[found]['label']}")

                    # Ядра игры изолируются от фоновых задач.
                    # Применяется ТОЛЬКО на время работы игры.
                    #
                    # ⚠ Раньше здесь стояло
                    # isolation.isolate(apply_to_background=True)
                    # без exclude_pids. Изоляция собирала фоновые
                    # процессы по правилу «4+ потока — кандидат»,
                    # и только что запущенная игра под это правило
                    # попадала: она лишалась своих ядер первой.
                    try:
                        if game_isolation_enabled():
                            res = isolation.isolate(
                                apply_to_background=True,
                                exclude_pids=_game_pids(found))
                            print(f"[profiles] {res['msg']}")
                    except Exception as e:
                        print(f"[profiles] изоляция ядер: {e}")

                # игра закрылась
                elif not found and _current_game:
                    print(f"[profiles] игра закрыта, снимаю профиль")
                    revert_game_profile()
                    _current_game = None
                    try:
                        booster.stop(manual=False)
                    except Exception:
                        pass
                    # ядро 0 возвращается системе — штатный режим
                    try:
                        if game_isolation_enabled():
                            res = isolation.release()
                            print(f"[profiles] {res['msg']}")
                    except Exception as e:
                        print(f"[profiles] снятие изоляции: {e}")

        except Exception as e:
            print(f"[profiles] монитор: {e}")

        _stop_flag.wait(interval)


def start_monitor(interval: int = 5) -> bool:
    """Запускает фоновый монитор."""
    global _monitor_thread

    if _monitor_thread and _monitor_thread.is_alive():
        return False

    _stop_flag.clear()
    _monitor_thread = threading.Thread(
        target=_monitor_loop, args=(interval,), daemon=True
    )
    _monitor_thread.start()
    return True


def stop_monitor():
    _stop_flag.set()


def is_monitoring() -> bool:
    return bool(_monitor_thread and _monitor_thread.is_alive())


def restart_monitor_on_startup() -> bool:
    """Если на старте есть игры под наблюдением — поднимаем монитор."""
    if watched_games():
        return start_monitor()
    return False


# ============================================================
# СОСТОЯНИЕ
# ============================================================
def get_all_status() -> dict:
    return {
        "watching": len(watched_games()),
        "monitoring": is_monitoring(),
        "current": current_game(),
    }


def apply_all() -> dict:
    return {"skipped": "игровые профили включаются вручную"}


def revert_all() -> dict:
    result = {"ok": True}
    if watched_games():
        _write_watched({"watched": {}})
        result["msg"] = "Слежение за играми отключено"
    return result
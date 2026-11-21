"""
core/discord_rpc.py
Discord Rich Presence для Lumen.

Слоган: Lumen — меньше лагов, больше FPS
"""

import threading
import time


APP_ID = "1555613854099308544"


_rpc = None
_start_time = None
_lock = threading.Lock()
_enabled = True
_initialized = False


def _read_active_profile() -> str:
    try:
        from . import config
        s = config.load_settings()
        return s.get("active_profile", "") or ""
    except Exception:
        return ""


def _read_version() -> str:
    try:
        from . import version
        return getattr(version, "__version__", "1.0")
    except Exception:
        return "1.0"


def _count_active_tweaks() -> tuple:
    try:
        from . import master
        count = 0
        total = 0
        for name, module in master.MODULES:
            try:
                st = module.get_all_status()
                if isinstance(st, dict):
                    count += sum(1 for v in st.values() if v)
                    total += len(st)
            except Exception:
                pass
        return count, total
    except Exception:
        return 0, 0


def _profile_label(pid: str) -> str:
    if not pid:
        return "не выбран"
    try:
        from . import profiles
        return profiles.PROFILES.get(pid, {}).get("label", pid)
    except Exception:
        return pid


def _clean_profile(profile: str) -> str:
    return (
        profile
        .replace("🛡", "").replace("⚖", "").replace("🔥", "")
        .replace("📡", "").replace("🎮", "").replace("🔒", "")
        .strip()
    )


def _enabled_in_settings() -> bool:
    try:
        from . import config
        return bool(config.get_setting("discord_rpc", True))
    except Exception:
        return True


def init():
    global _initialized
    if _initialized:
        return

    if not APP_ID:
        print("[discord_rpc] APP_ID не указан — presence отключён")
        return
    if not _enabled or not _enabled_in_settings():
        # ⚠ _initialized остаётся False: если человек включит
        # тумблер позже, set_enabled() сможет подключиться. Раньше
        # флаг ставился до проверки, и повторный init молчал.
        return

    _initialized = True
    threading.Thread(target=_connect_worker, daemon=True).start()


def set_enabled(enabled: bool):
    """Включить или выключить presence без перезапуска Lumen."""
    global _enabled, _initialized
    _enabled = bool(enabled)
    if not _enabled:
        close()
        _initialized = False
        return
    _initialized = False
    init()


def _connect_worker():
    global _rpc, _start_time
    try:
        from pypresence import Presence
    except ImportError:
        print("[discord_rpc] pypresence не установлен")
        print("[discord_rpc] Установи: pip install pypresence")
        return

    try:
        rpc = Presence(APP_ID)
        rpc.connect()
        # ⚠ Пока шло подключение, тумблер могли выключить.
        # Без этой проверки поток дописывал _rpc уже после
        # close(), и presence оставался жить при «выключено».
        if not _enabled or not _enabled_in_settings():
            try:
                rpc.close()
            except Exception:
                pass
            return
        _start_time = time.time()
        with _lock:
            _rpc = rpc
        print("[discord_rpc] подключено")
        update()
    except Exception as e:
        print(f"[discord_rpc] connect: {e}")


def update(details: str = None, state: str = None, small_text: str = None):
    with _lock:
        rpc = _rpc
    if rpc is None:
        return

    if details is None:
        details = "Меньше лагов, больше FPS"

    if state is None:
        active_pid = _read_active_profile()
        profile = _profile_label(active_pid)
        n_active, n_total = _count_active_tweaks()
        if n_active > 0:
            state = f"{_clean_profile(profile)} · {n_active} твиков"
        else:
            state = "Не оптимизировано"

    if small_text is None:
        small_text = "Lumen Ultimate"

    # Пробуем с картинками (если ты загрузил logo и active в Developer Portal)
    try:
        rpc.update(
            details=details[:128],
            state=state[:128],
            start=_start_time,
            large_image="logo",
            large_text="Lumen Ultimate",
            small_image="active",
            small_text=small_text[:128],
            buttons=[
                {"label": "GitHub", "url": "https://github.com/xnxv67/lumen"},
                {"label": "Telegram", "url": "https://t.me/lumen_tgk"},
            ],
        )
        return
    except Exception:
        pass

    # Fallback без картинок
    try:
        rpc.update(
            details=details[:128],
            state=state[:128],
            start=_start_time,
            buttons=[
                {"label": "GitHub", "url": "https://github.com/xnxv67/lumen"},
                {"label": "Telegram", "url": "https://t.me/lumen_tgk"},
            ],
        )
    except Exception as e2:
        print(f"[discord_rpc] update: {e2}")


def update_from_profile(profile_id: str):
    label = _clean_profile(_profile_label(profile_id))
    n_active, _ = _count_active_tweaks()
    state = f"{label} · {n_active} твиков" if n_active else label
    update(state=state)


def clear():
    with _lock:
        rpc = _rpc
    if rpc is None:
        return
    try:
        rpc.clear()
    except Exception:
        pass


def close():
    global _rpc
    with _lock:
        rpc = _rpc
        _rpc = None
    if rpc is None:
        return
    try:
        rpc.clear()
        rpc.close()
    except Exception:
        pass
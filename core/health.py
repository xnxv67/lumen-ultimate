"""
core/health.py
Индикатор здоровья системы — быстрое «как дела» по 5 зонам.

Каждая зона возвращает:
  {
    "id":      str,
    "label":   str,
    "emoji":   str,
    "status":  "good" | "warn" | "bad" | "off",
    "detail":  str (краткая причина),
    "action":  callable | None (что нажать чтобы починить),
  }
"""

import winreg

from . import network_tweaks, privacy_tweaks, gpu_tweaks, bypass_guard


def _reg_read(hive, path, name, default=None):
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


# ============================================================
# ЗОНА «ОБХОД» УБРАНА
# ============================================================
# ⚠ Удалено по просьбе. Что было: _check_bypass(), первая зона.
#
# Показывала плитку «Обход — Сломан: ECN, IPv6, TCP Timestamps»
# и кнопку починки, которая возвращала эти значения к дефолту.
# Плитка висела постоянно: твики живут в ручном списке, их
# включают осознанно, а «сломано» тут означало только «кто-то
# выбрал недефолт». Со стороны это выглядело так, будто программа
# ругается на человека за его же настройки.
#
# Твики остались: ECN, IPv6, Teredo, timestamps, RSC, RSS, QoS,
# Anti-BufferBloat, форс-DNS, MPO — всё доступно вручную.
# Сам обход блокировок (Goodbye DPI, Zapret) не тронут.


# ============================================================
# ЗОНА 1 — СЕТЬ
# ============================================================
def _check_network() -> dict:

    issues = []

    # Nagle — если TCPNoDelay=1, это норма (наш твик)
    try:
        v = _reg_read(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters",
            "TCPNoDelay", 0,
        )
        nagle_ok = v == 1
    except Exception:
        nagle_ok = False

    # Autotuning — если отключён, это плохо (медленный YouTube)
    try:
        autotuning_bad = network_tweaks.bufferbloat_get()
        if autotuning_bad:
            issues.append("autotuning off")
    except Exception:
        pass

    # Если нет ни одного сетевого твика и autotuning ок — neutral
    if not issues:
        if nagle_ok:
            return {
                "id": "network",
                "label": "Сеть",
                "emoji": "📡",
                "status": "good",
                "detail": "Nagle off, autotuning normal",
                "action": None,
            }
        return {
            "id": "network",
            "label": "Сеть",
            "emoji": "📡",
            "status": "off",
            "detail": "Твики не применены",
            "action": network_tweaks.apply_all,
        }

    return {
        "id": "network",
        "label": "Сеть",
        "emoji": "📡",
        "status": "warn",
        "detail": "; ".join(issues),
        "action": network_tweaks.bufferbloat_off,
    }


# ============================================================
# ЗОНА 3 — GPU
# ============================================================
def _check_gpu() -> dict:
    try:
        # HAGS через HwSchMode — если 2, включено
        hags = _reg_read(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
            "HwSchMode", 0,
        )

        # ShaderCache
        try:
            shader = gpu_tweaks.shader_cache_get()
        except Exception:
            shader = False

        # MPO — если OverlayTestMode=5, MPO сломан (не страшно, но warn)
        mpo_broken = _reg_read(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows\Dwm",
            "OverlayTestMode", 0,
        ) == 5

        issues = []
        if mpo_broken:
            issues.append("MPO off")

        if issues:
            return {
                "id": "gpu",
                "label": "GPU",
                "emoji": "🎮",
                "status": "warn",
                "detail": "; ".join(issues),
                "action": None,
            }

        if hags == 2 or shader:
            return {
                "id": "gpu",
                "label": "GPU",
                "emoji": "🎮",
                "status": "good",
                "detail": "HAGS / Shader Cache активны",
                "action": None,
            }

        return {
            "id": "gpu",
            "label": "GPU",
            "emoji": "🎮",
            "status": "off",
            "detail": "GPU твики не применены",
            "action": gpu_tweaks.apply_all,
        }
    except Exception as e:
        return {
            "id": "gpu",
            "label": "GPU",
            "emoji": "🎮",
            "status": "off",
            "detail": f"Ошибка: {e}",
            "action": None,
        }


# ============================================================
# ЗОНА 4 — ПРИВАТНОСТЬ
# ============================================================
def _check_privacy() -> dict:
    try:
        # DiagTrack отключен?
        v = _reg_read(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Services\DiagTrack",
            "Start", 2,
        )
        diag_ok = v == 4

        # Copilot отключен?
        try:
            copilot_ok = privacy_tweaks.copilot_get()
        except Exception:
            copilot_ok = False

        if diag_ok and copilot_ok:
            return {
                "id": "privacy",
                "label": "Приватность",
                "emoji": "🔒",
                "status": "good",
                "detail": "DiagTrack off, Copilot off",
                "action": None,
            }

        items = []
        if not diag_ok:
            items.append("DiagTrack")
        if not copilot_ok:
            items.append("Copilot")

        return {
            "id": "privacy",
            "label": "Приватность",
            "emoji": "🔒",
            "status": "off",
            "detail": f"Активно: {', '.join(items)}",
            "action": privacy_tweaks.apply_all,
        }
    except Exception as e:
        return {
            "id": "privacy",
            "label": "Приватность",
            "emoji": "🔒",
            "status": "off",
            "detail": f"Ошибка: {e}",
            "action": None,
        }


# ============================================================
# ЗОНА 5 — ТВИКИ
# ============================================================
def _check_tweaks() -> dict:
    """Сколько твиков активно и какой профиль."""
    try:
        from . import profiles
        active = profiles.get_active_profile()

        # Считаем модули с активными твиками
        from . import (
            game_booster, network_tweaks, privacy_tweaks, gpu_tweaks,
        )
        count = 0
        total = 0
        for mod in (game_booster, network_tweaks, privacy_tweaks, gpu_tweaks):
            try:
                st = mod.get_all_status()
                count += sum(1 for v in st.values() if v)
                total += len(st)
            except Exception:
                pass

        if count == 0:
            return {
                "id": "tweaks",
                "label": "Твики",
                "emoji": "⚡",
                "status": "off",
                "detail": "Ничего не применено",
                "action": None,
            }

        label = profiles.PROFILES.get(active, {}).get("label", "—")

        return {
            "id": "tweaks",
            "label": "Твики",
            "emoji": "⚡",
            "status": "good" if count >= total * 0.5 else "warn",
            "detail": f"{count} / {total} · профиль: {label}",
            "action": None,
        }
    except Exception as e:
        return {
            "id": "tweaks",
            "label": "Твики",
            "emoji": "⚡",
            "status": "off",
            "detail": f"Ошибка: {e}",
            "action": None,
        }


# ============================================================
# ПУБЛИЧНОЕ API
# ============================================================
def get_all() -> list:
    """Возвращает список всех зон."""
    return [
        # ⚠ Зона «Обход» убрана по просьбе. Раньше здесь стояла
        # _check_bypass(), и она постоянно показывала плитку
        # «Обход — Сломан: ECN, IPv6…» с кнопкой починки. Твики
        # ECN/IPv6/timestamps живут в ручном списке и включаются
        # осознанно, так что «сломано» там означало лишь «кто-то
        # выбрал недефолт». Обход блокировок (Goodbye DPI, Zapret)
        # мы не трогаем — он работает сам по себе.
        _check_network(),
        _check_gpu(),
        _check_privacy(),
        _check_tweaks(),
    ]


def get_summary() -> dict:
    """Сводка: сколько good / warn / bad / off."""
    zones = get_all()
    counts = {"good": 0, "warn": 0, "bad": 0, "off": 0}
    for z in zones:
        counts[z["status"]] = counts.get(z["status"], 0) + 1

    if counts["bad"] > 0:
        overall = "bad"
    elif counts["warn"] > 0:
        overall = "warn"
    elif counts["good"] >= 3:
        overall = "good"
    else:
        overall = "off"

    return {
        "overall": overall,
        "counts": counts,
        "zones": zones,
    }
"""
core/report.py
Экспорт отчёта Lumen в Markdown.

Для твикеров: показывает что применено, было → стало, где в реестре.
Файл можно скинуть другу, закинуть в Discord, выложить на pastebin.
"""

import platform
from datetime import datetime
from pathlib import Path

from . import (
    master, compat, config, state_snapshot, logger,
    profiles as _profiles,
)

try:
    from . import version
    VERSION = getattr(version, "__version__", "1.0")
except Exception:
    VERSION = "1.0"


MODULE_LABELS = {
    "game_booster": "Оптимизация",
    "performance_tweaks": "Производительность",
    "power_tweaks": "Power",
    "input_tweaks": "Input",
    "directx_tweaks": "DirectX",
    "gpu_tweaks": "GPU",
    "network_tweaks": "PING / Сеть",
    "privacy_tweaks": "Приватность",
    "disk_tweaks": "Диск",
    "service_tweaks": "Службы",
    "extra_tweaks": "Дополнительно",
    "uwp_tweaks": "UWP",
    "debloat": "Debloat",
    "edge_tweaks": "Edge",
    "bypass_guard": "Обход блокировок",
    "profiles": "Профили",
}


def _module_label(module) -> str:
    name = getattr(module, "__name__", "").split(".")[-1]
    return MODULE_LABELS.get(name, name)


# ============================================================
# СБОР ДАННЫХ
# ============================================================
def _collect_modules() -> list:
    """
    Возвращает список:
      [
        {
          "module": "game_booster",
          "label": "Оптимизация",
          "status": {"gamebar": True, "notifications": False, ...},
          "active": 5, "total": 8,
        },
        ...
      ]
    """
    out = []
    for name, module in master.MODULES:
        try:
            st = module.get_all_status()
            if not isinstance(st, dict):
                st = {}
        except Exception as e:
            logger.log_error(f"report {name}: {e}", e)
            st = {}

        active = sum(1 for v in st.values() if v)
        out.append({
            "module": name,
            "label": _module_label(module),
            "status": st,
            "active": active,
            "total": len(st),
        })
    return out


def _get_sysinfo() -> dict:
    try:
        return compat.get_system_summary()
    except Exception:
        return {}


def _get_bypass_status() -> list:
    try:
        from . import bypass_guard
        return bypass_guard.get_all_status()
    except Exception:
        return []


# ============================================================
# ГЕНЕРАЦИЯ MARKDOWN
# ============================================================
def build_markdown() -> str:
    lines = []

    # --- заголовок ---
    lines.append(f"# Lumen — отчёт по твикам")
    lines.append("")
    lines.append(f"**Версия:** `Lumen v{VERSION}`  ")
    lines.append(f"**Дата:** `{datetime.now().strftime('%Y-%m-%d %H:%M')}`  ")

    # --- система ---
    sysinfo = _get_sysinfo()
    if sysinfo:
        lines.append("")
        lines.append("## Система")
        lines.append("")
        lines.append(f"- **CPU:** {sysinfo.get('cpu', '—')}")
        lines.append(f"- **GPU:** {sysinfo.get('gpu', '—')}")
        lines.append(f"- **RAM:** {sysinfo.get('ram', '—')}")
        lines.append(f"- **Windows:** {sysinfo.get('windows', '—')}")

    # --- профиль ---
    active_profile = _profiles.get_active_profile() or "—"
    profile_label = "—"
    if active_profile in _profiles.PROFILES:
        profile_label = _profiles.PROFILES[active_profile]["label"]
    lines.append("")
    lines.append("## Профиль")
    lines.append("")
    lines.append(f"Активный: **{profile_label}**  ")
    if active_profile:
        lines.append(f"ID: `{active_profile}`")

    # --- сводка ---
    modules = _collect_modules()
    total_active = sum(m["active"] for m in modules)
    total_all = sum(m["total"] for m in modules)

    lines.append("")
    lines.append("## Сводка")
    lines.append("")
    lines.append(f"**Активных твиков:** `{total_active} / {total_all}`")
    lines.append("")
    lines.append("| Модуль | Активно | Всего |")
    lines.append("|---|---:|---:|")
    for m in modules:
        if m["total"] == 0:
            continue
        lines.append(f"| {m['label']} | {m['active']} | {m['total']} |")
    lines.append(f"| **Итого** | **{total_active}** | **{total_all}** |")

    # --- обход блокировок ---
    bypass = _get_bypass_status()
    if bypass:
        broken = [b for b in bypass if b["broken"]]
        lines.append("")
        lines.append("## Обход блокировок")
        lines.append("")
        if not broken:
            lines.append("✅ **Конфликтов нет** — обход работает корректно.")
        else:
            lines.append(f"⚠️ **Найдено конфликтов:** {len(broken)}")
            lines.append("")
            lines.append("| Параметр | Сейчас | Должно быть |")
            lines.append("|---|---|---|")
            for b in broken:
                cur = b.get("current", "—")
                safe = b.get("safe", "—")
                lines.append(f"| {b['label']} | `{cur}` | `{safe}` |")

    # --- детали по модулям ---
    lines.append("")
    lines.append("## Детали по модулям")
    lines.append("")

    for m in modules:
        if m["total"] == 0:
            continue
        if m["active"] == 0:
            continue

        lines.append(f"### {m['label']}")
        lines.append("")
        lines.append(f"*Активно {m['active']} из {m['total']}*")
        lines.append("")
        lines.append("| Твик | Статус | Совместимость |")
        lines.append("|:---|:---:|:---|")

        for tid, is_on in m["status"].items():
            if not is_on:
                continue
            try:
                cs, reason = compat.check_tweak(tid)
            except Exception:
                cs, reason = "ok", ""

            mark = {"ok": "✅", "warning": "ℹ️", "blocked": "🔴"}.get(cs, "—")
            reason_clean = (reason or "").replace("|", "/") if cs != "ok" else ""
            lines.append(f"| `{tid}` | {mark} | {reason_clean} |")

        lines.append("")

    # --- changes (было → стало) ---
    diff_lines = []
    for m in modules:
        for tid, is_on in m["status"].items():
            if not is_on:
                continue
            try:
                desc = state_snapshot.get_description(tid)
                if desc:
                    diff_lines.append(f"### `{tid}`")
                    diff_lines.append("")
                    diff_lines.append("```")
                    diff_lines.append(desc)
                    diff_lines.append("```")
                    diff_lines.append("")
            except Exception:
                pass

    if diff_lines:
        lines.append("## Было → Стало")
        lines.append("")
        lines.append("_Снимок до первого запуска Lumen и текущие значения._")
        lines.append("")
        lines.extend(diff_lines)

    # --- футер ---
    lines.append("---")
    lines.append("")
    lines.append("*Сгенерировано Lumen — оптимизатор Windows для геймеров.*")
    lines.append("")
    lines.append("Telegram: https://t.me/lumen_tgk  ")
    lines.append("GitHub: https://github.com/xnxv67/lumen")

    return "\n".join(lines)


# ============================================================
# ФАЙЛЫ
# ============================================================
def default_filename() -> str:
    ts = datetime.now().strftime("%Y-%m-%d_%H-%M")
    return f"lumen_report_{ts}.md"


def save_to_file(path: str) -> str:
    """
    Сохраняет Markdown в файл. Возвращает путь.
    Используется из UI после QFileDialog.
    """
    content = build_markdown()
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return str(p)


def get_text() -> str:
    """Просто текст отчёта — для буфера обмена."""
    return build_markdown()
"""
_smoke.py — прогон всех модулей Lumen Ultimate.

Проверяет:
  1. Импорт каждого .py в core/ и ui/
  2. Базовые функции (get_*/list_*/status) без применения твиков
  3. Создание окна PyQt6

Ничего не применяет к системе: только чтение.
Запуск: python _smoke.py
"""

import io
import os
import sys
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

RESULTS = []


def section(title):
    RESULTS.append("")
    RESULTS.append("=" * 60)
    RESULTS.append(title)
    RESULTS.append("=" * 60)


def ok(msg):
    RESULTS.append(f"  OK    {msg}")


def fail(msg):
    RESULTS.append(f"  FAIL  {msg}")


# ============================================================
# 1. ЗАВИСИМОСТИ
# ============================================================
section("1. ЗАВИСИМОСТИ")

REQUIRED = ["PyQt6", "psutil", "pypresence"]
OPTIONAL = ["keyboard", "pystray", "PIL", "requests"]

for mod in REQUIRED:
    try:
        __import__(mod)
        ok(f"{mod} — установлен")
    except ImportError as e:
        fail(f"{mod} — НЕТ: {e}")

for mod in OPTIONAL:
    try:
        __import__(mod)
        ok(f"{mod} — установлен (опциональный)")
    except ImportError:
        fail(f"{mod} — НЕТ (может понадобиться для части функций)")

# ============================================================
# 2. ИМПОРТ ВСЕХ МОДУЛЕЙ core/
# ============================================================
section("2. ИМПОРТ core/")

import importlib
import pkgutil

import core

core_modules = sorted(
    m.name for m in pkgutil.iter_modules(core.__path__)
    if not m.name.startswith("_")
)

core_ok = core_fail = 0
for name in core_modules:
    try:
        importlib.import_module(f"core.{name}")
        ok(f"core.{name}")
        core_ok += 1
    except Exception as e:
        fail(f"core.{name}: {type(e).__name__}: {e}")
        core_fail += 1

RESULTS.append(f"  ---> core: {core_ok} ok, {core_fail} fail")

# ============================================================
# 3. ИМПОРТ ВСЕХ МОДУЛЕЙ ui/
# ============================================================
section("3. ИМПОРТ ui/")

import ui

ui_modules = sorted(
    m.name for m in pkgutil.iter_modules(ui.__path__)
    if not m.name.startswith("_")
)

ui_ok = ui_fail = 0
for name in ui_modules:
    try:
        importlib.import_module(f"ui.{name}")
        ok(f"ui.{name}")
        ui_ok += 1
    except Exception as e:
        fail(f"ui.{name}: {type(e).__name__}: {e}")
        ui_fail += 1

RESULTS.append(f"  ---> ui: {ui_ok} ok, {ui_fail} fail")

# ============================================================
# 4. БАЗОВЫЕ ФУНКЦИИ (только чтение!)
# ============================================================
section("4. БАЗОВЫЕ ФУНКЦИИ")

CALLS = [
    ("core.config", "load_settings", None),
    ("core.config", "load_apps", None),
    ("core.config", "load_history", None),
    ("core.reg", "display_subkeys", None),
    ("core.reg", "is_writable", None),
    ("core.nvidia_tweaks", "has_nvidia", None),
    ("core.nvidia_tweaks", "get_gpu_name", None),
    ("core.nvidia_tweaks", "get_all_status", None),
    ("core.nvidia_tweaks", "powermode_get", None),
    ("core.nvidia_tweaks", "count", None),
    ("core.bios_tweaks", "get_board", None),
    ("core.bios_tweaks", "get_cpu", None),
    ("core.bios_tweaks", "status", None),
    ("core.bios_tweaks", "safe_settings", None),
    ("core.bios_tweaks", "all_settings", None),
    ("core.bios_tweaks", "generate_guide", None),
    ("core.game_booster_ultimate", "is_active", None),
    ("core.game_booster_ultimate", "time_left", None),
    ("core.game_booster_ultimate", "get_default_duration", None),
    ("core.game_booster_ultimate", "check_stale_on_startup", None),
    ("core.game_profiles", "list_games", None),
    ("core.game_profiles", "watched_games", None),
    ("core.game_profiles", "is_monitoring", None),
    ("core.game_profiles", "get_all_status", None),
    ("core.scheduler", "get_state", None),
    ("core.scheduler", "get_ram_percent", None),
    ("core.scheduler", "get_cpu_temp", None),
    ("core.scheduler", "get_all_status", None),
    ("core.scheduler", "list_tasks", None),
    ("core.profiles", "list_profiles", None),
    ("core.profiles", "get_profile", "ultimate"),
    ("core.compat", "get_system_summary", None),
    ("core.compat", "check_tweak", "gamebar"),
    ("core.master", "get_compat_report", None),
    ("core.bypass_guard", "has_conflicts", None),
    ("core.backup_manager", "has_original", None),
    ("core.state_snapshot", "has_snapshot", None),
    ("core.logger", "get_logger", None),
    ("core.system_info", "get_all", None),
]

call_ok = call_fail = 0
for mod_name, fn_name, arg in CALLS:
    try:
        mod = importlib.import_module(mod_name)
        fn = getattr(mod, fn_name, None)
        if fn is None:
            fail(f"{mod_name}.{fn_name}: функции нет")
            call_fail += 1
            continue
        result = fn(arg) if arg is not None else fn()
        ok(f"{mod_name}.{fn_name}()")
        call_ok += 1
    except Exception as e:
        fail(f"{mod_name}.{fn_name}: {type(e).__name__}: {e}")
        call_fail += 1

RESULTS.append(f"  ---> функции: {call_ok} ok, {call_fail} fail")

# атрибуты версии (модуль без функций — проверяем экспорт)
try:
    from core import version as _v
    ok(f"core.version: {getattr(_v, '__title__', '?')} "
       f"{getattr(_v, '__version__', '?')} "
       f"({getattr(_v, '__codename__', '?')})")
    if getattr(_v, "EDITION", None) != "ultimate":
        fail(f"core.version.EDITION = {getattr(_v, 'EDITION', None)}, "
             "ожидалось 'ultimate'")
except Exception as e:
    fail(f"core.version: {type(e).__name__}: {e}")

# ============================================================
# 5. ОКНО PyQt6
# ============================================================
section("5. ОКНО PyQt6")

try:
    from PyQt6.QtWidgets import QApplication
    app = QApplication([])

    from ui.main_window import MainWindow
    w = MainWindow()
    ok(f"MainWindow: {w.windowTitle()}, вкладок {w.tabs.count()}")
    ok(f"вкладка 18: {type(w.tabs.widget(18)).__name__}")

    w._switch_tab(18)
    w.ultimate_tab.refresh()
    ok("переключение на Ultimate + refresh")

    # Гасим фоновые потоки ДО выхода, иначе Qt падает при разрушении.
    # Тот же эффект даёт pypresence (Discord RPC) — он держит свой поток.
    w.ultimate_tab._tick.stop()

    from core import game_profiles as gp, scheduler as sched
    gp.stop_monitor()
    sched.stop()

    try:
        from core import discord_rpc
        discord_rpc.close()
    except Exception:
        pass

    del w
    ok("фоновые потоки остановлены, окно закрыто")
except Exception as e:
    fail(f"окно: {type(e).__name__}: {e}")
    RESULTS.append(traceback.format_exc())


# ============================================================
# ИТОГ
# ============================================================
section("ИТОГ")
fails = [line for line in RESULTS if line.strip().startswith("FAIL")]
if fails:
    RESULTS.append(f"  ПРОВАЛЕНО: {len(fails)}")
    for f in fails:
        RESULTS.append(f"  {f}")
else:
    RESULTS.append("  ВСЁ ЗЕЛЁНОЕ — провалов нет")

report = "\n".join(RESULTS)
with io.open("_smoke_report.txt", "w", encoding="utf-8") as f:
    f.write(report)

print(report)

# os._exit вместо sys.exit: Qt/PyInstaller-окружение (pypresence, сокеты)
# падает при штатном завершении интерпретатора. Отчёт уже записан.
os._exit(1 if fails else 0)
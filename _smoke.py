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
    ("core.sysinfo", "get_all", None),
    ("core.manual_tweaks", "count", None),
    ("core.nvidia_profiles", "groups", None),
    ("core.backup_manager", "list_backups", None),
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
#
# ⚠ Раньше здесь стояло `w.tabs.widget(18)` и `w.ultimate_tab`.
# Вкладок 17 (индексы 0..16), а ultimate_tab не существует:
# вкладка «Простые настройки» называется EasyTab и лежит под
# атрибутом easy_tab.
#
# Итог был один и тот же при любом состоянии кода: провал в
# отчёте. Инструмент, который всегда красный, перестают читать,
# и тогда он не ловит ничего — в том числе настоящие поломки.
# Проверка должна отражать то, что в окне есть на самом деле.
# ============================================================
section("5. ОКНО PyQt6")

window = None
try:
    from PyQt6.QtWidgets import QApplication
    app = QApplication([])

    from ui.main_window import MainWindow
    w = MainWindow()
    window = w
    n_tabs = w.tabs.count()
    ok(f"MainWindow: {w.windowTitle()}, вкладок {n_tabs}")

    # Все вкладки строятся по очереди: вкладка создаётся при
    # первом переходе на неё (_build_tab_lazy), поэтому «окно
    # открылось» ничего не говорит про половину интерфейса.
    built = {}
    for idx in range(n_tabs):
        w._switch_tab(idx)
        w._build_tab_lazy(idx)
        built[idx] = type(w.tabs.widget(idx)).__name__

    ok(f"все {n_tabs} вкладок построены: "
       + ", ".join(f"{i}:{n}" for i, n in sorted(built.items())))

    # Заглушка QWidget означает: фабрика вернула не то или
    # вернула пустое. Раньше это не проверялось.
    stubs = [i for i, n in built.items() if n == "QWidget"]
    if stubs:
        fail(f"вкладки остались заглушками: {stubs}")
    else:
        ok("заглушек нет — все вкладки настоящие")

    # Переходы по боковой панели: индексы жёстко заданы в
    # ui/sidebar.py, пустой переход — кнопка, которая молча
    # ничего не делает (такое уже было с индексами 20 и 21).
    import ast
    import io as _io

    from ui import sidebar
    bad = []
    for i, stmt in enumerate(ast.walk(ast.parse(_io.open(sidebar.__file__,
                                                          encoding="utf-8").read()))):
        if isinstance(stmt, ast.Call) and isinstance(stmt.func,
                                                    ast.Attribute) \
                and stmt.func.attr in ("_switch_tab", "setCurrentIndex"):
            for a in stmt.args:
                v = None
                if isinstance(a, ast.Constant) and isinstance(a.value, int):
                    v = a.value
                if v is not None and not (0 <= v < n_tabs):
                    bad.append((i, stmt.func.attr, v))
    if bad:
        fail(f"боковая панель ссылается на несуществующие вкладки: {bad}")
    else:
        ok(f"все индексы боковой панели в пределах 0..{n_tabs - 1}")

    # refresh() на вкладках, где он есть
    for attr in ("easy_tab", "nvidia_tab", "home_tab"):
        t = getattr(w, attr, None)
        if t is None:
            continue
        try:
            t.refresh()
            ok(f"{attr}.refresh() отработал")
        except Exception as e:
            fail(f"{attr}.refresh(): {type(e).__name__}: {e}")

    # Гасим фоновые потоки ДО выхода, иначе Qt падает при разрушении.
    # Тот же эффект даёт pypresence (Discord RPC) — он держит свой поток.
    for attr in ("easy_tab", "nvidia_tab"):
        t = getattr(w, attr, None)
        if t is not None and hasattr(t, "_tick"):
            try:
                t._tick.stop()
            except Exception:
                pass

    from core import game_profiles as gp, scheduler as sched
    gp.stop_monitor()
    sched.stop()

    try:
        from core import discord_rpc
        discord_rpc.close()
    except Exception:
        pass

    del w
    window = None
    ok("фоновые потоки остановлены, окно закрыто")
except Exception as e:
    fail(f"окно: {type(e).__name__}: {e}")
    RESULTS.append(traceback.format_exc())


# ============================================================
# 6. ИНВАРИАНТЫ (то, что ловит настоящее, а не «открылось»)
# ============================================================
section("6. ИНВАРИАНТЫ")

try:
    # 6.1 Откат покрывает всё, что программа меняет
    from core import backup_manager as bm
    from core import state_snapshot as ss
    from core import manual_tweaks as mt

    keys = bm._registry_keys_to_backup()
    covered = {(h, p.lower(), n.lower()) for h, p, n in keys}
    declared = set()
    for tid, targets in ss.TWEAK_TARGETS.items():
        for item in targets:
            if item and item[0] in ("HKLM", "HKCU", "HKCR", "HKU") \
                    and item[1] and item[2]:
                declared.add((item[0], item[1].lower(), item[2].lower()))
    lost = declared - covered
    if lost:
        fail(f"откат: не покрыто {len(lost)} из {len(declared)}: "
             + ", ".join(sorted(f"{h}|{p}|{n}" for h, p, n in lost)[:3]))
    else:
        ok(f"откат покрывает все {len(declared)} объявленных значений "
           f"(всего ключей {len(keys)})")

    manual_reg = set()
    for items in mt.MANUAL_REGISTRY_TARGETS.values():
        for x in items:
            manual_reg.add((x[0], x[1].lower(), x[2].lower()))
    mlost = manual_reg - covered
    if mlost:
        fail(f"откат: ручные твики не покрыты: {len(mlost)}")
    else:
        ok(f"откат покрывает ручные твики ({len(mt.MANUAL_REGISTRY_TARGETS)} "
           f"из {mt.count()} — остальные командные)")

    cmds = {t for t, _ in bm._command_tweaks()}
    missing_cmd = []
    for t in mt.MANUAL_COMMAND_TARGETS:
        if t[0] not in cmds:
            missing_cmd.append(t[0])
    if missing_cmd:
        fail(f"командные ручные твики не в отчёте отката: {missing_cmd}")
    else:
        ok(f"все {len(mt.MANUAL_COMMAND_TARGETS)} командных ручных "
           f"твиков помечены как неоткатываемые")

    # 6.2 У каждого ручного твика есть функции применения
    import importlib
    bad_fn = []
    for t in mt.list_all():
        mod = importlib.import_module(f"core.{t['module']}")
        for slot in ("on", "off"):
            fn = t.get(slot)
            if fn and not hasattr(mod, fn):
                bad_fn.append(f"{t['id']}.{slot}={fn}")
    if bad_fn:
        fail(f"нет функции у ручного твика: {bad_fn}")
    else:
        ok(f"у всех {mt.count()} ручных твиков есть функции on/off")

    # 6.3 apply() не обходит blocked ни при каком allow_warnings
    from core import compat
    real_check = compat.check_tweak
    blocked_ids = ["mpo", "ipv6", "qos", "ecn"]
    leaked = []
    real_backup = bm.create_backup
    bm.create_backup = lambda name="": "x.json"
    for tid in blocked_ids:
        compat.check_tweak = lambda t, tid=tid: (
            ("blocked", "Опасная настройка") if t == tid else ("ok", ""))
        for aw in (False, True):
            r = mt.apply(tid, allow_warnings=aw)
            if r.get("ok") or not r.get("skipped"):
                leaked.append(f"{tid}(allow_warnings={aw})")
    compat.check_tweak = real_check
    bm.create_backup = real_backup
    if leaked:
        fail(f"apply() обошёл blocked: {leaked}")
    else:
        ok(f"apply() не обходит blocked ни при каком allow_warnings "
           f"({len(blocked_ids)} твика × 2 режима)")

    # 6.4 Значение отсекается, если диапазон заявлен
    rng_bad = []
    for tid, rng in mt.VALUE_RANGES.items():
        for v in (rng["min"] - 1, rng["max"] + 1, "не число"):
            val, err = mt.clamp_value(tid, v)
            if val is not None or not err:
                rng_bad.append(f"{tid}={v!r}")
    for t in mt.list_all():
        if not mt.has_value(t["id"]):
            val, err = mt.clamp_value(t["id"], 1)
            if val is not None:
                rng_bad.append(f"{t['id']} без диапазона принял значение")
    if rng_bad:
        fail(f"диапазоны пропускают мусор: {rng_bad}")
    else:
        ok("диапазоны отсекают значения вне границ и лишние твики")

    # 6.5 Панель NVIDIA: Apply не пишет неизменённое
    try:
        from ui.tab_nvidia import NvidiaTab
        import core.nvidia_profiles as _np

        ntab = NvidiaTab()
        if not _np.first_nvidia():
            ok("панель NVIDIA: карты нет, проверка пропущена")
        else:
            written = []
            real_ap = _np.apply_parameter
            real_ag = _np.apply_global
            _np.apply_parameter = lambda k, p, v: (
                written.append(p) or True)
            _np.apply_global = lambda p, v: (written.append(p) or True)
            ntab._apply_changed()
            _np.apply_parameter = real_ap
            _np.apply_global = real_ag
            if written:
                fail(f"«Применить» без изменений записал "
                     f"{len(written)}: {written[:5]}")
            else:
                ok("панель NVIDIA: «Применить» без изменений "
                   "ничего не пишет")
            del ntab
    except Exception as e:
        fail(f"панель NVIDIA: {type(e).__name__}: {e}")

# 6.6 Подтверждение спрашивает про вред, а не про пригодность
    try:
        from core import safe_guard as sg
        import core.nvidia_profiles as np
        quiet = []
        for n, s in np.PARAMETERS.items():
            if s.get("risk") == "careful":
                need, _ = sg.confirm_required(n)
                if not need:
                    quiet.append(f"{n} (панель NVIDIA)")
        for t in mt.list_all():
            if t.get("risk") == "🔴":
                need, _ = sg.confirm_required(t["id"])
                if not need:
                    quiet.append(f"{t['id']} (красный ручной)")
        if quiet:
            fail(f"опасные без подтверждения: {quiet}")
        else:
            ok("все помеченные опасными спрашивают подтверждение")
    except Exception as e:
        fail(f"подтверждение опасных: {type(e).__name__}: {e}")

    # 6.7 Ни один путь применения не пишет без точки отката
    try:
        import inspect
        import ui.tab_tweaks as _tt
        import ui.tab_nvidia as _tn
        w_src = inspect.getsource(_tt.TweakWorker.run)
        check_ok = (w_src.find("create_backup") != -1
                    and w_src.find("create_backup")
                    < w_src.find("fn()"))
        if check_ok:
            ok("TweakWorker: точка отката раньше записи")
        else:
            fail("TweakWorker: точка отката не раньше записи")

        n_src = inspect.getsource(_tn.NvidiaTab._apply_changed)
        n_ok = (n_src.find("create_backup") != -1
                and n_src.find("create_backup")
                < n_src.find("apply_parameter"))
        if n_ok:
            ok("панель NVIDIA: точка отката раньше записи")
        else:
            fail("панель NVIDIA: точка отката не раньше записи")
    except Exception as e:
        fail(f"точка отката до записи: {type(e).__name__}: {e}")

except Exception as e:
    fail(f"инварианты: {type(e).__name__}: {e}")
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

# ⚡ stdout сбрасывается ДО os._exit: os._exit не сбрасывает буфер,
# и в консоль попадало пустое при полностью зелёном отчёте.
# Отчёт в файле есть, но тот, кто запускает из консоли, ничего не
# видел и думал, что прогон молча упал.
try:
    print(report)
    sys.stdout.flush()
    sys.stderr.flush()
except Exception:
    pass

# os._exit вместо sys.exit: Qt/PyInstaller-окружение (pypresence, сокеты)
# падает при штатном завершении интерпретатора. Отчёт уже записан.
os._exit(1 if fails else 0)
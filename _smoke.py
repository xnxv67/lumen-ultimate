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

    # 6.2b У каждого твика из карты есть правило проверки.
    #
    # ⚠ Зачем: новая настройка без правила получает в интерфейсе
    # «не проверено — спроси разработчика». Это честно, но
    # бесполезно: человек не понимает, что именно он включает.
    # Проверка ловит забытое правило сразу, а не на глазах у
    # пользователя.
    from core import master as _master
    from core import verify as _verify
    no_rule = [t for t in _master.TWEAK_MODULE_MAP
               if _verify.verify(t)["status"] == "unknown"]
    if no_rule:
        fail(f"нет правила проверки у твиков: {no_rule}")
    else:
        ok(f"у всех {len(_master.TWEAK_MODULE_MAP)} твиков карты "
           f"есть правило проверки")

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

    # 6.8 Первый этап: каталог разделов и откат у каждого твика
    try:
        from core import stage1 as _s1
        from core import tweak_spec as _ts

        section_ids = [s["id"] for s in _s1.SECTIONS]
        if len(section_ids) != 11 or len(set(section_ids)) != 11:
            fail(f"разделов первого этапа не 11 или есть дубли: "
                 f"{section_ids}")
        else:
            ok("первый этап: 11 разделов, идентификаторы уникальны")

        allowed_kinds = {"tweaks", "debloat", "cleanup", "background",
                         "devices", "audio", "tasks"}
        bad_kind = [s["id"] for s in _s1.SECTIONS
                    if s.get("kind") not in allowed_kinds]
        if bad_kind:
            fail(f"разделы с неизвестным типом: {bad_kind}")
        else:
            ok("первый этап: у всех разделов известный тип")

        tweaks = _s1.all_tweaks()
        ids = [t.id for t in tweaks]
        if len(ids) != len(set(ids)):
            fail("первый этап: повторяющиеся id твиков")
        else:
            ok(f"первый этап: {len(ids)} твиков, id уникальны")

        orphan = [t.id for t in tweaks if t.section not in section_ids]
        if orphan:
            fail(f"твики ссылаются на несуществующий раздел: {orphan[:5]}")
        else:
            ok("первый этап: все твики привязаны к существующим разделам")

        # ⚠ Твик с командой и без обратной команды обязан быть
        # помечен необратимым. Иначе кнопка «Откатить раздел»
        # промолчит, а человек будет думать, что вернул.
        no_revert = [
            t.id for t in tweaks
            if t.apply_cmds and not t.revert_cmds and not t.irreversible
        ]
        if no_revert:
            fail(f"команда без отката и без пометки: {no_revert[:5]}")
        else:
            ok("первый этап: командные твики имеют откат или пометку")

        # Покрытие снимка: всё, что движок пишет или удаляет,
        # должно быть в ключах отката.
        _covered = {(h, p.lower(), n.lower())
                    for h, p, n in bm._registry_keys_to_backup()}
        _stage_targets = {(h, p.lower(), n.lower())
                          for h, p, n in _ts.all_registry_targets()}
        _miss = _stage_targets - _covered
        if _miss:
            fail(f"первый этап: снимок не покрывает {len(_miss)} ключей: "
                 + ", ".join(f"{h}|{p}|{n}"
                             for h, p, n in sorted(_miss)[:3]))
        else:
            ok(f"первый этап: снимок покрывает все "
               f"{len(_stage_targets)} ключей твиков")
    except Exception as e:
        fail(f"первый этап: {type(e).__name__}: {e}")

    # 6.9 Второй этап: каталог ремонтов и точка отката до записи
    try:
        import inspect as _inspect
        from core import repairs as _rep

        rids = [r["id"] for r in _rep.REPAIRS]
        if len(rids) != len(set(rids)):
            fail("ремонты: повторяющиеся id")
        else:
            ok(f"ремонты: {len(rids)} штук, id уникальны")

        bad_rep = [r["id"] for r in _rep.REPAIRS
                   if not callable(r.get("apply"))
                   or r.get("risk") not in ("safe", "caution", "danger")
                   or not r.get("title") or not r.get("hint")]
        if bad_rep:
            fail(f"ремонты с отсутствующими полями: {bad_rep[:5]}")
        else:
            ok("ремонты: у всех есть функция, риск, название и причина")

        src = _inspect.getsource(_rep.apply)
        if src.find("create_backup") == -1 or \
                src.find("create_backup") > src.find('spec["apply"](sess)'):
            fail("ремонты: точка отката не раньше запуска ремонта")
        else:
            ok("ремонты: точка отката раньше запуска")
    except Exception as e:
        fail(f"ремонты: {type(e).__name__}: {e}")

    # 6.10 Движок первого этапа: backup раньше записи
    try:
        import inspect as _inspect
        from core import tweak_spec as _ts

        src = _inspect.getsource(_ts.apply)
        if src.find("create_backup") == -1 or \
                src.find("create_backup") > src.find("reg.set_value"):
            fail("движок твиков: точка отката не раньше записи")
        else:
            ok("движок твиков: точка отката раньше записи")

        src_many = _inspect.getsource(_ts.apply_many)
        if src_many.find("create_backup") == -1 or \
                src_many.find("create_backup") > src_many.find("r = apply("):
            fail("пакет твиков: точка отката не раньше применения")
        else:
            ok("пакет твиков: одна точка отката до применения")
    except Exception as e:
        fail(f"движок твиков: {type(e).__name__}: {e}")

    # 6.11 Третий этап: настройки существуют и бэкап-опции полны
    try:
        from core import config as _cfg
        from core import backup_manager as _bm

        settings = _cfg.DEFAULT_SETTINGS
        needed = ("low_end_ui", "show_hardware_home", "skip_intro",
                  "advanced_mode", "discord_rpc", "auto_update",
                  "send_errors", "pin_hash")
        missing = [k for k in needed if k not in settings]
        if missing:
            fail(f"этап 3: нет настроек {missing}")
        else:
            ok(f"этап 3: все {len(needed)} настроек объявлены")

        opts = _bm._backup_options()
        backup_keys = ("windows_restore", "updates", "drivers",
                       "processes", "memory", "services", "autostart",
                       "bios")
        absent = [k for k in backup_keys if k not in opts]
        if absent:
            fail(f"бэкап: нет категорий {absent}")
        else:
            ok(f"бэкап: {len(backup_keys)} категорий читаются из настроек")
    except Exception as e:
        fail(f"этап 3: {type(e).__name__}: {e}")

    # 6.12 Ремонт после отката не считается применённым
    try:
        import tempfile as _tempfile
        from pathlib import Path as _Path
        from core import repairs as _rep, tweak_store as _store
        from core import backup_manager as _bm2

        # ⚠ Подменяем файл памяти на временный: проверка не должна
        # трогать tweak_state.json пользователя.
        _old_store = _store.STORE_FILE
        try:
            with _tempfile.TemporaryDirectory() as _td:
                _store.STORE_FILE = _Path(_td) / "tweak_state.json"
                _fake = {
                    "id": "__smoke__", "title": "проверка",
                    "hint": "ничего", "risk": "safe", "group": "проверка",
                    "apply": lambda sess: "готово", "undoable": True,
                }
                _rep._BY_ID[_fake["id"]] = _fake
                _real_backup = _bm2.create_backup
                _bm2.create_backup = lambda name="": "stub"
                try:
                    _r = _rep.apply(_fake["id"])
                    _u = _rep.undo(_fake["id"])
                    _st = _store.recall("repair::__smoke__") or {}
                    _again = _rep.undo(_fake["id"])
                    if not _r.get("ok") or not _u.get("ok"):
                        fail(f"ремонт: применение/откат вернули "
                             f"{_r} / {_u}")
                    elif _st.get("applied") is not False:
                        fail("ремонт: после отката всё ещё помечен "
                             "применённым")
                    elif _again.get("ok"):
                        fail("ремонт: повторный откат снова доложил успех")
                    else:
                        ok("ремонт: откат снимает отметку «применён»")
                finally:
                    _bm2.create_backup = _real_backup
                    _rep._BY_ID.pop(_fake["id"], None)
        finally:
            _store.STORE_FILE = _old_store
    except Exception as e:
        fail(f"ремонт-откат: {type(e).__name__}: {e}")

except Exception as e:
    fail(f"инварианты: {type(e).__name__}: {e}")
    RESULTS.append(traceback.format_exc())


# ============================================================
# 7. ЧЕСТНОСТЬ ОТКАТА
# ============================================================
# ⚠ Добавлено. Самое важное в программе — кнопка «Откатить всё».
# Проверяем, что она не может сказать «готово», когда откат
# не прошёл.
#
# Что тут было сломано (найдено перехватом, не чтением):
#   • bm.restore() возвращался в никуда, интерфейс смотрел
#     только на откат модулей;
#   • apply_with_guard выбрасывал ответ apply_fn на всех
#     четырёх вызовах;
#   • на пути res=None стояло information «Настройки отменены»;
#   • отсутствие поля services в старом бэкапе считалось ошибкой,
#     из-за чего успешный откат докладывался как отказ;
#   • «откат не удался, потому что функция не понимает revert»
#     проглатывался и отдавался как успех.
section("7. ЧЕСТНОСТЬ ОТКАТА")

try:
    import json as _json
    import shutil as _shutil
    import tempfile as _tmpf
    import ui.tab_home as _th
    from core import backup_manager as _bm
    from core import safety_net as _sn

    # --- 7.1 restore() не путает «сломано» и «не было» ---
    from pathlib import Path as _Path
    _sandbox = _Path(_tmpf.mkdtemp(prefix="lumen_smoke_"))

    _real_dir, _real_orig = _bm.BACKUP_DIR, _bm.ORIGINAL_FILE
    _bm.BACKUP_DIR = _sandbox
    _bm.ORIGINAL_FILE = _sandbox / "_ORIGINAL.json"

    # реестр и команды — заглушки
    _imported = {}

    class _K:
        def __init__(self, *a, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    import winreg as _wr
    _imported["CreateKeyEx"] = _wr.CreateKeyEx
    _imported["SetValueEx"] = _wr.SetValueEx
    _imported["DeleteValue"] = _wr.DeleteValue
    _imported["OpenKey"] = _wr.OpenKey
    _wr.CreateKeyEx = lambda *a, **kw: _K()
    _wr.SetValueEx = lambda *a, **kw: None
    _wr.DeleteValue = lambda *a, **kw: None
    _wr.OpenKey = lambda *a, **kw: _K()

    def _write(name, payload):
        (_sandbox / name).write_text(
            _json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    # старый формат: поля services нет
    _write("2026-01-01_00-00-00.json",
           {"timestamp": "2026-01-01T00:00:00", "power_plan": "",
            "registry": {"HKCU\\Software\\Smoke\\A": 1}})
    _r_ok, _r_msg = _bm.restore("2026-01-01_00-00-00.json")
    if _r_ok and "ошибк" not in _r_msg.lower():
        ok("старый бэкап откатывается и не назван ошибкой")
    else:
        fail(f"старый бэкап: ({_r_ok}, {_r_msg})")

    # пустая точка — честный отказ, а не тишина
    _write("2026-01-02_00-00-00.json",
           {"timestamp": "2026-01-02T00:00:00", "power_plan": "",
            "registry": {}})
    _e_ok, _e_msg = _bm.restore("2026-01-02_00-00-00.json")
    if not _e_ok and "нечего" in _e_msg.lower():
        ok("пустая точка: сказано, что восстанавливать нечего")
    else:
        fail(f"пустая точка: ({_e_ok}, {_e_msg})")

    # битый файл — по-человечески, без сырого исключения
    (_sandbox / "2026-01-03_00-00-00.json").write_text("{битый",
                                                       encoding="utf-8")
    _b_ok, _b_msg = _bm.restore("2026-01-03_00-00-00.json")
    _raw = ("Expecting property", "line 1 column", "char 1",
            "JSONDecodeError")
    if not _b_ok and not any(x in _b_msg for x in _raw):
        ok("битая точка: сообщение по-человечески")
    else:
        fail(f"битая точка: ({_b_ok}, {_b_msg!r})")

    # реальная ошибка записи обязана быть отказом
    _write("2026-01-04_00-00-00.json",
           {"timestamp": "2026-01-04T00:00:00", "power_plan": "",
            "services": {}, "registry": {"HKCU\\Software\\Smoke\\B": 2}})
    _real_rrv = _bm._restore_registry_value

    def _boom(*a, **kw):
        raise OSError("отказано в доступе")

    _bm._restore_registry_value = _boom
    _f_ok, _f_msg = _bm.restore("2026-01-04_00-00-00.json")
    _bm._restore_registry_value = _real_rrv
    if not _f_ok and "доступ" in _f_msg:
        ok("ошибка записи: отказ, а не успех")
    else:
        fail(f"ошибка записи: ({_f_ok}, {_f_msg})")

    _wr.CreateKeyEx = _imported["CreateKeyEx"]
    _wr.SetValueEx = _imported["SetValueEx"]
    _wr.DeleteValue = _imported["DeleteValue"]
    _wr.OpenKey = _imported["OpenKey"]
    _bm.BACKUP_DIR, _bm.ORIGINAL_FILE = _real_dir, _real_orig
    _shutil.rmtree(_sandbox, ignore_errors=True)

    # --- 7.2 apply_with_guard не теряет ответ apply_fn ---
    _saved = (_sn.measure, _sn.worse, _sn.time.sleep,
              _sn.config.load_settings)
    _sn.measure = lambda: {"ok": True, "fps": 100}
    _sn.worse = lambda a, b: (False, "")
    _sn.time.sleep = lambda s: None
    _sn.config.load_settings = lambda: {"auto_rollback": True}

    _MARK = ("ВЕРНУЛОСЬ", 7)
    _lost = []
    for _en in (False, True):
        _g = _sn.apply_with_guard(lambda: _MARK, label="т", enabled=_en)
        if _g.get("result") != _MARK:
            _lost.append(f"enabled={_en}")
    if not _lost:
        ok("страховка возвращает ответ apply_fn")
    else:
        fail(f"ответ apply_fn потерян при {_lost}")

    # откат, которого нет, больше не отдаётся за успех
    _sn.worse = lambda a, b: (True, "стало хуже")
    _g = _sn.apply_with_guard(lambda: _MARK, label="т", enabled=True)
    if _g.get("ok") is False and _g.get("rolled_back") is False:
        ok("несуществующий откат больше не назван успехом")
    else:
        fail(f"несуществующий откат: ok={_g.get('ok')} "
             f"rolled_back={_g.get('rolled_back')}")

    (_sn.measure, _sn.worse, _sn.time.sleep,
     _sn.config.load_settings) = _saved

    # --- 7.3 кнопка «Откатить всё» ---
    # ⚠ Заглушки обязательны. Без них do_revert() зовёт
    # настоящий safe_master.revert(), и прогон дёргает
    # откат настоящей системы.
    _boxed = []

    class _MB:
        class StandardButton:
            Yes = 1
            No = 2

        @staticmethod
        def question(*a, **kw):
            return _MB.StandardButton.Yes

        @staticmethod
        def information(*a, **kw):
            _boxed.append(("information", a[1] if len(a) > 1 else ""))

        @staticmethod
        def warning(*a, **kw):
            _boxed.append(("warning", a[1] if len(a) > 1 else ""))

    _r_mb = _th.QMessageBox
    _r_rev = _th.safe_master.revert
    _r_res = _bm.restore
    _r_lb = _bm.list_backups
    _r_guard = _sn.apply_with_guard
    _r_admin = _th.safe_master.is_admin

    _th.QMessageBox = _MB
    _th.safe_master.revert = lambda *a, **kw: None
    _bm.restore = lambda f: (True, "Восстановлено: 12")
    _bm.list_backups = lambda: [{"file": "b.json",
                                 "timestamp": "2026-10-18T10:00:00",
                                 "date": "18.10.2026", "name": "точка"}]
    _th.safe_master.is_admin = lambda: True

    def _press(mods_ok, file_res):
        _boxed.clear()

        def _fg(apply_fn, label=None, enabled=None):
            if mods_ok is None:
                return None
            if mods_ok is False:
                return {"ok": False, "reason": "замер не удался"}
            apply_fn()
            return {"ok": True, "rolled_back": False, "guarded": False,
                    "result": file_res}

        _sn.apply_with_guard = _fg
        _th.safety_net = _sn
        _t = _th.HomeTab()
        _t._busy = False
        _t._fill_dashboard = lambda: None
        _t._undo_everything()
        return _boxed[0] if _boxed else ("НЕТ", "")

    _good = _press(True, (True, "Восстановлено: 12"))
    if _good[0] == "information" and "готово" in _good[1].lower():
        ok("полный откат: «Готово»")
    else:
        fail(f"полный откат показал {_good}")

    _bad = _press(True, (False, "Файл точки повреждён"))
    if _bad[0] == "warning":
        ok("откат файла не удался: предупреждение, а не «Готово»")
    else:
        fail(f"провал файла показал {_bad}")

    _none = _press(None, None)
    if _none[0] == "warning":
        ok("откат не начался: предупреждение, а не «Настройки отменены»")
    else:
        fail(f"откат не начался показал {_none}")

    # главное: успех невозможен при провале файла
    _liars = []
    for _m, _f in [(True, (True, "ок")), (True, (False, "упало")),
                   (True, None), (False, (False, "упало"))]:
        _got = _press(_m, _f)
        if _got[0] == "information" and not (_f and _f[0] is True):
            _liars.append(f"модули={_m} файл={_f} -> {_got}")
    if not _liars:
        ok("успех показывается только когда файл реально восстановлен")
    else:
        fail("успех при провале файла: " + "; ".join(_liars))

    _th.QMessageBox = _r_mb
    _th.safe_master.revert = _r_rev
    _th.safe_master.is_admin = _r_admin
    _bm.restore = _r_res
    _bm.list_backups = _r_lb
    _sn.apply_with_guard = _r_guard

except Exception as e:
    fail(f"честность отката: {type(e).__name__}: {e}")
    RESULTS.append(traceback.format_exc())


# ============================================================
# 8. ПРОВЕРКА ОБХОДА БЛОКИРОВОК УБРАНА
# ============================================================
# ⚠ Добавлено. По просьбе убрано всё, что вылезало само:
# окно при запуске, плитка «Обход» в здоровье, карточка с
# кнопкой починки в настройках, секция в отчёте.
#
# Что было не так: «конфликтом» называлось любое недефолтное
# значение ECN/IPv6/timestamps, а эти твики человек включает
# сам и осознанно. Приложение постоянно сообщало, что у
# человека включено то, что он сам включил.
#
# Твики остались, обход блокировок не тронут.
section("8. ПРОВЕРКА ОБХОДА УБРАНА")

try:
    import ast as _ast
    from pathlib import Path as _P2
    from core import health as _h, report as _rp, bypass_guard as _bg
    from core import manual_tweaks as _mt
    import ui.tab_settings as _ts

    _ROOT = _P2(__file__).parent
    _lz = (_ROOT / "launcher.py").read_text(encoding="utf-8")
    _lz_tree = _ast.parse(_lz)
    _lz_defs = [n.name for n in _ast.walk(_lz_tree)
                if isinstance(n, _ast.FunctionDef)]
    if "check_bypass_guard" not in _lz_defs:
        ok("launcher: окно проверки при запуске удалено")
    else:
        fail("launcher: check_bypass_guard всё ещё определена")
    if "_build_bypass_dialog" not in _lz_defs:
        ok("launcher: диалог удалён")
    else:
        fail("launcher: _build_bypass_dialog всё ещё определена")
    if "check_bypass_guard(log" not in _lz:
        ok("launcher: вызов убран")
    else:
        fail("launcher: всё ещё зовёт check_bypass_guard")

    _zids = [z["id"] for z in _h.get_all()]
    if "bypass" not in _zids:
        ok(f"здоровье: плитки обхода нет ({_zids})")
    else:
        fail(f"здоровье: плитка обхода вернулась: {_zids}")
    if not hasattr(_h, "_check_bypass"):
        ok("здоровье: функция проверки удалена")
    else:
        fail("здоровье: _check_bypass всё ещё есть")

    _w = _ts.SettingsTab()
    _battr = [a for a in dir(_w) if "bypass" in a.lower()]
    if not _battr:
        ok("настройки: карточки обхода нет")
    else:
        fail(f"настройки всё ещё держат: {_battr}")

    _md = _rp.build_markdown()
    if "Обход блокировок" not in _md:
        ok("отчёт: секция обхода убрана")
    else:
        fail("отчёт всё ещё содержит секцию «Обход блокировок»")

    # настоящие вызовы, а не упоминания в пояснениях
    _NAMES = {"check_bypass_guard", "_build_bypass_dialog",
              "_refresh_bypass_status", "_fix_bypass", "_check_bypass",
              "_get_bypass_status"}
    _found = []
    for _rel in ("launcher.py", "core/health.py", "ui/tab_settings.py",
                 "core/report.py", "core/master.py", "ui/tab_master.py",
                 "ui/health_card.py", "ui/main_window.py"):
        _p = _ROOT / _rel
        if not _p.exists():
            continue
        for _node in _ast.walk(_ast.parse(_p.read_text(encoding="utf-8"))):
            if not isinstance(_node, _ast.Call):
                continue
            _fn = _node.func
            _nm = (_fn.attr if isinstance(_fn, _ast.Attribute)
                   else getattr(_fn, "id", ""))
            if _nm in _NAMES:
                _found.append(f"{_rel}:{_node.lineno} {_nm}()")
    if not _found:
        ok("вызовов проверки не осталось нигде")
    else:
        fail("остались вызовы: " + "; ".join(_found))

    # твики не выкинули вместе с проверкой
    _ids = {t["id"] for t in _mt.MANUAL_TWEAKS}
    _need = {"ipv6", "ecn", "teredo", "tcp_timestamps", "tcp_chimney",
             "rsc", "rss", "qos", "dns_cloudflare", "dns_google",
             "bufferbloat_off", "mpo"}
    _missing = _need - _ids
    if not _missing:
        ok(f"твики на месте: все {len(_need)}")
    else:
        fail(f"пропали твики: {sorted(_missing)}")

    if hasattr(_bg, "restore_all"):
        ok("молчаливая починка в откате мастера осталась")
    else:
        fail("bypass_guard.restore_all исчез, а откат его зовёт")

except Exception as e:
    fail(f"проверка обхода убрана: {type(e).__name__}: {e}")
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
"""
core/tweak_spec.py
Декларативный движок твиков.

Идея: твик — это данные, а не код. У каждой настройки объявлены
три вещи, и все они обязательны:

    writes / deletes  — что именно меняется;
    revert            — как вернуть (или точная память tweak_store);
    verify            — как убедиться, что изменение применилось.

Из этого движок сам делает: точку отката ДО записи, проверку
после записи, автоматический откат при провале и honest-статус
для интерфейса.

⚠ Почему не «функция on() и функция off()», как в старых модулях.
Там откат писался руками рядом с применением, и разъехаться они
могли молча: добавили ключ в on(), забыли в off() — откат
отчитывается об успехе, настройка осталась. Здесь ключи лежат в
одном месте, поэтому «забыть» нечего.
"""

import subprocess
from dataclasses import dataclass, replace

from . import reg, shell


# ============================================================
# УРОВНИ РИСКА
# ============================================================
RISK_SAFE = "safe"        # обратимо и не ломает обычные сценарии
RISK_CAUTION = "caution"  # может изменить поведение, нужно понимать
RISK_DANGER = "danger"    # может лишить связи/звука/загрузки

RISK_LABELS = {
    RISK_SAFE: "Безопасно",
    RISK_CAUTION: "Осторожно",
    RISK_DANGER: "Опасно",
}

RISK_COLORS = {
    RISK_SAFE: "#34d399",
    RISK_CAUTION: "#fbbf24",
    RISK_DANGER: "#f43f5e",
}


# ============================================================
# ОПИСАНИЕ ОПЕРАЦИЙ
# ============================================================
@dataclass(frozen=True)
class RegWrite:
    """Записать значение в реестр. `%DISPLAY%` — все ветки видеокарт."""
    path: str
    name: str
    value: object
    kind: str = "DWord"


@dataclass(frozen=True)
class RegDelete:
    """Удалить значение. Отсутствие значения — не ошибка."""
    path: str
    name: str


@dataclass(frozen=True)
class Cmd:
    """Команда PowerShell. Обратный путь объявляется отдельной Cmd."""
    script: str


@dataclass(frozen=True)
class Tweak:
    id: str
    section: str
    title: str
    short: str
    risk: str = RISK_SAFE
    writes: tuple = ()
    deletes: tuple = ()
    apply_cmds: tuple = ()
    revert_cmds: tuple = ()
    # Явный откат на случай, если памяти tweak_store нет. Если пусто —
    # значения, записанные твиком, удаляются (политики Windows это
    # и означает «по умолчанию»).
    revert_writes: tuple = ()
    restart: bool = False
    admin: bool = True
    irreversible: str = ""
    note: str = ""


# ============================================================
# ХЕЛПЕРЫ ДЛЯ КАТАЛОГА
# ============================================================
def W(path, name, value, kind="DWord"):
    return RegWrite(path, name, value, kind)


def D(path, name):
    return RegDelete(path, name)


def PS(script):
    return Cmd(script)


# ============================================================
# РАЗВЁРТЫВАНИЕ ПУТЕЙ
# ============================================================
def _display_base() -> str:
    p = reg.DISPLAY_CLASS
    return p.split(":", 1)[1] if ":" in p else p.replace("HKLM", "", 1).lstrip("\\")


def expand_path(path: str) -> list:
    """
    `%DISPLAY%` -> каждая реальная ветка видеокарты.

    ⚠ Ветка Class\\{4d36...}\\0000 своя у каждой карты. Зашитый
    номер был бы ложью на другой машине, поэтому путь
    разворачивается в момент выполнения.
    """
    if "%DISPLAY%" not in path:
        return [path]
    base = _display_base()
    subs = reg.display_subkeys()
    if not subs:
        return []
    return [path.replace("%DISPLAY%", base + "\\" + str(s)) for s in subs]


def _ops_of(spec: Tweak) -> list:
    ops = []
    for w in spec.writes:
        for p in expand_path(w.path):
            ops.append((p, w.name, w.value, w.kind))
    for d in spec.deletes:
        for p in expand_path(d.path):
            ops.append((p, d.name, None, None))
    return ops


def _read_typed(path: str, name: str):
    """(value, kind_name) или (None, None), если значения нет."""
    try:
        import winreg
        hive_str, _, sub = path.partition(":")
        hive = reg.hive_of(hive_str)
        if hive is None or not sub:
            return None, None
        with winreg.OpenKey(hive, sub, 0, winreg.KEY_READ) as k:
            value, kind = winreg.QueryValueEx(k, name)
        names = {
            winreg.REG_SZ: "String",
            winreg.REG_EXPAND_SZ: "ExpandString",
            winreg.REG_BINARY: "Binary",
            winreg.REG_DWORD: "DWord",
            winreg.REG_MULTI_SZ: "MultiString",
            winreg.REG_QWORD: "QWord",
        }
        return value, names.get(kind, "String")
    except (FileNotFoundError, OSError):
        return None, None
    except Exception as e:
        print(f"[tweak_spec] read {path}\\{name}: {e}")
        return None, None


def _enc(value):
    if isinstance(value, (bytes, bytearray)):
        return {"__hex__": bytes(value).hex()}
    return value


def _dec(value):
    if isinstance(value, dict) and "__hex__" in value:
        try:
            return bytes.fromhex(value["__hex__"])
        except ValueError:
            return b""
    return value


def _expected_match(expected, actual) -> bool:
    if expected is None:
        return actual is None
    if isinstance(expected, bool):
        expected = int(expected)
    if isinstance(expected, int):
        try:
            return int(actual) == expected
        except (TypeError, ValueError):
            return False
    if isinstance(expected, (bytes, bytearray)):
        if not isinstance(actual, (bytes, bytearray)):
            return False
        return bytes(expected) == bytes(actual)
    if isinstance(expected, (list, tuple)):
        return list(expected) == list(actual or [])
    return str(actual) == str(expected)


def _ps(script: str, timeout: int = 90) -> dict:
    prefix = ("$ProgressPreference='SilentlyContinue';"
              "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
              "$ErrorActionPreference='Stop';")
    try:
        r = shell.run(
            ["powershell", "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-Command", prefix + script],
            capture_output=True, text=True, timeout=timeout)
        return {
            "ok": getattr(r, "returncode", 1) == 0,
            "code": getattr(r, "returncode", 1),
            "out": (getattr(r, "stdout", "") or "").strip(),
            "err": (getattr(r, "stderr", "") or "").strip(),
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "code": -1, "out": "",
                "err": "команда не ответила за отведённое время"}
    except Exception as e:
        return {"ok": False, "code": -1, "out": "",
                "err": f"{type(e).__name__}: {e}"}


# ============================================================
# СОСТОЯНИЕ
# ============================================================
def status(tweak_id: str):
    """
    True — включено, False — нет, None — прочитать нельзя.

    ⚠ None не равно False. Для командных твиков состояние
    неизвестно, если движок их не применял: показывать «выкл»
    значило бы утверждать то, чего мы не проверяли.
    """
    spec = get(tweak_id)
    if spec is None:
        return None

    ops = _ops_of(spec)
    if not ops:
        from . import tweak_store
        return True if tweak_store.is_applied(tweak_id) else None

    seen = False
    for path, name, expected, _kind in ops:
        actual, _ = _read_typed(path, name)
        if actual is not None:
            seen = True
        if not _expected_match(expected, actual):
            return False
    return True if (seen or ops) else None


def status_text(tweak_id: str) -> str:
    st = status(tweak_id)
    if st is True:
        return "включено"
    if st is False:
        return "выключено"
    return "не прочитано"


# ============================================================
# ПРИМЕНЕНИЕ
# ============================================================
def _snapshot_ops(ops) -> dict:
    out = {}
    for path, name, _expected, _kind in ops:
        value, kind = _read_typed(path, name)
        out[f"{path}\\{name}"] = {
            "value": _enc(value),
            "kind": kind,
            "existed": value is not None,
        }
    return out


def _restore_snapshot(snapshot: dict) -> list:
    errors = []
    for full, item in (snapshot or {}).items():
        try:
            hive_str, _, rest = full.partition(":")
            # путь и имя разделены последним обратным слэшем
            path, _, name = rest.rpartition("\\")
            full_path = f"{hive_str}:{path}"
            value = _dec(item.get("value"))
            if value is None and not item.get("existed"):
                reg.delete_value(full_path, name)
            else:
                reg.set_value(full_path, name, value,
                              item.get("kind") or "DWord")
        except Exception as e:
            errors.append(f"{full}: {e}")
    return errors


def _verify(spec: Tweak) -> tuple:
    """(всё совпало, список расхождений)."""
    bad = []
    for path, name, expected, _kind in _ops_of(spec):
        actual, _ = _read_typed(path, name)
        if not _expected_match(expected, actual):
            bad.append(f"{name}: ожидалось {expected!r}, "
                       f"сейчас {actual!r}")
    return not bad, bad


def _rollback_after_failure(spec: Tweak, snapshot: dict) -> str:
    errs = []
    try:
        errs.extend(_restore_snapshot(snapshot))
    except Exception as e:
        errs.append(str(e))
    for c in spec.revert_cmds:
        r = _ps(c.script)
        if not r["ok"]:
            errs.append(r["err"] or "команда отката вернула ошибку")
    return "; ".join(errs)


def apply(tweak_id: str, confirmed: bool = False,
          make_backup: bool = True) -> dict:
    """
    Применить твик.

    confirmed=False для caution/danger — отказ без записи. Так
    опасная настройка не может примениться «сама»: интерфейс
    обязан спросить человека.
    """
    spec = get(tweak_id)
    if spec is None:
        return {"ok": False, "skipped": True, "tweak": tweak_id,
                "reason": "Твик не найден"}

    if spec.risk in (RISK_CAUTION, RISK_DANGER) and not confirmed:
        return {
            "ok": False, "skipped": True, "tweak": tweak_id,
            "risk": spec.risk,
            "reason": ("Нужно подтверждение: " +
                       RISK_LABELS.get(spec.risk, spec.risk)),
        }

    from . import backup_manager, tweak_store

    if make_backup:
        try:
            backup_manager.create_backup(f"Твик: {spec.title}")
        except Exception as e:
            return {
                "ok": False, "skipped": True, "tweak": tweak_id,
                "reason": f"Нет точки отката: {e}. Ничего не изменено.",
            }

    ops = _ops_of(spec)
    snapshot = _snapshot_ops(ops)
    tweak_store.remember(tweak_id, {"reg": snapshot, "applied": False})

    errors = []
    outputs = []
    changed = 0
    for path, name, value, kind in ops:
        if value is None:
            done = reg.delete_value(path, name)
        else:
            done = reg.set_value(path, name, value, kind)
        if not done:
            errors.append(f"не записано: {path}\\{name}")
        else:
            changed += 1

    for c in spec.apply_cmds:
        r = _ps(c.script)
        if r["out"]:
            outputs.append(r["out"])
        if not r["ok"]:
            errors.append(r["err"] or f"команда вернула код {r['code']}")
        else:
            changed += 1

    if errors:
        rolled = _rollback_after_failure(spec, snapshot)
        tweak_store.forget(tweak_id)
        return {
            "ok": False, "tweak": tweak_id, "risk": spec.risk,
            "reason": "; ".join(errors[:3]) +
                      (f"\nАвтооткат: {rolled}" if rolled else
                       "\nИзменения отменены."),
        }

    ok, bad = _verify(spec)
    if not ok:
        rolled = _rollback_after_failure(spec, snapshot)
        tweak_store.forget(tweak_id)
        return {
            "ok": False, "tweak": tweak_id, "risk": spec.risk,
            "reason": ("Проверка после записи не прошла: " +
                       "; ".join(bad[:3]) +
                       (f"\nАвтооткат: {rolled}" if rolled else
                        "\nИзменения отменены.")),
        }

    data = tweak_store.recall(tweak_id)
    data["applied"] = True
    data["changed"] = changed
    tweak_store.remember(tweak_id, data)

    return {
        "ok": True, "tweak": tweak_id, "title": spec.title,
        "risk": spec.risk, "changed": changed,
        "restart": spec.restart, "reason": "",
        "output": "\n".join(outputs),
    }


def apply_many(tweak_ids, confirmed: bool = False) -> dict:
    """
    Применить набор. Одна точка отката на весь заход.

    ⚠ Это не оптимизация ради скорости: снимок системы дорогой,
    и 10 снимков подряд занимают место, ничего не добавляя.
    """
    ids = [t for t in tweak_ids if get(t) is not None]
    if not ids:
        return {"ok": 0, "failed": [], "reason": "Пустой набор"}

    needs_confirm = [t for t in ids
                     if get(t).risk in (RISK_CAUTION, RISK_DANGER)]
    if needs_confirm and not confirmed:
        return {"ok": 0, "failed": [(t, "нужно подтверждение")
                                    for t in needs_confirm],
                "reason": "Есть опасные настройки"}

    from . import backup_manager
    try:
        backup_manager.create_backup("Пакет твиков Lumen")
    except Exception as e:
        return {"ok": 0, "failed": [(t, f"нет точки отката: {e}")
                                    for t in ids]}

    done, failed = 0, []
    for tid in ids:
        r = apply(tid, confirmed=confirmed, make_backup=False)
        if r.get("ok"):
            done += 1
        else:
            failed.append((tid, r.get("reason", "ошибка")))
    return {"ok": done, "failed": failed, "total": len(ids)}


# ============================================================
# ОТКАТ
# ============================================================
def revert(tweak_id: str, make_backup: bool = False) -> dict:
    """
    Вернуть твик в состояние ДО применения.

    Источник правды — tweak_store: там точные значения, включая
    «значения не было». Если памяти нет (старая версия, другой
    запуск без файла), используется явный revert_writes. Если и
    его нет — записанные значения удаляются.
    """
    spec = get(tweak_id)
    if spec is None:
        return {"ok": False, "tweak": tweak_id, "reason": "Твик не найден"}

    from . import backup_manager, tweak_store

    if make_backup:
        try:
            backup_manager.create_backup(f"Откат твика: {spec.title}")
        except Exception as e:
            return {"ok": False, "tweak": tweak_id,
                    "reason": f"Нет точки отката: {e}"}

    memory = tweak_store.recall(tweak_id)
    errors = []

    if memory.get("reg"):
        errors.extend(_restore_snapshot(memory["reg"]))
    else:
        explicit = spec.revert_writes or tuple(
            RegWrite(p, n, None)
            for p, n, _v, _k in _ops_of(spec))
        for w in explicit:
            for p in expand_path(w.path):
                if w.value is None:
                    ok = reg.delete_value(p, w.name)
                else:
                    ok = reg.set_value(p, w.name, w.value, w.kind)
                if not ok:
                    errors.append(f"не откачено: {p}\\{w.name}")

    for c in spec.revert_cmds:
        r = _ps(c.script)
        if not r["ok"]:
            errors.append(r["err"] or "команда отката вернула ошибку")

    if errors:
        return {"ok": False, "tweak": tweak_id,
                "reason": "; ".join(errors[:4])}

    tweak_store.forget(tweak_id)
    return {"ok": True, "tweak": tweak_id, "title": spec.title}


def revert_many(tweak_ids, make_backup: bool = False) -> dict:
    ids = [t for t in tweak_ids if get(t) is not None]
    if not ids:
        return {"ok": 0, "failed": [], "total": 0}

    if make_backup:
        from . import backup_manager
        try:
            backup_manager.create_backup("Откат пакета твиков Lumen")
        except Exception as e:
            return {"ok": 0, "failed": [(t, f"нет точки отката: {e}")
                                        for t in ids],
                    "total": len(ids)}

    done, failed = 0, []
    for tid in ids:
        r = revert(tid, make_backup=False)
        if r.get("ok"):
            done += 1
        else:
            failed.append((tid, r.get("reason", "ошибка")))
    return {"ok": done, "failed": failed, "total": len(ids)}


# ============================================================
# КАТАЛОГ
# ============================================================
# stage1 импортирует этот модуль, поэтому обратная ссылка —
# только внутри функций: иначе получится цикл.
def get(tweak_id: str):
    try:
        from .stage1 import get as _get
        return _get(tweak_id)
    except Exception as e:
        print(f"[tweak_spec] каталог недоступен: {e}")
        return None


def all_specs() -> list:
    try:
        from .stage1 import all_tweaks
        return all_tweaks()
    except Exception as e:
        print(f"[tweak_spec] каталог недоступен: {e}")
        return []


def all_registry_targets() -> list:
    """
    Плоский список (hive, path, name) для backup_manager.

    ⚠ Сюда входят и writes, и deletes, и revert_writes: откат
    должен уметь вернуть любое из них, а снимок — знать путь.
    `%DISPLAY%` разворачивается по реальным веткам карты.
    """
    out, seen = [], set()

    def add(path, name):
        if ":" not in path:
            return
        hive, _, sub = path.partition(":")
        if hive not in ("HKLM", "HKCU", "HKCR", "HKU") or not sub or not name:
            return
        key = (hive, sub.lower(), name.lower())
        if key in seen:
            return
        seen.add(key)
        out.append((hive, sub, name))

    for spec in all_specs():
        for w in spec.writes:
            for p in expand_path(w.path):
                add(p, w.name)
        for d in spec.deletes:
            for p in expand_path(d.path):
                add(p, d.name)
        for w in spec.revert_writes:
            for p in expand_path(w.path):
                add(p, w.name)
    return out


def section_of(tweak_id: str) -> str:
    spec = get(tweak_id)
    return spec.section if spec else ""

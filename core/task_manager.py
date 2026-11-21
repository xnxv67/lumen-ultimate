"""
core/task_manager.py
Раздел 11 «Задачи»: планировщик Windows.

⚠ Почему не декларативный tweak_spec. У задачи нет «значения в
реестре», которое можно объявить заранее: путь задачи зависит от
сборки Windows, а состояние — Ready/Disabled. Поэтому здесь
отдельный путь с той же дисциплиной:

    • точка отката ДО изменения;
    • прежнее состояние (Enabled/Disabled) запоминается точно;
    • после изменения состояние перечитывается с планировщика;
    • откат без памяти не выдумывает, а честно отказывается.
"""

from . import backup_manager, ps, tweak_store


# Что искать в планировщике. Шаблоны — подстроки TaskPath+TaskName
# без учёта регистра. Список не «все задачи»: выключать всё
# подряд нельзя, часть задач нужна системе.
AREAS = {
    "insider": {
        "title": "Windows Insider",
        "hint": "Задачи программы предварительной оценки.",
        "patterns": ("insider",),
    },
    "maps": {
        "title": "Карты",
        "hint": "Обновление загружаемых карт и данных о пробках.",
        "patterns": ("maps",),
    },
    "analysis": {
        "title": "Анализ совместимости",
        "hint": "ProgramDataUpdater, Compatibility Appraiser, "
                "Consolidator и UsbCeip.",
        "patterns": ("programdataupdater", "compatibility appraiser",
                     "consolidator", "usbceip"),
    },
    "diagnostics": {
        "title": "Диагностика и отзывы",
        "hint": "DiagTrack, диагностические отчёты, сбор отзывов.",
        "patterns": ("diagtrack", "diagnosis", "feedback",
                     "windowsactiondialog"),
    },
    "proxy": {
        "title": "Автоопределение прокси",
        "hint": "Задачи, которые перепроверяют настройки прокси "
                "и WinHTTP.",
        "patterns": ("proxy", "wininet"),
    },
}


def _q(text: str) -> str:
    return "'" + str(text).replace("'", "''") + "'"


def list_tasks(limit: int = 300) -> list:
    """Все задачи: [{"path","name","state","enabled"}]."""
    data = ps.json_out(
        "$t = @(Get-ScheduledTask | Select-Object TaskPath,TaskName,State);"
        "$t | ConvertTo-Json -Compress -Depth 3", timeout=80)
    out = []
    for item in ps.as_list(data)[:limit]:
        if not isinstance(item, dict):
            continue
        state = str(item.get("State") or "")
        out.append({
            "path": str(item.get("TaskPath") or ""),
            "name": str(item.get("TaskName") or ""),
            "state": state,
            "enabled": state.lower() != "disabled",
        })
    return out


def _matches(task: dict, patterns) -> bool:
    text = (task["path"] + task["name"]).lower()
    return any(p in text for p in patterns)


def targets(area: str = "") -> list:
    """Задачи, подходящие под область. Пустая area — все области."""
    all_tasks = list_tasks()
    if area:
        conf = AREAS.get(area, {})
        pats = conf.get("patterns", ())
        return [t for t in all_tasks if _matches(t, pats)]

    seen, out = set(), []
    for conf in AREAS.values():
        for t in all_tasks:
            key = (t["path"].lower(), t["name"].lower())
            if key in seen:
                continue
            if _matches(t, conf["patterns"]):
                seen.add(key)
                out.append(t)
    return out


def _read_state(path: str, name: str):
    data = ps.json_out(
        f"$t = Get-ScheduledTask -TaskPath {_q(path)} "
        f"-TaskName {_q(name)}; "
        f"@{{state=[string]$t.State}} | ConvertTo-Json -Compress")
    items = ps.as_list(data)
    if not items or not isinstance(items[0], dict):
        return None
    state = str(items[0].get("state") or "")
    return state.lower() != "disabled"


def set_enabled(path: str, name: str, enabled: bool) -> dict:
    """
    Включить или выключить задачу. Прежнее состояние запоминается.
    """
    before = _read_state(path, name)
    if before is None:
        return {"ok": False, "reason": "Задача не найдена или "
                                       "планировщик не ответил"}

    key = f"task::{path}{name}"
    try:
        backup_manager.create_backup(
            f"Задача {name}: {'включить' if enabled else 'выключить'}")
    except Exception as e:
        return {"ok": False, "reason": f"Нет точки отката: {e}"}

    tweak_store.remember(key, {"enabled": before, "applied": False,
                               "path": path, "name": name})

    verb = "Enable-ScheduledTask" if enabled else "Disable-ScheduledTask"
    r = ps.run(f"{verb} -TaskPath {_q(path)} -TaskName {_q(name)} "
               f"| Out-Null")
    if not r["ok"]:
        tweak_store.forget(key)
        return {"ok": False, "reason": r["err"] or "планировщик отказал"}

    after = _read_state(path, name)
    if after is None or after != enabled:
        # вернуть как было, если прочиталось
        if before is not None:
            back = "Enable-ScheduledTask" if before else \
                "Disable-ScheduledTask"
            ps.run(f"{back} -TaskPath {_q(path)} -TaskName {_q(name)} "
                   f"| Out-Null")
        tweak_store.forget(key)
        return {"ok": False,
                "reason": "Планировщик не подтвердил новое состояние"}

    data = tweak_store.recall(key)
    data["applied"] = True
    tweak_store.remember(key, data)
    return {"ok": True, "enabled": enabled, "name": name}


def revert(path: str, name: str) -> dict:
    """Вернуть задаче то состояние, что было до нашего изменения."""
    key = f"task::{path}{name}"
    mem = tweak_store.recall(key)
    if not mem or "enabled" not in mem:
        return {"ok": False,
                "reason": "Нет памяти о прежнем состоянии задачи. "
                          "Верни из общей точки восстановления."}
    return set_enabled(path, name, bool(mem["enabled"]))


def toggle(path: str, name: str, enabled: bool) -> dict:
    return set_enabled(path, name, enabled)


def state_of(path: str, name: str):
    return _read_state(path, name)


def applied_paths() -> list:
    """Какие задачи менял движок (для отчёта)."""
    from . import tweak_store as ts
    out = []
    for key in ts.list_applied():
        if key.startswith("task::"):
            mem = ts.recall(key)
            out.append((mem.get("path", ""), mem.get("name", "")))
    return out

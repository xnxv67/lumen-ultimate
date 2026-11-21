"""
core/background_apps.py
Раздел 8 «Фоновая активность».

⚠ Здесь не «выключить всё, что не спит», а два разных действия:

  • автозапуск — обратимо (autostart_manager переносит ярлык или
    ставит флаг в StartupApproved);
  • удаление пакета — необратимо, поэтому живёт в разделе
    «Выпиливание», а здесь только ссылка на него.

Смешивать их в одну кнопку нельзя: «отключить Discord в фоне»
человек читает как «перестанет стартовать», а не «приложение
исчезнет с диска».
"""

from . import appx_manager, autostart_manager, backup_manager, tweak_store


# Что человек ожидает увидеть в этом разделе. Совпадение ищется
# по имени и по командной строке, без учёта регистра.
CATEGORIES = {
    "discord": {
        "title": "Discord", "emoji": "💬",
        "hint": "Обновляет статус и висит в фоне. Автозапуск "
                "отключается без удаления.",
        "match": ("discord",),
    },
    "steam": {
        "title": "Steam", "emoji": "🎮",
        "hint": "Steam можно запускать вручную перед игрой.",
        "match": ("steam",),
    },
    "xbox": {
        "title": "Xbox", "emoji": "🟢",
        "hint": "Game Bar, Xbox App и службы Xbox Live.",
        "match": ("xbox", "gamebar", "gamingapp"),
    },
    "edge": {
        "title": "Microsoft Edge", "emoji": "🌐",
        "hint": "Фоновые задачи и предзагрузка браузера.",
        "match": ("edge", "msedge"),
    },
    "msi": {
        "title": "MSI Center / Afterburner", "emoji": "🔴",
        "hint": "Панели MSI и RivaTuner стартуют вместе с Windows.",
        "match": ("msi", "afterburner", "rtss", "rivatuner"),
    },
    "other": {
        "title": "Другое", "emoji": "📦",
        "hint": "Остальные записи автозагрузки.",
        "match": (),
    },
}


def _category(item: dict) -> str:
    text = (str(item.get("name", "")) + " " +
            str(item.get("command", ""))).lower()
    for key, conf in CATEGORIES.items():
        if key == "other":
            continue
        if any(part in text for part in conf["match"]):
            return key
    return "other"


def _risk(item: dict) -> str:
    name = str(item.get("name", "")).lower()
    cmd = str(item.get("command", "")).lower()
    # Службы безопасности и драйверы не должны попадать под
    # «отключить фон» одним кликом.
    for bad in ("defender", "security", "antivirus", "audio",
                "realtek", "nvidia", "amd", "intel", "synaptics"):
        if bad in name or bad in cmd:
            return "danger"
    if autostart_manager.get_recommendation(item):
        return "safe"
    return "caution"


def list_autostart() -> list:
    out = []
    for item in autostart_manager.get_all():
        row = dict(item)
        row["kind"] = "autostart"
        row["category"] = _category(item)
        row["risk"] = _risk(item)
        row["reason"] = autostart_manager.get_recommendation(item)
        out.append(row)
    return out


def list_packages() -> list:
    """
    Установленные пакеты, которые обычно работают в фоне.

    ⚠ Это только подсказка: удаление отсюда не делается. Кнопка
    ведёт в «Выпиливание», где у каждого пакета есть риск и
    подтверждение.
    """
    wanted = ("Microsoft.Xbox", "Microsoft.GamingApp", "Microsoft.Teams",
              "MSTeams", "Microsoft.SkypeApp", "Microsoft.YourPhone",
              "Microsoft.BingWeather", "Microsoft.ZuneMusic")
    out = []
    for pkg in appx_manager.list_packages():
        if not any(pkg["name"].startswith(w) for w in wanted):
            continue
        row = dict(pkg)
        row["kind"] = "package"
        row["category"] = _category({"name": pkg["name"]})
        if row["category"] == "other":
            row["category"] = "xbox" if "xbox" in pkg["name"].lower() else "other"
        out.append(row)
    return out


def list_apps() -> dict:
    """Сгруппировано для интерфейса: {category: [rows]}."""
    rows = list_autostart() + list_packages()
    groups = {key: [] for key in CATEGORIES}
    for row in rows:
        groups.setdefault(row["category"], []).append(row)
    return groups


def _key(item: dict) -> str:
    if item.get("type") == "shortcut":
        return "auto::file::" + str(item.get("path", ""))
    return "auto::reg::" + str(item.get("hive", "")) + "::" + \
        str(item.get("name", ""))


def disable(item: dict, confirmed: bool = False) -> dict:
    """
    Убрать запись из автозагрузки.

    danger-записи (аудио, драйверы, безопасность) требуют
    подтверждения: отключение звукового драйвера не «ускоряет
    Windows», а оставляет человека без звука.
    """
    if item.get("kind") == "package":
        return {"ok": False, "skipped": True,
                "reason": "Пакет удаляется в разделе «Выпиливание» — "
                          "здесь только автозапуск"}

    risk = _risk(item)
    if risk == "danger" and not confirmed:
        return {"ok": False, "skipped": True,
                "reason": "Это драйвер или защита. Нужно подтверждение."}

    key = _key(item)
    try:
        backup_manager.create_backup(
            f"Автозагрузка: выключить {item.get('name', '')}")
    except Exception as e:
        return {"ok": False, "reason": f"Нет точки отката: {e}"}

    tweak_store.remember(key, {
        "applied": False,
        "name": item.get("name", ""),
        "type": item.get("type", ""),
        "path": item.get("path", ""),
        "hive": item.get("hive", ""),
        "reg_path": item.get("reg_path", ""),
        "location": item.get("location", ""),
    })

    if not autostart_manager.disable_item(item):
        tweak_store.forget(key)
        return {"ok": False, "reason": "Windows не дала изменить запись"}

    # Проверяем результат, а не верим возвращённому True.
    still = [r for r in autostart_manager.get_all()
             if r.get("name") == item.get("name")
             and r.get("enabled") is True]
    if still:
        autostart_manager.enable_item(item)
        tweak_store.forget(key)
        return {"ok": False,
                "reason": "Запись осталась включённой — изменение отменено"}

    data = tweak_store.recall(key)
    data["applied"] = True
    tweak_store.remember(key, data)
    return {"ok": True, "name": item.get("name", ""),
            "reason": "Убрано из автозагрузки. Приложение можно "
                      "запустить вручную."}


def enable(item: dict) -> dict:
    """Вернуть запись в автозагрузку."""
    if item.get("kind") == "package":
        return {"ok": False, "reason": "Это пакет, а не автозапуск"}

    if not autostart_manager.enable_item(item):
        return {"ok": False, "reason": "Windows не дала изменить запись"}

    tweak_store.forget(_key(item))
    return {"ok": True, "name": item.get("name", "")}


def revert(key: str) -> dict:
    """Откат по ключу памяти движка."""
    mem = tweak_store.recall(key)
    if not mem:
        return {"ok": False, "reason": "Нет памяти об этой записи"}
    item = {
        "name": mem.get("name", ""),
        "type": mem.get("type", ""),
        "path": mem.get("path", ""),
        "hive": mem.get("hive", ""),
        "reg_path": mem.get("reg_path", ""),
        "location": mem.get("location", ""),
    }
    return enable(item)

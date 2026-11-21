"""
core/appx_manager.py
Раздел 4 «Выпиливание»: установленные UWP-пакеты.

⚠ Удаление пакета нельзя отменить записью в реестр. Поэтому:
  • перед удалением создаётся общая точка отката;
  • в неё попадает список установленных пакетов (см.
    backup_manager._read_packages_snapshot);
  • «Восстановить» пытается зарегистрировать пакет из
    C:\\Program Files\\WindowsApps. Если файлов там уже нет —
    честно говорит, что вернуть можно только из Store.

Обещать полный откат удаления UWP было бы ложью.
"""

import re

from . import backup_manager, ps


REPO = (r"HKLM:SOFTWARE\Microsoft\Windows\CurrentVersion"
        r"\Appx\Repository\Packages")

# Понятные названия. Ключ — префикс имени пакета.
FRIENDLY = {
    "Microsoft.MicrosoftOfficeHub": "Office Hub (365)",
    "Microsoft.Office.Desktop": "Microsoft Office",
    "Microsoft.MicrosoftSolitaireCollection": "Solitaire",
    "Microsoft.XboxApp": "Xbox (старое приложение)",
    "Microsoft.XboxGamingOverlay": "Xbox Game Bar",
    "Microsoft.XboxGameOverlay": "Xbox Game Overlay",
    "Microsoft.XboxIdentityProvider": "Xbox Identity Provider",
    "Microsoft.XboxSpeechToTextOverlay": "Xbox Speech To Text",
    "Microsoft.GamingApp": "Xbox (новое приложение)",
    "Microsoft.BingWeather": "Погода",
    "Microsoft.BingNews": "Новости",
    "Microsoft.BingFinance": "Финансы",
    "Microsoft.BingSports": "Спорт",
    "Microsoft.GetHelp": "Получить помощь",
    "Microsoft.Getstarted": "Советы",
    "Microsoft.WindowsFeedbackHub": "Центр отзывов",
    "Microsoft.ZuneMusic": "Media Player",
    "Microsoft.ZuneVideo": "Фильмы и ТВ",
    "Microsoft.People": "Люди",
    "Microsoft.MicrosoftStickyNotes": "Записки",
    "Microsoft.SkypeApp": "Skype",
    "Microsoft.Teams": "Teams",
    "MSTeams": "Teams",
    "Microsoft.YourPhone": "Связь с телефоном",
    "Microsoft.WindowsMaps": "Карты",
    "Microsoft.Microsoft3DViewer": "3D Viewer",
    "Microsoft.MixedReality.Portal": "Mixed Reality",
    "Microsoft.OneConnect": "OneConnect",
    "Microsoft.Print3D": "Print 3D",
    "Microsoft.Wallet": "Wallet",
    "Microsoft.549981C3F5F10": "Cortana",
    "Microsoft.MicrosoftEdge.Stable": "Microsoft Edge",
    "Microsoft.WindowsStore": "Microsoft Store",
    "Microsoft.DesktopAppInstaller": "App Installer (winget)",
    "Microsoft.WindowsTerminal": "Windows Terminal",
    "Microsoft.WindowsCalculator": "Калькулятор",
    "Microsoft.WindowsCamera": "Камера",
    "Microsoft.WindowsPhotos": "Фотографии",
    "Microsoft.WindowsNotepad": "Блокнот",
    "Microsoft.Paint": "Paint",
    "Microsoft.ScreenSketch": "Набросок на фрагменте",
    "Microsoft.WindowsAlarms": "Будильники",
    "Microsoft.WindowsSoundRecorder": "Запись звука",
    "Microsoft.StorePurchaseApp": "Store Purchase App",
    "Microsoft.AAD.BrokerPlugin": "AAD Broker",
    "Microsoft.AccountsControl": "Accounts Control",
    "Microsoft.LockApp": "Lock App",
    "Microsoft.Windows.ShellExperienceHost": "Shell Experience Host",
    "Microsoft.Windows.StartMenuExperienceHost": "Start Menu",
    "Microsoft.Windows.Search": "Windows Search",
    "Microsoft.Copilot": "Copilot",
    "Microsoft.Windows.Photos": "Фотографии",
}

# Удалять их — почти всегда плохая идея. Не запрещаем, но
# помечаем красным и предупреждаем.
CRITICAL = {
    "Microsoft.WindowsStore": "Store — через него ставятся и "
                              "обновляются остальные приложения",
    "Microsoft.DesktopAppInstaller": "winget перестанет работать",
    "Microsoft.XboxIdentityProvider": "многие игры не смогут войти "
                                      "в Xbox Live",
    "Microsoft.Windows.ShellExperienceHost": "оболочка Windows",
    "Microsoft.Windows.StartMenuExperienceHost": "меню Пуск",
    "Microsoft.Windows.Search": "поиск Windows",
    "Microsoft.LockApp": "экран блокировки",
    "Microsoft.AAD.BrokerPlugin": "вход в учётную запись",
    "Microsoft.AccountsControl": "вход в учётную запись",
    "Microsoft.WindowsTerminal": "терминал (может быть нужен)",
}


def _friendly(name: str) -> str:
    for prefix, title in FRIENDLY.items():
        if name == prefix or name.startswith(prefix + "."):
            return title
    return name


def _risk(name: str) -> str:
    if name in CRITICAL:
        return "danger"
    if name in ("Microsoft.GamingApp", "Microsoft.XboxApp",
                "Microsoft.MicrosoftOfficeHub"):
        return "caution"
    return "safe"


def _critical_reason(name: str) -> str:
    return CRITICAL.get(name, "")


def list_packages(force: bool = False) -> list:
    """
    Установленные пакеты текущего пользователя.

    ⚠ Кэш на 15 секунд: Get-AppxPackage — это PowerShell и
    около секунды. Вкладка не должна ждать его на каждый
    переключатель, но и показывать устаревший список после
    удаления нельзя.
    """
    global _cache, _cache_at
    import time
    if not force and _cache and (time.time() - _cache_at) < 15:
        return list(_cache)

    data = ps.json_out(
        "$p = @(Get-AppxPackage | Where-Object "
        "{-not $_.IsFramework} | Select-Object "
        "Name,PackageFullName,Version,NonRemovable);"
        "$p | ConvertTo-Json -Compress -Depth 3", timeout=120)
    items = ps.as_list(data)
    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("Name") or "")
        if not name:
            continue
        out.append({
            "name": name,
            "full": str(item.get("PackageFullName") or ""),
            "version": str(item.get("Version") or ""),
            "friendly": _friendly(name),
            "risk": _risk(name),
            "reason": _critical_reason(name),
            "non_removable": bool(item.get("NonRemovable")),
        })
    out.sort(key=lambda p: (p["risk"] != "safe", p["friendly"].lower()))
    _cache = out
    _cache_at = time.time()
    return list(out)


_cache = []
_cache_at = 0.0


def refresh():
    list_packages(force=True)


def remove(name: str, all_users: bool = False) -> dict:
    """
    Удалить пакет. Возвращает {"ok", "reason", "restore_hint"}.

    ⚠ all_users=False намеренно по умолчанию: удаление для всех
    пользователей требует повышенных прав и задевает чужие
    профили на этом компьютере.
    """
    if not name:
        return {"ok": False, "reason": "Не указано имя пакета"}

    try:
        backup_manager.create_backup(f"Удаление пакета: {_friendly(name)}")
    except Exception as e:
        return {"ok": False,
                "reason": f"Нет точки отката: {e}. Пакет не удалён."}

    q = "'" + name.replace("'", "''") + "'"
    if all_users:
        script = (f"Get-AppxPackage -AllUsers -Name {q} | "
                  f"Remove-AppxPackage -AllUsers -ErrorAction Stop")
    else:
        script = (f"Get-AppxPackage -Name {q} | "
                  f"Remove-AppxPackage -ErrorAction Stop")

    r = ps.run(script, timeout=180)
    refresh()
    if not r["ok"]:
        return {"ok": False, "reason": r["err"] or "Windows отказала",
                "restore_hint": ""}

    still = [p for p in list_packages(force=True) if p["name"] == name]
    if still:
        return {"ok": False,
                "reason": "Команда прошла, но пакет всё ещё в списке. "
                          "Возможно, он закреплён системой.",
                "restore_hint": ""}

    return {
        "ok": True,
        "reason": "",
        "restore_hint": ("Вернуть: кнопка «Восстановить» ниже. "
                         "Если файлов пакета уже нет — только Store."),
    }


def restore(name: str) -> dict:
    """
    Попытаться зарегистрировать пакет обратно из WindowsApps.

    ⚠ Это не «откат» в строгом смысле: если файлы пакета удалены
    вместе с профилем, регистрировать нечего. Поэтому результат
    честный, а не «готово».
    """
    q = "'" + name.replace("'", "''") + "'"
    script = (
        f"$n = {q}; "
        f"$m = Get-ChildItem -Path "
        f"'C:\\Program Files\\WindowsApps' -Directory "
        f"-Filter ($n + '_*') -ErrorAction SilentlyContinue | "
        f"ForEach-Object {{ Join-Path $_.FullName 'AppxManifest.xml' }} | "
        f"Where-Object {{ Test-Path $_ }} | Select-Object -First 1; "
        f"if (-not $m) {{ throw 'Файлы пакета не найдены в WindowsApps' }}; "
        f"Add-AppxPackage -Register $m -DisableDevelopmentMode "
        f"-ErrorAction Stop; 'OK'"
    )
    r = ps.run(script, timeout=180)
    refresh()
    if r["ok"]:
        return {"ok": True, "reason": "Пакет зарегистрирован заново."}
    return {"ok": False, "reason": r["err"] or "не удалось"}


def installed_names() -> list:
    """
    Быстрый список имён из реестра — для снимка бэкапа.

    ⚠ Здесь именно реестр, а не PowerShell: снимок создаётся на
    каждый твик, и секундный запуск PowerShell в нём не нужен.
    Ветка Repository\\Packages содержит полные имена пакетов.
    """
    out = []
    try:
        import winreg
        path = (r"Software\Classes\Local Settings\Software\Microsoft"
                r"\Windows\CurrentVersion\AppModel\Repository\Packages")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                # Name_1.2.3.4_x64__publisher
                m = re.match(r"^(.+?)_\d+\.\d+", sub)
                if m:
                    out.append(m.group(1))
    except Exception as e:
        print(f"[appx] список из реестра: {e}")
    return sorted(set(out))


def categories() -> dict:
    """Для интерфейса: сгруппировать по смыслу."""
    groups = {
        "office": ("Microsoft.MicrosoftOfficeHub", "Microsoft.Office.Desktop"),
        "xbox": ("Microsoft.Xbox", "Microsoft.GamingApp"),
        "games": ("Microsoft.MicrosoftSolitaireCollection",),
        "media": ("Microsoft.Zune", "Microsoft.SkypeApp", "MSTeams",
                  "Microsoft.Teams"),
        "news": ("Microsoft.Bing", "Microsoft.GetHelp", "Microsoft.Getstarted",
                 "Microsoft.WindowsFeedbackHub"),
        "system": ("Microsoft.WindowsStore", "Microsoft.DesktopAppInstaller",
                   "Microsoft.Windows.ShellExperienceHost",
                   "Microsoft.Windows.StartMenuExperienceHost",
                   "Microsoft.Windows.Search", "Microsoft.LockApp"),
    }
    result = {k: [] for k in groups}
    for pkg in list_packages():
        placed = False
        for key, prefixes in groups.items():
            if any(pkg["name"].startswith(p) for p in prefixes):
                result[key].append(pkg)
                placed = True
                break
        if not placed:
            result.setdefault("other", []).append(pkg)
    return result

"""
core/cleanup_manager.py
Раздел 5 «Очистка»: временные файлы, кэши и остатки.

⚠ Очистка — единственный раздел, где «откат» невозможен по
природе. Удалённый кэш не восстанавливается, и притворяться
иначе нельзя. Поэтому:

  • каждая кнопка говорит, что удаляет и куда смотрит;
  • перед удалением создаётся общая точка отката (она не вернёт
    файлы, но зафиксирует состояние системы);
  • удаляются только перечисленные пути, без «почистить всё,
    что похоже на мусор».

Кэш браузеров и разработчика удаляется при закрытом приложении:
иначе Windows не отдаст занятые файлы, и отчёт будет врать про
«освобождено».
"""

import os
from pathlib import Path

from . import backup_manager, disk_cleaner, ps


# ============================================================
# ПУТИ
# ============================================================
def _local(*parts) -> Path:
    base = os.environ.get("LOCALAPPDATA", "")
    return Path(base, *parts) if base else Path()


def _roaming(*parts) -> Path:
    base = os.environ.get("APPDATA", "")
    return Path(base, *parts) if base else Path()


def _programdata(*parts) -> Path:
    base = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
    return Path(base, *parts)


def _home(*parts) -> Path:
    return Path.home().joinpath(*parts)


def _browser_dirs() -> list:
    dirs = list(disk_cleaner.get_browser_cache_dirs())

    # ⚠ Существующий disk_cleaner знает Chrome, Edge и Firefox.
    # Brave и Opera — те же движки, но другие папки; без них
    # «кэш браузеров» чистил бы не всё, что обещает название.
    brave = _local("BraveSoftware", "Brave-Browser", "User Data")
    if brave.exists():
        dirs += list(brave.glob("*/Cache")) + list(brave.glob("*/Code Cache"))

    opera = _roaming("Opera Software", "Opera Stable")
    if opera.exists():
        dirs += [opera / "Cache", opera / "Code Cache"]

    # Firefox пишет кэш ещё и в Roaming на части версий
    ff_roam = _roaming("Mozilla", "Firefox", "Profiles")
    if ff_roam.exists():
        dirs += list(ff_roam.glob("*/cache2"))

    seen, out = set(), []
    for d in dirs:
        try:
            key = str(d.resolve()).lower()
        except OSError:
            key = str(d).lower()
        if key in seen or not d.exists():
            continue
        seen.add(key)
        out.append(d)
    return out


def _dev_dirs() -> list:
    candidates = [
        _local("Microsoft", "VisualStudio", "ComponentModelCache"),
        _local("Microsoft", "VSCommon", "ComponentModelCache"),
        _home(".nuget", "packages"),
        _local("NuGet", "v3-cache"),
        _local("NuGet", "plugins-cache"),
        _roaming("npm-cache"),
        _local("npm-cache"),
        _local("Yarn", "Cache"),
        _local("pnpm-cache"),
        _local("pnpm", "store"),
        _home(".dotnet", "NuGetFallbackFolder"),
        _home(".templateengine"),
    ]
    return [d for d in candidates if d and d.exists()]


def _nvidia_dirs() -> list:
    candidates = [
        _local("NVIDIA", "DXCache"),
        _local("NVIDIA", "GLCache"),
        _local("NVIDIA Corporation", "NV_Cache"),
        _programdata("NVIDIA Corporation", "NV_Cache"),
        _programdata("NVIDIA", "DXCache"),
        _local("D3DSCache"),
    ]
    return [d for d in candidates if d and d.exists()]


def _defender_logs() -> list:
    return [
        _programdata("Microsoft", "Windows Defender", "Support"),
        _programdata("Microsoft", "Windows Defender", "Scans", "History"),
    ]


def _wer_dirs() -> list:
    return [
        _programdata("Microsoft", "Windows", "WER"),
        _local("Microsoft", "Windows", "WER"),
        _local("CrashDumps"),
    ]


# ============================================================
# ОПЕРАЦИИ
# ============================================================
def _clear_paths(paths, label: str) -> dict:
    deleted = errors = 0
    for p in paths:
        if not p or not p.exists():
            continue
        d, e = disk_cleaner._safe_clear_dir(p)
        deleted += d
        errors += e
    return {
        "ok": errors == 0,
        "deleted": deleted,
        "errors": errors,
        "label": label,
        "reason": "" if errors == 0 else
                  f"{errors} файлов заняты другой программой",
    }


def _dirs_size(paths) -> int:
    total = 0
    for p in paths:
        if p and p.exists():
            total += disk_cleaner.dir_size(p)
    return total


def _windows_update() -> dict:
    """
    Кэш скачанных обновлений.

    ⚠ Службы останавливаются только на время удаления. Если
    удаление упало, они всё равно поднимаются: оставить Windows
    Update выключенным «в наказание» — это сломать систему тише,
    чем показать ошибку.
    """
    services = ["wuauserv", "bits", "dosvc", "cryptsvc"]
    for svc in services:
        ps.run(f"Stop-Service -Name {svc} -Force -ErrorAction SilentlyContinue")
    try:
        paths = [
            Path(os.environ.get("SystemRoot", r"C:\Windows"),
                 "SoftwareDistribution", "Download"),
            Path(os.environ.get("SystemRoot", r"C:\Windows"), "Temp"),
        ]
        res = _clear_paths(paths, "Центр обновления")
    finally:
        for svc in services:
            ps.run(f"Start-Service -Name {svc} -ErrorAction SilentlyContinue")
    return res


def _stale_devices() -> dict:
    """
    Удалить устройства, которых физически нет.

    ⚠ danger: «неизвестное устройство» может быть мостом,
    который Windows использует для питания USB. Поэтому кнопка
    спрашивает подтверждение, а не срабатывает вместе с кэшем.
    """
    r = ps.run(
        "$d = @(Get-PnpDevice -PresentOnly:$false -ErrorAction Stop | "
        "Where-Object { $_.Status -eq 'Unknown' }); "
        "if ($d.Count -eq 0) { 'НЕТ'; exit 0 }; "
        "foreach ($x in $d) { "
        "  try { Remove-PnpDevice -InstanceId $x.InstanceId "
        "        -Confirm:$false -ErrorAction Stop; \"OK $($x.FriendlyName)\" } "
        "  catch { \"ERR $($x.FriendlyName): $($_.Exception.Message)\" } "
        "}", timeout=180)
    lines = [ln for ln in (r["out"] or "").splitlines() if ln.strip()]
    ok_lines = [ln for ln in lines if ln.startswith("OK ")]
    err_lines = [ln for ln in lines if ln.startswith("ERR ")]
    if not r["ok"] and not lines:
        return {"ok": False, "deleted": 0,
                "reason": r["err"] or "Диспетчер устройств не ответил"}
    if "НЕТ" in lines and not ok_lines:
        return {"ok": True, "deleted": 0,
                "reason": "Отключённых устройств нет"}
    return {
        "ok": not err_lines or bool(ok_lines),
        "deleted": len(ok_lines),
        "reason": ("Удалено устройств: " + str(len(ok_lines)) +
                   (f", ошибок: {len(err_lines)}" if err_lines else "")),
    }


def _uwp_leftovers() -> dict:
    """
    Остатки удалённых пакетов в WindowsApps и очередь развёртывания.

    ⚠ Здесь нет удаления самих пакетов — этим занимается раздел
    «Выпиливание». Чистятся только временные папки, которые
    Windows оставляет после своих же операций.
    """
    paths = [
        Path(os.environ.get("SystemRoot", r"C:\Windows"),
             "Temp", "AppXDeploymentServer"),
        Path(os.environ.get("ProgramData", r"C:\ProgramData"),
             "Microsoft", "Windows", "AppRepository", "Temp"),
    ]
    return _clear_paths(paths, "Остатки UWP")


def _empty_recycle() -> dict:
    ok = disk_cleaner.empty_recycle_bin()
    return {"ok": bool(ok), "deleted": 1 if ok else 0,
            "reason": "" if ok else "Корзина занята или недоступна"}


# ============================================================
# КАТАЛОГ
# ============================================================
# Функции хранятся здесь же, чтобы интерфейс не собирал имена
# вручную: одна карточка — одна запись.
ACTIONS = [
    {
        "id": "temp",
        "title": "Временные файлы Windows",
        "hint": "TEMP пользователя, C:\\Windows\\Temp, Prefetch.",
        "risk": "safe",
        "irreversible": True,
        "paths": disk_cleaner.get_temp_dirs,
        "run": lambda: _clear_paths(disk_cleaner.get_temp_dirs(),
                                    "Временные файлы"),
    },
    {
        "id": "thumbnails",
        "title": "Кэш эскизов проводника",
        "hint": "Миниатюры файлов. Проводник перестроит их сам.",
        "risk": "safe",
        "irreversible": True,
        "paths": lambda: ([p] if (p := disk_cleaner.get_thumbnail_cache())
                          else []),
        "run": lambda: _clear_paths(
            ([p] if (p := disk_cleaner.get_thumbnail_cache()) else []),
            "Кэш эскизов"),
    },
    {
        "id": "update_cache",
        "title": "Кэш Центра обновления",
        "hint": "SoftwareDistribution\\Download. Скачанные "
                "обновления будут загружены заново.",
        "risk": "caution",
        "irreversible": True,
        "paths": lambda: [
            Path(os.environ.get("SystemRoot", r"C:\Windows"),
                 "SoftwareDistribution", "Download")],
        "run": _windows_update,
    },
    {
        "id": "defender_logs",
        "title": "Логи и история Defender",
        "hint": "Отчёты сканирования. Сама защита не отключается.",
        "risk": "safe",
        "irreversible": True,
        "paths": _defender_logs,
        "run": lambda: _clear_paths(_defender_logs(), "Логи Defender"),
    },
    {
        "id": "wer_logs",
        "title": "Отчёты об ошибках (WER)",
        "hint": "Дампы и отчёты о падениях. Старые причины "
                "падений после очистки не посмотреть.",
        "risk": "safe",
        "irreversible": True,
        "paths": _wer_dirs,
        "run": lambda: _clear_paths(_wer_dirs(), "Отчёты WER"),
    },
    {
        "id": "shader_cache",
        "title": "Кэш шейдеров DirectX и NVIDIA",
        "hint": "D3DSCache, DXCache, GLCache, NV_Cache. Игры "
                "скомпилируют шейдеры заново при первом запуске.",
        "risk": "safe",
        "irreversible": True,
        "paths": _nvidia_dirs,
        "run": lambda: _clear_paths(_nvidia_dirs(), "Кэш шейдеров"),
    },
    {
        "id": "browser_cache",
        "title": "Кэш браузеров",
        "hint": "Chrome, Edge, Brave, Opera, Firefox. Закрой "
                "браузеры перед очисткой.",
        "risk": "safe",
        "irreversible": True,
        "paths": _browser_dirs,
        "run": lambda: _clear_paths(_browser_dirs(), "Кэш браузеров"),
    },
    {
        "id": "dev_cache",
        "title": "Кэш инструментов разработчика",
        "hint": "NuGet, npm, Yarn, pnpm, .NET, Visual Studio. "
                "Проекты не удаляются — только скачанные пакеты.",
        "risk": "caution",
        "irreversible": True,
        "paths": _dev_dirs,
        "run": lambda: _clear_paths(_dev_dirs(), "Кэш разработчика"),
    },
    {
        "id": "uwp_leftovers",
        "title": "Остатки удалённых UWP-пакетов",
        "hint": "Временные папки развёртывания, а не сами "
                "приложения.",
        "risk": "safe",
        "irreversible": True,
        "paths": lambda: [
            Path(os.environ.get("SystemRoot", r"C:\Windows"),
                 "Temp", "AppXDeploymentServer"),
            Path(os.environ.get("ProgramData", r"C:\ProgramData"),
                 "Microsoft", "Windows", "AppRepository", "Temp"),
        ],
        "run": _uwp_leftovers,
    },
    {
        "id": "recycle_bin",
        "title": "Корзина",
        "hint": "Файлы, удалённые в корзину. Восстановить их "
                "после очистки нельзя.",
        "risk": "caution",
        "irreversible": True,
        "paths": lambda: [],
        "run": _empty_recycle,
    },
    {
        "id": "stale_devices",
        "title": "Устройства, которых нет",
        "hint": "Записи о когда-то подключённом оборудовании. "
                "На некоторых ноутбуках через такие узлы питается "
                "USB — удаляй осознанно.",
        "risk": "danger",
        "irreversible": True,
        "paths": lambda: [],
        "run": _stale_devices,
    },
]

_BY_ID = {a["id"]: a for a in ACTIONS}


def list_actions() -> list:
    """Метаданные без запуска: id, название, подсказка, риск."""
    return [
        {k: a[k] for k in ("id", "title", "hint", "risk", "irreversible")}
        for a in ACTIONS
    ]


def size_of(action_id: str) -> int:
    """Сколько занимает. Ошибки чтения — 0, а не исключение."""
    action = _BY_ID.get(action_id)
    if action is None:
        return 0
    try:
        return _dirs_size(action["paths"]())
    except Exception as e:
        print(f"[cleanup] размер {action_id}: {e}")
        return 0


def run(action_id: str, confirmed: bool = False) -> dict:
    """
    Выполнить очистку.

    confirmed=False для caution/danger — отказ без изменений, как
    и у остальных опасных настроек.
    """
    action = _BY_ID.get(action_id)
    if action is None:
        return {"ok": False, "reason": "Действие не найдено"}

    if action["risk"] in ("caution", "danger") and not confirmed:
        return {"ok": False, "skipped": True,
                "reason": "Нужно подтверждение: действие необратимо"}

    try:
        backup_manager.create_backup(f"Очистка: {action['title']}")
    except Exception as e:
        return {"ok": False,
                "reason": f"Нет точки отката: {e}. Ничего не удалено."}

    try:
        result = action["run"]()
    except Exception as e:
        return {"ok": False, "reason": f"{type(e).__name__}: {e}"}

    result.setdefault("id", action_id)
    result.setdefault("title", action["title"])
    return result

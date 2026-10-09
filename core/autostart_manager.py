"""
"""

import os
import winreg
from pathlib import Path


REG_RUN_CURRENT = (winreg.HKEY_CURRENT_USER,
                   r"Software\Microsoft\Windows\CurrentVersion\Run")
REG_RUN_LOCAL   = (winreg.HKEY_LOCAL_MACHINE,
                   r"Software\Microsoft\Windows\CurrentVersion\Run")
APPROVED_CU = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
APPROVED_LM = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"

STARTUP_FOLDER_USER = (
    Path(os.getenv("APPDATA", "")) /
    "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
)
STARTUP_FOLDER_ALL = Path(
    "C:/ProgramData/Microsoft/Windows/Start Menu/Programs/Startup"
)


RECOMMENDED_DISABLE = {
    "steam": "Steam можно запускать вручную",
    "epicgameslauncher": "Epic запускается при игре",
    "discord": "Discord обновляет статус в фоне",
    "spotify": "Spotify можно запускать самому",
    "skype": "Skype — устаревшее",
    "teams": "Teams ест много RAM",
    "onedrive": "Если не пользуешься — отключи",
    "dropbox": "Если не пользуешься — отключи",
    "googledrive": "Если не пользуешься — отключи",
    "adobegc": "Adobe Creative Cloud жрёт ресурсы",
    "acrotray": "Adobe Acrobat — жрёт ресурсы",
    "itunes": "iTunes — можно вручную",
    "quicktime": "QuickTime — можно вручную",
    "groove": "Groove Music",
    "cortana": "Cortana",
    "yourphone": "Связь с телефоном",
    "gamebar": "Game Bar",
    "xbox": "Xbox",
    "taskbarhero": "TaskBarHero можно запускать вручную",
}


def _read_reg_run(hive, path: str, location: str, hive_str: str) -> list[dict]:
    items = []
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as key:
            i = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(key, i)
                    items.append({
                        "name": name,
                        "command": value,
                        "location": location,
                        "enabled": True,
                        "type": "registry",
                        "hive": hive_str,
                        "reg_path": path,
                    })
                    i += 1
                except OSError:
                    break
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"[autostart] Ошибка {location}: {e}")
    return items


def _read_startup_folder(folder: Path, location: str) -> list[dict]:
    items = []
    if not folder.exists():
        return items
    try:
        for f in folder.iterdir():
            if f.is_file() and f.suffix.lower() in (".lnk", ".url", ".exe", ".bat"):
                items.append({
                    "name": f.stem,
                    "command": str(f),
                    "location": location,
                    "enabled": True,
                    "type": "shortcut",
                    "path": str(f),
                })
    except Exception as e:
        print(f"[autostart] Ошибка папки: {e}")
    return items


def _is_disabled_in_approved(name: str, hive_str: str) -> bool:
    try:
        if hive_str == "HKCU":
            hive = winreg.HKEY_CURRENT_USER
            path = APPROVED_CU
        else:
            hive = winreg.HKEY_LOCAL_MACHINE
            path = APPROVED_LM

        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            try:
                value, _ = winreg.QueryValueEx(k, name)
                if isinstance(value, bytes) and len(value) > 0:
                    return value[0] == 0x03
            except FileNotFoundError:
                return False
    except FileNotFoundError:
        return False
    except Exception:
        return False
    return False


def hide_existing_backup_dirs() -> int:
    """
    Убирает старые папки _disabled_by_lumen из автозагрузки.

    ⚠ Папка появлялась в проводнике автозагрузки и выглядела как
    мусор, хотя внутри лежат целые ярлыки, которые Lumen отключил.
    Пользователь спросил, что это.

    Скрыть не получилось: папкой владеет Администраторы, и
    SetFileAttributes возвращал «отказано в доступе» без повышения.
    Поэтому не скрываем, а переносим в данные приложения — там
    уже лежат бэкапы и логи, и в автозагрузке становится чисто.

    Возвращает число найденных папок.
    """
    import os
    import shutil

    from . import config

    roots = [
        Path(os.environ.get("APPDATA", "")) /
        "Microsoft/Windows/Start Menu/Programs/Startup",
        Path(os.environ.get("PROGRAMDATA", "")) /
        "Microsoft/Windows/Start Menu/Programs/Startup",
    ]

    target = config.DATA_DIR / "disabled_autostart"
    found = 0

    for root in roots:
        try:
            if not root.exists():
                continue
            old = root / DISABLED_DIR
            if not old.exists():
                continue
            target.mkdir(parents=True, exist_ok=True)
            for f in old.iterdir():
                if not f.is_file():
                    continue
                tag = "user" if "Roaming" in str(old) else "all"
                dst = target / f"{tag}_{f.name}"
                try:
                    if dst.exists():
                        dst.unlink()
                    f.rename(dst)
                except Exception:
                    pass
            try:
                old.rmdir()          # удалится только если опустела
            except Exception:
                pass
            found += 1
        except Exception:
            continue

    return found


def get_all() -> list[dict]:
    items = []
    items.extend(_read_reg_run(*REG_RUN_CURRENT, "HKCU", "HKCU"))
    items.extend(_read_reg_run(*REG_RUN_LOCAL, "HKLM", "HKLM"))
    items.extend(_read_startup_folder(STARTUP_FOLDER_USER, "Startup (user)"))
    items.extend(_read_startup_folder(STARTUP_FOLDER_ALL, "Startup (all)"))

    for item in items:
        if item["type"] == "registry":
            item["enabled"] = not _is_disabled_in_approved(item["name"], item["hive"])

    items.sort(key=lambda x: (not x["enabled"], x["name"].lower()))
    return items


DISABLED_DIR = "_disabled_by_lumen"


def _backup_dir_for(p: Path) -> Path:
    """
    Куда складывать отключённые ярлыки.

    ⚠ Раньше папка _disabled_by_lumen создавалась прямо в папке
    автозагрузки, и пользователь видел её в проводнике: выглядело
    так, будто программа наследила там мусор. Скрыть не вышло —
    папкой владеет Администраторы, SetFileAttributes возвращал
    «отказано в доступе» без повышения прав.

    Теперь папка лежит в данных самого приложения, рядом с
    бэкапами и логами. В автозагрузке остаётся чисто, а ярлыки
    целы и откатываются как раньше.
    """
    from . import config
    d = config.DATA_DIR / "disabled_autostart"
    try:
        d.mkdir(parents=True, exist_ok=True)
    except Exception:
        d = p.parent / DISABLED_DIR
        d.mkdir(exist_ok=True)
    return d


def _backup_path_for(p: Path) -> Path:
    """Путь конкретного отключённого ярлыка."""
    # разные папки автозагрузки (пользовательская и общая) не должны
    # путать файлы с одинаковым именем
    tag = "user" if "Roaming" in str(p.parent) else "all"
    return _backup_dir_for(p) / f"{tag}_{p.name}"


def disable_item(item: dict) -> bool:
    try:
        if item["type"] == "shortcut":
            p = Path(item["path"])
            if p.exists():
                target = _backup_path_for(p)
                if target.exists():
                    target.unlink()
                p.rename(target)
            return True

        hive_str = item["hive"]
        if hive_str == "HKCU":
            hive = winreg.HKEY_CURRENT_USER
            path = APPROVED_CU
        else:
            hive = winreg.HKEY_LOCAL_MACHINE
            path = APPROVED_LM

        disabled_value = b"\x03\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
        with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, item["name"], 0, winreg.REG_BINARY, disabled_value)
        return True
    except Exception as e:
        print(f"[autostart] disable: {e}")
        return False


def enable_item(item: dict) -> bool:
    try:
        if item["type"] == "shortcut":
            p = Path(item["path"])
            backup_path = _backup_path_for(p)
            if backup_path.exists():
                if p.exists():
                    p.unlink()
                backup_path.rename(p)
            return True

        hive_str = item["hive"]
        if hive_str == "HKCU":
            hive = winreg.HKEY_CURRENT_USER
            path = APPROVED_CU
        else:
            hive = winreg.HKEY_LOCAL_MACHINE
            path = APPROVED_LM

        enabled_value = b"\x02\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
        with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, item["name"], 0, winreg.REG_BINARY, enabled_value)
        return True
    except Exception as e:
        print(f"[autostart] enable: {e}")
        return False


def get_recommendation(item: dict) -> str:
    name_low = item["name"].lower()
    cmd_low = item.get("command", "").lower()
    for key, reason in RECOMMENDED_DISABLE.items():
        if key in name_low or key in cmd_low:
            return reason
    return ""

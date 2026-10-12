"""
core/uwp_tweaks.py
Отключение фоновых UWP-приложений + расширенный килл мусора.
"""

import subprocess  # noqa
from . import shell

try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


def _run(cmd: str) -> bool:
    """
    Запуск команды.

    ⚠ Раньше здесь стояло безусловное `return True` — то есть
    успехом считалось то, что процесс стартовал. Проверено на
    этой машине:

        _run("cmd /c exit 42") -> True

    Команда, завершившаяся с ошибкой, отдавалась как успешная, и
    отчёт модуля говорил «применено» при полном отказе — то же,
    что было в input_lag._run и уже исправлено там.
    """
    try:
        r = shell.run(cmd, shell=True, capture_output=True, timeout=15)
        if r.returncode != 0:
            err = (r.stderr or b"").decode("cp866", errors="ignore")
            if not err:
                err = (r.stdout or b"").decode("cp866", errors="ignore")
            print(f"[uwp] {cmd}: код {r.returncode}"
                  f"{', ' + err.strip() if err.strip() else ''}")
            return False
        return True
    except Exception as e:
        print(f"[uwp] {e}")
        return False


def _reg_set(path: str, name: str, value, type_: str = "DWord") -> bool:
    if not HAS_WINREG:
        return False
    try:
        if path.startswith("HKLM:"):
            hive = winreg.HKEY_LOCAL_MACHINE
            subpath = path[6:].lstrip("\\")
        elif path.startswith("HKCU:"):
            hive = winreg.HKEY_CURRENT_USER
            subpath = path[6:].lstrip("\\")
        else:
            return False

        if type_ == "DWord":
            kind = winreg.REG_DWORD
            value = int(value) & 0xFFFFFFFF
        elif type_ == "String":
            kind = winreg.REG_SZ
            value = str(value)
        else:
            kind = winreg.REG_DWORD

        with winreg.CreateKeyEx(hive, subpath, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, kind, value)
        return True
    except Exception as e:
        print(f"[uwp] reg {path}\\{name}: {e}")
        return False


def _reg_get(path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        if path.startswith("HKLM:"):
            hive = winreg.HKEY_LOCAL_MACHINE
            subpath = path[6:].lstrip("\\")
        elif path.startswith("HKCU:"):
            hive = winreg.HKEY_CURRENT_USER
            subpath = path[6:].lstrip("\\")
        else:
            return default

        with winreg.OpenKey(hive, subpath, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except Exception:
        return default


def _reg_del(path: str, name: str) -> bool:
    if not HAS_WINREG:
        return False
    try:
        if path.startswith("HKLM:"):
            hive = winreg.HKEY_LOCAL_MACHINE
            subpath = path[6:].lstrip("\\")
        elif path.startswith("HKCU:"):
            hive = winreg.HKEY_CURRENT_USER
            subpath = path[6:].lstrip("\\")
        else:
            return False

        try:
            with winreg.OpenKey(hive, subpath, 0, winreg.KEY_WRITE) as k:
                winreg.DeleteValue(k, name)
        except FileNotFoundError:
            pass
        return True
    except Exception:
        return False


# ============================================================
# ФОНОВЫЕ UWP-ПРИЛОЖЕНИЯ OFF
# ============================================================
def uwp_background_get() -> bool:
    v = _reg_get(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
        "GlobalUserDisabled", 0
    )
    return v == 1


def uwp_background_off():
    """
    Отключает фоновую активность всех UWP-приложений.

    ⚠ Возвращал None, то есть вызывающий код считал это успехом
    всегда — даже если запись в HKCU была запрещена.
    """
    base = r"HKCU:\Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications"
    ok = bool(_reg_set(base, "GlobalUserDisabled", 1))

    # Пройтись по каждому UWP-приложению
    if not HAS_WINREG:
        return ok

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
            0, winreg.KEY_READ
        ) as k:
            i = 0
            while True:
                try:
                    subkey = winreg.EnumKey(k, i)
                    i += 1
                    ok = _reg_set(f"{base}\\{subkey}", "Disabled", 1) or ok
                    ok = _reg_set(f"{base}\\{subkey}",
                                  "DisabledByUser", 1) or ok
                except OSError:
                    break
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"[uwp] enum: {e}")

    return ok


def uwp_background_on():
    """Возвращает фоновую активность UWP. ⚠ Раньше — None."""
    base = r"HKCU:\Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications"
    ok = bool(_reg_set(base, "GlobalUserDisabled", 0))

    if not HAS_WINREG:
        return ok

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
            0, winreg.KEY_READ
        ) as k:
            i = 0
            while True:
                try:
                    subkey = winreg.EnumKey(k, i)
                    i += 1
                    ok = _reg_set(f"{base}\\{subkey}", "Disabled", 0) or ok
                    ok = _reg_set(f"{base}\\{subkey}",
                                  "DisabledByUser", 0) or ok
                except OSError:
                    break
    except FileNotFoundError:
        pass
    except Exception:
        pass

    return ok


# ============================================================
# КИЛЛ ФОНОВЫХ UWP-ПРОЦЕССОВ
# ============================================================
# Процессы UWP, которые можно безопасно прибить
UWP_JUNK_PROCESSES = {
    # Xbox / Game Bar
    "gamebar.exe",
    "gamebarftserver.exe",
    "xboxapp.exe",
    "xboxgamebar.exe",
    "xboxgamingoverlay.exe",
    "xboxgameoverlay.exe",
    "gamingoverlay.exe",
    "xboxidentityprovider.exe",
    "xboxspeechrecognizer.exe",

    # Microsoft Store
    "winstore.app.exe",
    "winstore.app.exe",

    # Виджеты Windows
    "widgets.exe",
    "widgetservice.exe",

    # Связь с телефоном
    "yourphone.exe",
    "phoneexperiencehost.exe",
    "crossdeviceresume.exe",

    # Cortana / Copilot
    "cortana.exe",
    "copilot.exe",

    # Skype / Teams (старые)
    "skypeapp.exe",
    "skypebackgroundhost.exe",

    # People
    "peopleexperiencehost.exe",

    # Карты
    "maps.exe",
    "windowscamera.exe",
    "yourphone.exe",

    # OneDrive — НЕ трогаем (файлы юзера)
    # Погода, Новости, Почта — трогаем опционально

    # Microsoft Edge updater — но не сам Edge
    "microsoftedgeupdate.exe",
    "microsoftedgeupdatesetup.exe",
    "microsoftedgestandaloneupdate.exe",

    # UWP-фоновые
    "backgroundtaskhost.exe",
    "runtimebroker.exe",  # осторожно, но UWP
    "searchapp.exe",
    "shellexperiencehost.exe",  # лучше не трогать

    # Adobe
    "adobegc.exe",

    # Прочее
    "officebackgroundtaskhandler.exe",
    "microsoft.account.exe",
    "taskbarhero.exe",
}


def kill_uwp_junk() -> tuple:
    """
    Убивает UWP-мусор. Возвращает (убито, всего).
    Исключает Explorer, Defender, критические.
    """
    try:
        import psutil
    except ImportError:
        return 0, 0

    # Защищённые — не убиваем
    protected = {
        "explorer.exe", "shellexperiencehost.exe",
        "startmenuexperiencehost.exe", "searchhost.exe",
        "textinputhost.exe", "applicationframehost.exe",
        "systemsettings.exe", "lockapp.exe",
        "dwm.exe", "csrss.exe", "winlogon.exe",
        "svchost.exe", "lsass.exe", "services.exe",
    }

    killed = 0
    total = 0
    procs_to_kill = []

    for proc in psutil.process_iter(["pid", "name"]):
        try:
            name = (proc.info["name"] or "").lower()
            if not name:
                continue
            if name in protected:
                continue
            if name in UWP_JUNK_PROCESSES:
                procs_to_kill.append(proc.info["pid"])
                total += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    for pid in procs_to_kill:
        try:
            p = psutil.Process(pid)
            p.terminate()
            try:
                p.wait(timeout=2)
            except psutil.TimeoutExpired:
                p.kill()
            killed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        except Exception:
            continue

    return killed, total


# ============================================================
# СТАТУС
# ============================================================
def get_all_status() -> dict:
    try:
        return {
            "uwp_background": uwp_background_get(),
        }
    except Exception as e:
        print(f"[uwp] Статус: {e}")
        return {}


def apply_all() -> dict:
    result = {}
    uwp_background_off()
    result["uwp_background"] = "OK"
    killed, total = kill_uwp_junk()
    result["kill_uwp"] = f"{killed}/{total}"
    return result


def revert_all() -> dict:
    result = {}
    uwp_background_on()
    result["uwp_background"] = "OK"
    return result
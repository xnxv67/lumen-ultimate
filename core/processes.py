"""
core/processes.py
Список процессов + фильтры + группировка + убийство.
Безопасно: только действительно мусор.
"""

import time
import psutil


PROTECTED = {
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe",
    "services.exe", "lsass.exe", "winlogon.exe", "svchost.exe",
    "dwm.exe", "spoolsv.exe", "fontdrvhost.exe", "sihost.exe",
    "ctfmon.exe", "runtimebroker.exe", "searchindexer.exe",
    "securityhealthservice.exe", "audiodg.exe", "conhost.exe",
    "dllhost.exe", "msmpeng.exe", "nissrv.exe",
    "explorer.exe", "startmenuexperiencehost.exe",
    "shellexperiencehost.exe", "textinputhost.exe",
    "applicationframehost.exe", "systemsettings.exe",
    "lockapp.exe", "searchhost.exe", "searchapp.exe",
    "msedge.exe", "chrome.exe", "firefox.exe", "opera.exe",
    "brave.exe", "vivaldi.exe", "yandex.exe",
    "discord.exe", "telegram.exe", "whatsapp.exe",
    "teams.exe", "msteams.exe", "skype.exe", "zoom.exe",
    "onedrive.exe", "dropbox.exe", "googledrivesync.exe",
    "python.exe", "pythonw.exe",
}


JUNK_PROCESSES = {
    # Виджеты и новости
    "widgets.exe", "widgetservice.exe",

    # Связь с телефоном
    "yourphone.exe", "phoneexperiencehost.exe",
    "crossdeviceresume.exe",

    # Ассистенты
    "cortana.exe", "copilot.exe",

    # Xbox / Game Bar
    "gamebar.exe", "gamebarftserver.exe",
    "xboxapp.exe", "xboxgamebar.exe", "xboxgamingoverlay.exe",
    "gamingoverlay.exe", "xboxgameoverlay.exe",
    "xboxidentityprovider.exe", "xboxspeechrecognizer.exe",

    # Edge — ТОЛЬКО updater
    "microsoftedgeupdate.exe", "microsoftedgeupdatesetup.exe",
    "microsoftedgestandaloneupdate.exe",

    # Skype
    "skypeapp.exe", "skypebackgroundhost.exe",

    # People
    "peopleexperiencehost.exe",

    # Фоновые задачи
    "backgroundtaskhost.exe",

    # Прочее
    "microsoft.account.exe",
    "officebackgroundtaskhandler.exe",
    "officeclicktorun.exe",

    # Adobe
    "adobegc.exe",
    "acrotray.exe",

    # UWP фоновые
    "windowscamera.exe",
    "maps.exe",
}


def get_processes(group: bool = True) -> list:
    raw = []

    for proc in psutil.process_iter(["pid", "name", "exe", "memory_info"]):
        try:
            info = proc.info
            name = info["name"] or ""
            name_lower = name.lower()

            if not name or name_lower in PROTECTED:
                continue

            try:
                cpu = proc.cpu_percent(interval=None) / psutil.cpu_count()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                cpu = 0.0

            mem = info.get("memory_info")
            ram_mb = (mem.rss / (1024 * 1024)) if mem else 0.0

            display = name[:-4] if name_lower.endswith(".exe") else name

            raw.append({
                "pid": info["pid"],
                "name": name,
                "display_name": display,
                "path": info.get("exe") or "",
                "ram_mb": round(ram_mb, 1),
                "cpu": round(cpu, 1),
                "is_junk": name_lower in JUNK_PROCESSES,
            })

        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
        except Exception:
            continue

    if group:
        grouped = {}
        for p in raw:
            key = p["name"].lower()
            if key in grouped:
                g = grouped[key]
                g["ram_mb"] = round(g["ram_mb"] + p["ram_mb"], 1)
                g["cpu"] = round(g["cpu"] + p["cpu"], 1)
                g["pids"].append(p["pid"])
                g["count"] += 1
            else:
                p["pids"] = [p["pid"]]
                p["count"] = 1
                grouped[key] = p
        result = list(grouped.values())
    else:
        for p in raw:
            p["pids"] = [p["pid"]]
            p["count"] = 1
        result = raw

    result.sort(key=lambda x: x["ram_mb"], reverse=True)
    return result


def kill_process(pid: int) -> tuple:
    try:
        proc = psutil.Process(pid)
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except psutil.TimeoutExpired:
            proc.kill()
        return True, "Закрыт"
    except psutil.NoSuchProcess:
        return True, "Уже закрыт"
    except psutil.AccessDenied:
        return False, "Нужны права администратора"
    except Exception as e:
        return False, f"Ошибка: {e}"


def kill_group(pids: list) -> tuple:
    ok = 0
    for pid in pids:
        success, _ = kill_process(pid)
        if success:
            ok += 1
    return ok, len(pids)


def kill_all_junk() -> tuple:
    """Двухпроходный килл мусора."""
    all_killed = 0
    all_total = 0

    procs = get_processes(group=False)
    junk_pids = [pid for p in procs if p["is_junk"] for pid in p["pids"]]
    ok, tot = kill_group(junk_pids)
    all_killed += ok
    all_total += tot

    time.sleep(1)

    procs = get_processes(group=False)
    junk_pids = [pid for p in procs if p["is_junk"] for pid in p["pids"]]
    if junk_pids:
        ok, tot = kill_group(junk_pids)
        all_killed += ok
        all_total += tot

    return all_killed, all_total


def format_ram(mb: float) -> str:
    if mb >= 1024:
        return f"{mb / 1024:.1f} ГБ"
    return f"{mb:.0f} МБ"


def filter_all(procs):
    return procs


def filter_top(procs, n: int = 15):
    return procs[:n]


def filter_junk(procs):
    return [p for p in procs if p["is_junk"]]


def filter_heavy(procs, min_mb: float = 100):
    return [p for p in procs if p["ram_mb"] >= min_mb]
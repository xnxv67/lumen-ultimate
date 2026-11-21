"""
# - Создание ОРИГИНАЛА при первом запуске (никогда не удаляется)
# - Создание обычных точек перед каждым применением
# - Хранение последних N точек
# - Восстановление из любой точки
"""

import json
import re
import subprocess  # noqa
from . import shell
from pathlib import Path
from datetime import datetime

from . import config


BACKUP_DIR = config.DATA_DIR / "backups"
ORIGINAL_FILE = BACKUP_DIR / "_ORIGINAL.json"
ORIGINAL_BACKUP = BACKUP_DIR / "_ORIGINAL_BACKUP.json"  # копия оригинала
MAX_BACKUPS = 10  # храним 10 обычных точек


def _ensure_dir():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def _timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def _pretty_date(filename: str) -> str:
    """Из '2025-01-15_14-32-00' → '15.01.2025 · 14:32'."""
    try:
        name = Path(filename).stem
        if name.startswith("_"):
            return "Оригинал"
        dt = datetime.strptime(name, "%Y-%m-%d_%H-%M-%S")
        return dt.strftime("%d.%m.%Y · %H:%M")
    except Exception:
        return filename


def _registry_keys_to_backup() -> list:
    """
    Какие значения реестра снимать в бэкап.

    ⚠ Зачем эта функция. Раньше список был зашит вручную — 13
    значений. Программа при этом меняет 96.

    Измерено на этой машине: 93 твика в TWEAK_TARGETS, из них
    96 уникальных значений реестра и 16 команд. В бэкап попадали
    13. То есть кнопка «Откатить всё» не возвращала 83
    изменения, а человек видел «откат выполнен».

    Это худший вид поломки: откат отчитывается об успехе, а
    состояние остаётся прежним. Хуже, чем если бы кнопки не было
    вовсе — человек перестаёт искать выход.

    Поэтому список берётся из того же источника, по которому
    твики пишут настройки: state_snapshot.TWEAK_TARGETS. Что
    программа меняет — то и попадает в бэкап. Зашитый список
    оставлен как дополнение: там есть значения, которых нет в
    карте твиков, но которые тоже стоит вернуть.
    """
    keys = list(_EXTRA_REGISTRY_KEYS)
    # ⚠ Ключ дедупликации — тройка (hive, путь, имя), а не
    # (hive, имя). Изначально было (hive, name), и это молча
    # теряло значения: GameDVR_Enabled есть и в System\
    # GameConfigStore, и в ...\CurrentVersion\GameDVR — разные
    # ветки, одно имя. Второе значение выпадало из бэкапа, и
    # откат его не возвращал бы. Проверено: с тройкой
    # непокрытых остаётся 0.
    seen = {(h, p.lower(), n.lower()) for h, p, n in keys}

    try:
        from core import state_snapshot as _ss
        for tid, targets in _ss.TWEAK_TARGETS.items():
            for item in targets:
                if not item:
                    continue
                hive = item[0]
                # ⚠ Раньше здесь стояло `if hive not in ("HKLM",
                # "HKCU")`. Из-за этого молча выпадали два куста:
                # HKU (InitialKeyboardIndicators у numlock) и
                # HKCR (IsPinnedToNameSpaceTree у onedrive).
                # Ни один из них не доходил до снимка, и откат их
                # не возвращал. Отфильтровывать надо только CMD —
                # у них нет ветки и имени.
                if hive == "CMD":
                    continue
                if hive not in _HIVES:
                    continue
                try:
                    path, name = item[1], item[2]
                except IndexError:
                    continue
                if not path or not name:
                    continue
                # Реестр не различает регистр в именах значений и
                # в путях, поэтому сравниваем в нижнем регистре.
                key = (hive, path.lower(), name.lower())
                if key in seen:
                    continue
                seen.add(key)
                keys.append((hive, path, name))
    except Exception as e:
        print(f"[backup] карта твиков недоступна: {e}")

    # ⚠ Добавлено: ручные твики. Их 22, и они по определению не
    # входят в «Применить ВСЁ», то есть в TWEAK_TARGETS их нет.
    # Список берётся из ручного списка, а не зашит: если твик
    # добавят туда и забудут про бэкап, покрытие снова разойдётся
    # молча.
    try:
        from core import manual_tweaks as _mt
        for item in _mt.all_registry_targets():
            hive, path, name = item
            key = (hive, path.lower(), name.lower())
            if key in seen:
                continue
            seen.add(key)
            keys.append(item)
    except Exception as e:
        print(f"[backup] ручные твики недоступны: {e}")

    # ⚠ Добавлено: декларативный каталог первого этапа.
    # Он живёт в core/stage1, и его ключи не попадают ни в
    # TWEAK_TARGETS, ни в ручные: разделы «Оптимизация» —
    # отдельный путь. Без этой строки они писались бы в реестр,
    # а «Откатить всё» о них не знал бы.
    try:
        from core import tweak_spec as _ts
        for item in _ts.all_registry_targets():
            hive, path, name = item
            key = (hive, path.lower(), name.lower())
            if key in seen:
                continue
            seen.add(key)
            keys.append(item)
    except Exception as e:
        print(f"[backup] каталог этапа 1 недоступен: {e}")

    # ⚠ Добавлено: ветки адаптеров под DNS. Их нельзя зашить
    # списком — имя ветки это GUID, он свой на каждой машине.
    # Поэтому они читаются в момент снимка. Без этого переключение
    # «DNS Cloudflare/Google» меняло NameServer на всех адаптерах,
    # а откат его не возвращал.
    for item in _dns_adapter_keys():
        key = (item[0], item[1].lower(), item[2].lower())
        if key in seen:
            continue
        seen.add(key)
        keys.append(item)

    # ⚠ Добавлено: ветка видеокарты. Панель NVIDIA пишет 29
    # параметров прямо в Class\{4d36...}\<номер карты>, и их не
    # было в снимке вообще: в TWEAK_TARGETS этот путь стоял
    # заглушкой ("CMD", "GPU Class: ...", ""), потому что формат
    # (hive, путь, имя) не умеет подставить номер подключа.
    #
    # Итог: 29 параметров применялись, а «Откатить всё» их не
    # возвращал. Номер подключа — тоже часть пути, он свой на
    # каждой машине, поэтому ветки перечисляются здесь.
    for item in _display_class_keys():
        key = (item[0], item[1].lower(), item[2].lower())
        if key in seen:
            continue
        seen.add(key)
        keys.append(item)

    return keys


def _display_class_keys() -> list:
    """
    Параметры ветки видеокарты + системные настройки графики.

    ⚠ Ветка Class\\{4d36e968-...}\\0000 своя у каждой карты, номер
    не угадать. Читаются в момент снимка, как и ветки адаптеров
    для DNS.

    Список имён берётся из nvidia_profiles — из того же места,
    откуда панель их пишет. Иначе через месяц панель получит
    новый параметр, а снимок об этом не узнает, и покрытие
    разойдётся молча, как уже разошлось.
    """
    out = []
    try:
        from core import nvidia_profiles as _np
    except Exception as e:
        print(f"[backup] профили видеокарты: {e}")
        return out

    base = str(_np.NVIDIA_CLASS).replace("HKLM:", "").replace("HKLM", "")

    # --- ветка карты ---
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                if not sub.isdigit():
                    continue
                for name in _np.PARAMETERS:
                    # глобальные не пишутся в ветку карты
                    if name in _np.GLOBAL_PARAMS:
                        continue
                    out.append(("HKLM", f"{base}\\{sub}", name))
    except Exception as e:
        print(f"[backup] ветки видеокарт: {e}")

    # --- системные настройки графики ---
    #
    # ⚠ Ветка берётся у самого модуля (_global_path), а не
    # задаётся здесь. Раньше здесь стоял один путь на все
    # глобальные параметры — GraphicsDrivers. Для DisableTelemetry
    # это неверно: он лежит в ветке драйвера nvlddmkm.
    #
    # Из-за этого телеметрия попадала в снимок как отсутствующая
    # (в GraphicsDrivers её нет), и откат её не возвращал — при том
    # что настройка была в интерфейсе и записывалась.
    for name in _np.GLOBAL_PARAMS:
        path = _np._global_path(name)
        if not path:
            print(f"[backup] у {name} нет ветки — он не попадёт в снимок")
            continue
        out.append(("HKLM", str(path).replace("HKLM:", "").replace(
            "HKLM", ""), name))

    return out


def _dns_adapter_keys() -> list:
    """
    NameServer на каждом сетевом адаптере.

    ⚠ Имена веток — GUID, поэтому статический список невозможен:
    на этой машине их 8, на другой будет другое число и другие
    имена. Читаются в момент создания снимка.

    Список нужен ручным DNS-твикам: они идут через
    Set-DnsClientServerAddress, и та пишет NameServer именно сюда.
    Проверено на этой машине: у 7 из 8 адаптеров NameServer есть,
    у одного (ecfd02c6-...) его нет вовсе.
    """
    out = []
    base = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                out.append(("HKLM", f"{base}\\{sub}", "NameServer"))
    except Exception as e:
        print(f"[backup] ветки адаптеров: {e}")
    return out


def _command_tweaks() -> list:
    """
    Твики, которые применяются командой, а не реестром.

    Их нельзя откатить простой записью значения обратно. Их
    список нужен, чтобы отчёт об откате говорил правду: если
    часть таких настроек откатить не удалось, человек должен
    знать про это, а не читать «откат выполнен».

    ⚠ Список дополнен ручными твиками. Из 22 ручных командных
    большинство — именно netsh/powercfg/bcdedit: teredo, ecn,
    tcp_timestamps, tcp_chimney, rsc, rss, qos, dns, hibernate,
    usb_suspend, boot_timeout, autotuning, bcdedit. Записью в
    реестр их не вернуть — значение живёт в настройках стека, и
    чтобы вернуть, нужна обратная команда. Поэтому они и должны
    попадать в этот список, а не молча считаться откатанными.
    """
    out = []
    try:
        from core import state_snapshot as _ss
        for tid, targets in _ss.TWEAK_TARGETS.items():
            for item in targets:
                if item and item[0] == "CMD":
                    label = item[1] if len(item) > 1 else ""
                    out.append((tid, label))
                    break
    except Exception as e:
        print(f"[backup] команды твиков: {e}")

    try:
        from core import manual_tweaks as _mt
        for tid, label in _mt.MANUAL_COMMAND_TARGETS:
            if tid in {t for t, _ in out}:
                continue
            out.append((tid, label))
    except Exception as e:
        print(f"[backup] команды ручных твиков: {e}")

    # ⚠ Командные твики первого этапа (BitLocker, телеметрия
    # через переменные окружения). Они тоже не возвращаются
    # записью в реестр, и отчёт об откате обязан это говорить.
    try:
        from core import stage1 as _s1
        for spec in _s1.all_tweaks():
            if spec.apply_cmds and spec.id not in {t for t, _ in out}:
                out.append((spec.id, spec.title))
    except Exception as e:
        print(f"[backup] команды этапа 1: {e}")

    return out


# Значения вне карты твиков. Снимаются тоже — на всякий случай,
# и потому, что часть из них программа всё же трогает.
_EXTRA_REGISTRY_KEYS = [
    ("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled"),
    ("HKCU", r"Software\Microsoft\GameBar", "AllowAutoGameMode"),
    ("HKCU", r"System\GameConfigStore", "GameDVR_Enabled"),
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled"),
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\PushNotifications", "ToastEnabled"),
    ("HKCU", r"Control Panel\Desktop\WindowMetrics", "MinAnimate"),
    ("HKCU", r"Control Panel\Mouse", "MouseSpeed"),
    ("HKCU", r"Control Panel\Mouse", "MouseThreshold1"),
    ("HKCU", r"Control Panel\Mouse", "MouseThreshold2"),
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Serialize", "StartupDelayInMSec"),
    ("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile", "NetworkThrottlingIndex"),
    ("HKLM", r"SYSTEM\CurrentControlSet\Services\Mouclass\Parameters", "MouseDataQueueSize"),
    ("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode"),
]

# ⚠ Все кусты, а не только HKLM и HKCU. Раньше снимок и откат
# понимали ровно два куста, и всё остальное молча читалось не из
# того места: HKU отдавался как HKLM, а HKCR — тоже как HKLM.
# Из-за этого значение, записанное в HKU, читалось из HKLM (то
# есть None), и откат затем писал None обратно — то есть
# стирал значение вместо возврата.
_HIVES = {
    "HKLM": "HKEY_LOCAL_MACHINE",
    "HKCU": "HKEY_CURRENT_USER",
    "HKCR": "HKEY_CLASSES_ROOT",
    "HKU": "HKEY_USERS",
}


def _hive(hive_str: str):
    """'HKU' -> winreg.HKEY_USERS. None для неизвестного куста."""
    try:
        import winreg
    except ImportError:
        return None
    name = _HIVES.get(hive_str)
    return getattr(winreg, name) if name else None


def _read_registry_snapshot() -> dict:
    """Читает все ключи, которые мы твикаем."""
    snapshot = {}
    try:
        import winreg
        # ⚠ Список берётся из карты твиков, а не зашит здесь.
        # Раньше здесь стояли 13 значений вручную, при том что
        # программа меняет 96. Пояснение — в
        # _registry_keys_to_backup().
        keys_to_read = _registry_keys_to_backup()
        for hive_str, path, name in keys_to_read:
            # ⚠ Раньше здесь стояло `... if hive_str == "HKCU"
            # else HKEY_LOCAL_MACHINE`. Любой куст, кроме HKCU,
            # читался как HKLM. Для HKU и HKCR это чтение не из
            # той ветки: значение находилось как отсутствующее и
            # попадало в снимок как None, а откат потом стирал
            # его вместо возврата.
            hive = _hive(hive_str)
            if hive is None:
                continue
            try:
                with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
                    value, _ = winreg.QueryValueEx(k, name)
                    # Байты конвертим в hex
                    if isinstance(value, bytes):
                        value = value.hex()
                    snapshot[f"{hive_str}\\{path}\\{name}"] = value
            except FileNotFoundError:
                snapshot[f"{hive_str}\\{path}\\{name}"] = None
            except Exception:
                continue
    except ImportError:
        pass
    return snapshot


def _read_power_plan() -> str:
    """Возвращает GUID активного плана питания.

    ⚠ Раньше здесь стояло `if "GUID:" in out` и разбор по
    подстроке. На русской Windows команда печатает:

        GUID беҐ¬л ЇЁвА­Їп: 34330dc6-a4d8-479e-8054-f5b8b2cbaf29

    То есть двоеточие после «GUID» есть, но между ними стоит
    слово «Активная схема», а не пустота. Условие `"GUID:" in out`
    не срабатывало, функция возвращала пустую строку, и поле
    power_plan в каждой точке было пустым.

    Итог: план питания не записывался и при восстановлении из
    точки не возвращался. На этой машине активна «Сбалансированная»
    (34330dc6-...), и она оставалась такой всегда — но если
    человек переключил схему, бэкап этого не помнил.

    Теперь GUID вытаскивается регулярным выражением, которому
    безразличен язык вывода.
    """
    try:
        r = shell.run("powercfg /getactivescheme",
                      shell=True, capture_output=True,
                      text=True, timeout=5)
        out = r.stdout or ""
        # GUID в любом случае: и в подписи, и после неё
        m = re.search(
            r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}"
            r"-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})", out)
        if m:
            return m.group(1)
    except Exception:
        pass
    return ""


def _collect_snapshot() -> dict:
    """Собирает полный снимок системы."""
    opts = _backup_options()
    snap = {
        "timestamp": datetime.now().isoformat(),
        "windows_version": _get_win_version(),
        # ⚠ Отпечаток машины. Точка ORIGINAL — обещание вернуть
        # систему как было. Оно верно только для той машины, где
        # снимок сделан, а create_original() раньше проверяла
        # только «файл есть». Папка данных, попавшая в релиз,
        # становилась обещанием откатить чужой компьютер.
        "machine_id": _machine_id(),
        "registry": _read_registry_snapshot(),
        "power_plan": _read_power_plan(),
        "backup_options": opts,
    }

    # ⚠ Поля добавляются только если человек их включил. Пустой
    # список — это «сняли, там ничего не было», а отсутствие поля
    # — «не снимали». restore() различает эти случаи в заметках.
    if opts["services"]:
        snap["services"] = _read_services_snapshot()
    if opts["processes"]:
        snap["processes"] = _read_processes_snapshot()
    if opts["updates"]:
        snap["updates"] = _read_updates_snapshot()
    if opts["drivers"]:
        snap["drivers"] = _read_drivers_snapshot()
    if opts["memory"]:
        snap["memory"] = _read_memory_snapshot()
    if opts["autostart"]:
        snap["autostart"] = _read_autostart_snapshot()
    if opts["bios"]:
        snap["bios"] = _read_bios_snapshot(True)

    # ⚠ Список UWP-пакетов. Удаление пакета нельзя откатить
    # записью в реестр, но точка должна хотя бы знать, что
    # было установлено: без этого «откатить всё» обещает
    # вернуть систему, не зная, чего в ней не хватает.
    snap["packages"] = _read_packages_snapshot()
    return snap


def _machine_id() -> str:
    """MachineGuid. Пусто, если не прочитан — см. пояснение."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Cryptography") as k:
            return str(winreg.QueryValueEx(k, "MachineGuid")[0])
    except Exception:
        return ""


def _get_win_version() -> str:
    import platform
    return f"{platform.system()} {platform.release()} {platform.version()}"


def _read_packages_snapshot() -> list:
    """
    Имена установленных UWP-пакетов.

    ⚠ Это не «откат», а справка. Пакет нельзя вернуть записью в
    реестр: файлы удаляются из WindowsApps, и если их там больше
    нет, восстановить нечего. Но точка обязана помнить, что было
    установлено, иначе «вернуть как было» звучит уверенно, а
    сверить не с чем.

    Чтение идёт из реестра, а не через Get-AppxPackage: снимок
    создаётся перед каждым твиком, и секундный запуск PowerShell
    в нём не нужен.
    """
    try:
        from . import appx_manager
        return appx_manager.installed_names()
    except Exception as e:
        print(f"[backup] список пакетов: {e}")
        return []


def _read_memory_snapshot() -> dict:
    """Сколько памяти было в момент снимка."""
    try:
        import psutil
        vm = psutil.virtual_memory()
        return {
            "total": getattr(vm, "total", 0),
            "available": getattr(vm, "available", 0),
            "percent": getattr(vm, "percent", 0),
        }
    except Exception as e:
        print(f"[backup] память: {e}")
        return {}


def _read_updates_snapshot() -> list:
    """
    Установленные пакеты обслуживания.

    ⚠ Это не «список горячих исправлений» в терминах Get-HotFix:
    тот запускает PowerShell и WMI. Здесь читается ветка CBS —
    она есть всегда и не требует процессов. Имена пакетов длинные,
    но по ним видно, что стояло на момент точки.
    """
    base = (r"SOFTWARE\Microsoft\Windows\CurrentVersion"
            r"\Component Based Servicing\Packages")
    out = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(k, i)
                except OSError:
                    break
                i += 1
                low = name.lower()
                if "kb" in low or "rollup" in low or "cumulative" in low:
                    out.append(name)
                if len(out) >= 500:
                    break
    except FileNotFoundError:
        return []
    except Exception as e:
        print(f"[backup] обновления: {e}")
    return sorted(set(out))


def _read_drivers_snapshot() -> list:
    """Сторонние и системные драйверы: имя, путь, тип запуска."""
    base = r"SYSTEM\CurrentControlSet\Services"
    out = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as root:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                        base + "\\" + name) as k:
                        try:
                            kind, _ = winreg.QueryValueEx(k, "Type")
                        except OSError:
                            continue
                        if int(kind) != 1:      # 1 = kernel driver
                            continue
                        try:
                            image, _ = winreg.QueryValueEx(k, "ImagePath")
                        except OSError:
                            image = ""
                        try:
                            start, _ = winreg.QueryValueEx(k, "Start")
                        except OSError:
                            start = None
                        out.append({"name": name,
                                    "image": str(image),
                                    "start": start})
                except OSError:
                    continue
    except Exception as e:
        print(f"[backup] драйверы: {e}")
    out.sort(key=lambda d: d["name"].lower())
    return out


def _read_autostart_snapshot() -> list:
    try:
        from . import autostart_manager
        items = autostart_manager.get_all()
        return [
            {"name": i.get("name", ""),
             "location": i.get("location", ""),
             "enabled": bool(i.get("enabled")),
             "type": i.get("type", "")}
            for i in items
        ]
    except Exception as e:
        print(f"[backup] автозагрузка: {e}")
        return []


def _read_bios_snapshot(write_dump: bool) -> dict:
    """
    Снимок настроек BIOS через SCEWIN, если инструмент есть.

    ⚠ Без SCEWIN честно возвращается «инструмента нет». Придумать
    дамп BIOS из реестра нельзя, а делать вид, что он снят, —
    значит обещать восстановление, которого не будет.
    """
    if not write_dump:
        return {"available": False, "reason": "выключено в настройках"}

    root = config.BASE_DIR / "tools"
    candidates = list(root.rglob("SCEWIN*.exe")) if root.exists() else []
    if not candidates:
        return {"available": False, "reason": "SCEWIN не найден в tools"}

    exe = candidates[0]
    out_dir = BACKUP_DIR / "bios"
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        target = out_dir / f"SCEWIN_{stamp}.txt"
        r = shell.run([str(exe), "/S", "/ASI"], shell=False,
                      capture_output=True, text=True, timeout=120,
                      cwd=str(out_dir))
        text = (getattr(r, "stdout", "") or "")
        if text.strip():
            target.write_text(text, encoding="utf-8", errors="ignore")
            return {"available": True, "file": target.name,
                    "tool": exe.name}
        return {"available": False,
                "reason": "SCEWIN не вернул данные (код "
                          f"{getattr(r, 'returncode', '?')})"}
    except Exception as e:
        return {"available": False, "reason": f"{type(e).__name__}: {e}"}


def _backup_options() -> dict:
    try:
        s = config.load_settings()
    except Exception:
        s = {}
    return {
        "windows_restore": bool(s.get("backup_windows_restore", False)),
        "updates": bool(s.get("backup_updates", True)),
        "drivers": bool(s.get("backup_drivers", True)),
        "processes": bool(s.get("backup_processes", True)),
        "memory": bool(s.get("backup_memory", True)),
        "services": bool(s.get("backup_services", True)),
        "autostart": bool(s.get("backup_autostart", True)),
        "bios": bool(s.get("backup_bios", False)),
    }


def _read_processes_snapshot() -> list:
    """Список имён процессов (без PID — они меняются)."""
    try:
        import psutil
        names = set()
        for p in psutil.process_iter(["name"]):
            if p.info["name"]:
                names.add(p.info["name"])
        return sorted(names)
    except Exception:
        return []


# Типы запуска служб в реестре. 2 — авто, 3 — вручную,
# 4 — отключена.
_SVC_DISABLED = 4


def _all_service_names() -> list:
    """
    Все службы, которые приложение умеет отключать.

    Берётся из service_tweaks, а не пишется здесь списком: там
    эти списки уже есть, и если добавить службу туда, снимок
    подхватит её сам. Дублировать 77 имён в двух местах — значит
    через месяц забыть про одно из них.
    """
    try:
        from . import service_tweaks
    except Exception:
        return []

    names = set()
    for attr in dir(service_tweaks):
        if not attr.endswith("_SERVICES"):
            continue
        value = getattr(service_tweaks, attr)
        if isinstance(value, (list, tuple, set)):
            for item in value:
                # там встречаются пары (имя, описание)
                if isinstance(item, (list, tuple)):
                    if item and isinstance(item[0], str):
                        names.add(item[0])
                elif isinstance(item, str):
                    names.add(item)
    return sorted(names)


def _read_services_snapshot() -> dict:
    """
    Тип запуска каждой службы ДО изменения.

    ⚠ Зачем. Снимок брал 14 ключей реестра, в основном из HKCU,
    а приложение при «Оптимизировать» отключает 77 служб через
    sc.exe. Ни одна из них в снимке не была.

    Итог: кнопка «Откатить всё» работала — там другой путь, через
    revert_all() модулей. Но восстановление ИЗ ФАЙЛА бэкапа эти
    службы не возвращало. То есть бэкап обещал откат там, где его
    не было, и человек узнавал об этом через месяц, когда уже
    не помнил, что нажимал.

    ⚠ Почему через реестр, а не «sc qc». У каждой службы был бы
    отдельный запуск процесса: 77 запусков на каждое создание
    точки. Именно из-за такого окно открывалось 7 секунд — там
    же стояло 15 вызовов sc.exe и около 50 запусков PowerShell.
    Тип запуска лежит в ветке самой службы и читается без
    процессов вообще.

    Возвращает {имя_службы: тип_запуска}. Службы, которых нет на
    этой системе, пропускаются.
    """
    result = {}
    try:
        import winreg
    except Exception:
        return result

    base = r"SYSTEM\CurrentControlSet\Services"
    for name in _all_service_names():
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                base + "\\" + name) as key:
                start, _ = winreg.QueryValueEx(key, "Start")
                result[name] = int(start)
        except FileNotFoundError:
            # службы нет на этой системе (например, Fax на
            # сборке без факса) — записывать нечего
            continue
        except OSError:
            continue
        except Exception:
            continue

    return result


def _restore_services(snapshot: dict) -> list:
    """
    Вернуть службам те типы запуска, что были в снимке.

    Службы, которых в снимке нет, не трогаем: это значит, что их
    не существовало на момент снимка, и «восстанавливать» их
    незачем.
    """
    errors = []
    if not snapshot:
        return errors

    try:
        import winreg
    except Exception as e:
        return [f"winreg недоступен: {e}"]

    base = r"SYSTEM\CurrentControlSet\Services"

    for name, start in snapshot.items():
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                base + "\\" + name, 0,
                                winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "Start", 0, winreg.REG_DWORD,
                                  int(start))
        except FileNotFoundError:
            continue
        except OSError as e:
            errors.append(f"{name}: {e}")
        except Exception as e:
            errors.append(f"{name}: {e}")

    return errors


def create_original() -> bool:
    """
    Создаёт ОРИГИНАЛЬНУЮ точку. Вызывается при первом запуске.
    Если уже есть — не перезаписывает.

    ⚠ Кроме своей машины. Проверка «файл есть» недостаточна:
    папка данных может попасть в релиз или остаться от прежней
    установки, и тогда оригинал с чужой машины становился бы
    обещанием вернуть чужую систему. Измеренный случай: в
    собранном релизе лежал снимок с 61 типом запуска служб
    с машины разработчика.

    Отпечатка в старых файлах нет, и такой файл остаётся своим:
    молча выбрасывать человеку его точку отката нельзя.
    """
    _ensure_dir()

    if ORIGINAL_FILE.exists():
        try:
            existing = json.loads(ORIGINAL_FILE.read_text(encoding="utf-8"))
            theirs = existing.get("machine_id", "")
            ours = _machine_id()
            if not (theirs and ours and theirs != ours):
                return False
            aside = ORIGINAL_FILE.with_suffix(".foreign.json")
            ORIGINAL_FILE.replace(aside)
            print(f"[backup] оригинал с другой машины, убран в "
                  f"{aside.name}; будет сделан свой")
        except json.JSONDecodeError:
            return False          # файл битый — не трогаем
        except Exception:
            return False

    snapshot = _collect_snapshot()
    data = json.dumps(snapshot, ensure_ascii=False, indent=2)

    # Основной файл
    ORIGINAL_FILE.write_text(data, encoding="utf-8")
    # Резервная копия
    ORIGINAL_BACKUP.write_text(data, encoding="utf-8")

    return True


def has_original() -> bool:
    return ORIGINAL_FILE.exists()


def create_backup(name: str = "") -> str:
    """
    Создаёт обычную точку восстановления.
    name — опциональное название (например "Гейминг").
    Возвращает имя файла.
    """
    _ensure_dir()
    opts = _backup_options()

    # ⚠ Точка Windows — отдельно от нашей. Она нужна, когда
    # трогаем драйверы/обновления: наш JSON возвращает реестр,
    # но не файлы. Windows ограничивает частоту, поэтому
    # неудача не отменяет нашу точку, а попадает в снимок.
    win_point = False
    if opts["windows_restore"]:
        try:
            win_point = create_windows_restore_point(
                f"Lumen: {name or 'перед изменениями'}")
        except Exception as e:
            print(f"[backup] restore point: {e}")

    ts = _timestamp()
    filename = f"{ts}.json"
    path = BACKUP_DIR / filename

    snapshot = _collect_snapshot()
    snapshot["name"] = name  # добавляем название
    snapshot["windows_restore_point"] = win_point
    path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    # Чистим старые
    _cleanup_old()

    return filename


def create_windows_restore_point(description: str = "Lumen backup"):
    """
    Пытается создать точку восстановления Windows.

    ⚠ Раньше здесь стояло безусловное `return True`. Checkpoint-
    Computer требует включённой защиты системы и прав
    администратора; без них PowerShell завершается с ошибкой,
    а функция отдавала True. То есть интерфейс сообщал
    «точка отката создана», когда её не было.
    """
    try:
        ps = f'Checkpoint-Computer -Description "{description}" -RestorePointType "MODIFY_SETTINGS"'
        r = shell.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, timeout=60
        )
        code = getattr(r, "returncode", 0)
        if code != 0:
            err = (getattr(r, "stderr", b"") or b"")
            if isinstance(err, bytes):
                err = err.decode("cp866", errors="ignore")
            print(f"[backup] точка восстановления не создана: "
                  f"код {code}, {err.strip()[:70]}")
            return False
        return True
    except Exception as e:
        print(f"[backup] Windows restore point: {e}")
        return False


def list_backups() -> list[dict]:
    """
    Возвращает список точек.
    Первая — всегда ОРИГИНАЛ (если есть).
    """
    _ensure_dir()
    result = []

    # Оригинал
    if ORIGINAL_FILE.exists():
        try:
            data = json.loads(ORIGINAL_FILE.read_text(encoding="utf-8"))
            result.append({
                "file": "_ORIGINAL.json",
                "is_original": True,
                "name": "Оригинал",
                "date": _pretty_date("_ORIGINAL.json"),
                "timestamp": data.get("timestamp", ""),
                "windows_version": data.get("windows_version", ""),
            })
        except Exception:
            pass

    # Обычные точки
    files = sorted(BACKUP_DIR.glob("2*.json"), reverse=True)
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            result.append({
                "file": f.name,
                "is_original": False,
                "name": data.get("name", "") or "Точка",
                "date": _pretty_date(f.name),
                "timestamp": data.get("timestamp", ""),
                "windows_version": data.get("windows_version", ""),
            })
        except Exception:
            continue

    return result


def restore_power_plan() -> tuple:
    """
    Вернуть план питания из точки отката.

    ⚠ Зачем отдельно от restore(). Откат модулей вызывается
    кнопкой «Откатить всё» и раньше просто ставил
    «Сбалансированную». Это не откат: человек настраивал
    «Высокую производительность», а получал «Сбалансированную».

    Настоящий план лежит в бэкапе, поэтому откат берёт его
    оттуда. Возвращает (удалось, сообщение) — сообщение
    честное: откуда взят план.

    ⚠ Здесь эта функция НИКОГДА не работала. В цикле стояло
    `b.get("path")`, а list_backups() такого ключа не отдаёт —
    он отдаёт file, date, name, timestamp, windows_version.
    То есть path всегда был None, цикл всегда пустой, и
    функция отдавала «точки с планом питания нет».

    Проверено прогоном: powercfg не звался ни разу, а
    power_tweaks._revert_power_plan() на это отвечал и ставил
    «Сбалансированную» — то есть откат питания был фикцией,
    и отчитывался об успехе.

    Заодно убраны os.path и io.open: модуль не импортирует ни
    os, ни io, так что при попадании в эти строки было бы
    NameError. Проверялось: import os в модуле — False.

    ⚠ Порядок точек: list_backups() отдаёт ОРИГИНАЛ первым.
    Для отката это правильно — оригинал снят до первого
    изменения, то есть это и есть «как было». Точки, где
    power_plan пустой (снимки до исправления разбора вывода
    powercfg), пропускаются — их на этой машине 12 из 12.
    """
    try:
        backups = list_backups()
    except Exception as e:
        return False, f"точки отката недоступны: {e}"

    for b in backups:
        # ⚠ Раньше здесь был b.get("path") — такого ключа нет.
        # Имя файла лежит в "file".
        filename = b.get("file")
        if not filename:
            continue
        path = BACKUP_DIR / filename
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except Exception:
            continue

        plan = data.get("power_plan")
        if not plan:
            continue

        try:
            r = shell.run(f"powercfg /setactive {plan}", shell=True,
                          capture_output=True, timeout=5)
            code = getattr(r, "returncode", 0)
        except Exception as e:
            return False, f"не удалось вернуть план: {e}"

        if code == 0:
            return True, f"план {plan} взят из точки «{b.get('name') or b.get('date')}»"
        return False, f"powercfg вернул код {code}"

    return False, "точки с планом питания нет"


def restore(filename: str) -> tuple[bool, str]:
    """
    Восстанавливает систему из точки.
    Возвращает (успех, сообщение).
    """
    path = BACKUP_DIR / filename
    if not path.exists():
        return False, "Файл точки не найден"

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return False, "Файл точки не найден"
    except json.JSONDecodeError:
        return False, ("Файл точки повреждён и не читается. Откат из "
                       "него невозможен — выбери другую точку или "
                       "создай новую")
    except Exception as e:
        return False, f"Не удалось прочитать файл точки: {e}"

    # ⚠ Разделено на две вещи, потому что раньше это была одна
    # переменная и от этого зависел успех:
    #   errors — что-то СЛОМАЛОСЬ при откате (запись не прошла);
    #   notes  — этого просто не было в снимке (старый формат).
    # Второе ничего не ломает. Но снимки служб появились недавно,
    # поэтому в любой точке, сделанной до этого изменения, поля
    # services нет — и раньше такая точка откатывалась целиком,
    # а отчёт говорил «Восстановлено с ошибками: 1», то есть
    # False. Человек видел отказ после успешного отката.
    errors = []
    notes = []
    restored = 0

    # Восстанавливаем реестр
    try:
        import winreg
        for key_path, value in data.get("registry", {}).items():
            try:
                _restore_registry_value(key_path, value)
                restored += 1
            except Exception as e:
                errors.append(f"{key_path}: {e}")
    except ImportError:
        errors.append("winreg недоступен")

    # Службы в снимке появились недавно, поэтому в старых бэкапах
    # этого поля нет.
    services = data.get("services")
    if services:
        bad = _restore_services(services)
        errors.extend(bad)
        restored += max(0, len(services) - len(bad))
    elif data.get("services") == {}:
        notes.append("службы в снимке пустые")
    else:
        notes.append("службы в этой точке не записаны — снимок сделан "
                     "до их появления; вернуть их отсюда нечем")

    # ⚠ Удалённые UWP-пакеты точкой не возвращаются. Список в
    # снимке нужен, чтобы отчёт сказал правду, а не чтобы
    # пообещать восстановление, которого нет.
    packages = data.get("packages")
    if packages:
        notes.append(f"пакеты не восстанавливаются автоматически "
                     f"(в снимке их {len(packages)}) — ставь из Store")

    # Драйверы, обновления и BIOS — справка, а не файлы.
    if data.get("drivers"):
        notes.append("драйверы в снимке только списком — файлы не "
                     "копировались")
    if data.get("updates"):
        notes.append("обновления в снимке только списком — удалить "
                     "или вернуть их из точки нельзя")
    if data.get("bios"):
        bios = data.get("bios") or {}
        if bios.get("available"):
            notes.append(f"дамп BIOS: {bios.get('file')} — вернуть его "
                         f"можно только через SCEWIN вручную")
        else:
            notes.append("BIOS не снят: " + str(bios.get("reason", "нет")))

    # Восстанавливаем план питания
    plan = data.get("power_plan", "")
    if plan:
        try:
            r = shell.run(f"powercfg /setactive {plan}",
                          shell=True, capture_output=True, timeout=5)
            code = getattr(r, "returncode", 0)
            if code != 0:
                err = (getattr(r, "stderr", b"") or b"")
                if isinstance(err, bytes):
                    err = err.decode("cp866", errors="ignore")
                errors.append(f"План питания: код {code}"
                              f"{', ' + err.strip()[:50] if err.strip() else ''}")
            else:
                restored += 1
        except Exception as e:
            errors.append(f"План питания: {e}")
    else:
        notes.append("план питания в этой точке не записан")

    # ⚠ Раньше здесь стояло `return True` в обоих случаях, то
    # есть даже при списке ошибок отдавалось True, а сообщение
    # «Восстановлено с ошибками: N» — это «сработало». Проверка
    # в интерфейсе смотрела именно на первый элемент кортежа:
    # на экране появлялось «Точка восстановлена».
    #
    # ⚠ Потом стало наоборот: любая запись в errors делала откат
    # неуспешным, а в errors попадало и «в этом снимке нет полей,
    # созданных позже». Итог: откат проходил целиком, а человек
    # читал отказ. Успех теперь значит именно «ничего не сломалось».
    if errors:
        detail = "; ".join(errors[:3])
        more = f" и ещё {len(errors) - 3}" if len(errors) > 3 else ""
        if restored:
            return False, (f"Восстановлено {restored}, но с ошибками "
                           f"({len(errors)}): {detail}{more}")
        return False, f"Не удалось восстановить: {detail}{more}"

    if restored == 0:
        # Раньше такой случай отдавал «Восстановлено с ошибками: 1»
        # или, после разделения, молчал об успехе. Ни то, ни другое
        # неправда: восстанавливать было нечего.
        return False, ("В этой точке нечего восстанавливать: "
                       "она пустая или сделана в формате, который "
                       "не содержит настроек")

    msg = f"Восстановлено: {restored}"
    if notes:
        msg += ". Не вернуто: " + "; ".join(notes)
    return True, msg


def _restore_registry_value(key_path: str, value):
    """Записывает значение обратно в реестр."""
    import winreg

    # Разбираем путь: "HKCU\Software\...\Name"
    parts = key_path.split("\\")
    hive_str = parts[0]
    name = parts[-1]
    path = "\\".join(parts[1:-1])

    # ⚠ Раньше здесь стояло `... if hive_str == "HKCU" else
    # HKEY_LOCAL_MACHINE` — то же, что было в снимке. Ошибка
    # проходила незамеченной ровно потому, что обе стороны
    # ошибались одинаково: значение читалось не оттуда и
    # записывалось не туда. Теперь куст определяется по строке.
    hive = _hive(hive_str)
    if hive is None:
        return

    if value is None:
        # Удаляем значение
        try:
            with winreg.OpenKey(hive, path, 0, winreg.KEY_WRITE) as k:
                winreg.DeleteValue(k, name)
        except FileNotFoundError:
            pass
        return

    # Определяем тип значения
    if isinstance(value, int):
        kind = winreg.REG_DWORD
    elif isinstance(value, str):
        # Может быть hex-строка от bytes, или обычная строка
        kind = winreg.REG_SZ
    else:
        kind = winreg.REG_SZ

    # Hex → bytes (для бинарных значений)
    if isinstance(value, str) and len(value) > 0 and all(c in "0123456789abcdef" for c in value.lower()):
        try:
            # Пробуем декодировать как hex
            if len(value) % 2 == 0 and len(value) > 20:
                value = bytes.fromhex(value)
                kind = winreg.REG_BINARY
        except Exception:
            pass

    with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_WRITE) as k:
        winreg.SetValueEx(k, name, 0, kind, value)


def delete_backup(filename: str) -> bool:
    """Удаляет точку (кроме оригинала)."""
    if filename == "_ORIGINAL.json":
        return False  # Оригинал нельзя удалить!
    try:
        (BACKUP_DIR / filename).unlink()
        return True
    except Exception:
        return False


def _cleanup_old():
    """Удаляет старые точки, оставляя MAX_BACKUPS."""
    files = sorted(BACKUP_DIR.glob("2*.json"), reverse=True)
    for old in files[MAX_BACKUPS:]:
        try:
            old.unlink()
        except Exception:
            continue


def clear_old_backups():
    """Удаляет все обычные точки (оригинал остаётся)."""
    for f in BACKUP_DIR.glob("2*.json"):
        try:
            f.unlink()
        except Exception:
            continue

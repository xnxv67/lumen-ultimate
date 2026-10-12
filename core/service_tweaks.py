def _report(value) -> str:
    """
    Честный результат вызова функции настройки.

    ⚠ Раньше здесь стояло `xxx_on(); result["k"] = "OK"`.
    Функция ничего не возвращала, поэтому отчёт всегда был
    «всё получилось» — в том числе при запуске без прав
    администратора, когда запись в реестр запрещена.

    True -> OK, False -> Ошибка, None -> нет данных.
    """
    if value is True:
        return "OK"
    if value is False:
        return "Ошибка"
    return "нет данных"


"""
core/service_tweaks.py
Расширенное отключение служб. Bluetooth НЕ трогаем.
sc.exe + demand вместо manual.
"""

import re
import subprocess  # noqa

from . import shell

try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


def _run(cmd: str) -> bool:
    try:
        r = shell.run(cmd, shell=True, capture_output=True, timeout=15)
        if r.returncode != 0:
            err = (r.stderr or b"").decode("cp866", errors="ignore")
            print(f"[svc] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[svc] {e}")
        return False


def _decode_sc_output(raw: bytes) -> str:
    for enc in ("utf-8", "cp866", "cp1251", "mbcs"):
        try:
            decoded = raw.decode(enc, errors="ignore")
            test = decoded.lower()
            if any(w in test for w in ("start_type", "service", "state",
                                        "имя_службы", "тип_запуска", "состояние")):
                return decoded
        except Exception:
            continue
    return raw.decode("utf-8", errors="ignore")


_svc_cache = {}


def _svc_get_all(names: list) -> dict:
    """
    Состояние запуска для СПИСКА служб одним вызовом.

    ⚠ Раньше каждая служба проверялась отдельным `sc.exe qc`,
    и при проверке пятнадцати служб это 15 запусков процесса.
    На этой машине — больше трёх секунд до появления окна.

    sc.exe не умеет отдавать состояние сразу по всем, но
    StartType лежит в реестре: HKLM\\SYSTEM\\CurrentControlSet\\
    Services\\<имя>\\Start. Один проход по ветке — и все ответы.
    """
    out = {}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services") as k:
            for name in names:
                try:
                    with winreg.OpenKey(k, name) as sk:
                        v, _ = winreg.QueryValueEx(sk, "Start")
                        out[name] = int(v)
                except (FileNotFoundError, OSError):
                    out[name] = -1
                except Exception:
                    out[name] = -1
    except Exception:
        for name in names:
            out[name] = -1

    _svc_cache.update(out)
    return out


def _svc_get(name: str) -> int:
    """
    Start службы: 2=auto, 3=demand(manual), 4=disabled. -1 если нет.

    ⚠ Значения кэшируются. Раньше каждый вызов запускал sc.exe,
    и проверка 15 служб блокировала запуск окна.
    """
    if name in _svc_cache:
        return _svc_cache[name]

    try:
        r = shell.run(f'sc.exe qc {name}', shell=True,
                           capture_output=True, timeout=5)
        out = _decode_sc_output(r.stdout or b"")
        out_low = out.lower()

        if "1060" in out or "не установлена" in out_low:
            val = -1
        elif ("disabled" in out_low
                or re.search(r"start_type\s*:\s*4", out_low)
                or re.search(r"тип_запуска\s*:\s*4", out_low)):
            val = 4
        elif ("demand" in out_low
                or re.search(r"start_type\s*:\s*3", out_low)
                or re.search(r"тип_запуска\s*:\s*3", out_low)):
            val = 3
        elif ("auto" in out_low
                or re.search(r"start_type\s*:\s*2", out_low)
                or re.search(r"тип_запуска\s*:\s*2", out_low)):
            val = 2
        else:
            val = -1
    except Exception:
        val = -1

    _svc_cache[name] = val
    return val


def _svc_set(name: str, start_type: str):
    """start_type: auto | demand | disabled | delayed-auto"""
    _run(f"sc.exe config {name} start= {start_type}")


# СПИСКИ СЛУЖБ (BLUETOOTH ИСКЛЮЧЁН)

HYPERV_SERVICES = [
    "vmickvpexchange", "vmicguestinterface", "vmicshutdown",
    "vmicheartbeat", "vmicvmsession", "vmicrdv",
    "vmictimesync", "vmicvss", "HvHost",
]

TELEMETRY_SERVICES = [
    "DiagTrack", "dmwappushservice", "WerSvc",
    "wercplsupport", "PcaSvc",
]

JUNK_SERVICES = [
    "Fax", "WalletService", "MapsBroker", "PhoneSvc", "RetailDemo",
    "SensorService", "SensorDataService", "SensrSvc", "ScDeviceEnum",
    "SCPolicySvc", "SNMPTRAP", "WpcMonSvc", "WwanSvc",
    "XblAuthManager", "XblGameSave", "XboxNetApiSvc", "XboxGipSvc",
    "lfsvc", "irmon", "SharedAccess", "MSiSCSI", "SmsRouter",
    "NaturalAuthentication", "NcdAutoSetup", "CscService",
    "SEMgrSvc", "SessionEnv", "TermService", "UmRdpService",
    "RpcLocator", "WebClient", "WFDSConSvc", "wcncsvc", "wisvc",
    "icssvc", "WinRM", "RemoteRegistry", "RemoteAccess",
    "WbioSrvc", "TabletInputService", "TrkWks", "WMPNetworkSvc",
    "diagnosticshub.standardcollector.service",
    "DsmSvc", "DevQueryBroker", "DusmSvc",
    "AJRouter", "ALG", "AppReadiness", "AssignedAccessManagerSvc",
    "PrintWorkflowUserSvc",
    "MixedRealityOpenXRSvc", "SharedRealitySvc",
]

XBOX_SERVICES = [
    "XblAuthManager", "XblGameSave", "XboxNetApiSvc", "XboxGipSvc",
]

PRINT_SERVICES = [
    "Spooler", "PrintWorkflowUserSvc", "PrintNotify",
]

REMOTE_SERVICES = [
    "TermService", "UmRdpService", "SessionEnv",
    "RemoteRegistry", "RemoteAccess", "WinRM",
]

SENSOR_SERVICES = [
    "SensorService", "SensorDataService", "SensrSvc",
    "TabletInputService", "ScDeviceEnum",
]

BIOMETRIC_SERVICES = [
    "WbioSrvc",
]


# HYPER-V
def hyperv_get() -> bool:
    try:
        r = shell.run("bcdedit /enum {current}",
                           shell=True, capture_output=True, timeout=5)
        out = _decode_sc_output(r.stdout or b"").lower()
        return "hypervisorlaunchtype" in out and "off" in out
    except Exception:
        return False


def hyperv_off():
    _run("bcdedit /set hypervisorlaunchtype off")
    ok = False
    for svc in HYPERV_SERVICES:
        ok = _svc_set(svc, "disabled") or ok
    return ok


def hyperv_on():
    _run("bcdedit /set hypervisorlaunchtype auto")
    ok = False
    for svc in HYPERV_SERVICES:
        ok = _svc_set(svc, "demand") or ok
    return ok


# ТЕЛЕМЕТРИЯ
def telemetry_get() -> bool:
    v = _svc_get("DiagTrack")
    return v == 4 or v == -1


def telemetry_off():
    ok = False
    for svc in TELEMETRY_SERVICES:
        ok = _run(f"sc.exe stop {svc}") or ok
        ok = _svc_set(svc, "disabled") or ok
    return ok


def telemetry_on():
    ok = False
    for svc in TELEMETRY_SERVICES:
        ok = _svc_set(svc, "auto") or ok
    ok = _run("sc.exe start DiagTrack") or ok
    return ok


# МУСОРНЫЕ СЛУЖБЫ
def junk_get() -> bool:
    checks = [
        _svc_get("MapsBroker") in (4, -1),
        _svc_get("RetailDemo") in (4, -1),
        _svc_get("WalletService") in (4, -1),
        _svc_get("Fax") in (4, -1),
        _svc_get("RemoteRegistry") in (4, -1),
        _svc_get("TrkWks") in (4, -1),
    ]
    return sum(checks) >= 4


def junk_off():
    ok = False
    for svc in JUNK_SERVICES:
        ok = _svc_set(svc, "disabled") or ok
    return ok


def junk_on():
    ok = False
    for svc in JUNK_SERVICES:
        ok = _svc_set(svc, "demand") or ok
    return ok


# XBOX
def xbox_get() -> bool:
    v = _svc_get("XblAuthManager")
    return v == 4 or v == -1


def xbox_off():
    ok = False
    for svc in XBOX_SERVICES:
        ok = _run(f"sc.exe stop {svc}") or ok
        ok = _svc_set(svc, "disabled") or ok
    return ok


def xbox_on():
    ok = False
    for svc in XBOX_SERVICES:
        ok = _svc_set(svc, "demand") or ok
    return ok


# ПЕЧАТЬ
def print_get() -> bool:
    v = _svc_get("Spooler")
    return v == 4 or v == -1


def print_off():
    ok = False
    for svc in PRINT_SERVICES:
        ok = _run(f"sc.exe stop {svc}") or ok
        ok = _svc_set(svc, "disabled") or ok
    return ok


def print_on():
    ok = False
    for svc in PRINT_SERVICES:
        ok = _svc_set(svc, "demand") or ok
    return ok


# УДАЛЁННЫЙ ДОСТУП
def remote_get() -> bool:
    v = _svc_get("TermService")
    return v == 4 or v == -1


def remote_off():
    ok = False
    for svc in REMOTE_SERVICES:
        ok = _run(f"sc.exe stop {svc}") or ok
        ok = _svc_set(svc, "disabled") or ok
    return ok


def remote_on():
    ok = False
    for svc in REMOTE_SERVICES:
        ok = _svc_set(svc, "demand") or ok
    return ok


# СЕНСОРЫ
def sensors_get() -> bool:
    v = _svc_get("SensrSvc")
    return v == 4 or v == -1


def sensors_off():
    ok = False
    for svc in SENSOR_SERVICES:
        ok = _run(f"sc.exe stop {svc}") or ok
        ok = _svc_set(svc, "disabled") or ok
    return ok


def sensors_on():
    ok = False
    for svc in SENSOR_SERVICES:
        ok = _svc_set(svc, "demand") or ok
    return ok


# БИОМЕТРИЯ
def biometric_get() -> bool:
    v = _svc_get("WbioSrvc")
    return v == 4 or v == -1


def biometric_off():
    ok = False
    for svc in BIOMETRIC_SERVICES:
        ok = _run(f"sc.exe stop {svc}") or ok
        ok = _svc_set(svc, "disabled") or ok
    return ok


def biometric_on():
    ok = False
    for svc in BIOMETRIC_SERVICES:
        ok = _svc_set(svc, "demand") or ok
    return ok


# СТАТУС
def _all_service_names() -> list:
    """Все службы, которыми интересуется модуль."""
    # ⚠ Раньше здесь было SENSORS_SERVICES — имени с такой буквой в
    # модуле нет, есть SENSOR_SERVICES. Исключение ловилось молча
    # (continue), и весь список остальных служб терялся целиком:
    # статус читался не для семи групп, а для пустого множества.
    names = set()
    for group in (TELEMETRY_SERVICES, JUNK_SERVICES, XBOX_SERVICES,
                  PRINT_SERVICES, REMOTE_SERVICES, SENSOR_SERVICES,
                  BIOMETRIC_SERVICES):
        try:
            names.update(group)
        except Exception:
            continue
    return sorted(names)


def get_all_status() -> dict:
    """
    ⚠ Раньше здесь вызывалось восемь get(), а каждый — свой
    sc.exe. Итого больше десяти запусков процесса при запуске
    окна, больше трёх секунд молчания.

    Теперь состояние всех служб читается из реестра одним
    проходом, и проверки идут по кэшу.
    """
    try:
        _svc_get_all(_all_service_names())
        return {
            "hyperv": hyperv_get(),
            "telemetry": telemetry_get(),
            "junk": junk_get(),
            "xbox": xbox_get(),
            "print": print_get(),
            "remote": remote_get(),
            "sensors": sensors_get(),
            "biometric": biometric_get(),
        }
    except Exception as e:
        print(f"[svc] Статус: {e}")
        return {}


def apply_all() -> dict:
    """
    Безопасный набор: фоновой мусор, который реально жрёт ресурсы.

    ⚠ hyperv_off() ЗДЕСЬ БОЛЬШЕ НЕ ВЫЗЫВАЕТСЯ.
    Раньше он был, хотя hyperv числится в BLOCKED — противоречие.
    Причина убрать: прирост от отключения Hyper-V — 0.5–1.5%, причём
    часто минус. Зато ломается WSL2, Docker, VirtualBox и Android Studio,
    а вместе с Hyper-V уходит изоляция ядра (Credential Guard, VBS),
    то есть падает безопасность. Обмен невыгодный.

    Тот же принцип, что и с DPC: задача — поднять FPS, а не менять
    систему в комплекте с побочными разрушениями.
    """
    result = {}
    result["telemetry"] = _report(telemetry_off())
    result["junk"] = _report(junk_off())
    result["xbox"] = _report(xbox_off())
    result["print"] = _report(print_off())
    result["remote"] = _report(remote_off())
    result["sensors"] = _report(sensors_off())
    result["biometric"] = _report(biometric_off())
    return result


def revert_all() -> dict:
    result = {}
    result["hyperv"] = _report(hyperv_on())
    result["telemetry"] = _report(telemetry_on())
    result["junk"] = _report(junk_on())
    result["xbox"] = _report(xbox_on())
    result["print"] = _report(print_on())
    result["remote"] = _report(remote_on())
    result["sensors"] = _report(sensors_on())
    result["biometric"] = _report(biometric_on())
    return result
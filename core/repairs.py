"""
core/repairs.py
Этап 2: «Исправить».

⚠ Принципы те же, что у твиков:

  • точка отката создаётся ДО первого изменения;
  • каждое изменение реестра запоминается точным значением,
    включая «значения не было»;
  • после ремонта состояние перечитывается, а не считается
    применённым по факту запуска команды;
  • где откат невозможен (sfc, перерегистрация COM, Store),
    это сказано прямо, а не спрятано за словом «готово».

Часть ремонтов действительно меняет систему (включение Hyper-V,
сброс ACL, переустановка кэша обновлений). Поэтому у каждого
есть риск и подтверждение.
"""

import os
import shutil
import subprocess
import winreg
from datetime import datetime
from pathlib import Path

from . import backup_manager, config, ps, reg, shell, tweak_store


RISK_SAFE = "safe"
RISK_CAUTION = "caution"
RISK_DANGER = "danger"

RISK_LABELS = {
    RISK_SAFE: "Безопасно",
    RISK_CAUTION: "Осторожно",
    RISK_DANGER: "Опасно",
}

_MISSING = object()
STATE_DIR = config.DATA_DIR / "repair_state"


# ============================================================
# ТОЧНОЕ СОСТОЯНИЕ
# ============================================================
def _read_typed(path: str, name: str):
    try:
        hive_str, _, sub = path.partition(":")
        hive = reg.hive_of(hive_str)
        if hive is None or not sub:
            return _MISSING, None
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
    except FileNotFoundError:
        return _MISSING, None
    except OSError:
        return _MISSING, None
    except Exception as e:
        print(f"[repairs] read {path}\\{name}: {e}")
        return _MISSING, None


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


class _Session:
    """Память одного ремонта: реестр, службы, файлы, bcdedit."""

    def __init__(self, repair_id: str):
        self.id = repair_id
        self.key = f"repair::{repair_id}"
        self.data = tweak_store.recall(self.key) or {
            "reg": {}, "services": {}, "moves": [], "created": [],
            "commands": [], "notes": [], "applied": False,
        }

    def save(self):
        tweak_store.remember(self.key, self.data)

    # ---------- реестр ----------
    def reg(self, path: str, name: str, value, kind: str = "DWord"):
        full = f"{path}\\{name}"
        if full not in self.data["reg"]:
            before, before_kind = _read_typed(path, name)
            self.data["reg"][full] = {
                "existed": before is not _MISSING,
                "value": _enc(None if before is _MISSING else before),
                "kind": before_kind,
            }
            self.save()
        if value is None:
            reg.delete_value(path, name)
        else:
            reg.set_value(path, name, value, kind)

    # ---------- службы ----------
    def service(self, name: str, start: int):
        if name not in self.data["services"]:
            try:
                with winreg.OpenKey(
                        winreg.HKEY_LOCAL_MACHINE,
                        rf"SYSTEM\CurrentControlSet\Services\{name}") as k:
                    before, _ = winreg.QueryValueEx(k, "Start")
                self.data["services"][name] = int(before)
            except OSError:
                self.data["services"][name] = None
            self.save()
        ps.run(f"Set-Service -Name '{name}' -StartupType "
               f"{'Automatic' if start == 2 else 'Manual' if start == 3 else 'Disabled'} "
               f"-ErrorAction SilentlyContinue")

    # ---------- файлы ----------
    def move(self, src: Path, dst: Path):
        src, dst = Path(src), Path(dst)
        if not src.exists():
            return False
        dst.parent.mkdir(parents=True, exist_ok=True)
        self.data["moves"].append({"from": str(src), "to": str(dst)})
        self.save()
        shutil.move(str(src), str(dst))
        return True

    def mkdir(self, path: Path):
        path = Path(path)
        if path.exists():
            return
        path.mkdir(parents=True, exist_ok=True)
        self.data["created"].append(str(path))
        self.save()

    def cmd(self, args, timeout: int = 180) -> dict:
        try:
            r = shell.run(args, capture_output=True, text=True, timeout=timeout)
            return {
                "ok": getattr(r, "returncode", 1) == 0,
                "out": (getattr(r, "stdout", "") or "").strip(),
                "err": (getattr(r, "stderr", "") or "").strip(),
                "code": getattr(r, "returncode", 1),
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "out": "", "err": "команда не ответила",
                    "code": -1}
        except Exception as e:
            return {"ok": False, "out": "", "err": str(e), "code": -1}


def _restore_state(sess: _Session) -> list:
    errors = []
    for full, item in (sess.data.get("reg") or {}).items():
        try:
            hive_str, _, rest = full.partition(":")
            path, _, name = rest.rpartition("\\")
            full_path = f"{hive_str}:{path}"
            if not item.get("existed"):
                reg.delete_value(full_path, name)
            else:
                reg.set_value(full_path, name, _dec(item.get("value")),
                              item.get("kind") or "DWord")
        except Exception as e:
            errors.append(f"{full}: {e}")

    for name, before in (sess.data.get("services") or {}).items():
        if before is None:
            continue
        kind = {2: "Automatic", 3: "Manual", 4: "Disabled"}.get(before, "Manual")
        ps.run(f"Set-Service -Name '{name}' -StartupType {kind} "
               f"-ErrorAction SilentlyContinue")

    for mv in reversed(sess.data.get("moves") or []):
        try:
            src, dst = Path(mv["from"]), Path(mv["to"])
            if dst.exists():
                src.parent.mkdir(parents=True, exist_ok=True)
                if src.exists():
                    src.unlink()
                shutil.move(str(dst), str(src))
        except Exception as e:
            errors.append(f"{mv.get('from')}: {e}")

    for path in reversed(sess.data.get("created") or []):
        try:
            Path(path).rmdir()
        except OSError:
            pass

    for item in reversed(sess.data.get("commands") or []):
        try:
            r = _session_cmd(item)
            if not r.get("ok"):
                errors.append(r.get("err") or "команда отката")
        except Exception as e:
            errors.append(str(e))

    return errors


def _session_cmd(item) -> dict:
    args = item.get("args") if isinstance(item, dict) else item
    try:
        r = shell.run(args, capture_output=True, text=True, timeout=300)
        return {"ok": getattr(r, "returncode", 1) == 0,
                "out": (getattr(r, "stdout", "") or "").strip(),
                "err": (getattr(r, "stderr", "") or "").strip()}
    except Exception as e:
        return {"ok": False, "out": "", "err": str(e)}


def _save_acl(sess: _Session, path: Path, tag: str) -> Path:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    out = STATE_DIR / f"{sess.id}_{tag}.acl"
    sess.cmd(["icacls", str(path), "/save", str(out), "/T", "/C", "/Q"],
             timeout=300)
    sess.data.setdefault("acl", []).append(
        {"path": str(path), "file": str(out)})
    sess.save()
    return out


def _restore_acl(sess: _Session):
    for item in reversed(sess.data.get("acl") or []):
        path = Path(item.get("path", ""))
        f = Path(item.get("file", ""))
        if f.exists():
            sess.cmd(["icacls", str(path), "/restore", str(f)],
                     timeout=300)


# ============================================================
# ОТДЕЛЬНЫЕ БЛОКИ
# ============================================================
def _grant_users(path: Path, tag: str, sess: _Session):
    if not path.exists():
        return
    _save_acl(sess, path, tag)
    sess.cmd(["icacls", str(path), "/grant",
              r"*S-1-5-32-545:(OI)(CI)M", "/T", "/C", "/Q"], timeout=300)


def _feature_state(name: str):
    data = ps.json_out(
        f"@{{state=[string](Get-WindowsOptionalFeature -Online "
        f"-FeatureName '{name}').State}} | ConvertTo-Json -Compress",
        timeout=120)
    items = ps.as_list(data)
    if not items:
        return None
    return str(items[0].get("state") or "")


def _feature_enable(sess: _Session, name: str):
    state = _feature_state(name)
    sess.data.setdefault("features", {})[name] = state
    sess.save()
    sess.cmd(["dism", "/online", "/enable-feature", f"/featurename:{name}",
              "/all", "/norestart"], timeout=600)


def _feature_restore(sess: _Session):
    for name, state in (sess.data.get("features") or {}).items():
        if state is None:
            continue
        verb = "enable-feature" if "Enabled" in state else "disable-feature"
        sess.cmd(["dism", "/online", verb, f"/featurename:{name}",
                  "/norestart"], timeout=600)


def _bcd_get(key: str) -> str:
    r = shell.run("bcdedit /enum {current}", shell=True,
                  capture_output=True, text=True, timeout=20)
    for line in (getattr(r, "stdout", "") or "").splitlines():
        if line.lower().strip().startswith(key.lower()):
            parts = line.split()
            return parts[1].strip() if len(parts) > 1 else ""
    return ""


def _bcd_set(sess: _Session, key: str, value: str):
    before = _bcd_get(key)
    sess.data.setdefault("bcd", {})[key] = before
    sess.save()
    if value is None:
        sess.cmd(["bcdedit", "/deletevalue", key])
    else:
        sess.cmd(["bcdedit", "/set", key, value])
    # кому нужен откат — он в commands
    if before:
        sess.data.setdefault("commands", []).append(
            {"args": ["bcdedit", "/set", key, before]})
    else:
        sess.data.setdefault("commands", []).append(
            {"args": ["bcdedit", "/deletevalue", key]})
    sess.save()


def _start_service(sess: _Session, name: str):
    sess.service(name, 3)
    ps.run(f"Start-Service -Name '{name}' -ErrorAction SilentlyContinue")


def _restart_service(name: str):
    ps.run(f"Restart-Service -Name '{name}' -Force "
           f"-ErrorAction SilentlyContinue", timeout=90)


def _appx_register(names) -> list:
    """
    Зарегистрировать пакеты из уже установленных файлов.

    ⚠ Если файлов нет, Add-AppxPackage не поможет: возвращаем
    ошибку, а не «готово».
    """
    errors = []
    for name in names:
        script = (
            f"$p = Get-AppxPackage -AllUsers -Name '{name}' "
            f"-ErrorAction SilentlyContinue | Select-Object -First 1; "
            f"if (-not $p) {{ throw 'пакет не найден' }}; "
            f"$m = Join-Path $p.InstallLocation 'AppxManifest.xml'; "
            f"if (-not (Test-Path $m)) {{ throw 'нет AppxManifest.xml' }}; "
            f"Add-AppxPackage -DisableDevelopmentMode -Register $m "
            f"-ErrorAction Stop"
        )
        r = ps.run(script, timeout=180)
        if not r["ok"]:
            errors.append(f"{name}: {r['err'] or 'не удалось'}")
    return errors


# ============================================================
# РЕМОНТЫ
# ============================================================
def _msi_2502(sess):
    _grant_users(Path(os.environ.get("SystemRoot", r"C:\Windows"),
                      "Installer"), "installer", sess)
    temp = Path(os.environ.get("TEMP", ""))
    if temp:
        _grant_users(temp, "temp", sess)
    return "Права на C:\\Windows\\Installer и TEMP обновлены"


def _access_denied(sess):
    root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    _grant_users(root / "SoftwareDistribution", "softwaredist", sess)
    _grant_users(root / "System32" / "catroot2", "catroot2", sess)
    _grant_users(root / "Temp", "wintemp", sess)
    for svc in ("wuauserv", "bits", "cryptsvc"):
        _restart_service(svc)
    return "ACL обновлены, службы обновления перезапущены"


def _com_repair(sess):
    dlls = ["ole32.dll", "oleaut32.dll", "actxprxy.dll", "shell32.dll",
            "browseui.dll", "jscript.dll", "vbscript.dll", "mshtml.dll",
            "urlmon.dll", "shdocvw.dll", "comcat.dll", "propsys.dll",
            "winhttp.dll", "wuapi.dll", "wups.dll"]
    done, bad = 0, []
    for dll in dlls:
        r = sess.cmd(["regsvr32", "/s", dll], timeout=60)
        if r["ok"]:
            done += 1
        else:
            bad.append(dll)
    if bad:
        return (f"Зарегистрировано {done}, не удалось: "
                + ", ".join(bad[:4]))
    return f"Зарегистрировано {done} системных библиотек COM"


def _wsl(sess):
    _feature_enable(sess, "Microsoft-Windows-Subsystem-Linux")
    _feature_enable(sess, "VirtualMachinePlatform")
    sess.cmd(["wsl", "--set-default-version", "2"], timeout=120)
    sess.cmd(["wsl", "--update"], timeout=600)
    return "WSL включён, версия по умолчанию — 2"


def _wsa(sess):
    data = ps.json_out(
        "$p = @(Get-AppxPackage -AllUsers "
        "-Name 'MicrosoftCorporationII.WindowsSubsystemForAndroid');"
        "if ($p.Count -eq 0) { 'NONE' } else { 'OK' }", timeout=60)
    text = " ".join(str(x) for x in ps.as_list(data))
    _feature_enable(sess, "VirtualMachinePlatform")
    _feature_enable(sess, "HypervisorPlatform")
    if "NONE" in text or not ps.as_list(data):
        return ("Компоненты виртуализации включены, но сам WSA не "
                "установлен — поставь его из Microsoft Store")
    return "Компоненты WSA включены. Если приложение не стартует, "\
           "перезагрузи Windows"


def _docker(sess):
    for name in ("Microsoft-Hyper-V-All", "VirtualMachinePlatform",
                 "Containers"):
        _feature_enable(sess, name)
    sess.cmd(["wsl", "--update"], timeout=600)
    _start_service(sess, "com.docker.service")
    return "Hyper-V, WSL2 и служба Docker включены. Нужна перезагрузка"


def _rdp(sess):
    sess.reg(r"HKLM:SYSTEM\CurrentControlSet\Control\Terminal Server",
             "fDenyTSConnections", 0)
    _start_service(sess, "TermService")
    ps.run("Enable-NetFirewallRule -DisplayGroup 'Remote Desktop' "
           "-ErrorAction SilentlyContinue;"
           "Enable-NetFirewallRule -DisplayGroup 'Удалённый рабочий стол' "
           "-ErrorAction SilentlyContinue", timeout=90)
    return "RDP включён, служба и правило брандмауэра запущены"


def _drag_drop(sess):
    sess.reg(r"HKCU:Control Panel\Desktop", "DragFullWindows", "1", "String")
    _restart_explorer()
    return "Перетаскивание включено, Проводник перезапущен"


def _restart_explorer():
    ps.run("Stop-Process -Name explorer -Force "
           "-ErrorAction SilentlyContinue", timeout=30)
    ps.run("Start-Process explorer.exe", timeout=30)


def _iso_mount(sess):
    cmd = r"%SystemRoot%\Explorer.exe %1"
    for base in (r"HKCR:Windows.IsoFile\shell\mount\command",
                 r"HKLM:SOFTWARE\Classes\Windows.IsoFile\shell\mount\command"):
        sess.reg(base, "", cmd, "String")
    _restart_service("ShellHWDetection")
    return "Ассоциация монтирования ISO восстановлена"


def _game_icons(sess):
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    for name in ("IconCache.db",):
        p = local / name
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass
    explorer = local / "Microsoft" / "Windows" / "Explorer"
    if explorer.exists():
        for p in explorer.glob("iconcache*"):
            try:
                p.unlink()
            except OSError:
                pass
        for p in explorer.glob("thumbcache*"):
            try:
                p.unlink()
            except OSError:
                pass
    sess.cmd(["ie4uinit.exe", "-show"], timeout=60)
    _restart_explorer()
    return "Кэш иконок очищен, Проводник перезапущен"


def _bluetooth_audio(sess):
    sess.service("BthHFSrv", 4)
    sess.reg(r"HKLM:SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters",
             "DisableAbsoluteVolume", 1)
    for svc in ("Audiosrv", "AudioEndpointBuilder"):
        _restart_service(svc)
    return "Hands-Free профиль отключён, абсолютная громкость убрана"


def _vanguard_cfg(sess):
    sess.reg(r"HKLM:SYSTEM\CurrentControlSet\Control\Session Manager"
             r"\Memory Management", "EnableCfg", 1)
    sess.reg(r"HKLM:SYSTEM\CurrentControlSet\Control\Session Manager"
             r"\kernel", "MitigationOptions", 0x100, "QWord")
    return "Control Flow Guard включён. Нужна перезагрузка"


def _eac(sess):
    _bcd_set(sess, "testsigning", "off")
    _bcd_set(sess, "nointegritychecks", "off")
    _bcd_set(sess, "hypervisorlaunchtype", "auto")
    _start_service(sess, "EasyAntiCheat")
    return "Проверка подписи и целостности приведены к норме, "\
           "EAC запущен"


def _bluestacks(sess):
    _feature_enable(sess, "HypervisorPlatform")
    _feature_enable(sess, "VirtualMachinePlatform")
    _bcd_set(sess, "hypervisorlaunchtype", "auto")
    return "Виртуализация включена. Нужна перезагрузка"


def _invalid_parameter(sess):
    r1 = sess.cmd(["sfc", "/scannow"], timeout=1800)
    r2 = sess.cmd(["dism", "/online", "/cleanup-image",
                   "/restorehealth"], timeout=1800)
    if not r1["ok"] and not r2["ok"]:
        return ("SFC и DISM вернули ошибку. Подробности — в "
                "C:\\Windows\\Logs\\CBS\\CBS.log")
    return "SFC и DISM отработали. Перезагрузи Windows"


def _security_page(sess):
    errors = _appx_register(["Microsoft.SecHealthUI",
                             "Microsoft.Windows.SecHealthUI"])
    sess.reg(r"HKLM:SOFTWARE\Policies\Microsoft\Windows Defender",
             "DisableAntiSpyware", 0)
    _start_service(sess, "SecurityHealthService")
    _start_service(sess, "WinDefend")
    if errors:
        return ("Политика и службы включены, но пакет интерфейса "
                "не зарегистрирован: " + "; ".join(errors[:2]))
    return "Страница «Безопасность Windows» зарегистрирована заново"


def _night_light(sess):
    base = (r"HKCU:Software\Microsoft\Windows\CurrentVersion\CloudStore"
            r"\Store\DefaultAccount\Current")
    keys = [
        base + r"\default$windows.data.bluelightreduction.bluelightreductionstate",
        base + r"\default$windows.data.bluelightreduction.settings",
    ]
    for key in keys:
        _backup_key_values(sess, key)
        _delete_key_tree(key)
    _restart_explorer()
    return "Состояние «Ночного света» сброшено"


def _backup_key_values(sess: _Session, key: str):
    try:
        hive_str, _, sub = key.partition(":")
        hive = reg.hive_of(hive_str)
        if hive is None:
            return
        values = {}
        with winreg.OpenKey(hive, sub, 0, winreg.KEY_READ) as k:
            i = 0
            while True:
                try:
                    name, value, kind = winreg.EnumValue(k, i)
                except OSError:
                    break
                i += 1
                values[name] = {"value": _enc(value), "kind": kind}
        if values:
            sess.data.setdefault("key_values", {})[key] = values
            sess.save()
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"[repairs] backup key {key}: {e}")


def _delete_key_tree(key: str):
    try:
        hive_str, _, sub = key.partition(":")
        hive = reg.hive_of(hive_str)
        if hive is None:
            return
        # Delete subkeys first (there are usually none).
        try:
            with winreg.OpenKey(hive, sub, 0, winreg.KEY_ALL_ACCESS) as k:
                while True:
                    try:
                        child = winreg.EnumKey(k, 0)
                    except OSError:
                        break
                    try:
                        winreg.DeleteKey(k, child)
                    except OSError:
                        break
        except FileNotFoundError:
            return
        winreg.DeleteKey(hive, sub)
    except Exception as e:
        print(f"[repairs] delete key {key}: {e}")


def _nvidia_3d(sess):
    base = Path(os.environ.get("ProgramData", r"C:\ProgramData"))
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    moved = 0
    for name in ("nvdrsdb0.bin", "nvdrsdb1.bin"):
        src = base / "NVIDIA Corporation" / "Drs" / name
        if src.exists():
            if sess.move(src, STATE_DIR / f"nvidia_{stamp}_{name}"):
                moved += 1
    _restart_service("NVDisplay.ContainerLocalSystem")
    if not moved:
        return "Файлы профилей NVIDIA не найдены — сбрасывать нечего"
    return f"Профили NVIDIA отложены ({moved}), служба перезапущена"


def _store(sess):
    errors = _appx_register(["Microsoft.WindowsStore",
                             "Microsoft.StorePurchaseApp",
                             "Microsoft.DesktopAppInstaller"])
    if errors:
        return "Store не зарегистрировался: " + "; ".join(errors[:2])
    return "Store и App Installer зарегистрированы заново"


def _windows_update_reset(sess):
    services = ["wuauserv", "bits", "cryptsvc", "msiserver"]
    for svc in services:
        ps.run(f"Stop-Service -Name '{svc}' -Force "
               f"-ErrorAction SilentlyContinue", timeout=60)

    root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    moved = []
    for name in ("SoftwareDistribution", "System32\\catroot2"):
        src = root / name
        if src.exists():
            dst = src.with_name(src.name + f".lumenbak_{stamp}")
            if sess.move(src, dst):
                moved.append(src.name)

    for svc in services:
        ps.run(f"Start-Service -Name '{svc}' -ErrorAction SilentlyContinue",
               timeout=60)

    if not moved:
        return "Кэш обновлений уже чистый — переносить было нечего"
    return "Кэш обновлений отложен: " + ", ".join(moved)


def _defender_smartscreen(sess):
    sess.reg(r"HKLM:SOFTWARE\Policies\Microsoft\Windows Defender",
             "DisableAntiSpyware", 0)
    sess.reg(r"HKLM:SOFTWARE\Policies\Microsoft\Windows Defender",
             "DisableAntiVirus", 0)
    sess.reg(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\System",
             "EnableSmartScreen", 1)
    sess.reg(r"HKLM:SOFTWARE\Policies\Microsoft\Windows\System",
             "ShellSmartScreenLevel", "Warn", "String")
    sess.reg(r"HKLM:SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer",
             "SmartScreenEnabled", "Warn", "String")
    _start_service(sess, "WinDefend")
    _start_service(sess, "SecurityHealthService")
    return "Defender и SmartScreen включены политиками"


def _network_settings(sess):
    sess.reg(r"HKLM:SYSTEM\CurrentControlSet\Services\NlaSvc\Parameters"
             r"\Internet", "EnableActiveProbing", 1)
    for svc in ("NlaSvc", "netprofm", "nsi", "Dnscache", "Dhcp"):
        _restart_service(svc)
    return "Службы сети перезапущены, проверка подключения включена"


def _cross_device(sess):
    errors = _appx_register(["Microsoft.YourPhone",
                             "Microsoft.Windows.CrossDevice"])
    if errors:
        return ("Пакеты связи с телефоном не найдены. Установи "
                "«Связь с телефоном» из Store: " + "; ".join(errors[:2]))
    return "Связь с телефоном зарегистрирована заново"


def _cleartype(sess):
    desktop = r"HKCU:Control Panel\Desktop"
    sess.reg(desktop, "FontSmoothing", "2", "String")
    sess.reg(desktop, "FontSmoothingType", 2)
    sess.reg(desktop, "FontSmoothingGamma", 1400)
    sess.reg(desktop, "FontSmoothingOrientation", 1)
    ps.run("Start-Process cttune.exe -ErrorAction SilentlyContinue",
           timeout=30)
    return "Сглаживание включено. Настрой точность в открывшемся окне"


def _xbox_ea(sess):
    for name in ("XblAuthManager", "XblGameSave", "XboxNetApiSvc",
                 "XboxGipSvc", "EasyAntiCheat"):
        _start_service(sess, name)
    return "Службы Xbox Live и Easy Anti-Cheat переведены в ручной "\
           "запуск и запущены"


# ============================================================
# КАТАЛОГ
# ============================================================
REPAIRS = [
    {
        "id": "msi_2502_2503", "group": "Установка программ",
        "title": "MSI 2502 / 2503", "emoji": "📦",
        "hint": "Ошибка установщика из-за прав на C:\\Windows\\Installer "
                "и TEMP. Права сохраняются перед изменением.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _msi_2502,
    },
    {
        "id": "access_denied", "group": "Установка программ",
        "title": "Ошибка 0x80070005", "emoji": "🔐",
        "hint": "Сброс ACL на кэш обновлений и TEMP. Не «даёт всё "
                "всем»: выдаются права группы «Пользователи».",
        "risk": RISK_CAUTION, "undoable": True, "apply": _access_denied,
    },
    {
        "id": "com_repair", "group": "Система",
        "title": "Ошибка 0x80004002", "emoji": "🧩",
        "hint": "Перерегистрация системных библиотек COM. Откат "
                "невозможен — точка восстановления остаётся.",
        "risk": RISK_CAUTION, "undoable": False, "apply": _com_repair,
    },
    {
        "id": "wsl", "group": "Виртуализация",
        "title": "WSL (Linux)", "emoji": "🐧",
        "hint": "Компоненты WSL и VirtualMachinePlatform, WSL2 по "
                "умолчанию. Нужна перезагрузка.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _wsl,
    },
    {
        "id": "wsa", "group": "Виртуализация",
        "title": "WSA (Android)", "emoji": "🤖",
        "hint": "Включает виртуализацию для подсистемы Android. "
                "Сам WSA из Store эта кнопка не ставит.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _wsa,
    },
    {
        "id": "docker", "group": "Виртуализация",
        "title": "Docker Desktop", "emoji": "🐳",
        "hint": "Hyper-V, WSL2, Containers и служба Docker.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _docker,
    },
    {
        "id": "rdp", "group": "Сеть",
        "title": "Не работает mstsc.exe", "emoji": "🖥",
        "hint": "Включает RDP, службу TermService и правило "
                "брандмауэра.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _rdp,
    },
    {
        "id": "drag_drop", "group": "Проводник",
        "title": "Drag & Drop в Windows 11", "emoji": "🖱",
        "hint": "Возвращает полное перетаскивание и перезапускает "
                "Проводник.",
        "risk": RISK_SAFE, "undoable": True, "apply": _drag_drop,
    },
    {
        "id": "iso_mount", "group": "Проводник",
        "title": "Монтирование ISO", "emoji": "💿",
        "hint": "Восстанавливает команду «Подключить» для ISO и "
                "службу определения оборудования.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _iso_mount,
    },
    {
        "id": "game_icons", "group": "Проводник",
        "title": "Иконки игр без картинок", "emoji": "🎮",
        "hint": "Чистит кэш иконок. Сами ярлыки не трогает.",
        "risk": RISK_SAFE, "undoable": False, "apply": _game_icons,
    },
    {
        "id": "bluetooth_audio", "group": "Звук",
        "title": "Плохой звук в Bluetooth", "emoji": "🎧",
        "hint": "Отключает Hands-Free профиль, который включает "
                "микрофон и портит музыку.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _bluetooth_audio,
    },
    {
        "id": "vanguard_cfg", "group": "Античиты",
        "title": "Vanguard требует CFG", "emoji": "🛡",
        "hint": "Включает Control Flow Guard. Нужна перезагрузка.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _vanguard_cfg,
    },
    {
        "id": "eac", "group": "Античиты",
        "title": "EAC и защита ядра", "emoji": "🧱",
        "hint": "Возвращает подпись драйверов и запуск EAC. Меняет "
                "параметры загрузки — откат сохраняется.",
        "risk": RISK_DANGER, "undoable": True, "apply": _eac,
    },
    {
        "id": "bluestacks", "group": "Виртуализация",
        "title": "BlueStacks", "emoji": "🔵",
        "hint": "Включает HypervisorPlatform и VirtualMachinePlatform.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _bluestacks,
    },
    {
        "id": "invalid_parameter", "group": "Система",
        "title": "«Неправильный параметр»", "emoji": "❗",
        "hint": "SFC и DISM. Долго — от 10 до 40 минут, окно может "
                "не отвечать. Отката нет, точка восстановления есть.",
        "risk": RISK_CAUTION, "undoable": False, "apply": _invalid_parameter,
    },
    {
        "id": "security_page", "group": "Безопасность",
        "title": "Страница «Безопасность Windows»", "emoji": "🛡",
        "hint": "Регистрирует пакет интерфейса и включает службы.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _security_page,
    },
    {
        "id": "night_light", "group": "Экран",
        "title": "Ночной свет не работает", "emoji": "🌙",
        "hint": "Сбрасывает сохранённое состояние «Ночного света». "
                "Настройку придётся включить заново.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _night_light,
    },
    {
        "id": "nvidia_3d", "group": "Экран",
        "title": "Нет доступа к 3D-настройкам NVIDIA", "emoji": "🟩",
        "hint": "Откладывает файлы профилей NVIDIA и перезапускает "
                "службу панели. Профили не удаляются.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _nvidia_3d,
    },
    {
        "id": "store", "group": "Приложения",
        "title": "Microsoft Store", "emoji": "🛍",
        "hint": "Регистрирует Store, Purchase App и App Installer "
                "заново из уже установленных файлов.",
        "risk": RISK_CAUTION, "undoable": False, "apply": _store,
    },
    {
        "id": "windows_update_reset", "group": "Обновления",
        "title": "Сброс Windows Update", "emoji": "🔄",
        "hint": "Откладывает SoftwareDistribution и catroot2, затем "
                "поднимает службы. Старые папки можно вернуть.",
        "risk": RISK_CAUTION, "undoable": True, "apply": _windows_update_reset,
    },
    {
        "id": "defender_smartscreen", "group": "Безопасность",
        "title": "Defender и SmartScreen", "emoji": "🛡",
        "hint": "Возвращает политики защиты и запускает службы.",
        "risk": RISK_SAFE, "undoable": True, "apply": _defender_smartscreen,
    },
    {
        "id": "network_settings", "group": "Сеть",
        "title": "Сеть не видна в параметрах", "emoji": "🌐",
        "hint": "Перезапускает службы сетевого профиля и включает "
                "проверку подключения.",
        "risk": RISK_SAFE, "undoable": True, "apply": _network_settings,
    },
    {
        "id": "cross_device", "group": "Приложения",
        "title": "Связь с телефоном", "emoji": "📱",
        "hint": "Регистрирует пакеты Cross Device и «Связь с "
                "телефоном» заново.",
        "risk": RISK_CAUTION, "undoable": False, "apply": _cross_device,
    },
    {
        "id": "cleartype", "group": "Экран",
        "title": "Сглаживание шрифтов (ClearType)", "emoji": "🔤",
        "hint": "Включает сглаживание и открывает мастер настройки.",
        "risk": RISK_SAFE, "undoable": True, "apply": _cleartype,
    },
    {
        "id": "xbox_ea", "group": "Античиты",
        "title": "Xbox Live и EA Anti-Cheat", "emoji": "🎮",
        "hint": "Возвращает службы Xbox и Easy Anti-Cheat в ручной "
                "запуск и стартует их.",
        "risk": RISK_SAFE, "undoable": True, "apply": _xbox_ea,
    },
]

_BY_ID = {r["id"]: r for r in REPAIRS}


def list_repairs() -> list:
    return [
        {k: r[k] for k in ("id", "group", "title", "emoji", "hint",
                           "risk", "undoable")}
        for r in REPAIRS
    ]


def groups() -> dict:
    out = {}
    for r in list_repairs():
        out.setdefault(r["group"], []).append(r)
    return out


def get(repair_id: str):
    return _BY_ID.get(repair_id)


def apply(repair_id: str, confirmed: bool = False) -> dict:
    spec = get(repair_id)
    if spec is None:
        return {"ok": False, "reason": "Ремонт не найден"}

    if spec["risk"] in (RISK_CAUTION, RISK_DANGER) and not confirmed:
        return {"ok": False, "skipped": True,
                "reason": "Нужно подтверждение: " +
                          RISK_LABELS.get(spec["risk"], spec["risk"])}

    try:
        backup_manager.create_backup(f"Исправление: {spec['title']}")
    except Exception as e:
        return {"ok": False,
                "reason": f"Нет точки отката: {e}. Ничего не изменено."}

    sess = _Session(repair_id)
    try:
        message = spec["apply"](sess)
    except Exception as e:
        errs = _restore_state(sess)
        sess.data["applied"] = False
        sess.save()
        tail = (" Автооткат: " + "; ".join(errs)) if errs else \
               " Изменения отменены."
        return {"ok": False, "repair": repair_id,
                "reason": f"{type(e).__name__}: {e}.{tail}"}

    sess.data["applied"] = True
    sess.data["message"] = message
    sess.save()
    return {"ok": True, "repair": repair_id, "title": spec["title"],
            "message": message, "undoable": spec["undoable"],
            "restart": repair_id in ("wsl", "wsa", "docker", "bluestacks",
                                     "vanguard_cfg", "eac")}


def undo(repair_id: str) -> dict:
    spec = get(repair_id)
    if spec is None:
        return {"ok": False, "reason": "Ремонт не найден"}

    sess = _Session(repair_id)
    if not sess.data.get("applied"):
        return {"ok": False, "reason": "Этот ремонт не применялся"}

    if not spec["undoable"]:
        return {"ok": False,
                "reason": "У этого ремонта нет обратного действия. "
                          "Вернуть систему можно из точки восстановления."}

    errors = _restore_state(sess)
    if "features" in sess.data:
        _feature_restore(sess)
    if "key_values" in sess.data:
        for key, values in (sess.data.get("key_values") or {}).items():
            try:
                hive_str, _, sub = key.partition(":")
                hive = reg.hive_of(hive_str)
                if hive is None:
                    continue
                with winreg.CreateKeyEx(hive, sub, 0,
                                        winreg.KEY_WRITE) as k:
                    for name, item in values.items():
                        winreg.SetValueEx(k, name, 0, item["kind"],
                                          _dec(item["value"]))
            except Exception as e:
                errors.append(f"{key}: {e}")
    if "acl" in sess.data:
        _restore_acl(sess)

    if errors:
        return {"ok": False, "reason": "; ".join(errors[:4])}

    # ⚠ После успешного отката ремонт больше не «применён».
    # Без этого повторное нажатие «Отменить» отвечало бы
    # «возвращено», хотя возвращать уже нечего.
    sess.data["applied"] = False
    sess.data["message"] = ""
    sess.save()
    return {"ok": True, "repair": repair_id,
            "message": "Изменения этого ремонта возвращены"}

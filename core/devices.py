"""
core/devices.py
Раздел 9 «Устройства»: USB, Ethernet, SATA, GPU, NVMe и MSI Mode.

⚠ MSI Mode — не «включить и станет быстрее». Устройство, которое
не умеет Message Signaled Interrupts, после такой записи может
перестать отвечать вовсе, вплоть до отсутствия изображения.
Поэтому:

  • строка показывает, что уже стоит в системе;
  • запись только по подтверждению;
  • прежнее значение (включая «значения не было») хранится в
    tweak_store, откат возвращает именно его;
  • без перезагрузки изменение не действует, и это написано.
"""

import winreg

from . import backup_manager, ps, tweak_store


MSI_SUB = (r"Device Parameters\Interrupt Management"
           r"\MessageSignaledInterruptProperties")


# ============================================================
# СПИСОК УСТРОЙСТВ
# ============================================================
def _query_devices() -> list:
    script = (
        "$d = @(Get-PnpDevice -ErrorAction Stop | Select-Object "
        "FriendlyName,InstanceId,Class,Status,Present);"
        "$d | ConvertTo-Json -Compress -Depth 3"
    )
    data = ps.json_out(script, timeout=120)
    out = []
    for item in ps.as_list(data):
        if not isinstance(item, dict):
            continue
        iid = str(item.get("InstanceId") or "")
        if not iid:
            continue
        out.append({
            "name": str(item.get("FriendlyName") or iid),
            "instance": iid,
            "class": str(item.get("Class") or ""),
            "status": str(item.get("Status") or ""),
            "present": bool(item.get("Present")),
        })
    out.sort(key=lambda d: (d["class"].lower(), d["name"].lower()))
    return out


def _group_of(dev: dict) -> str:
    cls = dev["class"].lower()
    iid = dev["instance"].lower()
    name = dev["name"].lower()

    if cls == "display":
        return "gpu"
    if cls in ("audioendpoint", "media", "audio"):
        return "audio"
    if cls == "bluetooth" or iid.startswith("bth"):
        return "bluetooth"
    if cls in ("net", "network"):
        if any(x in name for x in ("wi-fi", "wifi", "wireless", "wlan",
                                   "802.11", "беспровод")):
            return "wifi"
        return "ethernet"
    if cls in ("usb",) or iid.startswith("usb"):
        return "usb"
    if cls in ("scsiadapter", "hdc", "diskdrive", "volume"):
        return "nvme" if "nvme" in name else "sata"
    return "other"


GROUPS = {
    "gpu": ("🎮", "Видеокарты"),
    "nvme": ("⚡", "NVMe"),
    "sata": ("💽", "SATA и диски"),
    "ethernet": ("🌐", "Ethernet"),
    "wifi": ("📶", "Wi-Fi"),
    "usb": ("🔌", "USB"),
    "audio": ("🔊", "Аудио"),
    "bluetooth": ("🦷", "Bluetooth"),
    "other": ("🧩", "Другое"),
}


def list_devices(group: str = "") -> dict:
    """{группа: [устройства]} — только реально подключённые."""
    groups = {key: [] for key in GROUPS}
    for dev in _query_devices():
        if not dev["present"]:
            continue
        key = _group_of(dev)
        groups.setdefault(key, []).append(dev)
    if group:
        return {group: groups.get(group, [])}
    return groups


def count() -> int:
    return sum(len(v) for v in list_devices().values())


# ============================================================
# MSI MODE
# ============================================================
def _msi_path(instance: str) -> str:
    return r"SYSTEM\CurrentControlSet\Enum" + "\\" + instance + "\\" + MSI_SUB


def _read_dword(path: str, name: str):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0,
                            winreg.KEY_READ) as k:
            value, _ = winreg.QueryValueEx(k, name)
            return int(value)
    except FileNotFoundError:
        return None
    except OSError:
        return None


def msi_state(instance: str) -> bool | None:
    """True/False — что записано; None — значения нет или не прочитать."""
    value = _read_dword(_msi_path(instance), "MSISupported")
    if value is None:
        return None
    return bool(value)


def _write_dword(path: str, name: str, value: int) -> bool:
    try:
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, path, 0,
                                winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(value))
        return True
    except Exception as e:
        print(f"[devices] write {path}\\{name}: {e}")
        return False


def set_msi(instance: str, enabled: bool, confirmed: bool = False) -> dict:
    """
    Включить или выключить MSI Mode для одного устройства.

    ⚠ Одно устройство за раз. Групповое «включить всем» — это
    ровно тот случай, когда одна несовместимая карта оставляет
    человека без загрузки, а виноватым выглядит Lumen.
    """
    if not confirmed:
        return {"ok": False, "skipped": True,
                "reason": "MSI Mode требует подтверждения и перезагрузки"}

    path = _msi_path(instance)
    before = _read_dword(path, "MSISupported")

    try:
        backup_manager.create_backup(f"MSI Mode: {instance}")
    except Exception as e:
        return {"ok": False, "reason": f"Нет точки отката: {e}"}

    key = f"msi::{instance}"
    tweak_store.remember(key, {"existed": before is not None,
                               "value": before, "applied": False})

    if not _write_dword(path, "MSISupported", 1 if enabled else 0):
        tweak_store.forget(key)
        return {"ok": False, "reason": "Реестр не принял запись"}

    after = _read_dword(path, "MSISupported")
    if after != (1 if enabled else 0):
        # вернуть как было, если получится
        if before is None:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0,
                                    winreg.KEY_SET_VALUE) as k:
                    winreg.DeleteValue(k, "MSISupported")
            except Exception:
                pass
        else:
            _write_dword(path, "MSISupported", before)
        tweak_store.forget(key)
        return {"ok": False,
                "reason": "После записи значение не совпало — отменено"}

    data = tweak_store.recall(key)
    data["applied"] = True
    tweak_store.remember(key, data)
    return {"ok": True, "reboot": True,
            "reason": "Записано. Изменение начнёт действовать "
                      "после перезагрузки."}


def revert_msi(instance: str) -> dict:
    """Вернуть точное прежнее значение MSI Mode."""
    key = f"msi::{instance}"
    mem = tweak_store.recall(key)
    if not mem:
        return {"ok": False,
                "reason": "Нет памяти о прежнем значении этого устройства"}

    path = _msi_path(instance)
    if mem.get("existed"):
        ok = _write_dword(path, "MSISupported", int(mem.get("value") or 0))
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0,
                                winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, "MSISupported")
            ok = True
        except FileNotFoundError:
            ok = True
        except OSError as e:
            print(f"[devices] revert {instance}: {e}")
            ok = False

    if not ok:
        return {"ok": False, "reason": "Не удалось вернуть прежнее значение"}
    tweak_store.forget(key)
    return {"ok": True, "reboot": True}

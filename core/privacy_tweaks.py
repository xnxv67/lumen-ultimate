"""
core/privacy_tweaks.py
Телеметрия, Copilot, реклама, геолокация, UWP-приватность.
"""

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
            print(f"[privacy] {cmd}: код {r.returncode}, {err}")
            return False
        return True
    except Exception as e:
        print(f"[privacy] {e}")
        return False


def _ps_reg_set(path: str, name: str, value, type_: str = "DWord") -> bool:
    if not HAS_WINREG:
        return False
    try:
        import winreg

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
        elif type_ == "Binary":
            kind = winreg.REG_BINARY
        else:
            kind = winreg.REG_DWORD

        with winreg.CreateKeyEx(hive, subpath, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, kind, value)
        return True
    except Exception as e:
        print(f"[reg] Ошибка {path}\\{name}: {e}")
        return False


def _ps_reg_del(path: str, name: str) -> bool:
    if not HAS_WINREG:
        return False
    try:
        import winreg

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
    except Exception as e:
        print(f"[reg] Ошибка удаления {path}\\{name}: {e}")
        return False


def _reg_get(hive, path: str, name: str, default=None):
    if not HAS_WINREG:
        return default
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            return winreg.QueryValueEx(k, name)[0]
    except (FileNotFoundError, OSError):
        return default


# #1. DiagTrack
def diagtrack_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SYSTEM\CurrentControlSet\Services\DiagTrack",
                 "Start", 2)
    return v == 4


def diagtrack_off():
    _run("sc stop DiagTrack")
    _run("sc config DiagTrack start= disabled")
    _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Services\DiagTrack", "Start", 4)


def diagtrack_on():
    _ps_reg_set(r"HKLM:\SYSTEM\CurrentControlSet\Services\DiagTrack", "Start", 2)
    _run("sc config DiagTrack start= auto")


# #2. Copilot
def copilot_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"SOFTWARE\Policies\Microsoft\Windows\WindowsCopilot",
                 "TurnOffWindowsCopilot", 0)
    return v == 1


def copilot_off():
    _ps_reg_set(r"HKCU:\SOFTWARE\Policies\Microsoft\Windows\WindowsCopilot",
                "TurnOffWindowsCopilot", 1)
    _ps_reg_set(r"HKCU:\SOFTWARE\Policies\Microsoft\Windows\WindowsAI",
                "DisableAIDataAnalysis", 1)


def copilot_on():
    _ps_reg_del(r"HKCU:\SOFTWARE\Policies\Microsoft\Windows\WindowsCopilot",
                "TurnOffWindowsCopilot")
    _ps_reg_del(r"HKCU:\SOFTWARE\Policies\Microsoft\Windows\WindowsAI",
                "DisableAIDataAnalysis")


# #3. Location
def location_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
                 "Value", "Allow")
    return str(v).lower() == "deny"


def location_off():
    _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
        "Value", "Deny", "String"
    )
    _ps_reg_set(r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\LocationAndSensors",
                "DisableLocation", 1)


def location_on():
    _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
        "Value", "Allow", "String"
    )
    _ps_reg_del(r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\LocationAndSensors",
                "DisableLocation")


# #4. Advertising ID
def ads_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo",
                 "Enabled", 1)
    return v == 0


def ads_off():
    _ps_reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo",
                "Enabled", 0)
    _ps_reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Privacy",
                "TailoredExperiencesWithDiagnosticDataEnabled", 0)


def ads_on():
    _ps_reg_set(r"HKCU:\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo",
                "Enabled", 1)


# #5. Content Delivery
def content_delivery_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
                 "SystemPaneSuggestionsEnabled", 1)
    return v == 0


def content_delivery_off():
    keys = [
        "SystemPaneSuggestionsEnabled",
        "SilentInstalledAppsEnabled",
        "SubscribedContent-338389Enabled",
        "SubscribedContent-338387Enabled",
        "SubscribedContent-338393Enabled",
        "SubscribedContent-353694Enabled",
        "SubscribedContent-353696Enabled",
        "SubscribedContent-310093Enabled",
        "SoftLandingEnabled",
        "PreInstalledAppsEnabled",
        "OemPreInstalledAppsEnabled",
        "ContentDeliveryAllowed",
    ]
    for name in keys:
        _ps_reg_set(
            r"HKCU:\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
            name, 0
        )


def content_delivery_on():
    keys = [
        "SystemPaneSuggestionsEnabled",
        "SilentInstalledAppsEnabled",
        "SubscribedContent-338389Enabled",
        "SubscribedContent-353694Enabled",
        "ContentDeliveryAllowed",
    ]
    for name in keys:
        _ps_reg_set(
            r"HKCU:\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
            name, 1
        )


# #6. Handwriting
def handwriting_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Policies\Microsoft\Windows\TabletPC",
                 "PreventHandwritingDataSharing", 0)
    return v == 1


def handwriting_off():
    _ps_reg_set(r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\TabletPC",
                "PreventHandwritingDataSharing", 1)
    _ps_reg_set(r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\HandwritingErrorReports",
                "PreventHandwritingErrorReports", 1)
    _ps_reg_set(r"HKCU:\Software\Microsoft\Input\TIPC", "Enabled", 0)


def handwriting_on():
    _ps_reg_del(r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\TabletPC",
                "PreventHandwritingDataSharing")
    _ps_reg_del(r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\HandwritingErrorReports",
                "PreventHandwritingErrorReports")


# #7. Feedback
def feedback_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Siuf\Rules",
                 "NumberOfSIUFInPeriod", 1)
    return v == 0


def feedback_off():
    _ps_reg_set(r"HKCU:\Software\Microsoft\Siuf\Rules",
                "NumberOfSIUFInPeriod", 0)
    _ps_reg_set(r"HKLM:\SOFTWARE\Policies\Microsoft\SQMClient\Windows",
                "CEIPEnable", 0)


def feedback_on():
    _ps_reg_del(r"HKCU:\Software\Microsoft\Siuf\Rules",
                "NumberOfSIUFInPeriod")
    _ps_reg_del(r"HKLM:\SOFTWARE\Policies\Microsoft\SQMClient\Windows",
                "CEIPEnable")


# #8. Activity History
def activity_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Policies\Microsoft\Windows\System",
                 "PublishUserActivities", 1)
    return v == 0


def activity_off():
    _ps_reg_set(r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\System",
                "PublishUserActivities", 0)
    _ps_reg_set(r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\System",
                "UploadUserActivities", 0)


def activity_on():
    _ps_reg_del(r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\System",
                "PublishUserActivities")
    _ps_reg_del(r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\System",
                "UploadUserActivities")


# #9. Windows Error Reporting
def wer_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows\Windows Error Reporting",
                 "Disabled", 0)
    return v == 1


def wer_off():
    _ps_reg_set(r"HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting",
                "Disabled", 1)


def wer_on():
    _ps_reg_del(r"HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting",
                "Disabled")


def get_all_status() -> dict:
    try:
        return {
            "diagtrack": diagtrack_get(),
            "copilot": copilot_get(),
            "location": location_get(),
            "ads": ads_get(),
            "content_delivery": content_delivery_get(),
            "handwriting": handwriting_get(),
            "feedback": feedback_get(),
            "activity": activity_get(),
            "wer": wer_get(),
        }
    except Exception as e:
        print(f"[privacy] Статус: {e}")
        return {}


def apply_all() -> dict:
    result = {}
    diagtrack_off(); result["diagtrack"] = "OK"
    copilot_off(); result["copilot"] = "OK"
    location_off(); result["location"] = "OK"
    ads_off(); result["ads"] = "OK"
    content_delivery_off(); result["content_delivery"] = "OK"
    handwriting_off(); result["handwriting"] = "OK"
    feedback_off(); result["feedback"] = "OK"
    activity_off(); result["activity"] = "OK"
    wer_off(); result["wer"] = "OK"
    return result


def revert_all() -> dict:
    result = {}
    diagtrack_on(); result["diagtrack"] = "OK"
    copilot_on(); result["copilot"] = "OK"
    location_on(); result["location"] = "OK"
    ads_on(); result["ads"] = "OK"
    content_delivery_on(); result["content_delivery"] = "OK"
    handwriting_on(); result["handwriting"] = "OK"
    feedback_on(); result["feedback"] = "OK"
    activity_on(); result["activity"] = "OK"
    wer_on(); result["wer"] = "OK"
    return result
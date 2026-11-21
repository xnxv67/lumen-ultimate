"""
core/privacy_tweaks.py
Телеметрия, Copilot, реклама, геолокация, UWP-приватность.
"""


def _report(value) -> str:
    """
    Честный результат вызова функции настройки.

    ⚠ Раньше здесь стояло `diagtrack_off(); result["ads"] = "OK"`.
    Функция ничего не возвращала, поэтому отчёт ВСЕГДА был
    «всё получилось» — в том числе при запуске без прав
    администратора, когда запись в HKLM запрещена.

    Проверено на этой машине: reg.is_writable() = False, все
    записи в HKLM дают «Отказано в доступе», а отчёт показывал
    девять «OK».

    True -> OK, False -> Ошибка, None -> нет данных.
    """
    if value is True:
        return "OK"
    if value is False:
        return "Ошибка"
    return "нет данных"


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
    ok = bool(_run("sc stop DiagTrack"))
    ok = _run("sc config DiagTrack start= disabled") or ok
    ok = _ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\DiagTrack", "Start", 4) or ok
    return ok


def diagtrack_on():
    ok = bool(_ps_reg_set(
        r"HKLM:\SYSTEM\CurrentControlSet\Services\DiagTrack", "Start", 2))
    ok = _run("sc config DiagTrack start= auto") or ok
    return ok


# #2. Copilot
def copilot_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"SOFTWARE\Policies\Microsoft\Windows\WindowsCopilot",
                 "TurnOffWindowsCopilot", 0)
    return v == 1


def copilot_off():
    ok = _ps_reg_set(
        r"HKCU:\SOFTWARE\Policies\Microsoft\Windows\WindowsCopilot",
        "TurnOffWindowsCopilot", 1)
    ok = _ps_reg_set(
        r"HKCU:\SOFTWARE\Policies\Microsoft\Windows\WindowsAI",
        "DisableAIDataAnalysis", 1) or ok
    return ok


def copilot_on():
    ok = _ps_reg_del(
        r"HKCU:\SOFTWARE\Policies\Microsoft\Windows\WindowsCopilot",
        "TurnOffWindowsCopilot")
    ok = _ps_reg_del(
        r"HKCU:\SOFTWARE\Policies\Microsoft\Windows\WindowsAI",
        "DisableAIDataAnalysis") or ok
    return ok


# #3. Location
def location_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
                 "Value", "Allow")
    return str(v).lower() == "deny"


def location_off():
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
        "Value", "Deny", "String"
    )
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\LocationAndSensors",
        "DisableLocation", 1) or ok
    return ok


def location_on():
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location",
        "Value", "Allow", "String"
    )
    ok = _ps_reg_del(
        r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\LocationAndSensors",
        "DisableLocation") or ok
    return ok


# #4. Advertising ID
def ads_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo",
                 "Enabled", 1)
    return v == 0


def ads_off():
    ok = _ps_reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo",
        "Enabled", 0)
    ok = _ps_reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Privacy",
        "TailoredExperiencesWithDiagnosticDataEnabled", 0) or ok
    return ok


def ads_on():
    # ⚠ Раньше здесь восстанавливался только AdvertisingInfo.
    # TailoredExperiencesWithDiagnosticDataEnabled оставался в 0
    # навсегда — это первый из пяти пунктов «Данные диагностики»
    # в Windows, то есть откат был неполным.
    ok = _ps_reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo",
        "Enabled", 1)
    ok = _ps_reg_set(
        r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Privacy",
        "TailoredExperiencesWithDiagnosticDataEnabled", 1) or ok
    return ok


# #5. Content Delivery
def content_delivery_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
                 "SystemPaneSuggestionsEnabled", 1)
    return v == 0


_CONTENT_DELIVERY_KEYS = [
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

_CONTENT_DELIVERY_PATH = (
    r"HKCU:\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager")


def content_delivery_off():
    # ⚠ Раньше список был продублирован: 12 значений здесь и
    # 5 в content_delivery_on(). Откат возвращал половину, и
    # семь параметров оставались выключены навсегда — то есть
    # после отката Windows всё ещё показывала рекламу и подсказки.
    #
    # Теперь список один, и откат проходит по нему целиком.
    ok = True
    for name in _CONTENT_DELIVERY_KEYS:
        ok = _ps_reg_set(_CONTENT_DELIVERY_PATH, name, 0) or ok
    return ok


def content_delivery_on():
    ok = True
    for name in _CONTENT_DELIVERY_KEYS:
        ok = _ps_reg_set(_CONTENT_DELIVERY_PATH, name, 1) or ok
    return ok


# #6. Handwriting
def handwriting_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Policies\Microsoft\Windows\TabletPC",
                 "PreventHandwritingDataSharing", 0)
    return v == 1


def handwriting_off():
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\TabletPC",
        "PreventHandwritingDataSharing", 1)
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\HandwritingErrorReports",
        "PreventHandwritingErrorReports", 1) or ok
    ok = _ps_reg_set(
        r"HKCU:\Software\Microsoft\Input\TIPC", "Enabled", 0) or ok
    return ok


def handwriting_on():
    # ⚠ Раньше TIPC\Enabled не откатывался: off писал его в 0,
    # on трогал только две ветки HKLM. То есть после отката
    # отключение рукописного ввода оставалось включённым.
    ok = _ps_reg_del(
        r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\TabletPC",
        "PreventHandwritingDataSharing")
    ok = _ps_reg_del(
        r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\HandwritingErrorReports",
        "PreventHandwritingErrorReports") or ok
    ok = _ps_reg_del(
        r"HKCU:\Software\Microsoft\Input\TIPC", "Enabled") or ok
    return ok


# #7. Feedback
def feedback_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 r"Software\Microsoft\Siuf\Rules",
                 "NumberOfSIUFInPeriod", 1)
    return v == 0


def feedback_off():
    ok = _ps_reg_set(r"HKCU:\Software\Microsoft\Siuf\Rules",
                     "NumberOfSIUFInPeriod", 0)
    ok = _ps_reg_set(
        r"HKLM:\SOFTWARE\Policies\Microsoft\SQMClient\Windows",
        "CEIPEnable", 0) or ok
    return ok


def feedback_on():
    ok = _ps_reg_del(r"HKCU:\Software\Microsoft\Siuf\Rules",
                     "NumberOfSIUFInPeriod")
    ok = _ps_reg_del(
        r"HKLM:\SOFTWARE\Policies\Microsoft\SQMClient\Windows",
        "CEIPEnable") or ok
    return ok


# #8. Activity History
#
# ⚠ Список ключей один на включение и откат. Раньше off
# выключал два значения, а on возвращал те же два — но сама
# лента активности (Timeline) управляется ещё и
# EnableActivityFeed. Без него история перестаёт публиковаться,
# однако лента продолжает собирать локальные записи.
_ACTIVITY_PATH = r"SOFTWARE\Policies\Microsoft\Windows\System"
_ACTIVITY_KEYS = (
    "PublishUserActivities",
    "UploadUserActivities",
    "EnableActivityFeed",
)


def activity_get() -> bool:
    if not HAS_WINREG:
        return False
    publish = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                       _ACTIVITY_PATH, "PublishUserActivities", 1)
    feed = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                    _ACTIVITY_PATH, "EnableActivityFeed", None)
    # Отсутствие EnableActivityFeed — нормальное состояние старых
    # сборок. Тогда достаточно PublishUserActivities.
    return publish == 0 and feed in (None, 0)


def activity_off():
    ok = True
    for name in _ACTIVITY_KEYS:
        ok = _ps_reg_set("HKLM:" + "\\" + _ACTIVITY_PATH, name, 0) or ok
    return ok


def activity_on():
    ok = True
    for name in _ACTIVITY_KEYS:
        ok = _ps_reg_del("HKLM:" + "\\" + _ACTIVITY_PATH, name) or ok
    return ok


# #8a. Setting Sync
#
# Политика «Не синхронизировать»: DisableSettingSync = 2 полностью
# выключает синхронизацию параметров, а DisableSettingSyncUserOverride
# = 1 запрещает пользователю включить её обратно в Параметрах.
# Оба значения живут в одной ветке, поэтому и включаются, и
# откатываются вместе.
_SETTING_SYNC_PATH = r"SOFTWARE\Policies\Microsoft\Windows\SettingSync"


def setting_sync_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 _SETTING_SYNC_PATH, "DisableSettingSync", 0)
    return v == 2


def setting_sync_off():
    ok = _ps_reg_set("HKLM:\\" + _SETTING_SYNC_PATH,
                     "DisableSettingSync", 2)
    ok = _ps_reg_set("HKLM:\\" + _SETTING_SYNC_PATH,
                     "DisableSettingSyncUserOverride", 1) or ok
    return ok


def setting_sync_on():
    ok = _ps_reg_del("HKLM:\\" + _SETTING_SYNC_PATH,
                     "DisableSettingSync")
    ok = _ps_reg_del("HKLM:\\" + _SETTING_SYNC_PATH,
                     "DisableSettingSyncUserOverride") or ok
    return ok


# #8b. Steps Recorder / Action Recording
#
# «Записывать действия для воспроизведения проблемы» — мастер
# записи экрана, который Windows держит в фоне. Политика
# DisableUAR = 1 выключает его целиком. Откат удаляет значение:
# так возвращается заводское поведение, а не жёсткий 0.
_STEPS_PATH = r"SOFTWARE\Policies\Microsoft\Windows\AppCompat"


def steps_recorder_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 _STEPS_PATH, "DisableUAR", 0)
    return v == 1


def steps_recorder_off():
    return bool(_ps_reg_set("HKLM:\\" + _STEPS_PATH, "DisableUAR", 1))


def steps_recorder_on():
    return bool(_ps_reg_del("HKLM:\\" + _STEPS_PATH, "DisableUAR"))


# #8c. Mobility Center
#
# Панель «Центр мобильности Windows» на настольном ПК не нужна:
# она дублирует настройки яркости, звука и проектора. Политика
# лежит в HKCU, поэтому не требует прав администратора.
_MOBILITY_PATH = (r"SOFTWARE\Microsoft\Windows\CurrentVersion"
                  r"\Policies\MobilityCenter")


def mobility_center_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_CURRENT_USER,
                 _MOBILITY_PATH, "NoMobilityCenter", 0)
    return v == 1


def mobility_center_off():
    return bool(_ps_reg_set("HKCU:\\" + _MOBILITY_PATH,
                            "NoMobilityCenter", 1))


def mobility_center_on():
    return bool(_ps_reg_del("HKCU:\\" + _MOBILITY_PATH,
                            "NoMobilityCenter"))


# #9. Windows Error Reporting
def wer_get() -> bool:
    if not HAS_WINREG:
        return False
    v = _reg_get(winreg.HKEY_LOCAL_MACHINE,
                 r"SOFTWARE\Microsoft\Windows\Windows Error Reporting",
                 "Disabled", 0)
    return v == 1


def wer_off():
    return bool(_ps_reg_set(
        r"HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting",
        "Disabled", 1))


def wer_on():
    return bool(_ps_reg_del(
        r"HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting",
        "Disabled"))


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
            "setting_sync": setting_sync_get(),
            "steps_recorder": steps_recorder_get(),
            "mobility_center": mobility_center_get(),
            "wer": wer_get(),
        }
    except Exception as e:
        print(f"[privacy] Статус: {e}")
        return {}


def apply_all() -> dict:
    result = {}
    result["diagtrack"] = _report(diagtrack_off())
    result["copilot"] = _report(copilot_off())
    result["location"] = _report(location_off())
    result["ads"] = _report(ads_off())
    result["content_delivery"] = _report(content_delivery_off())
    result["handwriting"] = _report(handwriting_off())
    result["feedback"] = _report(feedback_off())
    result["activity"] = _report(activity_off())
    result["setting_sync"] = _report(setting_sync_off())
    result["steps_recorder"] = _report(steps_recorder_off())
    result["mobility_center"] = _report(mobility_center_off())
    result["wer"] = _report(wer_off())
    return result


def revert_all() -> dict:
    result = {}
    result["diagtrack"] = _report(diagtrack_on())
    result["copilot"] = _report(copilot_on())
    result["location"] = _report(location_on())
    result["ads"] = _report(ads_on())
    result["content_delivery"] = _report(content_delivery_on())
    result["handwriting"] = _report(handwriting_on())
    result["feedback"] = _report(feedback_on())
    result["activity"] = _report(activity_on())
    result["setting_sync"] = _report(setting_sync_on())
    result["steps_recorder"] = _report(steps_recorder_on())
    result["mobility_center"] = _report(mobility_center_on())
    result["wer"] = _report(wer_on())
    return result
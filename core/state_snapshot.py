"""
core/state_snapshot.py
Снимок состояния «до первого запуска Lumen».

Хранит:
  • states — человекочитаемое описание (для быстрого взгляда)
  • raw    — сырые значения реестра с полными путями (для точного diff)
  • system — железо/винда на момент снимка

API:
  has_snapshot() / create_snapshot() / load_snapshot() / reset_snapshot()
  get_state(tweak_id)         → что было до Lumen (строка)
  get_current_state(tweak_id) → что сейчас (строка)
  get_before(tweak_id)        → сырое значение до Lumen
  get_after(tweak_id)         → сырое значение сейчас
  get_description(tweak_id)   → многострочный блок «Было / Сейчас / Где»
"""

import json
from pathlib import Path
from datetime import datetime

from . import config


SNAPSHOT_FILE = config.DATA_DIR / "before_first_launch.json"


# ============================================================
# РЕЕСТР ЦЕЛЕЙ ТВИКОВ
# Для каждого tweak_id — список (hive, path, name).
# hive: "HKLM" | "HKCU" | "HKCR" | "HKU"
# Если твик не через реестр (netsh/sc/bcdedit) — указываем ("CMD", "", "").
# ============================================================
TWEAK_TARGETS = {
    # ---------- game_booster ----------
    "startup_delay": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Serialize", "StartupDelayInMSec"),
    ],
    "gamebar": [
        ("HKCU", r"System\GameConfigStore", "GameDVR_Enabled"),
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled"),
    ],
    "notifications": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\PushNotifications", "ToastEnabled"),
    ],
    "animations": [
        ("HKCU", r"Control Panel\Desktop\WindowMetrics", "MinAnimate"),
    ],
    "power_plan": [("CMD", "powercfg /setactive ...", "")],
    "network_throttle": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile", "NetworkThrottlingIndex"),
    ],
    "gamemode": [
        ("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled"),
        # ⚠ AllowAutoGameMode пишет game_booster (строки 214, 222),
        # а в снимке его не было. Ключ был только в бэкапе, то есть
        # откат «по снимку» его не возвращал.
        ("HKCU", r"Software\Microsoft\GameBar", "AllowAutoGameMode"),
    ],
    "win32_priority": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\PriorityControl", "Win32PrioritySeparation"),
    ],
    "system_responsiveness": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile", "SystemResponsiveness"),
    ],
    "timer_resolution": [("CMD", "bcdedit /set disabledynamictick yes", "")],
    "msi_mode": [("CMD", "MSISupported per-PnP (GPU)", "")],
    "mpo": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows\Dwm", "OverlayTestMode"),
    ],
    "iopagelock": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management", "IoPageLockLimit"),
    ],
    "pagingexec": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management", "DisablePagingExecutive"),
    ],
    "largesyscache": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management", "LargeSystemCache"),
    ],

    # ---------- power_tweaks ----------
    "power_throttling": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling", "PowerThrottlingOff"),
    ],
    "dpc": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\kernel", "UnlimitDpcQueue"),
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\kernel", "DpcTimeout"),
    ],
    "mmcss": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Games", "Priority"),
    ],

    # ---------- input_tweaks ----------
    "mouse_accel": [
        ("HKCU", r"Control Panel\Mouse", "MouseSpeed"),
        ("HKCU", r"Control Panel\Mouse", "MouseThreshold1"),
        ("HKCU", r"Control Panel\Mouse", "MouseThreshold2"),
    ],
    "mouse_1to1": [
        ("HKCU", r"Control Panel\Mouse", "MouseSensitivity"),
    ],
    "keyboard_fast": [
        ("HKCU", r"Control Panel\Keyboard", "KeyboardDelay"),
        ("HKCU", r"Control Panel\Keyboard", "KeyboardSpeed"),
    ],
    "keyboard_buffer": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\Kbdclass\Parameters", "KeyboardDataQueueSize"),
    ],
    # ⚠ Добавлено. Снимок был без очереди мыши: она появилась
    # в проекте вместе с настройкой, а снимок состояния — нет.
    # Из-за этого «Откатить всё» не возвращал MouseDataQueueSize,
    # и настройка оставалась после отката.
    "mouse_buffer": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\mouclass\Parameters", "MouseDataQueueSize"),
    ],
    "accessibility": [
        ("HKCU", r"Control Panel\Accessibility\StickyKeys", "Flags"),
        ("HKCU", r"Control Panel\Accessibility\ToggleKeys", "Flags"),
    ],

    # ---------- gpu_tweaks ----------
    "shader_cache": [("CMD", "GPU Class: ShaderCacheSize", "")],
    "thread_priority": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\nvlddmkm\Parameters", "ThreadPriority"),
    ],
    "power_latency": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Power", "HighestPerformance"),
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Power", "EnablePreemption"),
    ],
    "hdcp_off": [("CMD", "GPU Class: RMHdcpKeyglobZero", "")],
    "scaling_off": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "Scaling"),
    ],

    # ---------- network_tweaks ----------
    "nagle_off": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters", "TCPNoDelay"),
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters", "TcpAckFrequency"),
    ],
    "bufferbloat_off": [("CMD", "netsh int tcp set global autotuninglevel=...", "")],
    "maxconn": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", "MaxConnectionsPerServer"),
    ],

    # ---------- privacy_tweaks ----------
    "diagtrack": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\DiagTrack", "Start"),
    ],
    "copilot": [
        ("HKCU", r"SOFTWARE\Policies\Microsoft\Windows\WindowsCopilot", "TurnOffWindowsCopilot"),
        ("HKCU", r"SOFTWARE\Policies\Microsoft\Windows\WindowsAI", "DisableAIDataAnalysis"),
    ],
    "location": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\location", "Value"),
    ],
    "ads": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "Enabled"),
    ],
    "content_delivery": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager", "SystemPaneSuggestionsEnabled"),
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager", "ContentDeliveryAllowed"),
    ],
    "handwriting": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\TabletPC", "PreventHandwritingDataSharing"),
    ],
    "feedback": [
        ("HKCU", r"Software\Microsoft\Siuf\Rules", "NumberOfSIUFInPeriod"),
    ],
    "activity": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\System", "PublishUserActivities"),
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\System", "UploadUserActivities"),
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\System", "EnableActivityFeed"),
    ],
    "setting_sync": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\SettingSync", "DisableSettingSync"),
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\SettingSync", "DisableSettingSyncUserOverride"),
    ],
    "steps_recorder": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\AppCompat", "DisableUAR"),
    ],
    "mobility_center": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Policies\MobilityCenter", "NoMobilityCenter"),
    ],
    "wer": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows\Windows Error Reporting", "Disabled"),
    ],

    # ---------- extra_tweaks ----------
    "bing_search": [
        ("HKCU", r"Software\Policies\Microsoft\Windows\Explorer", "DisableSearchBoxSuggestions"),
    ],
    "widgets": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Dsh", "AllowNewsAndInterests"),
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "TaskbarDa"),
    ],
    "onedrive_explorer": [
        ("HKCR", r"CLSID\{018D5C66-4533-4307-9B53-224DE2ED1FE6}", "System.IsPinnedToNameSpaceTree"),
    ],
    "menu_delay": [
        ("HKCU", r"Control Panel\Desktop", "MenuShowDelay"),
    ],
    "drag_full_windows": [
        ("HKCU", r"Control Panel\Desktop", "DragFullWindows"),
    ],
    "autorun": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\AutoplayHandlers", "DisableAutoplay"),
        ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer", "NoDriveTypeAutoRun"),
    ],
    "hibernate": [("CMD", "powercfg /h off", "")],
    "boot_timeout": [("CMD", "bcdedit /timeout 3", "")],
    "numlock": [
        ("HKU", r".DEFAULT\Control Panel\Keyboard", "InitialKeyboardIndicators"),
    ],
    "auto_reboot": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU", "NoAutoRebootWithLoggedOnUsers"),
    ],
    "tcp_chimney": [("CMD", "netsh int tcp set global chimney=...", "")],
    "ecn": [("CMD", "netsh int tcp set global ecncapability=...", "")],
    "tcp_timestamps": [("CMD", "netsh int tcp set global timestamps=...", "")],
    "rss": [("CMD", "netsh int tcp set global rss=...", "")],
    "rsc": [("CMD", "netsh int tcp set global rsc=...", "")],
    "llmnr": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows NT\DNSClient", "EnableMulticast"),
    ],
    "netbios": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\NetBT\Parameters", "NodeType"),
    ],
    # ⚠ smb1 ниже объявлялся ещё раз, уже с ключом реестра. В
    # словаре Python повторный ключ перезаписывает первый, то
    # есть CMD-запись (отключение через PowerShell) исчезала из
    # снимка целиком. Здесь оставлены обе части: команда и ключ.
    "smb1": [
        ("CMD", "Set-SmbServerConfiguration -EnableSMB1Protocol", ""),
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters", "SMB1"),
    ],
    "wpad": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Internet Settings\Wpad", "WpadOverride"),
    ],
    "teredo": [("CMD", "netsh interface teredo set state ...", "")],
    "ipv6": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters", "DisabledComponents"),
    ],
    "recall": [
        ("HKCU", r"Software\Policies\Microsoft\Windows\WindowsAI", "DisableAIDataAnalysis"),
    ],
    "camera_privacy": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\webcam", "Value"),
    ],
    "mic_privacy": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone", "Value"),
    ],
    "fullscreen_opt": [
        ("HKCU", r"System\GameConfigStore", "GameDVR_FSEBehaviorMode"),
        ("HKCU", r"System\GameConfigStore", "GameDVR_HonorUserFSEBehaviorMode"),
    ],
    "delivery_opt": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization", "DODownloadMode"),
    ],
    "gamebar_tips": [
        ("HKCU", r"Software\Microsoft\GameBar", "ShowStartupPanel"),
    ],
    "qos": [("CMD", "Disable-NetAdapterBinding ms_pacer", "")],
    "clipboard_sync": [
        ("HKCU", r"Software\Microsoft\Clipboard", "EnableClipboardHistory"),
    ],
    "nearby_sharing": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\CDP", "NearShareChannelUserAuthzPolicy"),
    ],
    "rome_sdk": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\CDP", "RomeSdkChannelUserAuthzPolicy"),
    ],
    # ---------- добавлено: ключи, которые пишет код, но которых
    # не было в снимке ----------
    #
    # ⚠ Зачем: снимок создаётся один раз при первом запуске и по
    # нему же restore_from_snapshot() возвращает систему. Ключ,
    # которого в снимке нет, при откате не восстанавливается —
    # «Откатить всё» покажет успех, а настройка останется.
    #
    # Проверено сравнением: код пишет 86 ключей с литеральными
    # путями, из них 29 отсутствовали здесь. Список взят из
    # поиска по _reg_set/_ps_reg_set во всех модулях core.
    "clipboard_cloud": [
        ("HKCU", r"Software\Microsoft\Clipboard", "CloudClipboardAutomaticUpload"),
    ],
    "gamebar_nexus": [
        ("HKCU", r"Software\Microsoft\GameBar", "UseNexusForGameBarEnabled"),
    ],
    "gamebar_dvr": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "GameDVR_Enabled"),
    ],
    "fse_dxgi": [
        ("HKCU", r"System\GameConfigStore", "GameDVR_DXGIHonorFSEWindowsCompatible"),
    ],
    "fse_flags": [
        ("HKCU", r"System\GameConfigStore", "GameDVR_EFSEFeatureFlags"),
    ],
    "taskbar_min": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "TaskbarMn"),
    ],
    "maxconn10": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Internet Settings", "MaxConnectionsPer1_0Server"),
    ],
    "tipc": [
        ("HKCU", r"Software\Microsoft\Input\TIPC", "Enabled"),
    ],
    "tailored_diag": [
        ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Privacy", "TailoredExperiencesWithDiagnosticDataEnabled"),
    ],
    "ceip": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\SqmClient\Windows", "CEIPEnable"),
    ],
    "handwriting_errors": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\HandwritingErrorReports", "PreventHandwritingErrorReports"),
    ],
    "disable_location": [
        ("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\LocationAndSensors", "DisableLocation"),
    ],
    "flipnovsync": [
        ("HKLM", r"SOFTWARE\Microsoft\Direct3D", "FlipNoVsync"),
        ("HKLM", r"SOFTWARE\WOW6432Node\Microsoft\Direct3D", "FlipNoVsync"),
    ],
    "unload_dll": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer", "AlwaysUnloadDll"),
    ],
    "overlay_minfps": [
        ("HKLM", r"SOFTWARE\Microsoft\Windows\Dwm", "OverlayMinFPS"),
    ],
    "svchost_split": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control", "SvcHostSplitThresholdInKB"),
    ],
    "waittokill": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control", "WaitToKillServiceTimeout"),
    ],
    "crash_dumps": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\CrashControl", "AutoReboot"),
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\CrashControl", "CrashDumpEnabled"),
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\CrashControl", "DumpFile"),
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\CrashControl", "LogEvent"),
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\CrashControl", "MinidumpDir"),
    ],
    "prefetch": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters", "EnablePrefetcher"),
        ("HKLM", r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters", "EnableSuperfetch"),
    ],
    "lanman_max": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters", "Size"),
    ],
    "wsearch": [
        ("HKLM", r"SYSTEM\CurrentControlSet\Services\WSearch", "Start"),
    ],
}


# ============================================================
# ХЕЛПЕРЫ ЧТЕНИЯ РЕЕСТРА
# ============================================================
def _hive_open(hive_str: str):
    import winreg
    return {
        "HKLM": winreg.HKEY_LOCAL_MACHINE,
        "HKCU": winreg.HKEY_CURRENT_USER,
        "HKCR": winreg.HKEY_CLASSES_ROOT,
        "HKU":  winreg.HKEY_USERS,
    }.get(hive_str)


_REG_TYPE_NAMES = None


def _type_name(kind: int) -> str:
    """Имя типа значения в реестре."""
    global _REG_TYPE_NAMES
    if _REG_TYPE_NAMES is None:
        try:
            import winreg
            _REG_TYPE_NAMES = {
                winreg.REG_SZ: "String",
                winreg.REG_EXPAND_SZ: "ExpandString",
                winreg.REG_BINARY: "Binary",
                winreg.REG_DWORD: "DWord",
                winreg.REG_MULTI_SZ: "MultiString",
                winreg.REG_QWORD: "QWord",
                winreg.REG_NONE: "None",
            }
        except ImportError:
            _REG_TYPE_NAMES = {}
    return _REG_TYPE_NAMES.get(kind, str(kind))


def _reg_read_typed(hive_str: str, path: str, name: str):
    """Возвращает (значение, имя_типа)."""
    try:
        import winreg
        hive = _hive_open(hive_str)
        if hive is None:
            return None, None
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            value, kind = winreg.QueryValueEx(k, name)
            return value, _type_name(kind)
    except Exception:
        return None, None


def _reg_read(hive_str: str, path: str, name: str):
    value, _ = _reg_read_typed(hive_str, path, name)
    return value


def _format_value(value) -> str:
    if value is None:
        return "не задано"
    if isinstance(value, int):
        # Удобно и для маленьких, и для больших значений
        if 0 <= value <= 0xFF:
            return f"{value} (0x{value:02x})"
        return f"{value} (0x{value:x})"
    if isinstance(value, bytes):
        return f"binary ({len(value)} байт)"
    return str(value)


# ============================================================
# ЧТЕНИЕ RAW-ЗНАЧЕНИЙ
# ============================================================
def _read_raw_for_tweak(tweak_id: str) -> dict:
    """Возвращает {полный_путь: значение} для всех целей твика."""
    targets = TWEAK_TARGETS.get(tweak_id)
    if not targets:
        return {}

    result = {}
    for hive_str, path, name in targets:
        if hive_str == "CMD":
            # Командные твики не читаем — они и так отображаются через
            # get_state/get_current_state
            continue
        full = f"{hive_str}\\{path}\\{name}"
        value, kind = _reg_read_typed(hive_str, path, name)
        result[full] = value
        # ⚠ Раньше тип в снимоке сохранялся
        # как число, а теперь JSON тип не хранит.
        # Потому при восстановлении тип восстанавливался по умолчанию.
        if kind is not None:
            result[full + "#type"] = kind
    return result


# ============================================================
# СНИМОК
# ============================================================
def has_snapshot() -> bool:
    return SNAPSHOT_FILE.exists()


def create_snapshot() -> bool:
    if has_snapshot():
        # ⚠ Отпечаток чужой машины — снимок не наш. Раньше здесь
        # стояло просто «файл есть, значит не трогать», и папка
        # данных из чужой установки (или из собранного релиза)
        # становилась обещанием откатить чужую систему.
        try:
            existing = json.loads(SNAPSHOT_FILE.read_text(
                encoding="utf-8"))
            theirs = existing.get("machine_id", "")
            ours = machine_id()
            if theirs and ours and theirs != ours:
                aside = SNAPSHOT_FILE.with_suffix(".foreign.json")
                try:
                    SNAPSHOT_FILE.replace(aside)
                    print(f"[snapshot] снимок с другой машины, "
                          f"убран в {aside.name}; будет сделан свой")
                except Exception:
                    pass
            else:
                return False
        except Exception:
            return False

    try:
        snapshot = _collect_snapshot()
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_FILE.write_text(
            json.dumps(snapshot, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        print(f"[snapshot] Создан: {SNAPSHOT_FILE}")
        return True
    except Exception as e:
        print(f"[snapshot] Ошибка: {e}")
        return False


def load_snapshot() -> dict:
    if not has_snapshot():
        return {}
    try:
        return json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


# ============================================================
# ВОССТАНОВЛЕНИЕ ИЗ СНИМКА
# ============================================================
def restore_from_snapshot(verbose: bool = False) -> dict:
    """
    Вернуть систему к состоянию ДО первого запуска Lumen.

    ⚠ Этой функции не было в проекте, хотя снимок создавался при
    каждом первом запуске (launcher.py:251). То есть снимок был
    чисто декларативным: записать да, восстановить нечем.
    reg.restore_values() существовал и тоже не вызывался.

    Что восстанавливается:
      • значение было      -> ставится обратно
      • значения не было   -> значение УДАЛЯЕТСЯ (вернуть «не было»)
      • твики типа CMD     -> пропускаются, их состояние в
                              снимке не хранится

    ⚠ Значения, помеченные как "<binary N>", восстановить нельзя:
    тип потерян при сохранении в JSON. Их пропускаем и честно
    перечисляем в отчёте.

    Возвращает {ok: int, failed: int, skipped: [строки]}.
    """
    snapshot = load_snapshot()
    raw = snapshot.get("raw") or {}

    if not raw:
        return {
            "ok": 0, "failed": 0,
            "skipped": ["Снимок не содержит исходных значений. "
                        "Он создан старой версией программы — "
                        "восстановить по нему нечего."],
        }

    ok = failed = 0
    skipped = []

    for tweak_id, values in raw.items():
        # ⚠ Раньше здесь тип восстанавливаемого значения не
        # использовался: по умолчанию int -> DWord, всё остальное ->
        # String. То есть ExpandString и MultiString молча
        # превращались в другой тип, а это может изменить смысл
        # параметра (например, %SystemRoot% перестаёт
        # разворачиваться). Тип теперь лежит рядом со значением
        # под ключом «путь#type» и передаётся в _reg_write.
        types = {}
        for k, v in values.items():
            if k.endswith("#type"):
                types[k[:-5]] = v

        for full, value in values.items():
            if full.endswith("#type"):
                continue
            # разбираем "HKLM\SYSTEM\...\Value"
            parts = full.split("\\", 1)
            if len(parts) != 2:
                skipped.append(f"{full}: не разобрать путь")
                continue
            hive_str, rest = parts
            path, _, name = rest.rpartition("\\")

            # двоичные значения тип потерян — пропускаем честно
            if isinstance(value, str) and value.startswith("<binary"):
                skipped.append(f"{full}: бинарное значение, "
                               f"восстановить нельзя")
                continue

            try:
                if value is None:
                    done = _reg_delete(hive_str, path, name)
                else:
                    done = _reg_write(hive_str, path, name, value,
                                      types.get(full))
                if done:
                    ok += 1
                    if verbose:
                        print(f"[restore] {full} = {value!r}")
                else:
                    failed += 1
                    skipped.append(f"{full}: Windows не дала записать "
                                   f"(нужны права администратора)")
            except Exception as e:
                failed += 1
                skipped.append(f"{full}: {e}")

    return {"ok": ok, "failed": failed, "skipped": skipped}


def _hive_open(hive_str: str):
    import winreg
    table = {"HKLM": winreg.HKEY_LOCAL_MACHINE,
             "HKCU": winreg.HKEY_CURRENT_USER,
             "HKCR": winreg.HKEY_CLASSES_ROOT}
    return table.get(hive_str.upper())


def _reg_write(hive_str: str, path: str, name: str, value,
               kind_name: str = None) -> bool:
    """
    ⚠ kind_name добавлен, потому что раньше тип значения
    определялся по типу Python-объекта, а он терялся при записи
    снимка в JSON:

        int      -> DWord        (правильно)
        str      -> String       (почти правильно)
        str, бывший ExpandString -> String  (НЕПРАВИЛЬНО)
        список   -> String       (совсем не то)

    ExpandString и MultiString после восстановления становились
    обычной строкой, то есть параметр менял смысл. Теперь тип
    берётся из снимка, а если его там нет — как раньше.
    """
    import winreg
    hive = _hive_open(hive_str)
    if hive is None:
        return False

    KINDS = {
        "String": winreg.REG_SZ,
        "ExpandString": winreg.REG_EXPAND_SZ,
        "Binary": winreg.REG_BINARY,
        "DWord": winreg.REG_DWORD,
        "MultiString": winreg.REG_MULTI_SZ,
        "QWord": winreg.REG_QWORD,
    }

    try:
        kind = KINDS.get(kind_name)
        if kind is not None:
            if kind == winreg.REG_MULTI_SZ and not isinstance(value, list):
                value = [str(value)]
            elif kind in (winreg.REG_DWORD, winreg.REG_QWORD):
                value = int(value)
            else:
                value = str(value)
        elif isinstance(value, bytes):
            kind = winreg.REG_BINARY
        elif isinstance(value, (list, tuple)):
            kind = winreg.REG_MULTI_SZ
            value = [str(x) for x in value]
        elif isinstance(value, int):
            kind = winreg.REG_DWORD
        else:
            kind = winreg.REG_SZ
            value = str(value)

        with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_WRITE) as k:
            winreg.SetValueEx(k, name, 0, kind, value)
        return True
    except (OSError, ValueError, TypeError):
        return False


def _reg_delete(hive_str: str, path: str, name: str) -> bool:
    import winreg
    hive = _hive_open(hive_str)
    if hive is None:
        return False
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_WRITE) as k:
            winreg.DeleteValue(k, name)
        return True
    except FileNotFoundError:
        # значения и не было — это и есть нужное состояние
        return True
    except OSError:
        return False


def reset_snapshot() -> bool:
    try:
        if SNAPSHOT_FILE.exists():
            old = SNAPSHOT_FILE.with_suffix(".old.json")
            SNAPSHOT_FILE.rename(old)
        return True
    except Exception:
        return False


# ============================================================
# ПУБЛИЧНОЕ API ДЛЯ UI
# ============================================================
def get_state(tweak_id: str) -> str:
    """Человекочитаемое состояние ИЗ СНИМКА."""
    snapshot = load_snapshot()
    return snapshot.get("states", {}).get(tweak_id, "—")


def get_current_state(tweak_id: str) -> str:
    """
    Человекочитаемое состояние СЕЙЧАС.

    ⚠ Раньше здесь возвращалось «—» для всех, кого нет в
    TWEAK_TARGETS, — это 27 из 96 настроек. Такое значение не
    даёт отличить «состояние неизвестно» от «настройка выключена»,
    и подсчёт применённого после нажатия кнопки всегда показывал
    провал. Теперь при отсутствии точного пути состояние читается
    из модуля твика.
    """
    try:
        state = _read_tweak_state(tweak_id)
        if state and state != "—":
            return state
    except Exception as e:
        print(f"[snapshot] current {tweak_id}: {e}")

    return _read_via_module(tweak_id)


def get_before(tweak_id: str) -> dict:
    """
    Сырые значения реестра ДО первого запуска Lumen.
    Если снимок старый (без raw) — возвращаем пустой dict.
    """
    snapshot = load_snapshot()
    return snapshot.get("raw", {}).get(tweak_id, {})


def get_after(tweak_id: str) -> dict:
    """Сырые значения реестра СЕЙЧАС."""
    return _read_raw_for_tweak(tweak_id)


def get_description(tweak_id: str) -> str:
    """
    Готовый текстовый блок «Было / Сейчас / Где» для тултипа.
    Пустая строка — нечего показывать.
    """
    before = get_before(tweak_id)
    after = get_after(tweak_id)

    targets = TWEAK_TARGETS.get(tweak_id, [])
    if not targets:
        return ""

    # Командный твик — показываем только команду и человекочитаемое
    if targets and targets[0][0] == "CMD":
        label = targets[0][1]
        b = get_state(tweak_id)
        c = get_current_state(tweak_id)
        return (
            f"Команда: {label}\n"
            f"Было: {b}\n"
            f"Сейчас: {c}"
        )

    lines = []
    for full_path, before_val in before.items():
        after_val = after.get(full_path)
        b = _format_value(before_val)
        a = _format_value(after_val)
        short = full_path.split("\\")[-1]
        marker = "" if b == a else "  ←  изменено"
        lines.append(f"{short}: {b}  →  {a}{marker}")

    if not lines:
        return ""

    # Указываем базовый путь (без последнего компонента)
    sample = next(iter(before.keys()))
    base = sample.rsplit("\\", 1)[0]

    return "Где: " + base + "\n" + "\n".join(lines)


# ============================================================
# ЧЕЛОВЕКОЧИТАЕМОЕ СОСТОЯНИЕ (для тултипа — короткая строка)
# ============================================================
def _read_tweak_state(tweak_id: str) -> str:
    # -------- VALUE --------
    if tweak_id == "win32_priority":
        v = _reg_read("HKLM", r"SYSTEM\CurrentControlSet\Control\PriorityControl",
                      "Win32PrioritySeparation")
        return _format_value(v) if v is not None else "2 (0x02)"

    if tweak_id == "system_responsiveness":
        v = _reg_read("HKLM",
                      r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                      "SystemResponsiveness")
        return _format_value(v) if v is not None else "20 (0x14)"

    if tweak_id == "network_throttle":
        v = _reg_read("HKLM",
                      r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
                      "NetworkThrottlingIndex")
        if v is None:
            return "10 (0x0a)"
        if v == 0xFFFFFFFF:
            return "отключено (0xffffffff)"
        return _format_value(v)

    if tweak_id == "power_plan":
        try:
            from . import power_tweaks as pt
            plan = pt.power_plan_get()
            if plan == "ultimate":
                return "Максимальная производительность"
            if plan == "high":
                return "Высокая производительность"
            if plan == "balanced":
                return "Сбалансированная"
            return "другая"
        except Exception:
            return "—"

    if tweak_id == "timer_resolution":
        try:
            from . import game_booster as gb
            return "включено (HPET off)" if gb.timer_get() else "отключено (HPET on)"
        except Exception:
            return "—"

    if tweak_id == "msi_mode":
        try:
            from . import game_booster as gb
            return "MSISupported=1" if gb.msi_get() else "MSISupported=0"
        except Exception:
            return "—"

    # -------- TOGGLE --------
    return _read_toggle_state(tweak_id)


def _read_toggle_state(tweak_id: str) -> str:
    checks = []

    try:
        from . import game_booster as gb
        checks += [
            ("gamebar", gb.gamebar_get),
            ("notifications", gb.notif_get),
            ("animations", gb.anim_get),
            ("startup_delay", gb.startupdelay_get),
            ("gamemode", gb.gamemode_get),
            ("mpo", gb.mpo_get),
        ]
    except Exception:
        pass

    try:
        from . import power_tweaks as pt
        checks += [
            ("power_throttling", pt.power_throttling_get),
            ("dpc", pt.dpc_get),
            ("mmcss", pt.mmcss_get),
        ]
    except Exception:
        pass

    try:
        from . import network_tweaks as nt
        checks += [
            ("nagle_off", nt.nagle_get),
            ("bufferbloat_off", nt.bufferbloat_get),
            ("maxconn", nt.maxconn_get),
        ]
    except Exception:
        pass

    try:
        from . import privacy_tweaks as pt
        checks += [
            ("diagtrack", pt.diagtrack_get),
            ("copilot", pt.copilot_get),
            ("location", pt.location_get),
            ("ads", pt.ads_get),
            ("content_delivery", pt.content_delivery_get),
            ("handwriting", pt.handwriting_get),
            ("feedback", pt.feedback_get),
            ("activity", pt.activity_get),
            ("wer", pt.wer_get),
        ]
    except Exception:
        pass

    try:
        from . import disk_tweaks as dt
        checks += [
            ("prefetch", dt.prefetch_get),
            ("superfetch", dt.superfetch_get),
            ("wsearch", dt.wsearch_get),
            ("svchost", dt.svchost_get),
            ("unload_dll", dt.unload_dll_get),
            ("crash_dump", dt.crash_dump_get),
            ("lanman", dt.lanman_get),
        ]
    except Exception:
        pass

    try:
        from . import service_tweaks as st
        checks += [
            ("hyperv", st.hyperv_get),
            ("telemetry", st.telemetry_get),
            ("junk", st.junk_get),
        ]
    except Exception:
        pass

    try:
        from . import gpu_tweaks as gt
        checks += [
            ("shader_cache", gt.shader_cache_get),
            ("thread_priority", gt.thread_priority_get),
            ("power_latency", gt.power_latency_get),
            ("hdcp_off", gt.hdcp_get),
            ("scaling_off", gt.scaling_get),
        ]
    except Exception:
        pass

    try:
        from . import directx_tweaks as dt
        checks += [
            ("d3d_mt", dt.d3d_mt_get),
            ("dxgkrnl", dt.dxgkrnl_get),
            ("vsync_off", dt.vsync_get),
            ("hwaccel", dt.hwaccel_get),
        ]
    except Exception:
        pass

    try:
        from . import input_tweaks as it
        checks += [
            ("keyboard_fast", it.keyboard_fast_get),
            ("keyboard_buffer", it.keyboard_buffer_get),
            ("mouse_buffer", it.mouse_buffer_get),
            ("accessibility", it.accessibility_get),
        ]
    except Exception:
        pass

    for tid, fn in checks:
        if tid == tweak_id:
            try:
                return "включено" if fn() else "отключено"
            except Exception:
                return "—"

    return "—"


# ============================================================
# СБОР СНИМКА
# ============================================================
def _read_via_module(tweak_id: str) -> str:
    """
    Запасной путь: спрашиваем состояние у самого модуля твика.

    ⚠ Зачем. У 96 настроек 27 не описаны в TWEAK_TARGETS, но у
    них есть функция <id>_get() в своём модуле — например
    service_tweaks.telemetry_get(). Раньше get_current_state для
    них возвращала «—», то есть прочитать состояние было нельзя.

    Это ломало две вещи: переключатель на вкладке твиков не мог
    показать, включено ли что-то, и подсчёт применённого при
    сравнении «до/после» выглядел как изменение, хотя настройка
    просто не читалась.

    Теперь сначала пробуем точное чтение из реестра, а если его
    нет — берём значение из модуля.
    """
    try:
        from . import master
        mod = master.TWEAK_MODULE_MAP.get(tweak_id)
        if mod is None:
            return "—"
        fn = getattr(mod, tweak_id + "_get", None)
        if fn is None:
            return "—"
        val = fn()
    except Exception as e:
        print(f"[snapshot] module read {tweak_id}: {e}")
        return "—"

    if val is None:
        return "—"
    if isinstance(val, bool):
        return "включено" if val else "отключено"
    if isinstance(val, (int, float)):
        return _format_value(val)
    return str(val)


def machine_id() -> str:
    """
    Отпечаток машины. MachineGuid из реестра.

    ⚠ Зачем. Снимок «до первого запуска» — это обещание вернуть
    систему в то состояние, в каком она была. Обещание верное
    только для той машины, где снимок сделан.

    Раньше create_snapshot() просто проверяла «файл есть — значит
    не трогать». И это молча ломалось, если снимок попадал на
    другую машину: человек распаковывает новую версию поверх
    старой, а рядом лежит папка данных от прошлой установки или
    вовсе от чужих рук. Тогда свой снимок не создаётся, и
    «откатить всё» возвращает состояние чужого компьютера.

    Это не теория: папка данных собранного релиза содержала
    снимок с 61 типом запуска служб с машины разработчика.

    Пустая строка — MachineGuid не прочитан. Тогда файл
    считается своим (см. create_snapshot): у снимков, сделанных
    до этого изменения, отпечатка нет, и молча выбрасывать
    собственную точку отката нельзя.
    """
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Cryptography") as k:
            return str(winreg.QueryValueEx(k, "MachineGuid")[0])
    except Exception:
        return ""


def _collect_snapshot() -> dict:
    snapshot = {
        "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "machine_id": machine_id(),
        "system": _get_system_info(),
        "states": {},
        "raw": {},
    }

    # Все id, которые есть в TWEAK_TARGETS
    for tid in TWEAK_TARGETS.keys():
        try:
            snapshot["states"][tid] = _read_tweak_state(tid)
        except Exception as e:
            print(f"[snapshot] state {tid}: {e}")
            snapshot["states"][tid] = "—"

        try:
            raw = _read_raw_for_tweak(tid)
            if raw:
                # Значения могут быть bytes — приводим к JSON-совместимому
                safe = {}
                for k, v in raw.items():
                    if isinstance(v, bytes):
                        safe[k] = f"<binary {len(v)}>"
                    else:
                        safe[k] = v
                snapshot["raw"][tid] = safe
        except Exception as e:
            print(f"[snapshot] raw {tid}: {e}")

    return snapshot


def _get_system_info() -> dict:
    try:
        from . import compat
        summary = compat.get_system_summary()
        return {
            "cpu": summary.get("cpu", "—"),
            "gpu": summary.get("gpu", "—"),
            "ram": summary.get("ram", "—"),
            "windows": summary.get("windows", "—"),
            "is_laptop": summary.get("is_laptop", False),
        }
    except Exception:
        return {}
"""
core/debloat.py — безопасный деблоат Windows для FREE-версии Lumen.

Устойчив к защищённым ключам: если конкретный ключ под ACL TrustedInstaller —
просто пропускаем его, остальные применяются.
"""

import winreg


HKCU = winreg.HKEY_CURRENT_USER
HKLM = winreg.HKEY_LOCAL_MACHINE


TWEAKS = [
    # --- Уведомления ---
    {"id": "debloat_toasts", "label": "Отключить toast-уведомления",
     "hive": HKCU, "path": r"SOFTWARE\Policies\Microsoft\Windows\PushNotifications",
     "name": "ToastEnabled", "on_val": 0, "off_val": 1},
    {"id": "debloat_lockscreen_toasts", "label": "Убрать уведомления на lock screen",
     "hive": HKLM, "path": r"SOFTWARE\Policies\Microsoft\Windows\PushNotifications",
     "name": "NoToastApplicationNotificationOnLockscreen", "on_val": 1, "off_val": None},
    {"id": "debloat_cloud_toasts", "label": "Отключить облачные toast-уведомления",
     "hive": HKLM, "path": r"SOFTWARE\Policies\Microsoft\Windows\PushNotifications",
     "name": "NoCloudApplicationNotification", "on_val": 1, "off_val": None},
    {"id": "debloat_badge_lockscreen", "label": "Убрать бейджи на lock screen",
     "hive": HKLM, "path": r"SOFTWARE\Policies\Microsoft\Windows\PushNotifications",
     "name": "NoLockScreenApplicationBadge", "on_val": 1, "off_val": None},

    # --- Windows Spotlight ---
    {"id": "debloat_spotlight_lock", "label": "Убрать Spotlight на локскрине",
     "hive": HKLM, "path": r"SOFTWARE\Policies\Microsoft\Windows\CloudContent",
     "name": "DisableWindowsSpotlightOnLockScreen", "on_val": 1, "off_val": None},
    {"id": "debloat_spotlight_settings", "label": "Убрать Spotlight в Параметрах",
     "hive": HKLM, "path": r"SOFTWARE\Policies\Microsoft\Windows\CloudContent",
     "name": "DisableWindowsSpotlightInSettings", "on_val": 1, "off_val": None},
    {"id": "debloat_spotlight_search", "label": "Убрать Spotlight в поиске",
     "hive": HKLM, "path": r"SOFTWARE\Policies\Microsoft\Windows\CloudContent",
     "name": "DisableWindowsSpotlightInSearch", "on_val": 1, "off_val": None},

    # --- Content Delivery ---
    {"id": "debloat_start_tips", "label": "Убрать советы в меню Пуск",
     "hive": HKCU, "path": r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "name": "SubscribedContent-280810Enabled", "on_val": 0, "off_val": 1},
    {"id": "debloat_subscribed_338380", "label": "Убрать подсказки (338380)",
     "hive": HKCU, "path": r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "name": "SubscribedContent-338380Enabled", "on_val": 0, "off_val": None},
    {"id": "debloat_subscribed_310091", "label": "Убрать подсказки (310091)",
     "hive": HKCU, "path": r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "name": "SubscribedContent-310091Enabled", "on_val": 0, "off_val": None},
    {"id": "debloat_third_party_suggestions", "label": "Убрать предложения сторонних приложений",
     "hive": HKCU, "path": r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "name": "ThirdPartySuggestionsEnabled", "on_val": 0, "off_val": None},
    {"id": "debloat_spotlight_tips", "label": "Отключить Spotlight-подсказки",
     "hive": HKCU, "path": r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
     "name": "SubscribedContentEnabled", "on_val": 0, "off_val": None},

    # --- Store ---
    {"id": "debloat_store_autoplay", "label": "Убрать автовоспроизведение в Store",
     "hive": HKCU, "path": r"Software\Microsoft\Windows\CurrentVersion\Store",
     "name": "AutoPlayVideo", "on_val": 0, "off_val": 1},
    {"id": "debloat_store_push", "label": "Отключить push-уведомления Store",
     "hive": HKLM, "path": r"SOFTWARE\Policies\Microsoft\WindowsStore",
     "name": "DisablePushNotifications", "on_val": 1, "off_val": None},

    # --- Панель задач / Проводник ---
    {"id": "debloat_news_feed", "label": "Убрать новости с панели задач",
     "hive": HKCU, "path": r"Software\Microsoft\Windows\CurrentVersion\Feeds",
     "name": "ShellFeedsTaskbarViewMode", "on_val": 2, "off_val": 0},
    {"id": "debloat_balloon_tips", "label": "Отключить balloon-подсказки",
     "hive": HKCU, "path": r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "name": "EnableBalloonTips", "on_val": 0, "off_val": 1},
    {"id": "debloat_start_account_notif", "label": "Убрать уведомления аккаунта в Пуске",
     "hive": HKCU, "path": r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
     "name": "Start_AccountNotifications", "on_val": 0, "off_val": 1},
    {"id": "debloat_suggested_actions", "label": "Отключить предлагаемые действия",
     "hive": HKCU, "path": r"Software\Microsoft\Windows\CurrentVersion\SmartActionPlatform\SmartClipboard",
     "name": "Disabled", "on_val": 1, "off_val": None},
]


def _read(hive, path, name):
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            v, _ = winreg.QueryValueEx(k, name)
            return v
    except (FileNotFoundError, PermissionError, OSError):
        return None


def _write(hive, path, name, value):
    """Возвращает True/False, не падает."""
    try:
        with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(value))
        return True
    except PermissionError:
        return False
    except OSError:
        return False


def _delete(hive, path, name):
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
        return True
    except (FileNotFoundError, PermissionError, OSError):
        return True  # нет ключа — считаем «успешно»


def _is_on(t):
    return _read(t["hive"], t["path"], t["name"]) == t["on_val"]


def _apply_one(t) -> bool:
    return _write(t["hive"], t["path"], t["name"], t["on_val"])


def _revert_one(t) -> bool:
    off = t.get("off_val")
    if off is None:
        return _delete(t["hive"], t["path"], t["name"])
    return _write(t["hive"], t["path"], t["name"], off)


def apply_all() -> dict:
    """Возвращает {"ok": [...], "failed": [...]}."""
    ok, failed = [], []
    for t in TWEAKS:
        if _apply_one(t):
            ok.append(t["id"])
        else:
            failed.append(t["id"])
    return {"ok": ok, "failed": failed}


def revert_all() -> dict:
    ok, failed = [], []
    for t in TWEAKS:
        if _revert_one(t):
            ok.append(t["id"])
        else:
            failed.append(t["id"])
    return {"ok": ok, "failed": failed}


def get_all_status():
    return {t["id"]: _is_on(t) for t in TWEAKS}
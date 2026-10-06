r"""
core/edge_tweaks.py — твики Microsoft Edge через Policies.
Устойчив к защищённым ключам.
"""

import winreg


HKLM = winreg.HKEY_LOCAL_MACHINE
_EDGE = r"SOFTWARE\Policies\Microsoft\Edge"


TWEAKS = [
    {"id": "edge_sidebar_off", "label": "Отключить боковую панель Edge",
     "hive": HKLM, "path": _EDGE, "name": "HubsSidebarEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_copilot_sidebar_off", "label": "Убрать Copilot из Edge",
     "hive": HKLM, "path": _EDGE, "name": "CopilotCDPPageContext", "on_val": 0, "off_val": None},
    {"id": "edge_copilot_page_off", "label": "Запретить Copilot читать страницы",
     "hive": HKLM, "path": _EDGE, "name": "CopilotPageContext", "on_val": 0, "off_val": None},
    {"id": "edge_metrics_off", "label": "Отключить телеметрию Edge",
     "hive": HKLM, "path": _EDGE, "name": "DiagnosticData", "on_val": 0, "off_val": None},
    {"id": "edge_news_feed_off", "label": "Убрать новости на новой вкладке",
     "hive": HKLM, "path": _EDGE, "name": "NewTabPageContentEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_ntp_recommendations_off", "label": "Убрать рекомендации на новой вкладке",
     "hive": HKLM, "path": _EDGE, "name": "NewTabPageRecommendedContentEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_tab_preload_off", "label": "Отключить preload новой вкладки",
     "hive": HKLM, "path": _EDGE, "name": "PreloadNewTabPageEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_autoplay_off", "label": "Отключить автовоспроизведение в Edge",
     "hive": HKLM, "path": _EDGE, "name": "AutoplayAllowed", "on_val": 0, "off_val": None},
    {"id": "edge_shopping_assistant_off", "label": "Убрать Shopping Assistant",
     "hive": HKLM, "path": _EDGE, "name": "ShoppingAssistantEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_wallet_off", "label": "Отключить Edge Wallet",
     "hive": HKLM, "path": _EDGE, "name": "PaymentMethodQueryEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_collections_off", "label": "Отключить Collections",
     "hive": HKLM, "path": _EDGE, "name": "EdgeCollectionsEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_mini_menu_off", "label": "Убрать мини-меню Edge",
     "hive": HKLM, "path": _EDGE, "name": "MiniContextMenuEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_workspaces_off", "label": "Отключить Workspaces",
     "hive": HKLM, "path": _EDGE, "name": "EdgeWorkspacesEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_drop_off", "label": "Отключить Edge Drop",
     "hive": HKLM, "path": _EDGE, "name": "EdgeEDropEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_dns_prefetch_off", "label": "Отключить DNS prefetch в Edge",
     "hive": HKLM, "path": _EDGE, "name": "DNSPrefetchingEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_preconnect_off", "label": "Отключить speculative preconnect",
     "hive": HKLM, "path": _EDGE, "name": "SpeculativePreconnectEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_tracking_strict", "label": "Строгая защита от трекинга",
     "hive": HKLM, "path": _EDGE, "name": "TrackingPrevention", "on_val": 3, "off_val": 0},
    {"id": "edge_builtin_dns_off", "label": "Отключить встроенный DNS-клиент",
     "hive": HKLM, "path": _EDGE, "name": "BuiltInDnsClientEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_immersive_reader_off", "label": "Отключить грамматику Immersive Reader",
     "hive": HKLM, "path": _EDGE, "name": "ImmersiveReaderGrammarToolsEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_bar_off", "label": "Отключить Edge Bar",
     "hive": HKLM, "path": _EDGE, "name": "EdgeBarEnabled", "on_val": 0, "off_val": None},
    {"id": "edge_web_widget_off", "label": "Отключить Web Widget",
     "hive": HKLM, "path": _EDGE, "name": "WebWidgetAllowed", "on_val": 0, "off_val": None},
    {"id": "edge_insider_promo_off", "label": "Убрать рекламу Insider",
     "hive": HKLM, "path": _EDGE, "name": "MicrosoftEdgeInsiderPromotionEnabled", "on_val": 0, "off_val": None},
]


def _read(hive, path, name):
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as k:
            v, _ = winreg.QueryValueEx(k, name)
            return v
    except (FileNotFoundError, PermissionError, OSError):
        return None


def _write(hive, path, name, value) -> bool:
    try:
        with winreg.CreateKeyEx(hive, path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(value))
        return True
    except (PermissionError, OSError):
        return False


def _delete(hive, path, name) -> bool:
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
        return True
    except (FileNotFoundError, PermissionError, OSError):
        return True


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
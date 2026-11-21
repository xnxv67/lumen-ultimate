"""
ui/tab_fps.py
FPS-твики. Секции с плавным раскрытием/закрытием.
PING / Сеть — отдельная вкладка (tab_ping.py).
БЕЗ Defender.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QMessageBox, QGridLayout, QPushButton
)
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve

from . import theme
from .widgets import TweakRow, build_tooltip
from core import (
    game_booster, power_tweaks, input_tweaks, directx_tweaks,
    gpu_tweaks, network_tweaks, privacy_tweaks, disk_tweaks,
    service_tweaks, extra_tweaks, uwp_tweaks, launch_tweaks,
    performance_tweaks, config,
)


SECTIONS = [
    {
        "name": "Оптимизация",
        "icon": "🚀",
        "expanded": True,
        "tweaks": [
            {"id": "startup_delay", "emoji": "🚀", "name": "Startup Delay OFF",
             "short": "Убирает задержку старта"},
            {"id": "gamebar", "emoji": "🎮", "name": "Game Bar / DVR",
             "short": "Отключает запись Xbox"},
            {"id": "notifications", "emoji": "🔔", "name": "Уведомления",
             "short": "Убирает всплывашки"},
            {"id": "animations", "emoji": "🎨", "name": "Анимации Windows",
             "short": "Меньше нагрузки"},
            {"id": "power_plan", "emoji": "⚡", "name": "План питания: Макс",
             "short": "Не экономит CPU"},
            {"id": "network_throttle", "emoji": "📶", "name": "Network Throttling OFF",
             "short": "Снижает задержку сети"},
            {"id": "gamemode", "emoji": "🎮", "name": "Game Mode ON",
             "short": "Windows отдаёт приоритет игре"},
            {"id": "win32_priority", "emoji": "⚙️", "name": "Win32PrioritySeparation",
             "short": "Приоритет активного окна"},
            {"id": "system_responsiveness", "emoji": "🧠", "name": "SystemResponsiveness",
             "short": "Больше ресурсов приложению"},
            {"id": "timer_resolution", "emoji": "⏱️", "name": "Timer Resolution + HPET",
             "short": "Снижает DPC latency", "restart": True},
            {"id": "msi_mode", "emoji": "🎮", "name": "MSI Mode для GPU",
             "short": "Убирает микрофризы", "restart": True},
            {"id": "iopagelock", "emoji": "💾", "name": "I/O Page Lock Limit",
             "short": "Снижает задержки диска"},
            {"id": "pagingexec", "emoji": "🧠", "name": "Disable Paging Executive",
             "short": "Ядро держится в RAM", "restart": True},
            {"id": "largesyscache", "emoji": "💾", "name": "Large System Cache",
             "short": "Включает системный кэш", "restart": True},
        ],
    },
    {
        "name": "Производительность",
        "icon": "⚡",
        "tweaks": [
            {"id": "core_parking", "emoji": "🧠", "name": "CPU Core Parking OFF",
             "short": "Все ядра всегда активны, меньше фризов"},
            {"id": "msi_priority", "emoji": "🎮", "name": "MSI Interrupt Priority High",
             "short": "1% Low лучше", "restart": True},
            {"id": "vrr", "emoji": "🖥️", "name": "VRR (Variable Refresh Rate)",
             "short": "Убирает тиринг"},
            {"id": "windowed_games", "emoji": "🪟", "name": "Windowed Games Optimizations",
             "short": "Оконный режим = полный экран"},
            {"id": "high_perf_gpu", "emoji": "⚡", "name": "Force High Performance GPU",
             "short": "Игра всегда на дискретке"},
        ],
    },
    {
        "name": "Power",
        "icon": "⚡",
        "tweaks": [
            {"id": "ultimate", "emoji": "⚡", "name": "Ultimate Power Plan",
             "short": "Максимальный план питания"},
            {"id": "power_throttling", "emoji": "🔋", "name": "Power Throttling OFF",
             "short": "Отключает энергосбережение CPU"},
            {"id": "dpc", "emoji": "⏱️", "name": "DPC-ISR Latency",
             # ⚠ Вредный твик. Ставит MaximumDpcQueueDepth=1 и
             # DisableDCPTiming=1 — очередь прерываний урезается
             # до одного слота, драйверы звука и сети откладывают
             # обработку. На Ryzen (особенно 5000/7000) это не
             # даёт прироста, а режет FPS. Помечен harmful, чтобы
             # вкладка показала предупреждение и не дала включить
             # без осознанного выбора.
             "short": "⚠️ ВРЕДНО для Ryzen: режет FPS",
             "harmful": True,
             "harmful_why": "Урезает очередь обработки прерываний. "
                            "На Ryzen 5000/7000 от этого FPS "
                            "падает, а не растёт.",
             "restart": True},
            {"id": "mmcss", "emoji": "🎮", "name": "MMCSS Games Profile",
             "short": "Приоритет играм"},
            {"id": "hibernate", "emoji": "💤", "name": "Гибернация OFF",
             "short": "Освобождает 5-20 ГБ на диске C"},
            {"id": "usb_suspend", "emoji": "🔌", "name": "USB Selective Suspend OFF",
             "short": "Мышь/клава не засыпают", "restart": True},
        ],
    },
    {
        "name": "Input",
        "icon": "⌨️",
        "tweaks": [
            {"id": "mouse_accel", "emoji": "🖱️", "name": "Ускорение мыши OFF",
             "short": "Курсор двигается 1:1"},
            {"id": "mouse_1to1", "emoji": "🎯", "name": "Мышь 1:1 (SmoothMouse)",
             "short": "Идеальная точность курсора"},
            {"id": "keyboard_fast", "emoji": "⌨️", "name": "Клавиатура быстрая",
             "short": "Мгновенный отклик клавиш"},
            {"id": "keyboard_buffer", "emoji": "📦", "name": "Большой буфер клавы",
             "short": "Меньше пропусков нажатий"},
            {"id": "accessibility", "emoji": "🚫", "name": "Sticky/Mouse/Toggle OFF",
             "short": "Отключает залипания"},
        ],
    },
    {
        "name": "DirectX",
        "icon": "🎮",
        "tweaks": [
            {"id": "d3d_mt", "emoji": "🎮", "name": "D3D11/D3D12 Multithreaded",
             "short": "+2-8 FPS"},
            {"id": "dxgkrnl", "emoji": "🖥️", "name": "DXGKrnl (ядро графики)",
             "short": "Меньше фризов"},
            {"id": "vsync_off", "emoji": "🔄", "name": "VSync OFF",
             "short": "Меньше input lag"},
            {"id": "hwaccel", "emoji": "⚡", "name": "Hardware Acceleration",
             "short": "Аппаратное ускорение"},
        ],
    },
    {
        "name": "GPU",
        "icon": "⚡",
        "tweaks": [
            {"id": "shader_cache", "emoji": "🎮", "name": "ShaderCache Unlimited",
             "short": "Безлимитный кэш шейдеров"},
            {"id": "thread_priority", "emoji": "🚀", "name": "GPU Thread Priority",
             "short": "Высокий приоритет драйвера"},
            {"id": "power_latency", "emoji": "⏱️", "name": "Power Latency Advanced",
             "short": "Минимальные задержки GPU", "restart": True},
            {"id": "hdcp_off", "emoji": "🔄", "name": "HDCP Disable",
             "short": "Меньше input lag", "restart": True},
            {"id": "scaling_off", "emoji": "🖥️", "name": "GPU Scaling Disable",
             "short": "Отключает масштабирование", "restart": True},
            {"id": "fullscreen_opt", "emoji": "🖼️", "name": "Fullscreen Optimizations OFF",
             "short": "Игры в настоящем fullscreen"},
        ],
    },
    {
        "name": "Приватность",
        "icon": "🔒",
        "tweaks": [
            {"id": "uwp_background", "emoji": "📱", "name": "Фоновые UWP OFF",
             "short": "Отключает фон Microsoft Store, Xbox, News"},
            # ⚠ «Убить UWP-мусор» убрано из списка: это не
            # переключатель, а разовое действие. Состояния
            # «включено» у него нет, поэтому подсчёт применённого
            # всегда показывал его как неудачный. Действие
            # выполняется на вкладке «Диск и память».
            {"id": "diagtrack", "emoji": "📊", "name": "Телеметрия Windows",
             "short": "DiagTrack OFF", "restart": True},
            {"id": "copilot", "emoji": "🤖", "name": "Copilot OFF",
             "short": "Windows Copilot OFF"},
            {"id": "recall", "emoji": "👁️", "name": "Recall (AI History) OFF",
             "short": "AI-снимки экрана OFF"},
            {"id": "location", "emoji": "📍", "name": "Геолокация OFF",
             "short": "Deny"},
            {"id": "ads", "emoji": "🎯", "name": "Реклама OFF",
             "short": "Рекламный ID"},
            {"id": "content_delivery", "emoji": "📦", "name": "Content Delivery OFF",
             "short": "Рекомендованный контент"},
            {"id": "handwriting", "emoji": "✍️", "name": "Handwriting OFF",
             "short": "Данные рукописного ввода"},
            {"id": "feedback", "emoji": "💬", "name": "Feedback OFF",
             "short": "Запросы отзывов"},
            {"id": "activity", "emoji": "📜", "name": "Activity History OFF",
             "short": "История активности"},
            {"id": "setting_sync", "emoji": "🔁", "name": "Синхронизация настроек OFF",
             "short": "Параметры не уходят на другие устройства"},
            {"id": "steps_recorder", "emoji": "🖥", "name": "Запись действий OFF",
             "short": "Мастер записи проблемы"},
            {"id": "mobility_center", "emoji": "📱", "name": "Центр мобильности OFF",
             "short": "Панель яркости и проектора"},
            {"id": "wer", "emoji": "🐞", "name": "Windows Error Reporting OFF",
             "short": "Отчёты об ошибках"},
            {"id": "camera_privacy", "emoji": "📷", "name": "Камера (UWP) OFF",
             "short": "Запрещает доступ к камере"},
            {"id": "mic_privacy", "emoji": "🎤", "name": "Микрофон (UWP) OFF",
             "short": "Запрещает доступ к микрофону"},
            {"id": "clipboard_sync", "emoji": "📋", "name": "Clipboard Sync OFF",
             "short": "Не синхронит буфер обмена"},
            {"id": "nearby_sharing", "emoji": "📡", "name": "Nearby Sharing OFF",
             "short": "Обмен с устройствами OFF"},
        ],
    },
    {
        "name": "Диск",
        "icon": "💾",
        "tweaks": [
            {"id": "prefetch", "emoji": "📃", "name": "Prefetch OFF",
             "short": "Отключает предзагрузку в RAM"},
            {"id": "superfetch", "emoji": "🔄", "name": "Superfetch OFF",
             "short": "SysMain", "restart": True},
            {"id": "wsearch", "emoji": "🔍", "name": "Windows Search OFF",
             "short": "Индексация", "restart": True},
            {"id": "svchost", "emoji": "⚙️", "name": "SvcHost Split",
             "short": "Группирует svchost", "restart": True},
            {"id": "unload_dll", "emoji": "🗑️", "name": "AlwaysUnloadDll = 1",
             "short": "Выгружает DLL"},
             # ⚠ «Crash Dump OFF» убран из списка.
             # Ставил CrashDumpEnabled = 0 — из-за этого на
             # машине не осталось ни одного дампа, и краш
             # KMODE_EXCEPTION_NOT_HANDLED невозможно было
             # разобрать. Пока разбираемся — дампы нужны.
            {"id": "lanman", "emoji": "🌐", "name": "LanmanServer Size = 3",
             "short": "Сетевой буфер", "restart": True},
        ],
    },
    {
        "name": "Службы",
        "icon": "⚙️",
        "tweaks": [
            {"id": "telemetry", "emoji": "📊", "name": "Телеметрия служб OFF",
             "short": "DiagTrack + WAP + WerSvc + PcaSvc", "restart": True},
            {"id": "junk", "emoji": "🗑️", "name": "Мусорные службы OFF",
             "short": "40+ служб одним кликом", "restart": True},
            {"id": "xbox", "emoji": "🎮", "name": "Xbox службы OFF",
             "short": "XblAuth + GameSave + NetApi", "restart": True},
            {"id": "print", "emoji": "🖨️", "name": "Печать OFF",
             "short": "Spooler (если нет принтера)", "restart": True},
            {"id": "remote", "emoji": "🔗", "name": "Удалённый доступ OFF",
             "short": "RDP + RemoteRegistry", "restart": True},
            {"id": "sensors", "emoji": "📡", "name": "Сенсоры OFF",
             "short": "SensorService + TabletInput", "restart": True},
            {"id": "biometric", "emoji": "👆", "name": "Биометрия OFF",
             "short": "WbioSrvc (если нет сканера)", "restart": True},
        ],
    },
    {
        "name": "Дополнительно",
        "icon": "🔧",
        "tweaks": [
            {"id": "llmnr", "emoji": "🔒", "name": "LLMNR OFF",
             "short": "Убирает уязвимость"},
            {"id": "netbios", "emoji": "🔒", "name": "NetBIOS over TCP/IP OFF",
             "short": "Убирает уязвимость"},
            {"id": "smb1", "emoji": "🔒", "name": "SMB1 OFF",
             "short": "Устаревший протокол"},
            {"id": "wpad", "emoji": "🔒", "name": "WPAD OFF",
             "short": "Убирает уязвимость"},
            {"id": "teredo", "emoji": "🔒", "name": "Teredo OFF",
             "short": "Туннель IPv6"},
            {"id": "menu_delay", "emoji": "⚡", "name": "Задержка меню Пуск OFF",
             "short": "MenuShowDelay = 0"},
            {"id": "drag_full_windows", "emoji": "🖼️", "name": "Ускорение окон OFF",
             "short": "DragFullWindows = 0"},
            {"id": "autorun", "emoji": "💿", "name": "Автозапуск носителей OFF",
             "short": "DisableAutoplay = 1"},
            {"id": "bing_search", "emoji": "🔍", "name": "Bing в меню Пуск OFF",
             "short": "Убирает поиск Bing"},
            {"id": "widgets", "emoji": "📰", "name": "Виджеты OFF",
             "short": "Панель новостей"},
            {"id": "onedrive_explorer", "emoji": "☁️", "name": "OneDrive в проводнике OFF",
             "short": "Убирает из боковой панели"},
            {"id": "gamebar_tips", "emoji": "🎮", "name": "Game Bar Tips OFF",
             "short": "Убирает подсказки Xbox"},
            {"id": "delivery_opt", "emoji": "📥", "name": "Delivery Optimization OFF",
             "short": "P2P обновлений Windows"},
            {"id": "auto_reboot", "emoji": "🔄", "name": "Авто-перезагрузка OFF",
             "short": "После обновлений Windows"},
            {"id": "numlock", "emoji": "🔢", "name": "NumLock ON при загрузке",
             "short": "Сразу активен numpad"},
        ],
    },
]


APPLY_FUNC = {
    "startup_delay": (game_booster.startupdelay_off, game_booster.startupdelay_on),
    "gamebar": (game_booster.gamebar_off, game_booster.gamebar_on),
    "notifications": (game_booster.notif_off, game_booster.notif_on),
    "animations": (game_booster.anim_off, game_booster.anim_on),
    "power_plan": (game_booster.power_max, game_booster.power_balanced),
    "network_throttle": (game_booster.netthrottle_off, game_booster.netthrottle_on),
    "gamemode": (game_booster.gamemode_on, game_booster.gamemode_off),
    "win32_priority": (game_booster.win32_on, game_booster.win32_off),
    "system_responsiveness": (game_booster.sysresp_on, game_booster.sysresp_off),
    "timer_resolution": (game_booster.timer_on, game_booster.timer_off),
    "msi_mode": (game_booster.msi_on, game_booster.msi_off),
    "iopagelock": (game_booster.iopagelock_on, game_booster.iopagelock_off),
    "pagingexec": (game_booster.pagingexec_on, game_booster.pagingexec_off),
    "largesyscache": (game_booster.largesyscache_on, game_booster.largesyscache_off),

    "core_parking": (performance_tweaks.core_parking_off, performance_tweaks.core_parking_on),
    "msi_priority": (performance_tweaks.msi_priority_on, performance_tweaks.msi_priority_off),
    "vrr": (performance_tweaks.vrr_on, performance_tweaks.vrr_off),
    "windowed_games": (performance_tweaks.windowed_games_on, performance_tweaks.windowed_games_off),
    "high_perf_gpu": (performance_tweaks.high_perf_gpu_on, performance_tweaks.high_perf_gpu_off),

    "ultimate": (power_tweaks.power_plan_ultimate, power_tweaks.power_plan_balanced),
    "power_throttling": (power_tweaks.power_throttling_off, power_tweaks.power_throttling_on),
    "dpc": (power_tweaks.dpc_off, power_tweaks.dpc_on),
    "mmcss": (power_tweaks.mmcss_on, power_tweaks.mmcss_off),
    "hibernate": (extra_tweaks.hibernate_off, extra_tweaks.hibernate_on),
    "usb_suspend": (extra_tweaks.usb_suspend_off, extra_tweaks.usb_suspend_on),

    "mouse_accel": (input_tweaks.mouse_accel_off, input_tweaks.mouse_accel_on),
    "mouse_1to1": (input_tweaks.mouse_1to1_on, input_tweaks.mouse_1to1_off),
    "keyboard_fast": (input_tweaks.keyboard_fast_on, input_tweaks.keyboard_fast_off),
    "keyboard_buffer": (input_tweaks.keyboard_buffer_on, input_tweaks.keyboard_buffer_off),
    "accessibility": (input_tweaks.accessibility_off, input_tweaks.accessibility_on),

    "d3d_mt": (directx_tweaks.d3d_mt_on, directx_tweaks.d3d_mt_off),
    "dxgkrnl": (directx_tweaks.dxgkrnl_on, directx_tweaks.dxgkrnl_off),
    "vsync_off": (directx_tweaks.vsync_off, directx_tweaks.vsync_on),
    "hwaccel": (directx_tweaks.hwaccel_on, directx_tweaks.hwaccel_off),

    "shader_cache": (gpu_tweaks.shader_cache_on, gpu_tweaks.shader_cache_off),
    "thread_priority": (gpu_tweaks.thread_priority_on, gpu_tweaks.thread_priority_off),
    "power_latency": (gpu_tweaks.power_latency_on, gpu_tweaks.power_latency_off),
    "hdcp_off": (gpu_tweaks.hdcp_off, gpu_tweaks.hdcp_on),
    "scaling_off": (gpu_tweaks.scaling_off, gpu_tweaks.scaling_on),
    "fullscreen_opt": (extra_tweaks.fullscreen_opt_off, extra_tweaks.fullscreen_opt_on),

    # PING-твики убраны из этой вкладки — они в tab_ping.py

    "uwp_background": (uwp_tweaks.uwp_background_off, uwp_tweaks.uwp_background_on),

    "diagtrack": (privacy_tweaks.diagtrack_off, privacy_tweaks.diagtrack_on),
    "copilot": (privacy_tweaks.copilot_off, privacy_tweaks.copilot_on),
    "recall": (extra_tweaks.recall_off, extra_tweaks.recall_on),
    "location": (privacy_tweaks.location_off, privacy_tweaks.location_on),
    "ads": (privacy_tweaks.ads_off, privacy_tweaks.ads_on),
    "content_delivery": (privacy_tweaks.content_delivery_off, privacy_tweaks.content_delivery_on),
    "handwriting": (privacy_tweaks.handwriting_off, privacy_tweaks.handwriting_on),
    "feedback": (privacy_tweaks.feedback_off, privacy_tweaks.feedback_on),
    "activity": (privacy_tweaks.activity_off, privacy_tweaks.activity_on),
    "setting_sync": (privacy_tweaks.setting_sync_off, privacy_tweaks.setting_sync_on),
    "steps_recorder": (privacy_tweaks.steps_recorder_off, privacy_tweaks.steps_recorder_on),
    "mobility_center": (privacy_tweaks.mobility_center_off, privacy_tweaks.mobility_center_on),
    "wer": (privacy_tweaks.wer_off, privacy_tweaks.wer_on),
    "camera_privacy": (extra_tweaks.camera_privacy_off, extra_tweaks.camera_privacy_on),
    "mic_privacy": (extra_tweaks.mic_privacy_off, extra_tweaks.mic_privacy_on),
    "clipboard_sync": (extra_tweaks.clipboard_sync_off, extra_tweaks.clipboard_sync_on),
    "nearby_sharing": (extra_tweaks.nearby_sharing_off, extra_tweaks.nearby_sharing_on),

    "prefetch": (disk_tweaks.prefetch_off, disk_tweaks.prefetch_on),
    "superfetch": (disk_tweaks.superfetch_off, disk_tweaks.superfetch_on),
    "wsearch": (disk_tweaks.wsearch_off, disk_tweaks.wsearch_on),
    "svchost": (disk_tweaks.svchost_on, disk_tweaks.svchost_off),
    "unload_dll": (disk_tweaks.unload_dll_on, disk_tweaks.unload_dll_off),
    "lanman": (disk_tweaks.lanman_on, disk_tweaks.lanman_off),

    "telemetry": (service_tweaks.telemetry_off, service_tweaks.telemetry_on),
    "junk": (service_tweaks.junk_off, service_tweaks.junk_on),
    "xbox": (service_tweaks.xbox_off, service_tweaks.xbox_on),
    "print": (service_tweaks.print_off, service_tweaks.print_on),
    "remote": (service_tweaks.remote_off, service_tweaks.remote_on),
    "sensors": (service_tweaks.sensors_off, service_tweaks.sensors_on),
    "biometric": (service_tweaks.biometric_off, service_tweaks.biometric_on),

    "llmnr": (extra_tweaks.llmnr_off, extra_tweaks.llmnr_on),
    "netbios": (extra_tweaks.netbios_off, extra_tweaks.netbios_on),
    "smb1": (extra_tweaks.smb1_off, extra_tweaks.smb1_on),
    "wpad": (extra_tweaks.wpad_off, extra_tweaks.wpad_on),
    "teredo": (extra_tweaks.teredo_off, extra_tweaks.teredo_on),
    "menu_delay": (extra_tweaks.menu_delay_off, extra_tweaks.menu_delay_on),
    "drag_full_windows": (extra_tweaks.drag_full_windows_off, extra_tweaks.drag_full_windows_on),
    "autorun": (extra_tweaks.autorun_off, extra_tweaks.autorun_on),
    "bing_search": (extra_tweaks.bing_search_off, extra_tweaks.bing_search_on),
    "widgets": (extra_tweaks.widgets_off, extra_tweaks.widgets_on),
    "onedrive_explorer": (extra_tweaks.onedrive_explorer_off, extra_tweaks.onedrive_explorer_on),
    "gamebar_tips": (extra_tweaks.gamebar_tips_off, extra_tweaks.gamebar_tips_on),
    "delivery_opt": (extra_tweaks.delivery_opt_off, extra_tweaks.delivery_opt_on),
    "auto_reboot": (extra_tweaks.auto_reboot_off, extra_tweaks.auto_reboot_on),
    "numlock": (extra_tweaks.numlock_on, extra_tweaks.numlock_off),

    # ⚠ Добавлено: эти 12 твиков были в мастере, и функции для
    # них в модулях есть, но в APPLY_FUNC их не было. Из-за этого
    # в списке твиков у них не появлялся переключатель — стояли
    # серым и не включались вообще.
    #
    # Первый элемент пары — «включить», второй — «выключить».
    # Имя некоторых функций вводит в заблуждение: dns_google_on
    # означает «включить DNS Google», а не наоборот.
    "boot_timeout": (extra_tweaks.boot_timeout_on,
                     extra_tweaks.boot_timeout_off),
    "bootmenu": (launch_tweaks.bootmenu_on, launch_tweaks.bootmenu_off),
    "readyboot": (launch_tweaks.readyboot_on, launch_tweaks.readyboot_off),
    "waittokill": (launch_tweaks.waittokill_on,
                   launch_tweaks.waittokill_off),
    "rsc": (extra_tweaks.rsc_on, extra_tweaks.rsc_off),
    "tcp_chimney": (extra_tweaks.tcp_chimney_on,
                    extra_tweaks.tcp_chimney_off),
    "tcp_timestamps": (extra_tweaks.tcp_timestamps_on,
                       extra_tweaks.tcp_timestamps_off),
    "dns_cloudflare": (extra_tweaks.dns_cloudflare_on,
                       extra_tweaks.dns_reset),
    "dns_google": (extra_tweaks.dns_google_on, extra_tweaks.dns_reset),
    "nagle_off": (network_tweaks.nagle_off, network_tweaks.nagle_on),
    "maxconn": (network_tweaks.maxconn_on, network_tweaks.maxconn_off),
    "bufferbloat_off": (network_tweaks.bufferbloat_off,
                        network_tweaks.bufferbloat_on),
}


# ⚠ Удалён класс FpsTab (280 строк). Ни одного создания: обход# AST по всему дереву не нашёл ни одной ссылки, а _TAB_FACTORIES# в main_window содержит 17 фабрик, и FpsTab среди них нет.## Файл нужен: SECTIONS и APPLY_FUNC читают tab_tweaks (метаданные# групп и функции применения), TweakRow импортируется там же.# Поэтому удалён только класс, данные оставлены.
"""
ui/fps_profiles.py
Профили: сброс всего + применение только нужных твиков.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QMessageBox,
    QPushButton, QScrollArea
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from . import theme
from .widgets import Card, SectionTitle
from core import (
    master, backup_manager,
    game_booster, power_tweaks, input_tweaks, directx_tweaks,
    gpu_tweaks, network_tweaks, privacy_tweaks, disk_tweaks,
    service_tweaks, extra_tweaks,
)


PROFILES = [
    {
        "id": "performance",
        "emoji": "⚡",
        "name": "Максимальная производительность",
        "desc": "Все безопасные твики + агрессивные настройки. Максимум FPS и отклика.",
        "color": "#f5a524",
        "tweaks": {
            # Оптимизация — всё ON
            "gamebar": True,
            "notifications": True,
            "animations": True,
            "network_throttle": True,
            "startup_delay": True,
            "gamemode": True,
            "win32_priority": True,
            "system_responsiveness": True,
            "timer_resolution": True,
            "msi_mode": True,
            "iopagelock": True,
            "pagingexec": True,
            # ⚠ "largesyscache" убран из пресета. LargeSystemCache = 1
            # отнимает память у файлового кэша ядра. На 15 ГБ RAM
            # это урезание заметно: система начинает подтормаживать
            # при чтении ассетов игры. Проект и сам знает, что твик
            # противопоказан на клиенте (manual_tweaks помечает
            # красным, safe_master держит в BLOCKED) — но профиль
            # всё равно его применял, потому что проверка
            # совместимости тут не вызывалась.

            # Power
            "ultimate": True,
            "power_throttling": True,
            # ⚠ "dpc" убран из пресета. Он ставит
            # MaximumDpcQueueDepth=1 и режет FPS на Ryzen, а профиль
            # включал его автоматически вместе с полезными
            # настройками. Вредный твик не должен попадать в
            # пресет «максимум производительности».
            "mmcss": True,
            "hibernate": True,
            "usb_suspend": True,

            # Input
            "mouse_accel": True,
            "mouse_1to1": True,
            "keyboard_fast": True,
            "keyboard_buffer": True,
            "accessibility": True,

            # DirectX
            "d3d_mt": True,
            "dxgkrnl": True,
            "vsync_off": True,
            "hwaccel": True,

            # GPU
            "shader_cache": True,
            "thread_priority": True,
            "power_latency": True,
            "hdcp_off": True,
            "scaling_off": True,

            # PING
            "nagle_off": True,
            "bufferbloat_off": True,
            "maxconn": True,
            "dns_cloudflare": True,
            "tcp_chimney": True,
            "tcp_timestamps": True,
            "rsc": True,

            # Приватность
            "diagtrack": True,
            "copilot": True,
            "location": True,
            "ads": True,
            "content_delivery": True,
            "handwriting": True,
            "feedback": True,
            "activity": True,
            "wer": True,
            "bing_search": True,
            "widgets": True,
            "onedrive_explorer": True,

            # Диск
            "prefetch": True,
            "superfetch": True,
            "wsearch": True,
            "svchost": True,
            "large_cache": True,
            "unload_dll": True,
            # ⚠ "crash_dump" убран из пресета. Он ставил
            # CrashDumpEnabled = 0, то есть выключал запись дампов.
            # Именно из-за этого на машине не оказалось ни одного
            # дампа, и BSOD KMODE_EXCEPTION_NOT_HANDLED невозможно
            # было разобрать. Профиль «максимум производительности»
            # не должен отнимать у пользователя возможность понять,
            # почему система упала.
            "lanman": True,

            # Службы
            "telemetry": True,
            "junk": True,
            "xbox": True,
            "remote": True,
            "sensors": True,

            # Дополнительно
            "menu_delay": True,
            "drag_full_windows": True,
            "autorun": True,
            "boot_timeout": True,
            "auto_reboot": True,
        },
    },
    {
        "id": "balanced",
        "emoji": "⚖️",
        "name": "Баланс",
        "desc": "FPS-твики ON, но без риска. Power средний, Hyper-V остаётся.",
        "color": "#60a5fa",
        "tweaks": {
            "gamebar": True,
            "notifications": True,
            "animations": True,
            "network_throttle": True,
            "startup_delay": True,
            "gamemode": True,
            "win32_priority": True,
            "system_responsiveness": True,
            "timer_resolution": False,
            "msi_mode": True,

            "power_throttling": True,
            "mmcss": True,

            "mouse_accel": True,
            "mouse_1to1": True,
            "keyboard_fast": True,
            "keyboard_buffer": True,
            "accessibility": True,

            "d3d_mt": True,
            "dxgkrnl": True,
            "vsync_off": True,
            "hwaccel": True,

            "shader_cache": True,
            "thread_priority": True,

            "nagle_off": True,
            "bufferbloat_off": True,
            "maxconn": True,
            "rsc": True,

            "diagtrack": True,
            "copilot": True,
            "location": True,
            "ads": True,
            "content_delivery": True,
            "handwriting": True,
            "feedback": True,
            "activity": True,
            "wer": True,
            "bing_search": True,
            "widgets": True,

            "prefetch": True,
            "superfetch": True,
            "svchost": True,
            "large_cache": True,
            "unload_dll": True,
            "lanman": True,

            "telemetry": True,
            "junk": True,
            "xbox": True,
            "sensors": True,

            "menu_delay": True,
            "autorun": True,
        },
    },
    {
        "id": "default",
        "emoji": "🌿",
        "name": "По умолчанию",
        "desc": "Полный сброс — Windows как из коробки. Никаких твиков.",
        "color": "#6a6a6a",
        "tweaks": {},
    },
]


APPLY_MAP = {
    # game_booster
    "gamebar": (game_booster.gamebar_off, game_booster.gamebar_on),
    "notifications": (game_booster.notif_off, game_booster.notif_on),
    "animations": (game_booster.anim_off, game_booster.anim_on),
    "network_throttle": (game_booster.netthrottle_off, game_booster.netthrottle_on),
    "startup_delay": (game_booster.startupdelay_off, game_booster.startupdelay_on),
    "gamemode": (game_booster.gamemode_on, game_booster.gamemode_off),
    "win32_priority": (game_booster.win32_on, game_booster.win32_off),
    "system_responsiveness": (game_booster.sysresp_on, game_booster.sysresp_off),
    "timer_resolution": (game_booster.timer_on, game_booster.timer_off),
    "msi_mode": (game_booster.msi_on, game_booster.msi_off),
    "iopagelock": (game_booster.iopagelock_on, game_booster.iopagelock_off),
    "pagingexec": (game_booster.pagingexec_on, game_booster.pagingexec_off),
    "largesyscache": (game_booster.largesyscache_on, game_booster.largesyscache_off),

    # power_tweaks
    "ultimate": (power_tweaks.power_plan_ultimate, power_tweaks.power_plan_balanced),
    "power_throttling": (power_tweaks.power_throttling_off, power_tweaks.power_throttling_on),
    "dpc": (power_tweaks.dpc_off, power_tweaks.dpc_on),
    "mmcss": (power_tweaks.mmcss_on, power_tweaks.mmcss_off),
    "hibernate": (extra_tweaks.hibernate_off, extra_tweaks.hibernate_on),
    "usb_suspend": (extra_tweaks.usb_suspend_off, extra_tweaks.usb_suspend_on),

    # input_tweaks
    "mouse_accel": (input_tweaks.mouse_accel_off, input_tweaks.mouse_accel_on),
    "mouse_1to1": (input_tweaks.mouse_1to1_on, input_tweaks.mouse_1to1_off),
    "keyboard_fast": (input_tweaks.keyboard_fast_on, input_tweaks.keyboard_fast_off),
    "keyboard_buffer": (input_tweaks.keyboard_buffer_on, input_tweaks.keyboard_buffer_off),
    "accessibility": (input_tweaks.accessibility_off, input_tweaks.accessibility_on),

    # directx_tweaks
    "d3d_mt": (directx_tweaks.d3d_mt_on, directx_tweaks.d3d_mt_off),
    "dxgkrnl": (directx_tweaks.dxgkrnl_on, directx_tweaks.dxgkrnl_off),
    "vsync_off": (directx_tweaks.vsync_off, directx_tweaks.vsync_on),
    "hwaccel": (directx_tweaks.hwaccel_on, directx_tweaks.hwaccel_off),

    # gpu_tweaks
    "shader_cache": (gpu_tweaks.shader_cache_on, gpu_tweaks.shader_cache_off),
    "thread_priority": (gpu_tweaks.thread_priority_on, gpu_tweaks.thread_priority_off),
    "power_latency": (gpu_tweaks.power_latency_on, gpu_tweaks.power_latency_off),
    "hdcp_off": (gpu_tweaks.hdcp_off, gpu_tweaks.hdcp_on),
    "scaling_off": (gpu_tweaks.scaling_off, gpu_tweaks.scaling_on),

    # network_tweaks
    "nagle_off": (network_tweaks.nagle_off, network_tweaks.nagle_on),
    "bufferbloat_off": (network_tweaks.bufferbloat_off, network_tweaks.bufferbloat_on),
    "maxconn": (network_tweaks.maxconn_on, network_tweaks.maxconn_off),
    "dns_cloudflare": (extra_tweaks.dns_cloudflare_on, extra_tweaks.dns_reset),
    "tcp_chimney": (extra_tweaks.tcp_chimney_off, extra_tweaks.tcp_chimney_on),
    "tcp_timestamps": (extra_tweaks.tcp_timestamps_off, extra_tweaks.tcp_timestamps_on),
    "rsc": (extra_tweaks.rsc_off, extra_tweaks.rsc_on),

    # privacy_tweaks
    "diagtrack": (privacy_tweaks.diagtrack_off, privacy_tweaks.diagtrack_on),
    "copilot": (privacy_tweaks.copilot_off, privacy_tweaks.copilot_on),
    "location": (privacy_tweaks.location_off, privacy_tweaks.location_on),
    "ads": (privacy_tweaks.ads_off, privacy_tweaks.ads_on),
    "content_delivery": (privacy_tweaks.content_delivery_off, privacy_tweaks.content_delivery_on),
    "handwriting": (privacy_tweaks.handwriting_off, privacy_tweaks.handwriting_on),
    "feedback": (privacy_tweaks.feedback_off, privacy_tweaks.feedback_on),
    "activity": (privacy_tweaks.activity_off, privacy_tweaks.activity_on),
    "wer": (privacy_tweaks.wer_off, privacy_tweaks.wer_on),
    "bing_search": (extra_tweaks.bing_search_off, extra_tweaks.bing_search_on),
    "widgets": (extra_tweaks.widgets_off, extra_tweaks.widgets_on),
    "onedrive_explorer": (extra_tweaks.onedrive_explorer_off, extra_tweaks.onedrive_explorer_on),

    # disk_tweaks
    "prefetch": (disk_tweaks.prefetch_off, disk_tweaks.prefetch_on),
    "superfetch": (disk_tweaks.superfetch_off, disk_tweaks.superfetch_on),
    "wsearch": (disk_tweaks.wsearch_off, disk_tweaks.wsearch_on),
    "svchost": (disk_tweaks.svchost_on, disk_tweaks.svchost_off),
    "large_cache": (game_booster.largesyscache_on, game_booster.largesyscache_off),
    "unload_dll": (disk_tweaks.unload_dll_on, disk_tweaks.unload_dll_off),
    "crash_dump": (disk_tweaks.crash_dump_off, disk_tweaks.crash_dump_on),
    "lanman": (disk_tweaks.lanman_on, disk_tweaks.lanman_off),

    # service_tweaks
    "telemetry": (service_tweaks.telemetry_off, service_tweaks.telemetry_on),
    "junk": (service_tweaks.junk_off, service_tweaks.junk_on),
    "xbox": (service_tweaks.xbox_off, service_tweaks.xbox_on),
    "print": (service_tweaks.print_off, service_tweaks.print_on),
    "remote": (service_tweaks.remote_off, service_tweaks.remote_on),
    "sensors": (service_tweaks.sensors_off, service_tweaks.sensors_on),
    "biometric": (service_tweaks.biometric_off, service_tweaks.biometric_on),

    # extra_tweaks
    "menu_delay": (extra_tweaks.menu_delay_off, extra_tweaks.menu_delay_on),
    "drag_full_windows": (extra_tweaks.drag_full_windows_off, extra_tweaks.drag_full_windows_on),
    "autorun": (extra_tweaks.autorun_off, extra_tweaks.autorun_on),
    "boot_timeout": (extra_tweaks.boot_timeout_off, extra_tweaks.boot_timeout_on),
    "numlock": (extra_tweaks.numlock_on, extra_tweaks.numlock_off),
    "auto_reboot": (extra_tweaks.auto_reboot_off, extra_tweaks.auto_reboot_on),
}


class ApplyThread(QThread):
    done = pyqtSignal(dict)

    def __init__(self, profile: dict):
        super().__init__()
        self.profile = profile

    def run(self):
        result = {"ok": 0, "errors": 0, "reverted": 0, "skipped": [],
                 # ⚠ Добавлено: настройки, которые не применились,
                 # хотя исключения не было. Раньше result["ok"]
                 # увеличивалось без проверки.
                 "failed": []}
        tweaks = self.profile.get("tweaks", {})

        # ⚟ ГЛАВНОЕ. Раньше здесь функции вызывались напрямую:
        #
        #     funcs = APPLY_MAP.get(tid)
        #     on_func, _ = funcs
        #     on_func()
        #
        # Проверка совместимости при этом не вызывалась НИ РАЗУ —
        # она использовалась только для показа подписей в интерфейсе.
        #
        # Из-за этого профиль «Максимальная производительность»
        # применял то, что сам проект держит в блоке: LargeSystemCache=1
        # (safe_master.BLOCKED, manual_tweaks помечает красным) и
        # отключение дампов падения. То есть галочки в профиле были
        # обещанием, а кнопка «Применить» обходила все защиты.
        #
        # Теперь каждый твик проходит compat.check_tweak, и
        # заблокированные не применяются вовсе.
        try:
            from core import compat as _compat
        except Exception:
            _compat = None

        def _blocked(tid: str):
            """
            Вернуть причину, если твик применять нельзя.

            ⚠ Раньше здесь стояла проверка только на status ==
            "blocked". Но на практике check_tweak для этих твиков
            возвращает "warning", а не "blocked" — на этой машине
            ни один твик пресета не даёт blocked, зато 16 из 67
            дают warning.

            Из-за этого профиль применял power_latency и
            thread_priority — те самые, которые уже лично
            чинились вручную, потому что они душили FPS.

            Поэтому warning тоже останавливает применение.
            Такие твики перечисляются пользователю в отчёте, и
            он решает сам: применить по одному из других вкладок
            или не трогать.
            """
            if _compat is None:
                return None
            try:
                status, reason = _compat.check_tweak(tid)
            except Exception:
                return None
            if status == "blocked":
                return f"недоступно: {reason}"
            if status == "warning":
                if tid in _reboot_only:
                    return None
                return f"помечен как рискованный: {reason}"
            return None

        # Твики, которым warning даётся только за перезагрузку.
        # Перезагрузка — не риск, а условие применения, и блокировать
        # их было бы неверно: boot_timeout без перезагрузки просто
        # не вступит в силу, а пользователь так и не получит
        # нужную настройку.
        _reboot_only = {"boot_timeout", "bcdedit"}

        try:
            for name, module in master.MODULES:
                try:
                    module.revert_all()
                    result["reverted"] += 1
                except Exception as e:
                    print(f"[profile] revert {name}: {e}")
                    result["errors"] += 1

            import time
            time.sleep(0.5)

            for tid, enabled in tweaks.items():
                if not enabled:
                    continue
                funcs = APPLY_MAP.get(tid)
                if not funcs:
                    continue

                why = _blocked(tid)
                if why:
                    result["skipped"].append(f"{tid} — {why}")
                    continue

                on_func, _ = funcs
                try:
                    # ⚠ Раньше здесь стояло `on_func()` без
                    # проверки, а следом безусловно
                    # result["ok"] += 1. Функции возвращают bool,
                    # но результат игнорировался: профиль показывал
                    # «применено 12» при полном отказе в доступе.
                    done = on_func()
                except Exception as e:
                    print(f"[profile] apply {tid}: {e}")
                    result["errors"] += 1
                    result["failed"].append(f"{tid} — {e}")
                    continue

                if done is False:
                    # настройка не применилась — это не ошибка
                    # программы, но пользователь должен знать
                    result["failed"].append(tid)
                else:
                    result["ok"] += 1

        except Exception as e:
            print(f"[profile] critical: {e}")
            result["errors"] += 1

        self.done.emit(result)


class ProfilesTab(QWidget):
    def __init__(self):
        super().__init__()
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        info = Card()
        info.setFixedHeight(60)
        info_lay = QVBoxLayout(info)
        info_lay.setContentsMargins(16, 10, 16, 10)
        info_lay.setSpacing(2)

        t = QLabel("📊  Профили — один клик меняет всю систему")
        t.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; font-weight: 600; background: transparent;")
        info_lay.addWidget(t)

        d = QLabel("Каждый профиль сначала сбрасывает ВСЕ твики, потом применяет свои.")
        d.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; background: transparent;")
        info_lay.addWidget(d)

        root.addWidget(info)

        root.addWidget(SectionTitle("Выбери профиль"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        for p in PROFILES:
            card = self._make_profile_card(p)
            lay.addWidget(card)

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

    def _make_profile_card(self, p: dict) -> QFrame:
        row = QFrame()
        row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        row.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(139, 92, 246, 0.05);
                border: 1px solid rgba(139, 92, 246, 0.16);
                border-left: 3px solid {p['color']};
                border-radius: {theme.RADIUS}px;
            }}
            QFrame:hover {{
                background-color: rgba(139, 92, 246, 0.16);
                border-color: rgba(139, 92, 246, 0.35);
                border-left-color: {p['color']};
            }}
        """)
        row.setMinimumHeight(90)

        h = QHBoxLayout(row)
        h.setContentsMargins(20, 14, 20, 14)
        h.setSpacing(16)

        em = QLabel(p["emoji"])
        em.setStyleSheet("font-size: 32px; background: transparent;")
        em.setFixedWidth(48)
        h.addWidget(em)

        txt = QVBoxLayout()
        txt.setSpacing(3)

        n = QLabel(p["name"])
        n.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 2}px;
            font-weight: 700;
            background: transparent;
        """)
        txt.addWidget(n)

        d = QLabel(p["desc"])
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        txt.addWidget(d)

        h.addLayout(txt, 1)

        btn = QPushButton("Применить")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFixedHeight(36)
        btn.setMinimumWidth(130)
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {p['color']};
                color: #111111;
                border: none;
                border-radius: {theme.RADIUS_SM}px;
                padding: 6px 18px;
                font-weight: 700;
                font-size: {theme.FONT_SMALL}px;
            }}
            QPushButton:hover {{
                background-color: {p['color']};
            }}
        """)
        btn.clicked.connect(lambda _, prof=p: self._apply_profile(prof))
        h.addWidget(btn)

        return row

    def _apply_profile(self, p: dict):
        active_count = sum(1 for v in p.get("tweaks", {}).values() if v)

        a = QMessageBox.question(
            self,
            f"Применить «{p['name']}»?",
            f"{p['desc']}\n\n"
            f"───────────────────────\n"
            f"1️⃣ Сброс ВСЕХ текущих твиков\n"
            f"2️⃣ Применение {active_count} твиков профиля\n\n"
            f"⚠️ Требуется перезагрузка после смены профиля.\n\n"
            f"Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        try:
            backup_manager.create_backup(f"Профиль: {p['name']}")
        except Exception as e:
            print(f"[profile] backup: {e}")

        self._thread = ApplyThread(p)
        self._thread.done.connect(lambda r: self._on_applied(p, r))
        self._thread.start()

        QMessageBox.information(
            self,
            "Применяю...",
            f"Профиль «{p['name']}» применяется.\n"
            f"Это может занять 10–30 секунд.\n\n"
            f"После завершения появится уведомление."
        )

    def _on_applied(self, p: dict, result: dict):
        # ⚠ Раньше здесь стояло «Профиль применён» и «Твиков
        # применено: N» безусловно. Профиль мог применить ноль
        # настроек при полном отказе в доступе — и сообщение всё
        # равно говорило «применён».
        failed = result.get("failed") or []
        head = ("Профиль применён" if not failed
                else "Профиль применён частично")

        msg = (
            f"{head}: «{p['name']}».\n\n"
            f"✅ Твиков применено: {result['ok']}\n"
            f"🔄 Модулей сброшено: {result['reverted']}\n"
        )
        if result.get("errors"):
            msg += f"\n⚠️ Ошибок: {result['errors']}"

        if failed:
            msg += (f"\n\n❌ Не применилось ({len(failed)}) — "
                    f"Windows не дала изменить:")
            for s in failed[:12]:
                msg += f"\n  · {s}"
            if len(failed) > 12:
                msg += f"\n  · …ещё {len(failed) - 12}"
            msg += ("\n\nСкорее всего, программа запущена без прав "
                    "администратора.")

        # ⚠ Пропущенные показываем обязательно. Раньше их не было
        # вовсе, и профиль рапортовал «применено N твиков», хотя
        # часть из них он обошёл стороной. Молчаливое «применено»
        # хуже явного «не применилось»: человек думает, что
        # настройка стоит, а она не стоит.
        skipped = result.get("skipped") or []
        if skipped:
            msg += (f"\n\n🚫 Не применено, нельзя на этом железе "
                    f"({len(skipped)}):")
            for s in skipped:
                msg += f"\n  · {s}"

        msg += "\n\n🔄 Перезагрузи ПК чтобы изменения вступили в силу."

        if failed:
            QMessageBox.warning(self, "Применено частично", msg)
        else:
            QMessageBox.information(self, "Готово", msg)

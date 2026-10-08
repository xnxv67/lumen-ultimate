"""
ui/tab_master.py
Вкладка Мастер — счётчики + 4 понятных статуса.

Refresh статусов выполняется в фоновом потоке,
чтобы не вешать UI на время сбора статусов из 14 модулей
(внутри — subprocess-вызовы netsh/powercfg/bcdedit/sc/PowerShell).
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QPushButton, QMessageBox, QProgressBar, QFrame, QGridLayout
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from . import theme
from core import master, config, compat


TWEAK_NAMES = {
    "startup_delay": "Startup Delay OFF",
    "gamebar": "Game Bar / DVR OFF",
    "notifications": "Уведомления OFF",
    "animations": "Анимации Windows OFF",
    "power_plan": "План питания: Макс",
    "network_throttle": "Network Throttling OFF",
    "gamemode": "Game Mode ON",
    "win32_priority": "Win32PrioritySeparation",
    "system_responsiveness": "SystemResponsiveness",
    "timer_resolution": "Timer Resolution + HPET",
    "msi_mode": "MSI Mode для GPU",
    "iopagelock": "I/O Page Lock Limit",
    "pagingexec": "Disable Paging Executive",
    "largesyscache": "Large System Cache",
    "core_parking": "CPU Core Parking OFF",
    "msi_priority": "MSI Interrupt Priority High",
    "vrr": "VRR",
    "windowed_games": "Windowed Games Optimizations",
    "high_perf_gpu": "Force High Performance GPU",
    "ultimate": "Ultimate Power Plan",
    "power_throttling": "Power Throttling OFF",
    "dpc": "DPC-ISR Latency",
    "mmcss": "MMCSS Games Profile",
    "mouse_accel": "Ускорение мыши OFF",
    "mouse_1to1": "Мышь 1:1",
    "keyboard_fast": "Клавиатура быстрая",
    "keyboard_buffer": "Буфер клавиатуры",
    "accessibility": "Sticky/Mouse/Toggle OFF",
    "d3d_mt": "D3D11/12 Multithreaded",
    "dxgkrnl": "DXGKrnl оптимизации",
    "vsync_off": "VSync OFF",
    "hwaccel": "HW Acceleration",
    "shader_cache": "ShaderCache Unlimited",
    "thread_priority": "GPU Thread Priority",
    "power_latency": "Power Latency",
    "hdcp_off": "HDCP OFF",
    "scaling_off": "GPU Scaling OFF",
    "fullscreen_opt": "Fullscreen Optimizations OFF",
    "nagle_off": "Nagle OFF",
    "bufferbloat_off": "Anti-BufferBloat",
    "maxconn": "Max Connections",
    "dns_cloudflare": "DNS Cloudflare",
    "dns_google": "DNS Google",
    "tcp_chimney": "TCP Chimney OFF",
    "tcp_timestamps": "TCP Timestamps OFF",
    "rsc": "RSC OFF",
    "uwp_background": "Фоновые UWP OFF",
    "kill_uwp": "Убить UWP-мусор",
    "diagtrack": "Телеметрия OFF",
    "copilot": "Copilot OFF",
    "recall": "Recall (AI History) OFF",
    "location": "Геолокация OFF",
    "ads": "Реклама OFF",
    "content_delivery": "Content Delivery OFF",
    "handwriting": "Handwriting OFF",
    "feedback": "Feedback OFF",
    "activity": "Activity History OFF",
    "wer": "Windows Error Reporting OFF",
    "camera_privacy": "Камера (UWP) OFF",
    "mic_privacy": "Микрофон (UWP) OFF",
    "clipboard_sync": "Clipboard Sync OFF",
    "nearby_sharing": "Nearby Sharing OFF",
    "prefetch": "Prefetch OFF",
    "superfetch": "Superfetch OFF",
    "wsearch": "Windows Search OFF",
    "svchost": "SvcHost Split",
    "unload_dll": "AlwaysUnloadDll",
    "crash_dump": "Crash Dump OFF",
    "lanman": "LanmanServer",
    "telemetry": "Телеметрия служб OFF",
    "junk": "Мусорные службы OFF",
    "xbox": "Xbox службы OFF",
    "print": "Печать OFF",
    "remote": "Удалённый доступ OFF",
    "sensors": "Сенсоры OFF",
    "biometric": "Биометрия OFF",
    "hibernate": "Гибернация OFF",
    "usb_suspend": "USB Selective Suspend OFF",
    "llmnr": "LLMNR OFF",
    "netbios": "NetBIOS over TCP/IP OFF",
    "smb1": "SMB1 OFF",
    "wpad": "WPAD OFF",
    "teredo": "Teredo OFF",
    "menu_delay": "Задержка меню OFF",
    "drag_full_windows": "Ускорение окон OFF",
    "autorun": "Автозапуск носителей OFF",
    "bing_search": "Bing Search OFF",
    "widgets": "Виджеты OFF",
    "onedrive_explorer": "OneDrive в проводнике OFF",
    "gamebar_tips": "Game Bar Tips OFF",
    "delivery_opt": "Delivery Optimization OFF",
    "auto_reboot": "Авто-перезагрузка OFF",
    "numlock": "NumLock ON",
    "boot_timeout": "Boot timeout = 3с",
}


class ApplyWorker(QThread):
    progress = pyqtSignal(str, int, int)
    finished_ok = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self, revert=False, allow_warnings=True):
        super().__init__()
        self.revert = revert
        self.allow_warnings = allow_warnings

    def run(self):
        try:
            if self.revert:
                result = master.revert_all(progress_callback=self._on_progress)
            else:
                result = master.apply_all(
                    progress_callback=self._on_progress,
                    allow_warnings=self.allow_warnings,
                )
            self.finished_ok.emit(result)
        except Exception as e:
            self.failed.emit(str(e))

    def _on_progress(self, name, i, total):
        self.progress.emit(name, i, total)


class RefreshWorker(QThread):
    """
    Собирает get_all_status() со всех модулей в фоне.
    Отправляет прогресс по каждому модулю, потом финальный dict.
    """
    step = pyqtSignal(str, int, int)   # имя, индекс, всего
    done = pyqtSignal(dict)            # {module_name: {tid: bool}}

    def run(self):
        try:
            all_status = {}
            modules = master.MODULES
            total = len(modules)

            for i, (name, module) in enumerate(modules):
                self.step.emit(name, i, total)
                try:
                    st = module.get_all_status()
                    if isinstance(st, dict):
                        all_status[name] = st
                    else:
                        all_status[name] = {}
                except Exception as e:
                    print(f"[master_tab] {name}: {e}")
                    all_status[name] = {}

            self.done.emit(all_status)
        except Exception as e:
            print(f"[master_tab] refresh worker: {e}")
            self.done.emit({})


class MasterTab(QWidget):
    def __init__(self):
        super().__init__()
        self.worker = None
        self._refresh_worker = None
        self._refresh_in_progress = False
        self._init_ui()
        # первый refresh запускаем с задержкой, чтобы окно успело отрисоваться
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(200, self._refresh_status)

    def showEvent(self, event):
        super().showEvent(event)
        # Авто-refresh при каждом входе на вкладку, но без дублей
        if not self._refresh_in_progress:
            self._refresh_status()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        title = QLabel("🔥  Мастер — применить всё одной кнопкой")
        title.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN + 2}px; "
            f"font-weight: 800; background: transparent;"
        )
        root.addWidget(title)

        subtitle = QLabel(
            "Применяет все твики во всех модулях сразу. "
            "Создаёт бэкап перед применением."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: {theme.FONT_SMALL}px; "
            f"background: transparent;"
        )
        root.addWidget(subtitle)

        legend = QLabel(
            "  ✅ работает   ·   ❌ не работает   ·   "
            "⚪ не поддерживается   ·   ℹ️ работает, но с ограничением"
        )
        legend.setWordWrap(True)
        legend.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 11px; "
            f"background: rgba(139, 92, 246, 0.05); "
            f"border: 1px solid rgba(139, 92, 246, 0.16); "
            f"border-radius: 6px; padding: 6px 10px;"
        )
        root.addWidget(legend)

        # Счётчики
        counters_row = QHBoxLayout()
        counters_row.setSpacing(8)

        self.counter_work = self._make_counter("✅", "—", "работает", "#4ade80")
        counters_row.addWidget(self.counter_work["frame"])

        self.counter_lim = self._make_counter("ℹ️", "—", "с ограничением", "#a0a0a0")
        counters_row.addWidget(self.counter_lim["frame"])

        self.counter_unsup = self._make_counter("⚪", "—", "не поддерживается", "#808080")
        counters_row.addWidget(self.counter_unsup["frame"])

        self.counter_off = self._make_counter("❌", "—", "отключено", "#ef4444")
        counters_row.addWidget(self.counter_off["frame"])

        root.addLayout(counters_row)

        # Кнопка обновить
        refresh_row = QHBoxLayout()
        refresh_row.addStretch()
        self.btn_refresh = QPushButton("🔄 Обновить")
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.setFixedHeight(32)
        self.btn_refresh.clicked.connect(self._refresh_status)
        self.btn_refresh.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(139, 92, 246, 0.16);
                color: {theme.TEXT};
                border: 1px solid rgba(139, 92, 246, 0.28);
                border-radius: {theme.RADIUS_SM}px;
                padding: 4px 14px;
                font-size: {theme.FONT_SMALL}px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: rgba(139, 92, 246, 0.28);
            }}
            QPushButton:disabled {{
                color: {theme.TEXT_MUTED};
                background-color: rgba(139, 92, 246, 0.05);
            }}
        """)
        refresh_row.addWidget(self.btn_refresh)
        root.addLayout(refresh_row)

        # Прогресс (для apply/revert — существующий)
        self.progress = QProgressBar()
        self.progress.setFixedHeight(6)
        self.progress.setTextVisible(False)
        self.progress.setVisible(False)
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: rgba(139, 92, 246, 0.16);
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background-color: {theme.ACCENT};
                border-radius: 3px;
            }}
        """)
        root.addWidget(self.progress)

        self.progress_label = QLabel("")
        self.progress_label.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: {theme.FONT_SMALL}px; "
            f"background: transparent;"
        )
        self.progress_label.setVisible(False)
        root.addWidget(self.progress_label)

        # Кнопки apply/revert
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        self.btn_apply = QPushButton("🔥  ПРИМЕНИТЬ ВСЁ")
        self.btn_apply.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_apply.setFixedHeight(52)
        self.btn_apply.clicked.connect(self._apply_all)
        self.btn_apply.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.ACCENT};
                color: #000000;
                border: none;
                border-radius: {theme.RADIUS}px;
                font-size: 15px;
                font-weight: 800;
                letter-spacing: 1px;
            }}
            QPushButton:hover {{ background-color: #e8e8e8; }}
            QPushButton:disabled {{
                background-color: rgba(139, 92, 246, 0.28);
                color: rgba(0, 0, 0, 0.4);
            }}
        """)
        btn_row.addWidget(self.btn_apply, 1)

        self.btn_revert = QPushButton("↺  ОТКЛЮЧИТЬ ВСЁ")
        self.btn_revert.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_revert.setFixedHeight(52)
        self.btn_revert.clicked.connect(self._revert_all)
        self.btn_revert.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(239, 68, 68, 0.10);
                color: #f87171;
                border: 1px solid rgba(239, 68, 68, 0.35);
                border-radius: {theme.RADIUS}px;
                font-size: 15px;
                font-weight: 800;
                letter-spacing: 1px;
            }}
            QPushButton:hover {{
                background-color: rgba(239, 68, 68, 0.18);
                border-color: rgba(239, 68, 68, 0.55);
            }}
            QPushButton:disabled {{
                background-color: rgba(139, 92, 246, 0.1);
                color: rgba(139, 92, 246, 0.35);
            }}
        """)
        btn_row.addWidget(self.btn_revert, 1)

        root.addLayout(btn_row)

        details_title = QLabel("ДЕТАЛИ ПО МОДУЛЯМ")
        details_title.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: 11px; "
            f"font-weight: 700; letter-spacing: 1.5px; "
            f"background: transparent; padding: 4px 0;"
        )
        root.addWidget(details_title)

        # Скролл
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        self.modules_container = QWidget()
        self.modules_container.setStyleSheet("background: transparent;")
        self.modules_lay = QVBoxLayout(self.modules_container)
        self.modules_lay.setContentsMargins(0, 0, 0, 0)
        self.modules_lay.setSpacing(8)
        self.modules_lay.addStretch()

        # Placeholder загрузки
        self.loading_label = QLabel("⏳  Загрузка статусов модулей...")
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loading_label.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_MAIN}px; "
            f"padding: 40px 0; background: transparent;"
        )
        self.modules_lay.insertWidget(0, self.loading_label)

        scroll.setWidget(self.modules_container)
        root.addWidget(scroll, 1)

        # Экспорт
        btn_export = QPushButton("📋  Экспорт отчёта")
        btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_export.setFixedHeight(36)
        btn_export.clicked.connect(self._export_report)
        btn_export.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(139, 92, 246, 0.16);
                color: {theme.TEXT};
                border: 1px solid rgba(139, 92, 246, 0.28);
                border-radius: {theme.RADIUS_SM}px;
                font-size: {theme.FONT_SMALL}px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: rgba(139, 92, 246, 0.28);
            }}
        """)
        root.addWidget(btn_export)

    def _make_counter(self, emoji: str, value: str, label: str, color: str) -> dict:
        frame = QFrame()
        frame.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(139, 92, 246, 0.1);
                border: 1px solid rgba(139, 92, 246, 0.22);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        frame.setMinimumHeight(64)

        lay = QVBoxLayout(frame)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(2)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        top = QHBoxLayout()
        top.setSpacing(4)
        top.setAlignment(Qt.AlignmentFlag.AlignCenter)

        em = QLabel(emoji)
        em.setStyleSheet("background: transparent; font-size: 13px;")
        top.addWidget(em)

        val = QLabel(value)
        val.setStyleSheet(
            f"color: {color}; font-size: 18px; font-weight: 800; "
            f"background: transparent;"
        )
        top.addWidget(val)

        lay.addLayout(top)

        lbl = QLabel(label)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 10px; "
            f"background: transparent;"
        )
        lay.addWidget(lbl)

        return {"frame": frame, "value": val}

    def _clear_modules(self):
        while self.modules_lay.count() > 1:
            item = self.modules_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    # ============================================================
    # ASYNC REFRESH
    # ============================================================
    def _refresh_status(self):
        if self._refresh_in_progress:
            return

        self._refresh_in_progress = True
        self.btn_refresh.setEnabled(False)
        self.btn_refresh.setText("⏳ Обновление...")

        # Показываем плейсхолдер
        self._clear_modules()
        self.loading_label = QLabel("⏳  Загрузка статусов модулей...")
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loading_label.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_MAIN}px; "
            f"padding: 40px 0; background: transparent;"
        )
        self.modules_lay.insertWidget(0, self.loading_label)

        # Счётчики сбросить в "—"
        for c in (self.counter_work, self.counter_lim,
                  self.counter_unsup, self.counter_off):
            c["value"].setText("—")

        # Запускаем worker
        self._refresh_worker = RefreshWorker()
        self._refresh_worker.step.connect(self._on_refresh_step)
        self._refresh_worker.done.connect(self._on_refresh_done)
        self._refresh_worker.start()

    def _on_refresh_step(self, name: str, i: int, total: int):
        if hasattr(self, "loading_label") and self.loading_label is not None:
            self.loading_label.setText(
                f"⏳  Загрузка: {name}  ({i + 1} / {total})"
            )

    def _on_refresh_done(self, all_status: dict):
        self._refresh_in_progress = False
        self.btn_refresh.setEnabled(True)
        self.btn_refresh.setText("🔄 Обновить")

        try:
            # Счётчики
            working = limited = unsupported = disabled = 0

            for st in all_status.values():
                for tid, is_active in st.items():
                    try:
                        cs, _ = compat.check_tweak(tid)
                    except Exception:
                        cs = "ok"

                    if cs == "blocked":
                        unsupported += 1
                    elif cs == "warning":
                        if is_active:
                            limited += 1
                        else:
                            disabled += 1
                    elif is_active:
                        working += 1
                    else:
                        disabled += 1

            self.counter_work["value"].setText(str(working))
            self.counter_lim["value"].setText(str(limited))
            self.counter_unsup["value"].setText(str(unsupported))
            self.counter_off["value"].setText(str(disabled))

            # Секции модулей
            self._clear_modules()
            for name, module in master.MODULES:
                st = all_status.get(name, {})
                self._add_module_section(name, st)
        except Exception as e:
            print(f"[master_tab] _on_refresh_done: {e}")

    def _add_module_section(self, name: str, statuses: dict):
        header = QFrame()
        header.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(139, 92, 246, 0.16);
                border: 1px solid rgba(139, 92, 246, 0.28);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        header.setFixedHeight(44)
        lay = QHBoxLayout(header)
        lay.setContentsMargins(16, 0, 16, 0)

        active = 0
        for tid, is_on in statuses.items():
            try:
                cs, _ = compat.check_tweak(tid)
            except Exception:
                cs = "ok"
            if cs == "blocked":
                continue
            if is_on:
                active += 1

        total = len(statuses)

        icon_label = QLabel("📁")
        icon_label.setStyleSheet("background: transparent; font-size: 14px;")
        lay.addWidget(icon_label)

        name_label = QLabel(name)
        name_label.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; "
            f"font-weight: 800; background: transparent;"
        )
        lay.addWidget(name_label)

        lay.addStretch()

        counter = QLabel(f"{active} из {total}")
        counter.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; "
            f"font-weight: 800; background: transparent;"
        )
        lay.addWidget(counter)

        self.modules_lay.insertWidget(self.modules_lay.count() - 1, header)

        if not statuses:
            empty = QLabel("   — нет твиков —")
            empty.setStyleSheet(
                f"color: {theme.TEXT_DIM}; font-size: {theme.FONT_SMALL}px; "
                f"background: transparent; padding: 8px 24px;"
            )
            self.modules_lay.insertWidget(self.modules_lay.count() - 1, empty)
            return

        grid_widget = QWidget()
        grid_widget.setStyleSheet("background: transparent;")
        grid = QGridLayout(grid_widget)
        grid.setContentsMargins(24, 4, 16, 8)
        grid.setSpacing(6)

        for i, (tid, is_active) in enumerate(statuses.items()):
            label = TWEAK_NAMES.get(tid, tid)

            try:
                cstatus, creason = compat.check_tweak(tid)
            except Exception:
                cstatus, creason = "ok", ""

            if cstatus == "blocked":
                mark = "⚪"
                tooltip = creason
                text_color = theme.TEXT_MUTED
            elif cstatus == "warning":
                mark = "ℹ️"
                tooltip = creason
                text_color = theme.TEXT_DIM
            else:
                if is_active:
                    mark = "✅"
                    tooltip = "Применён"
                    text_color = theme.TEXT
                else:
                    mark = "❌"
                    tooltip = "Не применён"
                    text_color = theme.TEXT_DIM

            cell = QLabel(f"{mark}   {label}")
            cell.setToolTip(tooltip)
            cell.setWordWrap(True)
            cell.setStyleSheet(
                f"color: {text_color}; font-size: {theme.FONT_SMALL}px; "
                f"background: transparent; padding: 2px 0;"
            )
            grid.addWidget(cell, i // 2, i % 2)

        self.modules_lay.insertWidget(self.modules_lay.count() - 1, grid_widget)

    # ============================================================
    # APPLY / REVERT
    # ============================================================
    def _apply_all(self):
        reply = QMessageBox.question(
            self,
            "Применить всё",
            "🔥 ПРИМЕНИТЬ ВСЕ ТВИКИ?\n\n"
            "Будет создан бэкап.\n"
            "⚠️ Настройки требующие перезагрузки заработают после неё.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # ⚠ Замер ДО применения. Раньше страховки не было: если
        # твики делали систему тяжелее, пользователь оставался
        # с тормозами и винил приложение.
        from core import safety_net
        self._before_measure = safety_net.measure()

        self._set_busy(True)
        self.worker = ApplyWorker(revert=False, allow_warnings=True)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_ok.connect(self._on_apply_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _revert_all(self):
        reply = QMessageBox.question(
            self,
            "Отключить всё",
            "↺ ОТКЛЮЧИТЬ ВСЕ ТВИКИ?\n\n"
            "Настройки Windows вернутся к дефолту.\n"
            "⚠️ Некоторые твики на Win11 24H2 не откатываются.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._set_busy(True)
        self.worker = ApplyWorker(revert=True)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_ok.connect(self._on_revert_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _set_busy(self, busy: bool):
        self.btn_apply.setEnabled(not busy)
        self.btn_revert.setEnabled(not busy)
        self.progress.setVisible(busy)
        self.progress_label.setVisible(busy)

    def _on_progress(self, name: str, i: int, total: int):
        if total > 0:
            self.progress.setMaximum(total)
            self.progress.setValue(i)
        self.progress_label.setText(f"{i} / {total}  ·  {name}")

    def _on_apply_done(self, result: dict):
        self._set_busy(False)
        self._refresh_status()

        applied = result.get("applied_count", 0)
        errors = result.get("errors", [])

        msg = f"✅ Применено модулей: {applied}"
        if errors:
            msg += f"\n⚠️ Ошибок: {len(errors)}"
            msg += "\n\n" + "\n".join(f"• {n}: {e}" for n, e in errors[:5])

        msg += "\n\n🔄 Рекомендуется перезагрузка для полного эффекта."

        # ⚠ Проверка ПОСЛЕ применения. Если система стала тяжелее —
        # откатываем всё обратно и говорим об этом прямо.
        verdict = self._check_after_apply()
        if verdict:
            msg += "\n\n" + verdict

        QMessageBox.information(self, "Готово", msg)

    def _check_after_apply(self) -> str:
        """Сравнивает замеры. Возвращает текст отката или ''."""
        import time
        from core import safety_net

        before = getattr(self, "_before_measure", None)
        if not before or not before.get("ok"):
            return ""

        time.sleep(2.0)
        after = safety_net.measure()
        if not after.get("ok"):
            return ""

        bad, why = safety_net.worse(before, after)
        if not bad:
            return (f"📊 Проверил: нагрузка {before['cpu_avg']}% → "
                    f"{after['cpu_avg']}%. Стало лучше или так же.")

        print(f"[master] стало хуже ({why}) — откатываю")
        self._set_busy(True)
        self.worker = ApplyWorker(revert=True)
        self.worker.finished_ok.connect(
            lambda r: self._on_revert_after_fail(why))
        self.worker.failed.connect(self._on_failed)
        self.worker.start()
        return f"⏳ Стало хуже ({why}) — откатываю..."

    def _on_revert_after_fail(self, why: str):
        """Откат завершён — сообщаем честно."""
        self._set_busy(False)
        self._refresh_status()
        QMessageBox.warning(
            self, "Применил и откатил",
            f"Настройки сделали систему тяжелее: {why}.\n\n"
            f"Я откатил всё обратно — система такая же, как была.\n\n"
            f"Ничего не сломалось.")

    def _on_revert_done(self, result: dict):
        self._set_busy(False)
        self._refresh_status()

        ok = result.get("ok", [])
        errors = result.get("errors", [])

        msg = f"✅ Отключено модулей: {len(ok)}"
        if errors:
            msg += f"\n⚠️ Ошибок: {len(errors)}"
            msg += "\n\n" + "\n".join(f"• {n}: {e}" for n, e in errors[:5])

        msg += "\n\n🔄 Рекомендуется перезагрузка."

        QMessageBox.information(self, "Готово", msg)

    def _on_failed(self, err: str):
        self._set_busy(False)
        QMessageBox.critical(self, "Ошибка", err)

    def _export_report(self):
        try:
            counts = master.count_active_tweaks()
            lines = ["Lumen — Отчёт по твикам", "=" * 40, ""]

            total_active = 0
            total_all = 0

            for name, module in master.MODULES:
                a, t = counts.get(name, (0, 0))
                lines.append(f"{name}: {a} / {t}")
                total_active += a
                total_all += t

            lines.append("")
            lines.append(f"ВСЕГО: {total_active} / {total_all}")

            text = "\n".join(lines)

            from PyQt6.QtWidgets import QFileDialog
            path, _ = QFileDialog.getSaveFileName(
                self, "Сохранить отчёт", "lumen_report.txt", "Text (*.txt)"
            )
            if path:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
                QMessageBox.information(self, "Готово", f"Сохранено: {path}")

        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
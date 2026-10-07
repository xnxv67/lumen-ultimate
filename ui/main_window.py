"""
ui/main_window.py
Главное окно + сетка + профили в топбаре + аккордеон-сайдбар.
"""

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QFrame, QPushButton, QMessageBox
)
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve

from . import theme
from .grid_background import GridBackground
from .widgets import AnimatedStack, set_compact
from .sidebar import Sidebar
from core import config

from .tab_launch import LaunchTab
from .tab_processes import ProcessesTab
from .tab_tweaks import TweaksTab
from .tab_fps import FpsTab
from .tab_ping import PingTab
from .tab_interrupts import TabInterrupts
from .tab_sysinfo import SysInfoTab
from .tab_privacy import PrivacyTab
from .tab_disk import DiskTab
from .tab_services import ServicesTab
from .tab_cleaner import CleanerTab
from .tab_diagnostics import DiagnosticsTab
from .tab_autostart import AutostartTab
from .tab_sysactions import SysActionsTab
from .tab_master import MasterTab
from .tab_settings import SettingsTab
from .tab_bloat import BloatTab
from .tab_launch_tweaks import LaunchTweaksTab
from .tab_danger import DangerTab
from .tab_ultimate import UltimateTab
from .tab_nvidia import NvidiaTab
from .tab_easy import EasyTab
from .tab_home import HomeTab

from .quick_optimize import QuickOptimizePanel
from .master_dialog import MasterDialog
from .profile_selector import ProfileSelector

from core.tray import get_app_icon


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._quick_panel = None
        self.tray = None
        self._init_ui()
        self._fade_in()

    def _init_ui(self):
        settings = config.load_settings()

        self.setWindowTitle("Lumen Ultimate")
        self.setWindowIcon(get_app_icon())
        self.resize(theme.WINDOW_WIDTH, theme.WINDOW_HEIGHT)
        self.setStyleSheet(theme.get_stylesheet())

        compact = settings.get("compact_mode", True)
        set_compact(compact)

        central = QWidget()
        self.setCentralWidget(central)

        self._bg_grid = GridBackground(central)
        self._bg_grid.setGeometry(0, 0, self.width(), self.height())
        self._bg_grid.lower()

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.tab_selected.connect(self._switch_tab)
        root.addWidget(self.sidebar)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        # Топбар убран: на нём было три кнопки, которые делали одно и то же
        # («Оптимизация», «Применить ВСЁ», «Отключить ВСЁ»).
        # Всё это теперь есть на домашнем экране, где понятно что где.
        # Кнопки профиля остались — выбор профиля нужен и здесь.
        self.topbar = self._build_topbar()
        right.addWidget(self.topbar)

        self.tabs = AnimatedStack()
        self.tabs.setStyleSheet("background: transparent;")
        self._build_tabs()
        right.addWidget(self.tabs, 1)

        root.addLayout(right, 1)

        self._switch_tab(0)   # домашний экран

    def _build_tabs(self):
        self.home_tab = HomeTab()                # 0 — главный экран
        self.tabs.addWidget(self.home_tab)
        self.tabs.addWidget(LaunchTab())         # 1
        self.tabs.addWidget(ProcessesTab())      # 1
        # ⚠ Новая вкладка твиков вместо простыни FpsTab.
        # 96 настроек разложены по 6 группам с честным ответом,
        # а не вывалены одним списком.
        #
        # Старая FpsTab остаётся в проекте: новая вкладка берёт
        # оттуда метаданные (SECTIONS) и функции применения
        # (APPLY_FUNC). Сам FpsTab в список вкладок не добавляется.
        self.tweaks_tab = TweaksTab()
        self.tabs.addWidget(self.tweaks_tab)   # 2
        self.tabs.addWidget(PingTab())           # 3
        self.tabs.addWidget(TabInterrupts())     # 4
        self.tabs.addWidget(SysInfoTab())        # 5
        self.tabs.addWidget(PrivacyTab())        # 6
        self.tabs.addWidget(DiskTab())           # 7
        self.tabs.addWidget(ServicesTab())       # 8
        self.tabs.addWidget(CleanerTab())        # 9
        self.tabs.addWidget(DiagnosticsTab())    # 10
        self.tabs.addWidget(AutostartTab())      # 11
        self.tabs.addWidget(SysActionsTab())     # 12
        self.tabs.addWidget(MasterTab())         # 13
        self.settings_tab = SettingsTab()
        self.settings_tab.compact_changed.connect(self._on_compact_changed)
        self.settings_tab.tray_changed.connect(self._on_tray_changed)
        self.tabs.addWidget(self.settings_tab)   # 14
        self.tabs.addWidget(BloatTab())          # 15
        self.tabs.addWidget(LaunchTweaksTab())   # 16
        self.tabs.addWidget(DangerTab())         # 17
        self.ultimate_tab = UltimateTab()        # 18
        self.tabs.addWidget(self.ultimate_tab)
        self.nvidia_tab = NvidiaTab()            # 19
        self.tabs.addWidget(self.nvidia_tab)
        self.easy_tab = EasyTab()                 # 20
        self.tabs.addWidget(self.easy_tab)

    def _on_compact_changed(self, state: bool):
        set_compact(state)

    def _on_tray_changed(self, state: bool):
        print(f"[main_window] Сворачивание в трей: {state}")

    def closeEvent(self, event):
        settings = config.load_settings()
        close_to_tray = settings.get("close_to_tray", True)

        if close_to_tray and self.tray is not None:
            event.ignore()
            self.hide()
            try:
                self.tray.notify("Lumen Ultimate", "Свёрнут в трей. Ctrl+Alt+L — открыть.")
            except Exception as e:
                print(f"[main_window] notify: {e}")
        else:
            event.accept()
            if self.tray is not None:
                try:
                    self.tray.tray.hide()
                except Exception:
                    pass
            from PyQt6.QtWidgets import QApplication
            QApplication.quit()

    def _build_topbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("topbar")
        bar.setFixedHeight(theme.TOPBAR_HEIGHT)
        bar.setStyleSheet(f"""
            QFrame#topbar {{
                background-color: rgba(20, 20, 20, 0.75);
                border: none;
                border-bottom: 1px solid {theme.BORDER};
            }}
        """)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(8)

        layout.addStretch()

        self.profile_selector = ProfileSelector()
        self.profile_selector.profile_applied.connect(self._on_profile_applied)
        layout.addWidget(self.profile_selector)

        layout.addSpacing(4)

        # Раньше здесь были три кнопки — «Оптимизация», «Применить ВСЁ»
        # и «Отключить ВСЁ». Все три делали одно и то же и путали.
        # Теперь одна: открывает домашний экран, где всё понятно.
        self.btn_home = QPushButton("🏠  Домой")
        self.btn_home.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_home.setFixedHeight(30)
        self.btn_home.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.ACCENT};
                color: {theme.ACCENT_TEXT};
                border: none;
                border-radius: {theme.RADIUS_SM}px;
                padding: 4px 16px;
                font-weight: 700;
                font-size: {theme.FONT_SMALL}px;
            }}
            QPushButton:hover {{ background-color: {theme.ACCENT_HOVER}; }}
            QPushButton:pressed {{ background-color: {theme.ACCENT_PRESS}; }}
        """)
        self.btn_home.clicked.connect(lambda: self._switch_tab(0))
        layout.addWidget(self.btn_home)

        return bar

    def _on_profile_applied(self, profile_id: str):
        current = self.tabs.currentWidget()
        if hasattr(current, "refresh"):
            try:
                current.refresh()
            except Exception:
                pass
        # настройки изменились — обновляем числа в сайдбаре
        self.refresh_sidebar_counts()

    def showEvent(self, event):
        """Обновляет числа в сайдбаре при каждом показе окна."""
        super().showEvent(event)
        try:
            self.refresh_sidebar_counts()
        except Exception:
            pass

    def _switch_tab(self, index: int):
        self.tabs.setCurrentIndex(index)
        self.sidebar.set_active(index)

    def refresh_sidebar_counts(self):
        """
        Показывает в сайдбаре, сколько настроек включено в разделах.

        ⚠ Зачем: пользователь не мог понять, применено ли что-нибудь,
        пока не заходил внутрь каждой вкладки. Теперь на главном
        экране сразу видно: «Простые настройки · 5», «Профили NVIDIA · 3».

        Считаем по тем ключам, которые реально есть во вкладке —
        иначе число показывало бы настройки, которых пользователь
        не видит, и он бы не поверил счётчику.
        """
        counts = {}

        try:
            tab = self.tabs.widget(21)      # Простые настройки
            if hasattr(tab, "_rows"):
                n = 0
                for row in tab._rows:
                    try:
                        if row.is_applied():
                            n += 1
                    except Exception:
                        pass
                counts[21] = n
        except Exception:
            pass

        try:
            tab = self.tabs.widget(20)      # Профили NVIDIA
            if hasattr(tab, "_rows"):
                n = sum(1 for k, row in tab._rows.items()
                        if not getattr(row, "_is_default", True))
                counts[20] = n
        except Exception:
            pass

        for idx, n in counts.items():
            self.sidebar.set_count(idx, n)

    def _show_master_apply(self):
        # Кнопка «Применить ВСЁ» ведёт на БЕЗОПАСНЫЙ мастер.
        # Старый MasterDialog применял 15 модулей подряд, включая
        # сомнительные твики — для кнопки в топбаре это нельзя.
        from core import safe_master

        reply = QMessageBox.question(
            self, "Оптимизировать систему?",
            safe_master.risk_summary() + "\n\n"
            "Создам точку отката перед изменениями.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._run_safe_in_background()

    def _run_safe_in_background(self):
        """Безопасное применение в фоновом потоке."""
        from PyQt6.QtCore import QThread, QObject, pyqtSignal
        from core import safe_master

        class _W(QObject):
            progress = pyqtSignal(str, int, int)
            finished = pyqtSignal(dict)
            failed = pyqtSignal(str)

            def run(self):
                try:
                    def cb(n, i, t):
                        self.progress.emit(n, i, t)
                    self.finished.emit(
                        safe_master.apply(progress_callback=cb))
                except Exception as e:
                    self.failed.emit(str(e))

        prog = QProgressDialog("Подготовка...", "Отмена", 0, 100, self)
        prog.setWindowTitle("Lumen Ultimate")
        prog.setWindowModality(Qt.WindowModality.ApplicationModal)
        prog.setMinimumDuration(0)
        prog.setAutoClose(False)
        prog.setAutoReset(False)
        prog.setMinimumWidth(380)

        worker = _W()
        thread = QThread(self)
        worker.moveToThread(thread)

        def on_done(result):
            prog.setValue(100)
            prog.close()
            thread.quit()
            ok = len(result.get("ok", []))
            errs = result.get("errors", [])
            msg = f"Готово.\n\nВыполнено: {ok}"
            if errs:
                msg += f"\nОшибок: {len(errs)}"
            if not safe_master.is_admin():
                msg += "\n\nЧасть настроек не применилась — нет прав."
            msg += "\n\nОткатить можно кнопкой «Отключить ВСЁ»."
            QMessageBox.information(self, "Готово", msg)
            cur = self.tabs.currentWidget()
            if hasattr(cur, "refresh"):
                try:
                    cur.refresh()
                except Exception:
                    pass

        def on_failed(err):
            prog.close()
            thread.quit()
            QMessageBox.warning(self, "Ошибка", err)

        worker.progress.connect(
            lambda n, i, t: (prog.setValue(int((i / max(1, t)) * 100)),
                             prog.setLabelText(n)))
        worker.finished.connect(on_done)
        worker.failed.connect(on_failed)
        thread.started.connect(worker.run)
        thread.finished.connect(worker.deleteLater)

        self._safe_thread = thread
        self._safe_worker = worker
        thread.start()

    def _show_master_revert(self):
        reply = QMessageBox.question(
            self, "Подтверждение",
            "⟲ ОТКЛЮЧИТЬ ВСЕ ТВИКИ?\n\nПродолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        d = MasterDialog(mode="revert", parent=self)
        d.exec()

    def _show_quick_optimize(self):
        """Быстрая оптимизация. Кнопка убрана из топбара,
        метод оставлен на случай если вернём."""
        if self._quick_panel is None:
            self._quick_panel = QuickOptimizePanel(self)
        self._quick_panel.show()

    def _fade_in(self):
        self.setWindowOpacity(0.0)
        a = QPropertyAnimation(self, b"windowOpacity")
        a.setDuration(300)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setEasingCurve(QEasingCurve.Type.OutCubic)
        a.start()
        self._wa = a

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_bg_grid"):
            self._bg_grid.setGeometry(0, 0, self.width(), self.height())
            self._bg_grid.lower()
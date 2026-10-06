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
        self.tabs.addWidget(FpsTab())            # 2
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

        self.btn_quick = QPushButton("⚡  Оптимизация")
        self.btn_quick.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_quick.setFixedHeight(30)
        self.btn_quick.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.ACCENT};
                color: {theme.ACCENT_TEXT};
                border: none;
                border-radius: {theme.RADIUS_SM}px;
                padding: 4px 14px;
                font-weight: 700;
                font-size: {theme.FONT_SMALL}px;
            }}
            QPushButton:hover {{ background-color: {theme.ACCENT_HOVER}; }}
            QPushButton:pressed {{ background-color: {theme.ACCENT_PRESS}; }}
        """)
        self.btn_quick.clicked.connect(self._show_quick_optimize)
        layout.addWidget(self.btn_quick)

        self.btn_master = QPushButton("🔥  Применить ВСЁ")
        self.btn_master.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_master.setFixedHeight(30)
        self.btn_master.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.ACCENT};
                color: {theme.ACCENT_TEXT};
                border: none;
                border-radius: {theme.RADIUS_SM}px;
                padding: 4px 14px;
                font-weight: 700;
                font-size: {theme.FONT_SMALL}px;
            }}
            QPushButton:hover {{ background-color: {theme.ACCENT_HOVER}; }}
            QPushButton:pressed {{ background-color: {theme.ACCENT_PRESS}; }}
        """)
        self.btn_master.clicked.connect(self._show_master_apply)
        layout.addWidget(self.btn_master)

        self.btn_revert = QPushButton("⟲  Отключить ВСЁ")
        self.btn_revert.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_revert.setFixedHeight(30)
        self.btn_revert.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {theme.DANGER};
                border: 1px solid {theme.DANGER};
                border-radius: {theme.RADIUS_SM}px;
                padding: 4px 14px;
                font-weight: 700;
                font-size: {theme.FONT_SMALL}px;
            }}
            QPushButton:hover {{
                background-color: {theme.DANGER};
                color: #ffffff;
            }}
        """)
        self.btn_revert.clicked.connect(self._show_master_revert)
        layout.addWidget(self.btn_revert)

        return bar

    def _on_profile_applied(self, profile_id: str):
        current = self.tabs.currentWidget()
        if hasattr(current, "refresh"):
            try:
                current.refresh()
            except Exception:
                pass

    def _switch_tab(self, index: int):
        self.tabs.setCurrentIndex(index)
        self.sidebar.set_active(index)

    def _show_master_apply(self):
        reply = QMessageBox.question(
            self, "Подтверждение",
            "🔥 ПРИМЕНИТЬ ВСЕ ТВИКИ?\n\nПродолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        d = MasterDialog(mode="apply", parent=self)
        d.exec()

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
        if self._quick_panel is None:
            self._quick_panel = QuickOptimizePanel(self)

        btn_pos = self.btn_quick.mapToGlobal(
            self.btn_quick.rect().bottomLeft()
        )
        self._quick_panel.move(btn_pos.x() - 200, btn_pos.y() + 4)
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
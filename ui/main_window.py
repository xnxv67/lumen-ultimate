"""
ui/main_window.py

Главное окно. Согласовано с ui/sidebar.py:

    0. Главная (HomeTab)
    1. Твики GPU и CPU (NvidiaTab)
    2. Задержка ввода (InputLagTab)
    3. Простые настройки (EasyTab)   — открывается карточкой с главной
    4. Настройки программы (SettingsTab)

⚠ Каждый индекс в _TAB_FACTORIES обязан существовать и быть
настоящей вкладкой, а не заглушкой QWidget: пустой индекс —
это кнопка, которая молча ничего не делает (уже было с 20 и 21).
Проверка: _smoke.py, раздел 5.
"""
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFrame,
    QStackedWidget, QPushButton, QApplication
)
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve

from . import theme
from .grid_background import GridBackground
from .widgets import AnimatedStack, set_compact
from .sidebar import Sidebar
from core import config

from .tab_home import HomeTab
from .tab_input_lag import InputLagTab
from .tab_easy import EasyTab
from .profile_selector import ProfileSelector
from core.tray import get_app_icon

try:
    from .tab_nvidia import NvidiaTab
except Exception:
    NvidiaTab = None

try:
    from .tab_settings import SettingsTab
except Exception:
    SettingsTab = None


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.tray = None
        self._built = set()
        self._widgets = {}
        self._init_ui()
        self._fade_in()

    # ------------------------------------------------------------
    # Фабрики вкладок. Индексы соответствуют ui/sidebar.py.
    # ------------------------------------------------------------
    def _make_tab_0(self):
        self.home_tab = HomeTab()
        return self.home_tab

    def _make_tab_1(self):
        if NvidiaTab is None:
            raise RuntimeError("tab_nvidia недоступен")
        self.nvidia_tab = NvidiaTab()
        return self.nvidia_tab

    def _make_tab_2(self):
        self.input_lag_tab = InputLagTab()
        return self.input_lag_tab

    def _make_tab_3(self):
        self.easy_tab = EasyTab()
        return self.easy_tab

    def _make_tab_4(self):
        if SettingsTab is None:
            raise RuntimeError("tab_settings недоступен")
        self.settings_tab = SettingsTab()
        try:
            self.settings_tab.compact_changed.connect(self._on_compact_changed)
        except Exception:
            pass
        try:
            self.settings_tab.tray_changed.connect(self._on_tray_changed)
        except Exception:
            pass
        return self.settings_tab

    _TAB_FACTORIES = (
        _make_tab_0,
        _make_tab_1,
        _make_tab_2,
        _make_tab_3,
        _make_tab_4,
    )

    def _init_ui(self):
        settings = config.load_settings()
        self.setWindowTitle("Lumen Ultimate")
        self.setWindowIcon(get_app_icon())
        self.resize(theme.WINDOW_WIDTH, theme.WINDOW_HEIGHT)
        self.setStyleSheet(theme.get_stylesheet())

        set_compact(settings.get("compact_mode", True))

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

        #🔎 Все вкладки лежат в стеке сразу (заглушки там, где ещё не
        # построены) — иначе currentIndex уезжает относительно
        # индексов сайдбара при ленивой сборке.
        self.tabs = AnimatedStack()
        self.tabs.setStyleSheet("background: transparent;")
        for _ in self._TAB_FACTORIES:
            self.tabs.addWidget(QWidget())
        right.addWidget(self.tabs, 1)
        root.addLayout(right, 1)

        self._switch_tab(0)

    def _build_tab_lazy(self, index: int) -> None:
        if index in self._built:
            return
        if not (0 <= index < len(self._TAB_FACTORIES)):
            return
        try:
            widget = self._TAB_FACTORIES[index](self)
        except Exception as e:
            print(f"[main_window] вкладка {index}: {e}")
            import traceback
            traceback.print_exc()
            return
        old = self.tabs.widget(index)
        if old is not None:
            self.tabs.removeWidget(old)
            old.deleteLater()
        self.tabs.insertWidget(index, widget)
        self.tabs.setCurrentIndex(self._current)
        self._built.add(index)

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
                self.tray.notify("Lumen Ultimate", "Свёрнут в трей.")
            except Exception as e:
                print(f"[main_window] notify: {e}")
        else:
            event.accept()
            if self.tray is not None:
                try:
                    self.tray.tray.hide()
                except Exception:
                    pass
            QApplication.quit()

    def _build_topbar(self) -> QFrame:
        if theme.TOPBAR_HEIGHT <= 0:
            return None
        bar = QFrame()
        bar.setObjectName("topbar")
        bar.setFixedHeight(theme.TOPBAR_HEIGHT)
        bar.setStyleSheet(f"""
            QFrame#topbar {{
                background-color: rgba(5, 5, 6, 0.9);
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
        self.btn_home = QPushButton("Главная")
        self.btn_home.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_home.setFixedHeight(28)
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
        self.refresh_sidebar_counts()

    def showEvent(self, event):
        super().showEvent(event)
        self._switch_tab(0)
        try:
            self.refresh_sidebar_counts()
        except Exception:
            pass

    def _switch_tab(self, index: int):
        self._current = index
        self._build_tab_lazy(index)
        self.tabs.setCurrentIndex(index)
        self.sidebar.set_active(index)

    def refresh_sidebar_counts(self):
        # (index, extractor): NvidiaTab держит _rows как dict
        counts = {}
        try:
            tab = self.tabs.widget(1)
            if tab is not None and hasattr(tab, "_rows"):
                counts[1] = sum(
                    1 for row in tab._rows.values()
                    if not getattr(row, "_is_default", True))
        except Exception:
            pass
        try:
            tab = self.tabs.widget(2)
            if tab is not None and hasattr(tab, "_rows"):
                n = 0
                for row in tab._rows:
                    try:
                        if hasattr(row, "is_applied") and row.is_applied():
                            n += 1
                        elif hasattr(row, "toggle") and row.toggle.isChecked():
                            n += 1
                    except Exception:
                        pass
                counts[2] = n
        except Exception:
            pass
        for idx, n in counts.items():
            self.sidebar.set_count(idx, n)

    def _fade_in(self):
        self.setWindowOpacity(0.0)
        a = QPropertyAnimation(self, b"windowOpacity")
        a.setDuration(250)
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

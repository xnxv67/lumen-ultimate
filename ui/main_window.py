"""
ui/main_window.py
Главное окно + сетка + профили в топбаре + аккордеон-сайдбар.
"""

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFrame, QPushButton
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
from .tab_settings import SettingsTab
from .tab_bloat import BloatTab
from .tab_launch_tweaks import LaunchTweaksTab
from .tab_nvidia import NvidiaTab
from .tab_easy import EasyTab
from .tab_home import HomeTab

from .profile_selector import ProfileSelector

from core.tray import get_app_icon


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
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

        # ⚠ Раньше все 22 вкладки создавались здесь, до показа
        # окна. Часть из них при создании зовёт PowerShell — на
        # этой машине около 40 запусков процесса, и окно
        # открывалось 7–8 секунд, а пользователь думал, что
        # программа зависла.
        #
        # Теперь сначала появляется пустое окно с боковой панелью,
        # и только потом, когда оно уже на экране, создаются
        # вкладки. Окно видно сразу, остальное догружается.
        right.addWidget(self.tabs, 1)

        root.addLayout(right, 1)

        # ⚠ Раньше все 22 вкладки создавались здесь, до показа
        # окна. Часть из них при создании зовёт PowerShell — на
        # этой машине около 40 запусков процесса, и окно
        # открывалось 7–8 секунд. Пользователь успевал решить,
        # что программа зависла.
        #
        # Теперь создаются не все сразу, а по мере надобности:
        # вкладка строится при первом переходе на неё.
        # Домашний экран создаётся сразу — он открывается сразу.
        self._built = set()
        self._build_tab_lazy(0)

    def _build_tab_lazy(self, index: int) -> None:
        """Создаёт вкладку при первом обращении к ней."""
        if index in self._built or index >= len(self._TAB_FACTORIES):
            return
        self._built.add(index)

        # ⚠ QStackedWidget.insertWidget не вставляет «с дырой».
        # Проверено: при двух виджетах вставка на индекс 5 даёт
        # виджет на позиции 2, а не на 5. Из-за этого нумерация
        # ехала и «Профили NVIDIA» открывала Settings.
        #
        # Поэтому добираем пустышками ДО вставки, и после
        # вставки проверяем, что виджет оказался именно там.
        try:
            widget = self._TAB_FACTORIES[index](self)
        except Exception as e:
            print(f"[main_window] вкладка {index}: {e}")
            self._built.discard(index)
            return

        while self.tabs.count() < index:
            self.tabs.addWidget(QWidget())

        self.tabs.insertWidget(index, widget)

        # страховка: если Qt всё-таки сдвинул, чиним порядок
        actual = self.tabs.indexOf(widget)
        if actual != index:
            print(f"[main_window] вкладка {index} попала на "
                  f"позицию {actual} — исправляю")
            self.tabs.removeWidget(widget)
            while self.tabs.count() < index:
                self.tabs.addWidget(QWidget())
            self.tabs.insertWidget(index, widget)

    # ⚠ Порядок вкладок нельзя менять: индексы используются
    # в боковой панели и в refresh_sidebar_counts.
    #
    # Список фабрик, а не готовые виджеты: вкладка создаётся при
    # первом переходе на неё. Раньше все двадцать две строились
    # сразу, до показа окна, и часть из них запускала PowerShell —
    # на этой машине около сорока запусков процесса. Окно
    # открывалось 7–8 секунд, и человек успевал решить, что
    # программа зависла. На скрине это и было: «минуту грузили
    # эти вкладки».
    def _make_tab_0(self):
        self.home_tab = HomeTab()
        return self.home_tab

    def _make_tab_11(self):
        self.settings_tab = SettingsTab()
        self.settings_tab.compact_changed.connect(self._on_compact_changed)
        self.settings_tab.tray_changed.connect(self._on_tray_changed)
        return self.settings_tab

    def _make_tab_17(self):
        """Профили NVIDIA. Позиция 17 по боковой панели."""
        self.nvidia_tab = NvidiaTab()
        return self.nvidia_tab

    def _make_tab_18(self):
        """Простые настройки. Позиция 18 по боковой панели."""
        self.easy_tab = EasyTab()
        return self.easy_tab

    _TAB_FACTORIES = (
        lambda s: s._make_tab_0(),
        lambda s: LaunchTab(),
        lambda s: ProcessesTab(),
        lambda s: TweaksTab(),
        lambda s: PingTab(),
        lambda s: TabInterrupts(),
        lambda s: SysInfoTab(),
        lambda s: PrivacyTab(),
        lambda s: DiskTab(),
        lambda s: ServicesTab(),
        lambda s: CleanerTab(),
        lambda s: DiagnosticsTab(),
        lambda s: AutostartTab(),
        lambda s: SysActionsTab(),
        lambda s: s._make_tab_11(),
        lambda s: BloatTab(),
        lambda s: LaunchTweaksTab(),
        lambda s: s._make_tab_17(),
        lambda s: s._make_tab_18(),
    )

    def _build_tabs(self):
        """Создаёт все вкладки разом.

        ⚠ Оставлено для мест, которым нужны все сразу. Обычный
        переход на вкладку вызывает _build_tab_lazy.
        """
        for i in range(len(self._TAB_FACTORIES)):
            self._build_tab_lazy(i)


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
        # дом��шний экран строим сразу, остальные — по надобности
        self._build_tab_lazy(0)
        try:
            self.refresh_sidebar_counts()
        except Exception:
            pass

    def _switch_tab(self, index: int):
        # вкладка строится при первом обращении
        self._build_tab_lazy(index)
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

        # ⚠ Раньше здесь стояло _build_tab_lazy(...) перед чтением
        # вкладки. Это ломало нумерацию: insertWidget при уже
        # созданной вкладке сдвигает её, и после счётчиков
        # «Простые настройки» оказывались на месте Nvidia, а
        # на их позициях стояли пустые виджеты.
        #
        # Счётчик должен только читать. Если вкладка ещё не
        # создана — счётчика не будет, он появится, когда
        # пользователь туда зайдёт.
        try:
            tab = self.tabs.widget(18)      # Простые настройки
            if tab is not None and hasattr(tab, "_rows"):
                n = 0
                for row in tab._rows:
                    try:
                        if row.is_applied():
                            n += 1
                    except Exception:
                        pass
                counts[18] = n
        except Exception:
            pass

        try:
            tab = self.tabs.widget(17)      # Профили NVIDIA
            if tab is not None and hasattr(tab, "_rows"):
                n = sum(1 for k, row in tab._rows.items()
                        if not getattr(row, "_is_default", True))
                counts[17] = n
        except Exception:
            pass

        for idx, n in counts.items():
            self.sidebar.set_count(idx, n)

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
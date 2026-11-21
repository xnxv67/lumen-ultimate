"""
ui/main_window.py

Главное окно. Согласовано с ui/sidebar.py:

    0.  Домой (HomeTab)
    1.  Запуск (LaunchTab)
    2.  Процессы (ProcessesTab)
    3.  Все твики (TweaksTab) ~100 штук
    4.  Ping (TabPing)
    5.  Прерывания (TabInterrupts)
    6.  Информация о системе (SysInfoTab)
    7.  Приватность, службы, Debloat (PrivacyTab)
    8.  Диск и память (DiskTab)
    9.  Очистка (CleanerTab)
    10. Автозагрузка (AutostartTab)
    11. Действия (SysActionsTab)
    12. Настройки программы (SettingsTab)
    13. Твики запуска (LaunchTweaksTab)
    14. Профили NVIDIA (NvidiaTab)
    15. Задержка ввода (InputLagTab)
    16. Простые настройки (EasyTab)
    17. Оптимизация (OptimizeTab) — 11 разделов первого этапа
    18. Исправления (RepairsTab) — второй этап
    19. Восстановление (BackupsTab) — третий этап

⚠ Каждый индекс в _TAB_FACTORIES обязан существовать и быть
настоящей вкладкой, а не заглушкой QWidget: пустой индекс —
это кнопка, которая молча ничего не делает. Проверка: _smoke.py.
"""
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFrame, QPushButton, QApplication, QMessageBox
)
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve

from . import theme
from .grid_background import GridBackground
from .widgets import AnimatedStack, set_compact, set_animations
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
from .tab_cleaner import CleanerTab
from .tab_autostart import AutostartTab
from .tab_sysactions import SysActionsTab
from .tab_launch_tweaks import LaunchTweaksTab
from .tab_settings import SettingsTab
from .tab_nvidia import NvidiaTab
from .tab_easy import EasyTab
from .tab_input_lag import InputLagTab
from .tab_home import HomeTab
from .tab_optimize import OptimizeTab
from .tab_repairs import RepairsTab
from .tab_backups import BackupsTab

from .profile_selector import ProfileSelector
from .license_tab import LicenseLockedTab
from core import licensing
from core.tray import get_app_icon


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.tray = None
        self._built = set()
        self._widgets = {}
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
        # ⚠ «Режим слабого ПК» читается до создания вкладок, иначе
        # первая же анимация перехода успевает сработать.
        set_animations(not bool(settings.get("low_end_ui", False)))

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
        self._apply_advanced_mode()

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        self.topbar = self._build_topbar()
        right.addWidget(self.topbar)

        self.tabs = AnimatedStack()
        self.tabs.setStyleSheet("background: transparent;")

        # ⚠ Все вкладки лежат в стеке сразу (заглушки там, где ещё
        # не построены) — иначе currentIndex уезжает относительно
        # индексов сайдбара при ленивой сборке, и вкладки
        # «пропадали», когда уходишь и возвращаешься.
        for _ in self._TAB_FACTORIES:
            self.tabs.addWidget(QWidget())
        right.addWidget(self.tabs, 1)
        root.addLayout(right, 1)

        self._current = 0
        self._build_tab_lazy(0)

    # ------------------------------------------------------------
    # Фабрики вкладок. Индексы соответствуют ui/sidebar.py.
    # Вкладка строится при первом переходе на неё — иначе окно
    # открывалось 7-8 секунд, пока строились все 17.
    # ------------------------------------------------------------
    def _make_tab_0(self):
        self.home_tab = HomeTab()
        return self.home_tab

    def _make_tab_12(self):
        self.settings_tab = SettingsTab()
        try:
            self.settings_tab.compact_changed.connect(self._on_compact_changed)
        except Exception:
            pass
        try:
            self.settings_tab.tray_changed.connect(self._on_tray_changed)
        except Exception:
            pass
        try:
            self.settings_tab.appearance_changed.connect(
                self._on_appearance_changed)
        except Exception:
            pass
        try:
            self.settings_tab.advanced_changed.connect(
                self._on_advanced_changed)
        except Exception:
            pass
        return self.settings_tab

    def _make_tab_14(self):
        """Профили NVIDIA. Позиция 14 по боковой панели."""
        self.nvidia_tab = NvidiaTab()
        return self.nvidia_tab

    def _make_tab_16(self):
        """Простые настройки. Позиция 16 по боковой панели."""
        self.easy_tab = EasyTab()
        return self.easy_tab

    _TAB_FACTORIES = (
        lambda s: s._make_tab_0(),      # 0
        lambda s: LaunchTab(),          # 1
        lambda s: ProcessesTab(),       # 2
        lambda s: TweaksTab(),          # 3
        lambda s: PingTab(),            # 4
        lambda s: TabInterrupts(),      # 5
        lambda s: SysInfoTab(),         # 6
        lambda s: PrivacyTab(),         # 7
        lambda s: DiskTab(),            # 8
        lambda s: CleanerTab(),         # 9
        lambda s: AutostartTab(),       # 10
        lambda s: SysActionsTab(),      # 11
        lambda s: s._make_tab_12(),     # 12
        lambda s: LaunchTweaksTab(),    # 13
        lambda s: s._make_tab_14(),     # 14
        lambda s: InputLagTab(),        # 15
        lambda s: s._make_tab_16(),     # 16
        lambda s: OptimizeTab(),        # 17
        lambda s: RepairsTab(),         # 18
        lambda s: BackupsTab(),         # 19
    )

    # Разделы, которые есть только в Ultimate. Без license.key вместо
    # них показывается экран активации, а не пустая вкладка. Free
    # эти разделы вообще не содержит — поэтому Ultimate без ключа
    # ведёт себя как Free, а не как «сломанный Ultimate».
    _PREMIUM_TABS = {
        17: ("optimize", "Оптимизация и твики"),
        18: ("repairs", "Исправления"),
        19: ("backups", "Восстановление"),
    }

    def _build_tab_lazy(self, index: int) -> None:
        if index in self._built:
            return
        if not (0 <= index < len(self._TAB_FACTORIES)):
            return

        try:
            premium = self._PREMIUM_TABS.get(index)
            if premium is not None and not licensing.is_activated():
                feature, title = premium
                widget = LicenseLockedTab(feature=feature, title=title)
            else:
                widget = self._TAB_FACTORIES[index](self)
        except Exception as e:
            # ⚠ Здесь был print и return. В оконной сборке print
            # некуда, ошибка выглядела как пустая вкладка. Теперь
            # traceback всё равно печатается, а заглушка честно
            # показывается пустой до перезапуска.
            print(f"[main_window] вкладка {index}: {e}")
            import traceback
            traceback.print_exc()
            return

        self._widgets[index] = widget
        old = self.tabs.widget(index)
        if old is not None:
            self.tabs.removeWidget(old)
            old.deleteLater()
        self.tabs.insertWidget(index, widget)
        self.tabs.setCurrentIndex(self._current)
        self._built.add(index)

        actual = self.tabs.indexOf(widget)
        if actual != index:
            print(f"[main_window] вкладка {index} попала на позицию "
                  f"{actual} — порядок нарушен")

    def _on_compact_changed(self, state: bool):
        set_compact(state)

    def _on_appearance_changed(self):
        """
        Перечитать внешний вид после тумблеров в настройках.

        ⚠ Настройки уже сохранены вкладкой; здесь не пишем их
        повторно, а только применяем. Два места записи одного ключа
        — это способ разойтись.
        """
        settings = config.load_settings()
        set_compact(bool(settings.get("compact_mode", True)))
        set_animations(not bool(settings.get("low_end_ui", False)))
        if hasattr(self, "home_tab"):
            try:
                self.home_tab.apply_settings()
            except Exception as e:
                print(f"[main_window] home settings: {e}")

    def _on_advanced_changed(self, state: bool):
        self._apply_advanced_mode()

    def _apply_advanced_mode(self):
        settings = config.load_settings()
        try:
            self.sidebar.set_group_visible(
                "Инструменты", bool(settings.get("advanced_mode", True)))
        except Exception as e:
            print(f"[main_window] advanced mode: {e}")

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
            # ⚠ Сначала дожидаемся фоновых операций. Окно можно
            # закрыть в момент, когда «Устройства» или ремонт ещё
            # читают систему. QThread, уничтоженный во время run(),
            # роняет процесс вместо нормального выхода.
            busy = []
            for index in (17, 18, 19):
                tab = self.tabs.widget(index)
                stop = getattr(tab, "stop_workers", None)
                if stop is None:
                    continue
                try:
                    if not stop(3000):
                        busy.append(tab.__class__.__name__)
                except Exception as e:
                    print(f"[main_window] stop_workers: {e}")
            if busy:
                event.ignore()
                QMessageBox.warning(
                    self, "Ещё выполняется",
                    "Дождись окончания операции: "
                    + ", ".join(busy)
                    + ". Закрытие отменено, чтобы не оборвать её "
                      "на середине.")
                return

            # ⚠ Проверка обновлений тоже живёт в QThread. Её таймаут
            # 8 секунд, поэтому ждём чуть больше: иначе выход во
            # время запроса к GitHub уничтожит работающий поток.
            checker = getattr(self, "_update_checker", None)
            if checker is not None:
                try:
                    if checker.isRunning():
                        checker.wait(9000)
                except Exception as e:
                    print(f"[main_window] update checker: {e}")

            event.accept()
            if self.tray is not None:
                try:
                    self.tray.tray.hide()
                except Exception:
                    pass
            QApplication.quit()

    def _build_topbar(self) -> QFrame:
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

        layout.addSpacing(4)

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
        self.refresh_sidebar_counts()

    def showEvent(self, event):
        """Обновляет числа в сайдбаре при каждом показе окна."""
        super().showEvent(event)
        self._build_tab_lazy(0)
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
        """
        Показывает в сайдбаре, сколько настроек включено в разделах.

        Счётчик только читает уже построенные вкладки: если человек
        ещё не заходил в раздел — числа не будет, иначе он не
        поверил бы счётчику.
        """
        counts = {}

        try:
            tab = self.tabs.widget(14)      # Профили NVIDIA
            if tab is not None and hasattr(tab, "_rows"):
                n = sum(1 for k, row in tab._rows.items()
                        if not getattr(row, "_is_default", True))
                counts[14] = n
        except Exception:
            pass

        try:
            tab = self.tabs.widget(16)      # Простые настройки
            if tab is not None and hasattr(tab, "_rows"):
                n = 0
                for row in tab._rows:
                    try:
                        if row.is_applied():
                            n += 1
                    except Exception:
                        pass
                counts[16] = n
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

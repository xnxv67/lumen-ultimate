"""
ui/tab_launch.py
Главная вкладка: лаунчер приложений.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QLineEdit, QStackedWidget, QGraphicsOpacityEffect
)
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QSize

from . import theme
from .widgets import LineButton, PrimaryButton, Card, SectionTitle
from core import apps_manager, icons


class LaunchTab(QWidget):
    def __init__(self):
        super().__init__()
        self.current_index = None
        self.apps = apps_manager.get_all()
        self._init_ui()
        self._refresh_list()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")

        root = QHBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(16)

        # ===== ЛЕВАЯ =====
        left = QVBoxLayout()
        left.setSpacing(8)

        left.addWidget(SectionTitle("Приложения"))

        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍  Поиск...")
        self.search.setFixedWidth(220)
        self.search.textChanged.connect(self._on_search)
        left.addWidget(self.search)

        self.list_w = QListWidget()
        self.list_w.setFixedWidth(220)
        self.list_w.setIconSize(QSize(20, 20))
        self.list_w.itemClicked.connect(self._on_selected)
        left.addWidget(self.list_w)

        btn_add = LineButton("+ Добавить")
        btn_add.clicked.connect(self._on_add)
        left.addWidget(btn_add)

        root.addLayout(left)

        # ===== ПРАВАЯ =====
        right = QVBoxLayout()
        right.setSpacing(0)

        card = Card()
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(32, 32, 32, 32)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background: transparent;")

        empty = QWidget()
        el = QVBoxLayout(empty)
        el.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.setSpacing(8)
        t = QLabel("Выбери программу")
        t.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: 14px;")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        el.addWidget(t)
        self.stack.addWidget(empty)

        self.app_page = QWidget()
        self.app_page.setStyleSheet("background: transparent;")
        apl = QVBoxLayout(self.app_page)
        apl.setContentsMargins(0, 0, 0, 0)
        apl.setSpacing(12)
        apl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.app_icon = QLabel()
        self.app_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.app_icon.setFixedHeight(64)
        apl.addWidget(self.app_icon)

        self.app_name = QLabel("")
        self.app_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.app_name.setStyleSheet(
            f"color: {theme.TEXT}; font-size: 18px; font-weight: 600;"
        )
        apl.addWidget(self.app_name)

        self.app_path = QLabel("")
        self.app_path.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.app_path.setWordWrap(True)
        self.app_path.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 11px;"
        )
        apl.addWidget(self.app_path)

        apl.addSpacing(16)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch()

        self.btn_run = PrimaryButton("▶  Запустить")
        self.btn_run.clicked.connect(self._on_run)
        btns.addWidget(self.btn_run)

        self.btn_rm = LineButton("Удалить", danger=True)
        self.btn_rm.clicked.connect(self._on_remove)
        btns.addWidget(self.btn_rm)

        btns.addStretch()
        apl.addLayout(btns)

        self.stack.addWidget(self.app_page)

        self.eff = QGraphicsOpacityEffect()
        self.eff.setOpacity(1.0)
        self.app_page.setGraphicsEffect(self.eff)

        card_lay.addWidget(self.stack)
        right.addWidget(card, 1)

        root.addLayout(right, 1)

    def refresh(self):
        pass

    def _refresh_list(self, apps=None):
        if apps is None:
            apps = self.apps
        self.list_w.clear()
        for a in apps:
            it = QListWidgetItem(f"  {a['name']}")
            it.setData(Qt.ItemDataRole.UserRole, a)
            ic = icons.get_icon(a["path"])
            if not ic.isNull():
                it.setIcon(ic)
            self.list_w.addItem(it)
        self.stack.setCurrentIndex(0)
        self.current_index = None

    def _on_search(self, text):
        self._refresh_list(apps_manager.search(text))

    def _on_selected(self, item):
        app = item.data(Qt.ItemDataRole.UserRole)
        if not app:
            return
        try:
            self.current_index = self.apps.index(app)
        except ValueError:
            return
        pm = icons.get_pixmap(app["path"], 48)
        if not pm.isNull():
            self.app_icon.setPixmap(pm)
        else:
            self.app_icon.setText(app.get("emoji", "📦"))
            self.app_icon.setStyleSheet("font-size: 42px;")
        self.app_name.setText(app["name"])
        self.app_path.setText(app["path"])
        self.stack.setCurrentIndex(1)
        self.eff.setOpacity(0.0)
        a = QPropertyAnimation(self.eff, b"opacity")
        a.setDuration(220)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setEasingCurve(QEasingCurve.Type.OutCubic)
        a.start()
        self._anim = a

    def _on_add(self):
        r = apps_manager.ask_add_app(self)
        if r:
            self.apps = apps_manager.get_all()
            self._refresh_list()

    def _on_run(self):
        if self.current_index is None:
            return
        apps_manager.launch(self.current_index)

    def _on_remove(self):
        if self.current_index is None:
            return
        if apps_manager.ask_remove_app(self.current_index, self):
            self.apps = apps_manager.get_all()
            self._refresh_list()
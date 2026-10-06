"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QCheckBox, QMessageBox, QScrollArea
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from . import theme
from .widgets import LineButton, PrimaryButton
from core import quick_optimize


OPTIONS = [
    {
        "id": "ram",
        "emoji": "🧠",
        "name": "Очистить RAM (Standby List)",
        "desc": "Освобождает 2-8 ГБ оперативки",
    },
    {
        "id": "temp",
        "emoji": "🌡️",
        "name": "Очистить Temp",
        "desc": "Временные файлы Windows и пользователя",
    },
    {
        "id": "browser",
        "emoji": "🌐",
        "name": "Кэш браузеров",
        "desc": "Chrome, Edge, Firefox, Opera, Yandex",
    },
    {
        "id": "thumbnails",
        "emoji": "🖼️",
        "name": "Кэш миниатюр",
        "desc": "Обновляется автоматически",
    },
    {
        "id": "dns",
        "emoji": "📡",
        "name": "Сбросить DNS",
        "desc": "Ускоряет открытие сайтов",
    },
    {
        "id": "prefetch",
        "emoji": "📁",
        "name": "Очистить Prefetch",
        "desc": "Только .pf файлы, безопасно",
    },
    {
        "id": "recycle",
        "emoji": "🗑️",
        "name": "Очистить корзину",
        "desc": "Безвозвратно удалит содержимое",
    },
]


class OptimizeThread(QThread):
    done = pyqtSignal(dict)

    def __init__(self, options):
        super().__init__()
        self.options = options

    def run(self):
        try:
            result = quick_optimize.run_all(self.options)
            self.done.emit(result)
        except Exception as e:
            print(f"[quick_optimize] thread error: {e}")
            self.done.emit({})


class QuickOptimizePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Popup |
            Qt.WindowType.FramelessWindowHint
        )
        self.setFixedWidth(420)
        self.checkboxes = {}
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet(f"""
            QuickOptimizePanel {{
                background-color: {theme.BG_SIDEBAR};
                border: 1px solid {theme.ACCENT};
                border-radius: {theme.RADIUS}px;
            }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Заголовок
        title = QLabel("⚡  Быстрая оптимизация")
        title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 15px;
            font-weight: 700;
            background: transparent;
        """)
        root.addWidget(title)

        sub = QLabel("Выбери что почистить и нажми кнопку")
        sub.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        root.addWidget(sub)

        # Скролл со списком
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(260)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        items_lay = QVBoxLayout(container)
        items_lay.setContentsMargins(0, 0, 0, 0)
        items_lay.setSpacing(4)

        for opt in OPTIONS:
            items_lay.addWidget(self._make_item(opt))

        items_lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll)

        # RAM инфо
        self.ram_lbl = QLabel()
        self.ram_lbl.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: 11px;
            background: transparent;
        """)
        root.addWidget(self.ram_lbl)
        self._update_ram()

        # Кнопки
        btns = QHBoxLayout()
        btns.setSpacing(8)

        self.btn_run = PrimaryButton("⚡  ОПТИМИЗИРОВАТЬ")
        self.btn_run.clicked.connect(self._run)
        btns.addWidget(self.btn_run, 1)

        btn_all = LineButton("Всё")
        btn_all.clicked.connect(self._select_all)
        btns.addWidget(btn_all)

        btn_none = LineButton("Ничего")
        btn_none.clicked.connect(self._select_none)
        btns.addWidget(btn_none)

        root.addLayout(btns)

    def _make_item(self, opt: dict) -> QFrame:
        row = QFrame()
        row.setStyleSheet(f"""
            QFrame {{
                background-color: {theme.BG_MAIN};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
            }}
        """)
        row.setFixedHeight(46)

        h = QHBoxLayout(row)
        h.setContentsMargins(10, 6, 10, 6)
        h.setSpacing(10)

        cb = QCheckBox()
        cb.setChecked(True)
        cb.setCursor(Qt.CursorShape.PointingHandCursor)
        cb.setStyleSheet(f"""
            QCheckBox::indicator {{
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid {theme.BORDER};
                background-color: {theme.BG_INPUT};
            }}
            QCheckBox::indicator:checked {{
                background-color: {theme.ACCENT};
                border-color: {theme.ACCENT};
            }}
        """)
        h.addWidget(cb)
        self.checkboxes[opt["id"]] = cb

        txt = QVBoxLayout()
        txt.setSpacing(0)

        n = QLabel(f"{opt['emoji']}  {opt['name']}")
        n.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 12px;
            font-weight: 600;
            background: transparent;
        """)
        txt.addWidget(n)

        d = QLabel(opt["desc"])
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 10px;
            background: transparent;
        """)
        txt.addWidget(d)

        h.addLayout(txt, 1)

        return row

    def _update_ram(self):
        info = quick_optimize.get_ram_info()
        self.ram_lbl.setText(
            f"🧠 RAM: {info['used_gb']}/{info['total_gb']} ГБ "
            f"({info['percent']}%)"
        )

    def _select_all(self):
        for cb in self.checkboxes.values():
            cb.setChecked(True)

    def _select_none(self):
        for cb in self.checkboxes.values():
            cb.setChecked(False)

    def _run(self):
        options = {
            k: cb.isChecked() for k, cb in self.checkboxes.items()
        }

        if not any(options.values()):
            QMessageBox.information(self, "Пусто",
                                    "Выбери хотя бы один пункт.")
            return

        self.btn_run.setEnabled(False)
        self.btn_run.setText("⏳  Работаю...")

        self.thread = OptimizeThread(options)
        self.thread.done.connect(self._on_done)
        self.thread.start()

    def _on_done(self, results: dict):
        self.btn_run.setEnabled(True)
        self.btn_run.setText("⚡  ОПТИМИЗИРОВАТЬ")
        self._update_ram()

        if not results:
            QMessageBox.warning(self, "Ошибка",
                                "Ничего не выполнено.")
            return

        lines = []
        for key, r in results.items():
            icon = "✅" if r["ok"] else "⚠️"
            lines.append(f"{icon} {key}: {r['msg']}")

        QMessageBox.information(
            self, "Готово",
            "Результат:\n\n" + "\n".join(lines)
        )

        # Закрываем панель
        self.close()

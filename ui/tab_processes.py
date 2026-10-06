"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer

from . import theme
from .widgets import LineButton
from core import icons, processes


class ProcessesTab(QWidget):
    def __init__(self):
        super().__init__()
        self.filter_mode = "top"
        self._all = []
        self._init_ui()
        self._start_timer()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        self.count_lbl = QLabel("Загрузка...")
        self.count_lbl.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: {theme.FONT_MAIN}px;"
        )
        root.addWidget(self.count_lbl)

        # Фильтры
        f_row = QHBoxLayout()
        f_row.setSpacing(6)
        self.filters = {}
        for key, name in [
            ("top", "Топ-15"),
            ("junk", "Мусор"),
            ("heavy", ">100 МБ"),
            ("all", "Все"),
        ]:
            btn = QPushButton(name)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(28)
            btn.clicked.connect(lambda _, k=key: self._set_filter(k))
            f_row.addWidget(btn)
            self.filters[key] = btn
        f_row.addStretch()

        btn_junk = LineButton("Убить весь мусор", danger=True)
        btn_junk.clicked.connect(self._kill_junk)
        f_row.addWidget(btn_junk)

        root.addLayout(f_row)

        # Скролл
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.pl = QVBoxLayout(self.container)
        self.pl.setContentsMargins(0, 0, 0, 0)
        self.pl.setSpacing(4)
        self.pl.addStretch()

        scroll.setWidget(self.container)
        root.addWidget(scroll, 1)

        self._update_filter_styles()
        self._refresh()

    def _start_timer(self):
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh)
        self.timer.start(5000)

    def _set_filter(self, mode):
        self.filter_mode = mode
        self._update_filter_styles()
        self._render()

    def _update_filter_styles(self):
        active = f"""
            QPushButton {{
                background-color: {theme.BG_ACTIVE};
                color: {theme.TEXT};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
                padding: 4px 12px;
                font-size: {theme.FONT_SMALL}px;
                font-weight: 600;
            }}
        """
        inactive = f"""
            QPushButton {{
                background-color: transparent;
                color: {theme.TEXT_DIM};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
                padding: 4px 12px;
                font-size: {theme.FONT_SMALL}px;
            }}
            QPushButton:hover {{
                background-color: {theme.BG_HOVER};
                color: {theme.TEXT};
            }}
        """
        for key, btn in self.filters.items():
            btn.setStyleSheet(active if key == self.filter_mode else inactive)

    def _refresh(self):
        self._all = processes.get_processes(group=True)
        self._render()

    def _render(self):
        while self.pl.count() > 1:
            it = self.pl.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        all_p = self._all
        if self.filter_mode == "top":
            filtered = processes.filter_top(all_p, 15)
        elif self.filter_mode == "junk":
            filtered = processes.filter_junk(all_p)
        elif self.filter_mode == "heavy":
            filtered = processes.filter_heavy(all_p, 100)
        else:
            filtered = all_p

        total_ram = sum(p["ram_mb"] for p in all_p)
        total_count = sum(p["count"] for p in all_p)
        self.count_lbl.setText(
            f"Запущено: {total_count}  ·  "
            f"RAM: {processes.format_ram(total_ram)}  ·  "
            f"Показано: {len(filtered)}"
        )

        if not filtered:
            empty = QLabel("Нет процессов по фильтру")
            empty.setStyleSheet(
                f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_MAIN}px; "
                f"padding: 40px;"
            )
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.pl.insertWidget(0, empty)
            return

        for p in filtered:
            self.pl.insertWidget(self.pl.count() - 1, self._make_row(p))

    def _make_row(self, p):
        row = QFrame()
        row.setStyleSheet(f"""
            QFrame {{
                background-color: {theme.BG_SIDEBAR};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
            }}
            QFrame:hover {{
                background-color: {theme.BG_HOVER};
            }}
        """)
        row.setFixedHeight(46)

        h = QHBoxLayout(row)
        h.setContentsMargins(10, 6, 10, 6)
        h.setSpacing(10)

        ic = QLabel()
        ic.setFixedSize(24, 24)
        ic.setStyleSheet("background: transparent;")
        if p["path"]:
            pm = icons.get_pixmap(p["path"], 24)
            if not pm.isNull():
                ic.setPixmap(pm)
        h.addWidget(ic)

        name = p["display_name"]
        if p["count"] > 1:
            name += f"  ×{p['count']}"
        n = QLabel(name)
        n.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px;"
        )
        h.addWidget(n)

        h.addStretch()

        s = QLabel(
            f"{p['cpu']:.1f}%   {processes.format_ram(p['ram_mb'])}"
        )
        s.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: {theme.FONT_SMALL}px;"
        )
        h.addWidget(s)

        kb = QPushButton("✕")
        kb.setCursor(Qt.CursorShape.PointingHandCursor)
        kb.setFixedSize(24, 24)
        kb.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {theme.TEXT_MUTED};
                border: none;
                border-radius: 4px;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background-color: {theme.DANGER};
                color: #ffffff;
            }}
        """)
        kb.clicked.connect(
            lambda _, pids=p["pids"], name=p["display_name"]:
            self._kill(pids, name)
        )
        h.addWidget(kb)

        return row

    def _kill(self, pids, name):
        count = len(pids)
        txt = (f"Закрыть «{name}» ({count} процессов)?"
               if count > 1 else f"Закрыть «{name}»?")
        a = QMessageBox.question(
            self, "Закрыть?", txt,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return
        ok, tot = processes.kill_group(pids)
        if ok < tot:
            QMessageBox.warning(
                self, "Не всё закрылось",
                f"Закрыто {ok} из {tot}. Нужны права админа."
            )
        QTimer.singleShot(300, self._refresh)

    def _kill_junk(self):
        junk = processes.filter_junk(self._all)
        if not junk:
            QMessageBox.information(self, "Нечего убивать",
                                    "Мусорных процессов нет")
            return

        total = sum(p["count"] for p in junk)
        ram = sum(p["ram_mb"] for p in junk)

        # Убиваем БЕЗ подтверждения
        ok, tot = processes.kill_all_junk()

        QMessageBox.information(
            self, "Готово",
            f"Закрыто {ok} процессов\n"
            f"Освобождено ~{processes.format_ram(ram)} RAM"
        )
        QTimer.singleShot(500, self._refresh)

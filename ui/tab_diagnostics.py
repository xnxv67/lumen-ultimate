"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QMessageBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle
from core import diagnostics


class DiagThread(QThread):
    done = pyqtSignal(dict)

    def run(self):
        try:
            report = diagnostics.get_full_report()
            self.done.emit(report)
        except Exception as e:
            print(f"[diag] error: {e}")
            self.done.emit({})


class DiagnosticsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # Инфо
        info = Card()
        info.setFixedHeight(50)
        info_lay = QHBoxLayout(info)
        info_lay.setContentsMargins(16, 8, 16, 8)
        i = QLabel("📊  Проверка здоровья системы")
        i.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_MAIN}px;
            background: transparent;
        """)
        info_lay.addWidget(i)
        root.addWidget(info)

        # ===== КАРТОЧКА С ОЦЕНКОЙ =====
        score_card = Card()
        score_card.setFixedHeight(120)
        score_lay = QVBoxLayout(score_card)
        score_lay.setContentsMargins(20, 16, 20, 16)
        score_lay.setSpacing(4)
        score_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.score_lbl = QLabel("—")
        self.score_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.score_lbl.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 40px;
            font-weight: 700;
            background: transparent;
        """)
        score_lay.addWidget(self.score_lbl)

        self.score_status = QLabel("Проверяю...")
        self.score_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.score_status.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_MAIN}px;
            background: transparent;
        """)
        score_lay.addWidget(self.score_status)

        root.addWidget(score_card)

        # ===== СКРОЛЛ С ИНФО =====
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.info_lay = QVBoxLayout(self.container)
        self.info_lay.setContentsMargins(0, 0, 0, 0)
        self.info_lay.setSpacing(10)
        self.info_lay.addStretch()

        scroll.setWidget(self.container)
        root.addWidget(scroll, 1)

        # ===== КНОПКИ =====
        btns = QHBoxLayout()
        btns.setSpacing(8)

        btn_refresh = PrimaryButton("🔄  Обновить")
        btn_refresh.clicked.connect(self._start)
        btns.addWidget(btn_refresh, 1)

        root.addLayout(btns)

    def _start(self):
        self.score_lbl.setText("...")
        self.score_status.setText("Проверяю систему")

        self.thread = DiagThread(self)
        self.thread.done.connect(self._on_done)
        self.thread.start()

    def _on_done(self, report: dict):
        if not report:
            self.score_lbl.setText("—")
            self.score_status.setText("Ошибка диагностики")
            return

        health = report.get("health", {})
        score = health.get("score", 0)
        label = health.get("label", "—")
        level = health.get("level", "good")

        # Цвет оценки
        colors = {
            "excellent": theme.SUCCESS,
            "good": theme.ACCENT,
            "warning": "#f5a524",
            "critical": theme.DANGER,
        }
        color = colors.get(level, theme.TEXT)

        self.score_lbl.setText(str(score))
        self.score_lbl.setStyleSheet(f"""
            color: {color};
            font-size: 40px;
            font-weight: 700;
            background: transparent;
        """)
        self.score_status.setText(label)

        # Перерисовываем инфо
        self._render(report, health)

    def _render(self, report: dict, health: dict):
        # Чистим
        while self.info_lay.count() > 1:
            it = self.info_lay.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        # ===== ПРОБЛЕМЫ =====
        issues = health.get("issues", [])
        if issues:
            card = self._make_issues_card(issues)
            self.info_lay.insertWidget(self.info_lay.count() - 1, card)

        # ===== СИСТЕМА =====
        sys_info = report.get("system", {})
        sys_card = self._make_section("💻 Система", [
            ("ОС", sys_info.get("os", "—")),
            ("CPU", f"{sys_info.get('cpu', '—')}  ({sys_info.get('cores', 0)} ядер)"),
            ("RAM", f"{sys_info.get('ram_gb', 0)} ГБ"),
            ("Uptime", sys_info.get("uptime", "—")),
        ])
        self.info_lay.insertWidget(self.info_lay.count() - 1, sys_card)

        # ===== ДИСКИ =====
        disks = report.get("disks", [])
        if disks:
            disk_items = []
            for d in disks:
                status = "✅" if d["health"] in ("Healthy", "Здоров") else "⚠️"
                disk_items.append((
                    f"{status} {d['name']}",
                    f"{d['type']}  ·  {d['size_gb']} ГБ  ·  {d['health']}"
                ))
            disk_card = self._make_section("💽 Диски", disk_items)
            self.info_lay.insertWidget(self.info_lay.count() - 1, disk_card)

        # ===== СЛУЖБЫ =====
        services = report.get("services", [])
        if services:
            running = [s for s in services if s["state"] == "running"]
            svc_items = []
            for s in services:
                icon = "🟢" if s["state"] == "running" else "⚪"
                svc_items.append((f"{icon} {s['name']}", s["desc"]))
            svc_card = self._make_section(
                f"⚙️ Службы ({len(running)} активны)", svc_items
            )
            self.info_lay.insertWidget(self.info_lay.count() - 1, svc_card)

        # ===== ДРАЙВЕРЫ С ОШИБКАМИ =====
        drivers = report.get("drivers", [])
        if drivers:
            drv_items = []
            for d in drivers[:5]:
                drv_items.append((f"⚠️ {d['name']}", f"Код ошибки: {d['error_code']}"))
            drv_card = self._make_section(
                f"🔧 Проблемные драйверы ({len(drivers)})", drv_items
            )
            self.info_lay.insertWidget(self.info_lay.count() - 1, drv_card)

    def _make_issues_card(self, issues: list) -> QFrame:
        """Карточка с проблемами."""
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(229, 72, 77, 30);
                border: 1px solid {theme.DANGER};
                border-radius: {theme.RADIUS}px;
            }}
        """)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(6)

        t = QLabel("⚠️  Найдены проблемы")
        t.setStyleSheet(f"""
            color: {theme.DANGER};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        lay.addWidget(t)

        for issue in issues:
            lbl = QLabel(f"•  {issue}")
            lbl.setWordWrap(True)
            lbl.setStyleSheet(f"""
                color: {theme.TEXT};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            """)
            lay.addWidget(lbl)

        return card

    def _make_section(self, title: str, items: list[tuple]) -> QFrame:
        """Секция с информацией."""
        card = QFrame()
        card.setStyleSheet(f"""
            QFrame {{
                background-color: {theme.BG_SIDEBAR};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
            }}
        """)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)

        t = QLabel(title)
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        lay.addWidget(t)

        for name, value in items:
            row = QHBoxLayout()
            row.setSpacing(8)

            n = QLabel(str(name))
            n.setStyleSheet(f"""
                color: {theme.TEXT_DIM};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            """)
            n.setMinimumWidth(200)
            row.addWidget(n)

            v = QLabel(str(value))
            v.setWordWrap(True)
            v.setStyleSheet(f"""
                color: {theme.TEXT};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            """)
            row.addWidget(v, 1)

            lay.addLayout(row)

        return card

    def showEvent(self, event):
        """
        Запускает сбор данных только когда вкладку открыли.

        ⚠ Раньше работа начиналась в __init__, а вкладки создаются
        все сразу при сборке окна. Три вкладки дёргали PowerShell
        до появления окна: 43 вызова, 4–7 секунд молчания, и
        пользователь успевал решить, что программа зависла.

        Теперь пока вкладку не открыли — она ничего не делает.
        """
        super().showEvent(event)
        if not getattr(self, "_lazy_started", False):
            self._lazy_started = True
            QTimer.singleShot(0, self._start)

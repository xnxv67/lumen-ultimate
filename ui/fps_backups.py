"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QPushButton, QMessageBox, QInputDialog
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle
from core import backup_manager


class BackupsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._init_ui()
        self._refresh()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # Инфо
        info = Card()
        info.setFixedHeight(60)
        info_lay = QVBoxLayout(info)
        info_lay.setContentsMargins(16, 8, 16, 8)
        info_lay.setSpacing(2)

        t = QLabel("🛡️  Точки восстановления")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        info_lay.addWidget(t)

        d = QLabel("Оригинал создаётся один раз и не удаляется")
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        info_lay.addWidget(d)

        root.addWidget(info)

        root.addWidget(SectionTitle("Сохранённые точки"))

        # Скролл со списком
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.list_lay = QVBoxLayout(self.container)
        self.list_lay.setContentsMargins(0, 0, 0, 0)
        self.list_lay.setSpacing(6)
        self.list_lay.addStretch()

        scroll.setWidget(self.container)
        root.addWidget(scroll, 1)

        # Кнопки внизу
        btns = QHBoxLayout()
        btns.setSpacing(8)

        btn_create = PrimaryButton("+ Создать точку")
        btn_create.clicked.connect(self._create_point)
        btns.addWidget(btn_create, 1)

        btn_cleanup = LineButton("Очистить старые")
        btn_cleanup.clicked.connect(self._cleanup)
        btns.addWidget(btn_cleanup)

        root.addLayout(btns)

    def _refresh(self):
        while self.list_lay.count() > 1:
            it = self.list_lay.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        backups = backup_manager.list_backups()

        if not backups:
            empty = QLabel("Нет сохранённых точек.\nНажми «Создать точку».")
            empty.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_MAIN}px;
                padding: 40px;
                background: transparent;
            """)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.list_lay.insertWidget(0, empty)
            return

        for b in backups:
            row = self._make_row(b)
            self.list_lay.insertWidget(self.list_lay.count() - 1, row)

    def _make_row(self, b: dict) -> QFrame:
        row = QFrame()
        is_orig = b.get("is_original", False)

        if is_orig:
            border = theme.ACCENT
            bg = "rgba(186, 66, 255, 30)"
        else:
            border = theme.BORDER
            bg = theme.BG_SIDEBAR

        row.setStyleSheet(f"""
            QFrame {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: {theme.RADIUS}px;
            }}
        """)
        row.setFixedHeight(58)

        h = QHBoxLayout(row)
        h.setContentsMargins(14, 8, 14, 8)
        h.setSpacing(10)

        icon = "🔒" if is_orig else "📌"
        ic = QLabel(icon)
        ic.setStyleSheet("font-size: 18px; background: transparent;")
        h.addWidget(ic)

        txt = QVBoxLayout()
        txt.setSpacing(1)

        name_text = "ОРИГИНАЛ" if is_orig else (b["name"] or "Точка")

        n = QLabel(name_text)
        n.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        txt.addWidget(n)

        d = QLabel(b["date"])
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        txt.addWidget(d)

        h.addLayout(txt, 1)

        btn_restore = QPushButton("Восстановить")
        btn_restore.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_restore.setFixedHeight(28)
        btn_restore.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {theme.ACCENT};
                border: 1px solid {theme.ACCENT};
                border-radius: {theme.RADIUS}px;
                padding: 2px 12px;
                font-size: {theme.FONT_SMALL}px;
            }}
            QPushButton:hover {{
                background-color: {theme.ACCENT};
                color: #ffffff;
            }}
        """)
        btn_restore.clicked.connect(
            lambda _, f=b["file"], n=name_text: self._restore(f, n)
        )
        h.addWidget(btn_restore)

        if not is_orig:
            btn_del = QPushButton("✕")
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.setFixedSize(28, 28)
            btn_del.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {theme.TEXT_MUTED};
                    border: none;
                    border-radius: {theme.RADIUS}px;
                }}
                QPushButton:hover {{
                    background-color: {theme.DANGER};
                    color: #ffffff;
                }}
            """)
            btn_del.clicked.connect(
                lambda _, f=b["file"]: self._delete(f)
            )
            h.addWidget(btn_del)

        return row

    def _create_point(self):
        name, ok = QInputDialog.getText(
            self, "Создать точку",
            "Название (например «До гейминга»):"
        )
        if not ok:
            return
        backup_manager.create_backup(name or "Точка")
        self._refresh()
        QMessageBox.information(self, "Готово", "Точка создана.")

    def _restore(self, filename: str, name: str):
        a = QMessageBox.question(
            self, "Восстановить?",
            f"Восстановить состояние из «{name}»?\n\n"
            f"Все твики вернутся к этой точке.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        ok, msg = backup_manager.restore(filename)
        if ok:
            QMessageBox.information(
                self, "Готово",
                f"Восстановлено!\n{msg}\n\n"
                f"Перезагрузи ПК для полного эффекта."
            )
        else:
            QMessageBox.warning(self, "Ошибка", msg)

    def _delete(self, filename: str):
        a = QMessageBox.question(
            self, "Удалить?",
            "Удалить эту точку восстановления?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return
        backup_manager.delete_backup(filename)
        self._refresh()

    def _cleanup(self):
        a = QMessageBox.question(
            self, "Очистить?",
            "Удалить все точки кроме ОРИГИНАЛА?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return
        backup_manager.clear_old_backups()
        self._refresh()

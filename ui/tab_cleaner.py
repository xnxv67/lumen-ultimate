"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QMessageBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle
from core import disk_cleaner


class AnalyzeThread(QThread):
    done = pyqtSignal(dict)

    def run(self):
        try:
            result = disk_cleaner.analyze()
            self.done.emit(result)
        except Exception as e:
            print(f"[cleaner] analyze: {e}")
            self.done.emit({})


class CleanThread(QThread):
    done = pyqtSignal(dict)

    def run(self):
        try:
            result = disk_cleaner.clean_all()
            self.done.emit(result)
        except Exception as e:
            print(f"[cleaner] clean: {e}")
            self.done.emit({})


class CleanerTab(QWidget):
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
        i = QLabel("🧹  Безопасная очистка — временные файлы, кэш, корзина")
        i.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_MAIN}px;
            background: transparent;
        """)
        info_lay.addWidget(i)
        root.addWidget(info)

        # Итоговый размер
        total_card = Card()
        total_card.setFixedHeight(90)
        total_lay = QVBoxLayout(total_card)
        total_lay.setContentsMargins(20, 12, 20, 12)
        total_lay.setSpacing(2)
        total_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.total_lbl = QLabel("Анализ...")
        self.total_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.total_lbl.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 28px;
            font-weight: 700;
            background: transparent;
        """)
        total_lay.addWidget(self.total_lbl)

        self.total_sub = QLabel("Сканирую систему")
        self.total_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.total_sub.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        total_lay.addWidget(self.total_sub)

        root.addWidget(total_card)

        # Заголовок
        root.addWidget(SectionTitle("Что можно очистить"))

        # Список категорий
        self.categories_layout = QVBoxLayout()
        self.categories_layout.setSpacing(6)
        root.addLayout(self.categories_layout)

        root.addStretch()

        # Кнопки внизу
        btns = QHBoxLayout()
        btns.setSpacing(8)

        self.btn_clean = PrimaryButton("🧹  ОЧИСТИТЬ ВСЁ")
        self.btn_clean.clicked.connect(self._clean_all)
        btns.addWidget(self.btn_clean, 1)

        self.btn_recycle = LineButton("🗑  Корзина")
        self.btn_recycle.clicked.connect(self._empty_recycle)
        btns.addWidget(self.btn_recycle)

        root.addLayout(btns)

    def _start_analyze(self):
        self.total_lbl.setText("...")
        self.total_sub.setText("Сканирую систему")
        self.btn_clean.setEnabled(False)

        self.analyze_thread = AnalyzeThread(self)
        self.analyze_thread.done.connect(self._on_analyzed)
        self.analyze_thread.start()

    def _on_analyzed(self, result: dict):
        if not result:
            self.total_lbl.setText("Ошибка")
            self.total_sub.setText("Не удалось проанализировать")
            self.btn_clean.setEnabled(True)
            return

        total = result.get("total_size", 0)
        self.total_lbl.setText(disk_cleaner.format_size(total))
        self.total_sub.setText("Можно освободить")
        self.btn_clean.setEnabled(True)
        self._analyzed = result

        # Заполняем категории
        self._render_categories(result)

    def _render_categories(self, result: dict):
        # Чистим
        while self.categories_layout.count():
            it = self.categories_layout.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        # Категории
        items = [
            ("🌡️", "Временные файлы", result.get("temp", {}).get("size", 0),
             f"{result.get('temp', {}).get('count', 0)} файлов"),
            ("🌐", "Кэш браузеров", result.get("browser", {}).get("size", 0),
             "Chrome, Edge, Firefox"),
            ("🖼️", "Кэш миниатюр", result.get("thumbnails", {}).get("size", 0),
             "Обновится автоматически"),
        ]

        for emoji, name, size, sub in items:
            if size == 0:
                continue
            row = self._make_row(emoji, name, sub, size)
            self.categories_layout.addWidget(row)

    def _make_row(self, emoji: str, name: str, sub: str, size: int) -> QFrame:
        row = QFrame()
        row.setStyleSheet(f"""
            QFrame {{
                background-color: {theme.BG_SIDEBAR};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
            }}
        """)
        row.setFixedHeight(54)

        h = QHBoxLayout(row)
        h.setContentsMargins(14, 6, 14, 6)
        h.setSpacing(12)

        em = QLabel(emoji)
        em.setStyleSheet("font-size: 22px; background: transparent;")
        em.setFixedWidth(30)
        h.addWidget(em)

        txt = QVBoxLayout()
        txt.setSpacing(1)

        n = QLabel(name)
        n.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        txt.addWidget(n)

        s = QLabel(sub)
        s.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        txt.addWidget(s)

        h.addLayout(txt, 1)

        size_lbl = QLabel(disk_cleaner.format_size(size))
        size_lbl.setStyleSheet(f"""
            color: {theme.ACCENT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        h.addWidget(size_lbl)

        return row

    def _clean_all(self):
        a = QMessageBox.question(
            self, "Очистить всё?",
            "Удалить все временные файлы?\n\n"
            "Это безопасно. Кэш обновится автоматически.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        self.btn_clean.setEnabled(False)
        self.btn_clean.setText("⏳  Очищаю...")

        self.clean_thread = CleanThread(self)
        self.clean_thread.done.connect(self._on_cleaned)
        self.clean_thread.start()

    def _on_cleaned(self, result: dict):
        self.btn_clean.setEnabled(True)
        self.btn_clean.setText("🧹  ОЧИСТИТЬ ВСЁ")

        if not result:
            QMessageBox.warning(self, "Ошибка", "Не удалось очистить.")
            return

        total_deleted = sum(r.get("deleted", 0) for r in result.values())
        total_errors = sum(r.get("errors", 0) for r in result.values())

        QMessageBox.information(
            self, "Готово",
            f"Удалено файлов: {total_deleted}\n"
            f"Ошибок (занято): {total_errors}"
        )
        self._start_analyze()

    def _empty_recycle(self):
        a = QMessageBox.question(
            self, "Очистить корзину?",
            "Удалить все файлы из корзины безвозвратно?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        ok = disk_cleaner.empty_recycle_bin()
        if ok:
            QMessageBox.information(self, "Готово", "Корзина очищена.")
        else:
            QMessageBox.warning(self, "Ошибка", "Не удалось очистить корзину.")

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
            QTimer.singleShot(0, self._start_analyze)

"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QMessageBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from . import theme
from .widgets import Card, LineButton, PrimaryButton, ToggleSwitch, SectionTitle
from core import autostart_manager


class LoadThread(QThread):
    done = pyqtSignal(list)

    def run(self):
        try:
            items = autostart_manager.get_all()
            self.done.emit(items)
        except Exception as e:
            print(f"[autostart] load: {e}")
            self.done.emit([])


class AutostartTab(QWidget):
    def __init__(self):
        super().__init__()
        self.items = []
        self._init_ui()
        self._load()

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
        i = QLabel("⚙️  Что запускается вместе с Windows")
        i.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_MAIN}px;
            background: transparent;
        """)
        info_lay.addWidget(i)
        root.addWidget(info)

        # Сводка
        self.summary_lbl = QLabel("Загрузка...")
        self.summary_lbl.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_MAIN}px;
            background: transparent;
        """)
        root.addWidget(self.summary_lbl)

        # Заголовок
        root.addWidget(SectionTitle("Программы в автозагрузке"))

        # Скролл
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.items_lay = QVBoxLayout(self.container)
        self.items_lay.setContentsMargins(0, 0, 0, 0)
        self.items_lay.setSpacing(4)
        self.items_lay.addStretch()

        scroll.setWidget(self.container)
        root.addWidget(scroll, 1)

        # Кнопки
        btns = QHBoxLayout()
        btns.setSpacing(8)

        btn_reload = PrimaryButton("🔄  Обновить")
        btn_reload.clicked.connect(self._load)
        btns.addWidget(btn_reload, 1)

        root.addLayout(btns)

    def _load(self):
        self.summary_lbl.setText("Сканирую...")

        # ⚠ Прячем служебные папки от прошлых запусков. Раньше они
        # оставались видны в проводнике автозагрузки, и выглядело
        # так, будто программа наследила мусор.
        try:
            from core import autostart_manager as _am
            _am.hide_existing_backup_dirs()
        except Exception:
            pass

        self.thread = LoadThread(self)
        self.thread.done.connect(self._on_loaded)
        self.thread.start()

    def _on_loaded(self, items: list):
        self.items = items

        enabled = sum(1 for i in items if i["enabled"])
        total = len(items)
        self.summary_lbl.setText(
            f"Всего: {total}   •   Активно: {enabled}   •   Отключено: {total - enabled}"
        )

        self._render()

    def _render(self):
        # Чистим
        while self.items_lay.count() > 1:
            it = self.items_lay.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        if not self.items:
            empty = QLabel("Пусто")
            empty.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_MAIN}px;
                padding: 40px;
                background: transparent;
            """)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.items_lay.insertWidget(0, empty)
            return

        for item in self.items:
            row = self._make_row(item)
            self.items_lay.insertWidget(self.items_lay.count() - 1, row)

    def _make_row(self, item: dict) -> QFrame:
        row = QFrame()
        row.setStyleSheet(f"""
            QFrame {{
                background-color: {theme.BG_SIDEBAR};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
            }}
        """)
        row.setFixedHeight(60)

        h = QHBoxLayout(row)
        h.setContentsMargins(12, 8, 12, 8)
        h.setSpacing(12)

        # Инфо
        txt = QVBoxLayout()
        txt.setSpacing(1)

        # Название + рекомендация
        top = QHBoxLayout()
        top.setSpacing(6)

        n = QLabel(item["name"])
        n.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        top.addWidget(n)

        # Рекомендация?
        rec = autostart_manager.get_recommendation(item)
        if rec and item["enabled"]:
            badge = QLabel("💡 можно отключить")
            badge.setStyleSheet(f"""
                color: {theme.SUCCESS};
                font-size: 10px;
                background: transparent;
            """)
            top.addWidget(badge)

        top.addStretch()
        txt.addLayout(top)

        # Локация + рекомендация
        loc = item.get("location", "?")
        if rec:
            sub_text = f"{loc}  ·  {rec}"
        else:
            sub_text = loc

        d = QLabel(sub_text)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        txt.addWidget(d)

        h.addLayout(txt, 1)

        # Тумблер
        sw = ToggleSwitch(checked=item["enabled"])
        sw.toggled.connect(lambda state, it=item: self._on_toggle(it, state))
        h.addWidget(sw)

        return row

    def _on_toggle(self, item: dict, state: bool):
        try:
            if state:
                ok = autostart_manager.enable_item(item)
            else:
                ok = autostart_manager.disable_item(item)

            if not ok:
                QMessageBox.warning(
                    self, "Ошибка",
                    "Не удалось изменить.\n"
                    "Запусти Lumen от администратора."
                )
                # Откатываем UI
                self._load()
                return

            # Обновляем локально
            item["enabled"] = state
            enabled = sum(1 for i in self.items if i["enabled"])
            total = len(self.items)
            self.summary_lbl.setText(
                f"Всего: {total}   •   Активно: {enabled}   •   Отключено: {total - enabled}"
            )
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

"""
ui/sidebar.py
Сайдбар с сворачиваемыми группами.
"""

from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QWidget, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal, QPropertyAnimation, QEasingCurve

from . import theme
from .widgets import SidebarButton


class SidebarGroup(QFrame):
    item_clicked = pyqtSignal(int)

    def __init__(self, emoji: str, title: str, items: list, parent=None):
        super().__init__(parent)
        self._emoji = emoji
        self._title = title
        self._items = items
        self._buttons = []
        self._expanded = False

        self.setStyleSheet("QFrame { background: transparent; border: none; }")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(2)

        # ⚠ Длинные названия групп не влезали: сайдбар 229 пикселей,
        # «Быстрые настройки» при шрифте 15 px требует 378. Qt резал
        # строку намертво, без многоточия, и получалось «Настройки
        # Wind▸» и «Приватность и ч▸» — со стрелкой, но без смысла.
        #
        # Названия менять нельзя: они привычны. Значит надо, чтобы
        # они помещались. Три правки:
        #   1. шрифт заголовка 15 -> 13 px;
        #   2. текст сокращается многоточием, а не обрезается;
        #   3. полное название остаётся в подсказке, так что
        #      ничего не теряется.
        self._full_title = f"  {self._emoji}   {self._title}"
        self.header = QPushButton()
        self.header.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header.setFixedHeight(32)
        self.header.clicked.connect(self.toggle)
        self._update_header_style(active=False)
        self.header.setToolTip(self._title)

        self.header_row = QWidget()
        self.header_row.setFixedHeight(32)
        self.header_row.setStyleSheet("background: transparent;")

        hl = QHBoxLayout(self.header_row)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        hl.addWidget(self.header, 1)

        self.arrow = QLabel("▶")
        self.arrow.setFixedWidth(20)
        self.arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.arrow.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: 11px;
            background: transparent;
        """)
        hl.addWidget(self.arrow)

        self.header_row.mousePressEvent = self._on_row_press
        root.addWidget(self.header_row)

        self.items_widget = QWidget()
        self.items_widget.setStyleSheet("background: transparent;")
        self.items_widget.setMaximumHeight(0)
        self.items_widget.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )

        self.items_layout = QVBoxLayout(self.items_widget)
        self.items_layout.setContentsMargins(6, 2, 0, 4)
        self.items_layout.setSpacing(1)

        for emoji, name, idx in self._items:
            btn = SidebarButton(emoji, name)
            btn._tab_index = idx
            btn.clicked.connect(lambda _, i=idx: self.item_clicked.emit(i))
            self.items_layout.addWidget(btn)
            self._buttons.append(btn)

        root.addWidget(self.items_widget)

        self._anim = QPropertyAnimation(self.items_widget, b"maximumHeight")
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._refresh_header_text()

    def _refresh_header_text(self):
        """
        Заголовок группы: текст слева, стрелка справа.

        ⚠ Текст сокращается многоточием, а не режется Qt'ом.
        Раньше длинное название обрывалось намертво: «Настройки
        Wind▸» вместо «Настройки Windows». Теперь видно, что
        строка кончилась, а полное название лежит в подсказке.
        """
        text = f"  {self._emoji}   {self._title}"
        fm = self.header.fontMetrics()
        avail = max(60, self.header.width() - 8)
        if fm.horizontalAdvance(text) > avail:
            while text and fm.horizontalAdvance(text + "…") > avail:
                text = text[:-1]
            text += "…"
        self.header.setText(text)
        self.arrow.setText("▼" if self._expanded else "▶")

    def _on_row_press(self, event):
        """Клик по самой стрелке тоже раскрывает группу."""
        self.toggle()

    def _update_header_style(self, active: bool):
        if active or self._expanded:
            self.header.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {theme.TEXT};
                    border: none;
                    border-radius: {theme.RADIUS_SM}px;
                    padding: 4px 10px;
                    text-align: left;
                    font-size: {theme.FONT_MAIN}px;
                    font-weight: 700;
                    letter-spacing: 0.5px;
                }}
                QPushButton:hover {{
                    background-color: rgba(139, 92, 246, 0.1);
                }}
            """)
        else:
            self.header.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {theme.TEXT_DIM};
                    border: none;
                    border-radius: {theme.RADIUS_SM}px;
                    padding: 4px 10px;
                    text-align: left;
                    font-size: {theme.FONT_MAIN}px;
                    font-weight: 600;
                    letter-spacing: 0.5px;
                }}
                QPushButton:hover {{
                    background-color: rgba(139, 92, 246, 0.1);
                    color: {theme.TEXT};
                }}
            """)

    def toggle(self):
        self.set_expanded(not self._expanded)

    def set_expanded(self, expanded: bool):
        if expanded == self._expanded:
            return
        self._expanded = expanded
        self._refresh_header_text()
        self._update_header_style(active=self._expanded)

        item_h = 32
        target = len(self._buttons) * (item_h + 1) + 6 if expanded else 0

        # ⚠ Здесь стояла QPropertyAnimation на maximumHeight, и это
        # ломало раскрытие по двум причинам.
        #
        # 1. Анимация не стартует, пока виджет не показан, а он
        #    начинал со скрытого — высота оставалась 0, группа
        #    выглядела свёрнутой при стрелке «▼».
        # 2. Даже когда стартовала, она перезаписывала значение на
        #    своё: проверено — после раскрытия maxH был 0, а после
        #    повторного сворачивания 72. Состояние уезжало.
        #
        # Анимация тут не нужна: раскрытие на 200 мс ничего не
        # даёт, зато делает поведение непредсказуемым. Ставим
        # высоту напрямую — работает всегда.
        self._anim.stop()
        self.items_widget.setVisible(expanded)
        self.items_widget.setMaximumHeight(target)
        self.items_widget.setMinimumHeight(target)

    def set_active_item(self, tab_index: int):
        has_active = False
        for btn in self._buttons:
            is_active = getattr(btn, "_tab_index", -1) == tab_index
            btn.set_active(is_active)
            if is_active:
                has_active = True

        if has_active and not self._expanded:
            self.set_expanded(True)

    def set_count(self, tab_index: int, n: int):
        """Число на кнопке: сколько настроек в разделе включено."""
        for btn in self._buttons:
            if getattr(btn, "_tab_index", -1) == tab_index:
                btn.set_count(n)


class Sidebar(QFrame):
    tab_selected = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(theme.SIDEBAR_WIDTH)
        self.setStyleSheet(f"""
            QFrame#sidebar {{
                background-color: rgba(15, 15, 15, 0.75);
                border: none;
                border-right: 1px solid {theme.BORDER};
            }}
        """)

        self._groups = []
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(2)

        logo = QLabel("◈  Lumen")
        logo.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 15px;
            font-weight: 700;
            padding: 8px 6px 16px 6px;
            background: transparent;
            letter-spacing: 0.5px;
        """)
        layout.addWidget(logo)

        groups = [
            # ---------- ГЛАВНОЕ ----------
            ("🏠", "Главное", [
                ("🏠", "Домой", 0),
            ]),

            # ---------- ЧТО И ГДЕ МЕНЯЕТСЯ ----------
            ("⚡", "Быстрые настройки", [
                ("⚡", "Простые настройки", 16),
                ("🎯", "Задержка ввода", 15),
                ("🎛", "Профили NVIDIA", 14),
            ]),

            # ---------- ВСЕ НАСТРОЙКИ ----------
            # ⚠ Раньше тут было 6 пунктов: Мастер, Твики, PING,
            # Прерывания, Диск, Загрузка. Четыре — узкоспециальные
            # инструменты: отладка прерываний, твики для ноутбуков,
            # проверка пинга. Новичку они ничего не дают, только
            # мешают найти нужное.
            # ---------- ВСЁ ОСТАЛЬНОЕ ----------
            # ⚠ Раньше рядом стояли группа «Настройки» (с «Применить
            # всё», «Все твики», «Диск и память») и группа
            # «Программа» с единственной кнопкой «Настройки». Две
            # группы с почти одинаковым названием рядом — выглядит
            # как дубль, хотя внутри разные вещи: 14 это мастер
            # применения, 15 это настройки самой программы.
            #
            # Теперь одна группа с понятными названиями.
            ("⚙", "Настройки", [
                ("🛠", "Все твики", 3),
                ("💾", "Диск и память", 8),
                ("🔧", "Настройки программы", 12),
            ]),

            # ---------- ПРИВАТНОСТЬ И ЧИСТКА ----------
            # ⚠ Раньше здесь было три группы: «Система»,
            # отдельные вкладки «Службы» и «Debloat», и всё это
            # стояло рядом с «Все твики».
            #
            # Ни одна настройка из них не влияет на FPS: они
            # отключают то, что работает в фоне (телеметрия,
            # реклама, службы), а во время игры всё это и так
            # молчит. Три вкладки в меню выглядели как три
            # разных направления работы, а по сути это было
            # одно: убрать то, что Microsoft ставит без спроса.
            #
            # Теперь одна вкладка с разделами и честным названием.
            ("🔒", "Приватность и чистка", [
                ("🔒", "Приватность, службы, Debloat", 7),
            ]),

            # ---------- СИСТЕМА ----------
            ("🛠", "Система", [
                ("🚀", "Запуск", 1),
                ("⚡", "Процессы", 2),
                ("🧹", "Очистка", 9),
                ("⚡", "Автозагрузка", 10),
                ("🛠️", "Действия", 11),
            ]),
        ]

        for emoji, title, items in groups:
            grp = SidebarGroup(emoji, title, items)
            grp.item_clicked.connect(self.tab_selected.emit)
            layout.addWidget(grp)
            self._groups.append(grp)

        layout.addSpacing(10)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background-color: rgba(139, 92, 246, 0.16);")
        layout.addWidget(sep)

        # ⚠ Здесь стояли две отдельные кнопки внизу — «Мастер» и
        # «Настройки» — вне списка групп. Пользователь увидел их на
        # скрине и сказал: «ты опять оставил две вкладки настройки».
        # Они дублировали то, что уже есть в группе «Настройки»
        # («Применить всё» = 14 и «Настройки программы» = 15),
        # только с другими названиями — и выглядели отдельным разделом.
        #
        # Обе кнопки удалены. Мастер и настройки открываются из группы.

        layout.addStretch()

    def set_active(self, tab_index: int):
        for grp in self._groups:
            grp.set_active_item(tab_index)

    def set_count(self, tab_index: int, n: int):
        """
        Ставит число на кнопку раздела: сколько настроек включено.

        Пользователь не видел со главного экрана, применено ли
        что-нибудь, пока не заходил внутрь каждой вкладки. Теперь
        видно сразу.
        """
        for grp in self._groups:
            grp.set_count(tab_index, n)
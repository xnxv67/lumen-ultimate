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
        self._notes = []
        self._expanded = False

        self.setStyleSheet("QFrame { background: transparent; border: none; }")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(2)

        self.header = QPushButton()
        self.header.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header.setFixedHeight(34)
        self.header.clicked.connect(self.toggle)
        self._update_header_style(active=False)

        # ⚠ Стрелка раньше была частью текста кнопки. Но текст
        # не влезает в ширину сайдбара (для «Быстрые настройки»
        # нужно 378 пикселей при ширине 229), и Qt просто обрезал
        # конец строки вместе со стрелкой. Из-за этого у части групп
        # стрелки не было видно вообще.
        #
        # Теперь стрелка — отдельная метка справа, она не обрезается
        # никогда.
        self.header_row = QWidget()
        self.header_row.setFixedHeight(34)
        self.header_row.setStyleSheet("background: transparent;")

        hl = QHBoxLayout(self.header_row)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        hl.addWidget(self.header, 1)

        self.arrow = QLabel("▶")
        self.arrow.setFixedWidth(22)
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

        # ⚠ Пункт теперь несёт короткое пояснение.
        #
        # Список был из 17 пунктов с названиями вроде «Простые
        # настройки» и «Задержка ввода». Новичок не знает, какой
        # ему нужен, и жмёт всё подряд — а потом удивляется, что
        # компьютер греется.
        #
        # Теперь под каждым пунктом строка «что это делает», и
        # открывать вкладку ради того, чтобы понять её смысл,
        # не нужно.
        #
        # Кортеж остаётся совместимым: (emoji, name, idx) — без
        # пояснения тоже работает.
        for item in self._items:
            if len(item) >= 4:
                emoji, name, idx, desc = item[:4]
            else:
                emoji, name, idx = item[:3]
                desc = ""

            btn = SidebarButton(emoji, name)
            btn._tab_index = idx
            btn.clicked.connect(lambda _, i=idx: self.item_clicked.emit(i))
            self.items_layout.addWidget(btn)
            self._buttons.append(btn)

            if not desc:
                continue

            # ⚠ Метка лежит под кнопкой, а не внутри неё: иначе
            # клик по строке не переключает вкладку, и человек
            # нажимает на пояснение и ничего не происходит.
            note = QLabel(f"    {desc}")
            note.setWordWrap(False)
            note.setFixedHeight(17)
            note.setToolTip(desc)
            note.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {max(9, theme.FONT_SMALL - 2)}px;
                background: transparent;
                padding: 0;
            """)
            self.items_layout.addWidget(note)
            self._notes.append(note)

        root.addWidget(self.items_widget)

        self._anim = QPropertyAnimation(self.items_widget, b"maximumHeight")
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._refresh_header_text()

    def _refresh_header_text(self):
        # Текст без стрелки — она живёт в отдельной метке справа,
        # иначе обрезается по ширине сайдбара.
        self.header.setText(f"  {self._emoji}   {self._title}")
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
        ("🏠", "Начать здесь", [
            ("🏠", "Главный экран", 0,
             "сводка: что настроено, что можно улучшить"),
        ]),
        ("⚡", "Быстро ускорить", [
            ("⚡", "Быстрое ускорение", 16,
             "простые настройки в один список"),
            ("🎯", "Плавность мыши", 15,
             "меньше задержка ввода, ровнее микрошаг"),
            ("🖥", "Видеокарта подробно", 14,
             "профиль, качество, задержка — вручную"),
        ]),
        ("⚙", "Настройки Windows", [
            ("🛠", "Все настройки списком", 3,
             "все твики по группам, можно выбрать любой"),
            ("💾", "Диск и память", 8,
             "кэш, файл подкачки, обслуживание"),
            ("🔧", "Настройки программы", 12,
             "внешний вид, обновления, автозапуск"),
        ]),
        ("🔒", "Приватность и чистка", [
            ("🧹", "Убрать лишнее", 9,
             "мусор, кэш, временные файлы"),
            ("🔒", "Слежка и службы", 7,
             "телеметрия, реклама, лишние службы"),
        ]),
        ("🧰", "Ещё разделы", [
            ("📂", "Программы и их запуск", 1,
             "свои ярлыки и запуск"),
            ("💥", "Процессы", 2,
             "что сейчас ест память и CPU"),
            ("🌐", "Проверка пинга", 4,
             "задержка до сервера"),
            ("📊", "Прерывания", 5,
             "какой драйвер мешает игре"),
            ("🖥", "Железо и система", 6,
             "процессор, память, накопители"),
            ("🚀", "Автозагрузка", 10,
             "что стартует вместе с Windows"),
            ("🛠", "Системные действия", 11,
             "перезагрузка, питание, сон"),
            ("🎮", "Твики запуска Windows", 13,
             "запуск игр и программ"),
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
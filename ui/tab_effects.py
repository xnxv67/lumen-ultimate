"""
ui/tab_effects.py  🌟 ULTIMATE
Экран «Что даёт FPS, а что нет».

Самый важный экран Ultimate. Отвечает на вопрос новичка:
«я включил 140 твиков — почему FPS не вырос?»

Показывает честно: большинство твиков не про FPS вообще.
Настоящий прирост дают настройки железа.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QComboBox
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import Card, PrimaryButton, LineButton, SectionTitle

from core import effects


class EffectRow(QFrame):
    """Строка одного твика с честной оценкой."""

    def __init__(self, data: dict, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            EffectRow {{
                background-color: {self._bg(data['effect'])};
                border: 1px solid {self._border(data['effect'])};
                border-left: 3px solid {self._accent(data['effect'])};
                border-radius: {theme.RADIUS}px;
            }}
        """)

        h = QHBoxLayout(self)
        h.setContentsMargins(14, 10, 14, 10)
        h.setSpacing(12)

        txt = QVBoxLayout()
        txt.setSpacing(3)

        title_row = QHBoxLayout()
        icon = QLabel(data["effect_icon"])
        icon.setStyleSheet(f"""
            font-size: 18px;
            background: transparent;
        """)
        title_row.addWidget(icon)

        t = QLabel(data["label"])
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        title_row.addWidget(t)

        src = data.get("source")
        if not src and data["group"]:
            src = data["group"]
        if src:
            tag = QLabel(src)
            tag.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 10px;
                background: transparent;
                padding-top: 3px;
            """)
            title_row.addWidget(tag)

        title_row.addStretch()
        txt.addLayout(title_row)

        d = QLabel(data["honest"])
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        txt.addWidget(d)

        h.addLayout(txt, 1)

        # колонка эффекта
        eff = QVBoxLayout()
        eff.setSpacing(2)
        eff.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        e1 = QLabel(data["effect_text"])
        e1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        e1.setWordWrap(True)
        e1.setFixedWidth(120)
        e1.setStyleSheet(f"""
            color: {self._accent(data['effect'])};
            font-size: 11px;
            font-weight: 700;
            background: transparent;
        """)
        eff.addWidget(e1)

        if data["smooth"] == "yes":
            e2 = QLabel("плавность")
            e2.setAlignment(Qt.AlignmentFlag.AlignCenter)
            e2.setStyleSheet(f"""
                color: {theme.SUCCESS};
                font-size: 10px;
                background: transparent;
            """)
            eff.addWidget(e2)

        h.addLayout(eff)

    @staticmethod
    def _accent(level: int) -> str:
        return {
            5: "#4ade80",
            4: "#4ade80",
            3: "#a78bfa",
            2: "#fbbf24",
            1: "#7d75a0",
            0: "#5b5470",
        }.get(level, "#5b5470")

    @staticmethod
    def _bg(level: int) -> str:
        if level >= 4:
            return "rgba(74, 222, 128, 0.07)"
        if level == 3:
            return "rgba(167, 139, 250, 0.07)"
        if level == 2:
            return "rgba(251, 191, 36, 0.05)"
        return "rgba(139, 92, 246, 0.04)"

    @staticmethod
    def _border(level: int) -> str:
        if level >= 4:
            return "rgba(74, 222, 128, 0.25)"
        if level == 3:
            return "rgba(167, 139, 250, 0.22)"
        return "rgba(139, 92, 246, 0.14)"


class EffectsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._rows = []
        self._filter = "all"
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        root.addWidget(self._build_headline())
        root.addWidget(self._build_hardware())
        root.addWidget(self._build_filters())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self._lay = QVBoxLayout(container)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(8)

        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        self._rebuild()

    # ---- заголовок с честной сводкой ----
    def _build_headline(self) -> QWidget:
        s = effects.summary()

        box = QFrame()
        box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        box.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(74,222,128,0.12), stop:1 rgba(139,92,246,0.08));
                border: 1px solid rgba(74,222,128,0.35);
                border-radius: 10px;
            }
        """)

        v = QVBoxLayout(box)
        v.setContentsMargins(18, 14, 18, 14)
        v.setSpacing(5)

        t = QLabel(s["headline"])
        t.setStyleSheet(f"""
            color: #86efac;
            font-size: {theme.FONT_MAIN + 3}px;
            font-weight: 800;
            background: transparent;
        """)
        v.addWidget(t)

        d = QLabel(s["detail"])
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        v.addWidget(d)

        # три цифры рядом
        stats = QHBoxLayout()
        stats.setSpacing(20)
        for num, label, color in (
            (s["real_count"], "реально дают FPS", "#4ade80"),
            (s["useless_count"], "не про FPS", "#7d75a0"),
            (s["network_count"], "про сеть / пинг", "#a78bfa"),
        ):
            col = QVBoxLayout()
            col.setSpacing(0)
            n = QLabel(str(num))
            n.setStyleSheet(f"""
                color: {color};
                font-size: 22px;
                font-weight: 800;
                background: transparent;
            """)
            l = QLabel(label)
            l.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 10px;
                background: transparent;
            """)
            col.addWidget(n)
            col.addWidget(l)
            stats.addLayout(col)
        stats.addStretch()
        v.addLayout(stats)

        return box

    # ---- блок про железо: главное ----
    def _build_hardware(self) -> QWidget:
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(8)

        t = QLabel("🔧 Самое важное — это настройки железа, а не твики Windows")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(t)

        d = QLabel(
            "Большинство «твиков для FPS» из интернета почти ничего не дают. "
            "Реальный прирост идёт от трёх вещей: частоты памяти в BIOS, "
            "Resizable BAR и аппаратного планировщика GPU.\n\n"
            "Это бесплатно и настраивается один раз."
        )
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(d)

        return card

    # ---- фильтры ----
    def _build_filters(self) -> QWidget:
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)

        lbl = QLabel("Показать:")
        lbl.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        h.addWidget(lbl)

        self.cmb = QComboBox()
        self.cmb.setFixedWidth(280)
        for text, key in (
            ("Все твики", "all"),
            ("💎 Только те, что дают FPS", "real"),
            ("〰 Только плавность", "smooth"),
            ("🌐 Только сеть и пинг", "network"),
            ("○ Не про FPS (чтобы не тратить время)", "none"),
        ):
            self.cmb.addItem(text, key)
        self.cmb.currentIndexChanged.connect(self._on_filter)
        h.addWidget(self.cmb)

        h.addStretch()

        # легенда
        legend = QLabel("Легенда:")
        legend.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        h.addWidget(legend)

        for icon, text, _ in effects.effect_legend():
            item = QLabel(f"{icon} {text}")
            item.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 10px;
                background: transparent;
            """)
            h.addWidget(item)

        h.addStretch()
        return box

    def _on_filter(self):
        self._filter = self.cmb.currentData()
        self._rebuild()

    def _rebuild(self):
        # чистим
        for r in self._rows:
            self._lay.removeWidget(r)
            r.deleteLater()
        self._rows = []

        if self._filter == "real":
            items = effects.real_winners(3)
        elif self._filter == "smooth":
            items = [effects.get(t) for t, e in effects.CATALOG.items()
                     if e["smooth"] == "yes"]
        elif self._filter == "network":
            items = effects.network_only()
        elif self._filter == "none":
            items = effects.no_benefit()
        else:
            items = [effects.get(t) for t in effects.CATALOG]

        items.sort(key=lambda x: (-x["effect"], x["label"]))

        for data in items:
            row = EffectRow(data)
            self._lay.addWidget(row)
            self._rows.append(row)

        self._lay.addStretch()
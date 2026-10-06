"""
ui/health_card.py
Карточка «Здоровье системы» — 5 плиток в ряд.
"""

from PyQt6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal


from . import theme
from core import health as _health


STATUS_COLORS = {
    "good": "#4caf50",
    "warn": "#ffb84d",
    "bad":  "#f87171",
    "off":  "#6a6a6a",
}

STATUS_EMOJI = {
    "good": "●",
    "warn": "●",
    "bad":  "●",
    "off":  "○",
}


class HealthTile(QFrame):
    """Одна плитка зоны."""

    action_clicked = pyqtSignal(dict)

    def __init__(self, zone: dict, parent=None):
        super().__init__(parent)
        self._zone = zone

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumHeight(74)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        color = STATUS_COLORS.get(zone["status"], theme.TEXT_MUTED)

        self.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.07);
                border-left: 3px solid {color};
                border-radius: {theme.RADIUS}px;
            }}
            QFrame:hover {{
                background-color: rgba(255, 255, 255, 0.06);
            }}
        """)

        v = QVBoxLayout(self)
        v.setContentsMargins(12, 10, 12, 10)
        v.setSpacing(4)

        # Заголовок: emoji + label + точка
        top = QHBoxLayout()
        top.setSpacing(6)

        title = QLabel(f"{zone['emoji']}  {zone['label']}")
        title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        top.addWidget(title)
        top.addStretch()

        dot = QLabel(STATUS_EMOJI.get(zone["status"], "○"))
        dot.setStyleSheet(f"""
            color: {color};
            font-size: 16px;
            font-weight: 700;
            background: transparent;
        """)
        top.addWidget(dot)

        v.addLayout(top)

        # Детали
        detail = QLabel(zone["detail"])
        detail.setWordWrap(True)
        detail.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(detail)

        self.setToolTip(zone["detail"])

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)

        zone = self._zone
        if zone.get("action"):
            self.action_clicked.emit(zone)
        else:
            QMessageBox.information(
                self, zone["label"],
                zone["detail"]
            )


class HealthCard(QFrame):
    """
    Карточка здоровья: заголовок + 5 плиток в ряд.
    Действия (fix) выполняются прямо из плитки.
    """

    refreshed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            HealthCard {{
                background-color: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: {theme.RADIUS}px;
            }}
        """)

        v = QVBoxLayout(self)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(10)

        # --- заголовок ---
        head = QHBoxLayout()
        head.setSpacing(8)

        title = QLabel("❤️  Здоровье системы")
        title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        head.addWidget(title)

        head.addStretch()

        self.summary = QLabel("")
        self.summary.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        head.addWidget(self.summary)

        btn_refresh = QPushButton("↻")
        btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_refresh.setFixedSize(26, 26)
        btn_refresh.setToolTip("Обновить")
        btn_refresh.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(255, 255, 255, 0.06);
                color: {theme.TEXT_DIM};
                border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px;
                font-size: 14px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: rgba(255, 255, 255, 0.12);
                color: {theme.TEXT};
            }}
        """)
        btn_refresh.clicked.connect(self.refresh)
        head.addWidget(btn_refresh)

        v.addLayout(head)

        # --- плитки ---
        self._tiles_row = QHBoxLayout()
        self._tiles_row.setSpacing(8)
        v.addLayout(self._tiles_row)

        self._tiles = []
        self.refresh()

    def _clear_tiles(self):
        while self._tiles_row.count():
            item = self._tiles_row.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self._tiles = []

    def refresh(self):
        """Пересобирает плитки по текущему состоянию."""
        self._clear_tiles()

        data = _health.get_summary()
        zones = data["zones"]
        counts = data["counts"]

        # summary строка
        total = sum(counts.values())
        good = counts.get("good", 0)
        bad = counts.get("bad", 0)
        warn = counts.get("warn", 0)

        if bad > 0:
            self.summary.setText(f"⚠  проблем: {bad}")
            self.summary.setStyleSheet(f"""
                color: #f87171;
                font-size: {theme.FONT_SMALL}px;
                font-weight: 600;
                background: transparent;
            """)
        elif warn > 0:
            self.summary.setText(f"внимание: {warn}")
            self.summary.setStyleSheet(f"""
                color: #ffb84d;
                font-size: {theme.FONT_SMALL}px;
                font-weight: 600;
                background: transparent;
            """)
        elif good >= 3:
            self.summary.setText(f"✓  {good} / {total} в норме")
            self.summary.setStyleSheet(f"""
                color: #4caf50;
                font-size: {theme.FONT_SMALL}px;
                font-weight: 600;
                background: transparent;
            """)
        else:
            self.summary.setText(f"оффлайн · {total - good} не применено")
            self.summary.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            """)

        # плитки
        for zone in zones:
            tile = HealthTile(zone)
            tile.action_clicked.connect(self._on_action)
            self._tiles_row.addWidget(tile, 1)
            self._tiles.append(tile)

    def _on_action(self, zone: dict):
        action = zone.get("action")
        if not action:
            QMessageBox.information(self, zone["label"], zone["detail"])
            return

        reply = QMessageBox.question(
            self, f"Починить: {zone['label']}",
            f"{zone['detail']}\n\nПочинить сейчас?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            result = action()
            # restore_all возвращает список исправленных id
            if isinstance(result, list):
                msg = f"Исправлено: {len(result)}"
            elif isinstance(result, dict):
                msg = "Готово"
            else:
                msg = "Готово"

            QMessageBox.information(self, "Починено", msg)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

        self.refresh()
        self.refreshed.emit()
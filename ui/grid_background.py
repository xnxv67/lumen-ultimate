"""
ui/grid_background.py
Фон с сеткой 55x55 + мягкие цветовые пятна (aurora).
"""

from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QPen, QColor, QRadialGradient


class GridBackground(QWidget):
    def __init__(self, parent=None,
                 cell_size: int = 55,
                 bg_color: str = "#0b0d14",
                 line_color: str = "rgba(148,163,184,0.06)",
                 aurora: bool = True):
        super().__init__(parent)
        self.cell_size = cell_size
        self._bg = QColor(bg_color)
        self._line = QColor(*self._parse_rgba(line_color))
        self._aurora = aurora

        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)

    @staticmethod
    def _parse_rgba(s: str):
        try:
            inner = s[s.index("(") + 1:s.index(")")]
            parts = [p.strip() for p in inner.split(",")]
            r, g, b = int(parts[0]), int(parts[1]), int(parts[2])
            a = float(parts[3]) if len(parts) > 3 else 1.0
            return r, g, b, int(a * 255)
        except Exception:
            return 120, 120, 120, 46

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        w, h = self.width(), self.height()
        step = self.cell_size

        p.fillRect(self.rect(), self._bg)

        pen = QPen(self._line)
        pen.setWidth(1)
        p.setPen(pen)

        x = step
        while x < w:
            p.drawLine(x, 0, x, h)
            x += step

        y = step
        while y < h:
            p.drawLine(0, y, w, y)
            y += step

        if self._aurora:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

            # Aurora: мягкие пятна — индиго слева сверху, холодный
            # бирюзовый справа снизу. Прозрачность низкая, чтобы
            # фон оставался фоном, а не dominating картинкой.
            g1 = QRadialGradient(w * 0.15, h * 0.05, max(w, h) * 0.7)
            g1.setColorAt(0.0, QColor(99, 102, 241, 34))
            g1.setColorAt(1.0, QColor(99, 102, 241, 0))
            p.fillRect(self.rect(), g1)

            g2 = QRadialGradient(w * 0.92, h * 0.92, max(w, h) * 0.6)
            g2.setColorAt(0.0, QColor(34, 211, 238, 22))
            g2.setColorAt(1.0, QColor(34, 211, 238, 0))
            p.fillRect(self.rect(), g2)

            g3 = QRadialGradient(w * 0.55, h * 1.15, max(w, h) * 0.55)
            g3.setColorAt(0.0, QColor(129, 140, 248, 18))
            g3.setColorAt(1.0, QColor(129, 140, 248, 0))
            p.fillRect(self.rect(), g3)

        p.end()

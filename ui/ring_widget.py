"""
ui/ring_widget.py
Кольцевые индикаторы CPU/RAM/GPU (QPainter).
GPU через nvidia-smi через shell.run (без мигания).
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import Qt, QTimer, QRectF, QSize
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QFontMetrics

from . import theme
from core import shell


# ============================================================
# ЦВЕТ ПО ПРОЦЕНТУ
# ============================================================
def _color_for_percent(percent: float) -> QColor:
    if percent >= 90:
        return QColor(theme.DANGER)
    elif percent >= 70:
        return QColor("#f5a524")
    elif percent >= 40:
        return QColor(theme.ACCENT)
    else:
        return QColor(theme.SUCCESS)


# ============================================================
# RING INDICATOR
# ============================================================
class RingIndicator(QWidget):
    def __init__(
        self,
        label: str = "",
        subtitle: str = "",
        size: int = 130,
        parent=None,
    ):
        super().__init__(parent)

        self._value = 0.0
        self._label = label
        self._subtitle = subtitle
        self._ring_size = size
        self._thickness = 8

        self.setFixedSize(size + 20, size + 50)

        self._value_font = QFont("Segoe UI", 22, QFont.Weight.Bold)
        self._label_font = QFont("Segoe UI", 10, QFont.Weight.DemiBold)
        self._sub_font = QFont("Segoe UI", 8)

    def set_value(self, value: float):
        self._value = max(0.0, min(100.0, float(value)))
        self.update()

    def set_subtitle(self, text: str):
        self._subtitle = text
        self.update()

    def set_label(self, text: str):
        self._label = text
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()

        cx = w / 2
        cy = self._ring_size / 2 + 5
        radius = (self._ring_size - self._thickness) / 2

        rect = QRectF(
            cx - radius,
            cy - radius,
            radius * 2,
            radius * 2,
        )

        # Фоновое кольцо
        bg_pen = QPen(QColor(theme.BORDER))
        bg_pen.setWidth(self._thickness)
        bg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(bg_pen)
        painter.drawArc(rect, 0, 360 * 16)

        # Цветное кольцо
        if self._value > 0:
            color = _color_for_percent(self._value)
            fg_pen = QPen(color)
            fg_pen.setWidth(self._thickness)
            fg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(fg_pen)

            start_angle = 90 * 16
            span_angle = -int(self._value / 100 * 360 * 16)
            painter.drawArc(rect, start_angle, span_angle)

        # Значение
        painter.setFont(self._value_font)
        painter.setPen(QColor(theme.TEXT))

        value_text = f"{int(self._value)}%"
        fm = QFontMetrics(self._value_font)
        text_rect = fm.boundingRect(value_text)
        painter.drawText(
            int(cx - text_rect.width() / 2),
            int(cy + text_rect.height() / 2 - 4),
            value_text,
        )

        # Subtitle
        painter.setFont(self._sub_font)
        painter.setPen(QColor(theme.TEXT_MUTED))
        if self._subtitle:
            fm2 = QFontMetrics(self._sub_font)
            sub_rect = fm2.boundingRect(self._subtitle)
            painter.drawText(
                int(cx - sub_rect.width() / 2),
                int(cy + text_rect.height() / 2 + 14),
                self._subtitle,
            )

        # Метка под кругом
        if self._label:
            painter.setFont(self._label_font)
            painter.setPen(QColor(theme.TEXT_DIM))
            fm3 = QFontMetrics(self._label_font)
            label_rect = fm3.boundingRect(self._label)
            painter.drawText(
                int(cx - label_rect.width() / 2),
                int(self._ring_size + 28),
                self._label,
            )

        painter.end()


# ============================================================
# RING ROW
# ============================================================
class RingRow(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rings = {}
        self._nvidia_available = None
        self._init_ui()
        self._start_timer()

    def _init_ui(self):
        h = QVBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)

        row = QHBoxLayout()
        row.setContentsMargins(20, 20, 20, 10)
        row.setSpacing(20)
        row.addStretch()

        self.rings["cpu"] = RingIndicator(label="CPU", subtitle="—", size=130)
        row.addWidget(self.rings["cpu"])

        self.rings["ram"] = RingIndicator(label="RAM", subtitle="—", size=130)
        row.addWidget(self.rings["ram"])

        self.rings["gpu"] = RingIndicator(label="GPU", subtitle="—", size=130)
        row.addWidget(self.rings["gpu"])

        row.addStretch()
        h.addLayout(row)

    def _start_timer(self):
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._update)
        self._timer.start(2000)
        QTimer.singleShot(100, self._update)

    def _update(self):
        try:
            self._update_cpu()
            self._update_ram()
            self._update_gpu()
        except Exception as e:
            print(f"[ring] {e}")

    def _update_cpu(self):
        try:
            import psutil
            percent = psutil.cpu_percent(interval=None)
            freq = psutil.cpu_freq()
            if freq:
                freq_mhz = int(freq.current)
                self.rings["cpu"].set_subtitle(f"{freq_mhz} МГц")
            self.rings["cpu"].set_value(percent)
        except Exception:
            pass

    def _update_ram(self):
        try:
            import psutil
            mem = psutil.virtual_memory()
            used_gb = round(mem.used / (1024 ** 3), 1)
            total_gb = round(mem.total / (1024 ** 3), 1)
            self.rings["ram"].set_subtitle(f"{used_gb}/{total_gb} ГБ")
            self.rings["ram"].set_value(mem.percent)
        except Exception:
            pass

    def _check_nvidia(self) -> bool:
        """Проверяет наличие nvidia-smi. Кэширует результат."""
        if self._nvidia_available is not None:
            return self._nvidia_available

        try:
            r = shell.run(
                ["nvidia-smi", "--version"],
                capture_output=True,
                text=True,
                timeout=3,
            )
            self._nvidia_available = (r.returncode == 0)
        except Exception:
            self._nvidia_available = False

        return self._nvidia_available

    def _update_gpu(self):
        """GPU загрузка через nvidia-smi через shell.run."""
        if not self._check_nvidia():
            self.rings["gpu"].set_subtitle("нет NVIDIA")
            return

        try:
            r = shell.run(
                [
                    "nvidia-smi",
                    "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=3,
            )

            if r.returncode == 0 and r.stdout.strip():
                line = r.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in line.split(",")]

                if len(parts) >= 4:
                    gpu_load = float(parts[0])
                    gpu_temp = int(parts[1])
                    mem_used = int(parts[2])
                    mem_total = int(parts[3])

                    self.rings["gpu"].set_subtitle(
                        f"{gpu_temp}°C · {mem_used}/{mem_total} МБ"
                    )
                    self.rings["gpu"].set_value(gpu_load)

        except Exception:
            pass
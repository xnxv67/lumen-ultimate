"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox, QApplication
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle
from .ring_widget import RingRow
from core import sysinfo


class SysInfoTab(QWidget):
    def __init__(self):
        super().__init__()
        self._init_ui()
        self._load_info()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # Инфо
        info = Card()
        info.setFixedHeight(60)
        info_lay = QVBoxLayout(info)
        info_lay.setContentsMargins(16, 10, 16, 10)
        info_lay.setSpacing(2)
        t = QLabel("📊  Информация о системе")
        t.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; font-weight: 600; background: transparent;")
        info_lay.addWidget(t)
        d = QLabel("Комплектующие ПК, Windows, сеть, монитор")
        d.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; background: transparent;")
        info_lay.addWidget(d)
        root.addWidget(info)

        # КОЛЬЦА
        rings_card = Card()
        rings_lay = QVBoxLayout(rings_card)
        rings_lay.setContentsMargins(0, 0, 0, 0)
        rings_lay.setSpacing(0)

        self.ring_row = RingRow()
        rings_lay.addWidget(self.ring_row)
        root.addWidget(rings_card)

        # Кнопки
        top = QHBoxLayout()
        top.setSpacing(8)

        btn_refresh = PrimaryButton("🔄  Обновить")
        btn_refresh.clicked.connect(self._load_info)
        top.addWidget(btn_refresh, 1)

        btn_copy = LineButton("📋  Скопировать всё")
        btn_copy.clicked.connect(self._copy_all)
        top.addWidget(btn_copy)

        root.addLayout(top)

        # Скролл с деталями
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self.info_lay = QVBoxLayout(container)
        self.info_lay.setContentsMargins(0, 0, 0, 0)
        self.info_lay.setSpacing(10)

        scroll.setWidget(container)
        root.addWidget(scroll, 1)

    def _load_info(self):
        while self.info_lay.count():
            it = self.info_lay.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        try:
            data = sysinfo.get_all()

            w = data["windows"]

            # ⚠ Раньше здесь показывалось w["name"] из реестра.
            # На Windows 11 это поле всё ещё говорит
            # «Windows 10 Pro» — Microsoft не обновляла его с
            # времён десятки, чтобы старые программы не ломались.
            #
            # Проверено на машине пользователя: сборка 28000 —
            # это Windows 11, а программа показывала «Windows».
            # Теперь версия определяется по номеру сборки.
            try:
                from core import winver
                wname = winver.get_info()["name"]
                wbuild = winver.get_info()["build"]
                if winver.get_info()["display"]:
                    wbuild = (f"{wbuild} ({winver.get_info()['display']})")
            except Exception:
                wname = w["name"]
                wbuild = w["build"]

            self.info_lay.addWidget(self._make_section("🪟 WINDOWS", [
                ("Версия", wname),
                ("Сборка", str(wbuild)),
                ("Архитектура", w["arch"]),
            ]))

            c = data["cpu"]
            cpu_items = [
                ("Модель", c["name"]),
                ("Ядра", str(c["cores"])),
                ("Потоки", str(c["threads"])),
            ]
            if c["freq"]:
                cpu_items.append(("Частота", f"{c['freq']} МГц"))
            self.info_lay.addWidget(self._make_section("💻 CPU", cpu_items))

            for i, g in enumerate(data["gpu"]):
                items = [("Модель", g["name"])]
                if g["vram"]:
                    items.append(("VRAM", f"{g['vram']} ГБ"))
                items.append(("Драйвер", g["driver"]))
                title = f"🎮 GPU #{i+1}" if len(data["gpu"]) > 1 else "🎮 GPU"
                self.info_lay.addWidget(self._make_section(title, items))

            r = data["ram"]
            ram_items = [
                ("Объём", f"{r['total_gb']} ГБ"),
                ("Занято", f"{r['used_gb']} ГБ"),
            ]
            if r["type"] != "—":
                ram_items.append(("Тип", r["type"]))
            if r["freq"]:
                ram_items.append(("Частота", f"{r['freq']} МГц"))
            self.info_lay.addWidget(self._make_section("🧠 RAM", ram_items))

            if data["disks"]:
                disk_items = []
                for d in data["disks"]:
                    disk_items.append((d["name"], f"{d['size_gb']} ГБ ({d['type']})"))
                self.info_lay.addWidget(self._make_section("💾 ДИСКИ", disk_items))

            if data["network"]:
                net_items = []
                for n in data["network"]:
                    net_items.append((n["name"], n["speed"]))
                self.info_lay.addWidget(self._make_section("🌐 СЕТЬ", net_items))

            m = data["monitor"]
            if m["width"]:
                mon_items = [("Разрешение", f"{m['width']}x{m['height']}")]
                if m["hz"]:
                    mon_items.append(("Частота", f"{m['hz']} Гц"))
                self.info_lay.addWidget(self._make_section("🖥️ МОНИТОР", mon_items))

            self.info_lay.addStretch()

        except Exception as e:
            err = QLabel(f"Ошибка: {e}")
            err.setStyleSheet(f"color: {theme.DANGER}; padding: 20px; background: transparent;")
            self.info_lay.addWidget(err)

    def _make_section(self, title: str, items: list) -> QFrame:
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
        lay.setSpacing(6)

        t = QLabel(title)
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            padding-bottom: 6px;
            background: transparent;
        """)
        lay.addWidget(t)

        for name, value in items:
            row = QHBoxLayout()
            row.setSpacing(12)

            n = QLabel(str(name))
            n.setStyleSheet(f"""
                color: {theme.TEXT_DIM};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            """)
            n.setMinimumWidth(120)
            n.setAlignment(Qt.AlignmentFlag.AlignTop)
            row.addWidget(n)

            v = QLabel(str(value))
            v.setWordWrap(True)
            v.setStyleSheet(f"""
                color: {theme.TEXT};
                font-size: {theme.FONT_MAIN}px;
                background: transparent;
            """)
            row.addWidget(v, 1)

            lay.addLayout(row)

        return card

    def _copy_all(self):
        try:
            text = sysinfo.format_all()
            clipboard = QApplication.clipboard()
            clipboard.setText(text)
            QMessageBox.information(self, "Готово",
                                    "Информация скопирована в буфер обмена.")
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

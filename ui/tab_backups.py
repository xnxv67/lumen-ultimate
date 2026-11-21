"""
ui/tab_backups.py
Третий этап: настройки бэкапов и точки восстановления.

⚠ Галочки здесь — не украшение. Они меняют то, что реально
попадает в снимок. Если «Службы» выключены, снимок не запишет
типы запуска, и откат служб из него невозможен — в отчёте
восстановления это будет сказано словами.

Драйверы, обновления и BIOS сохраняются списком/дампом, а не
файлами. Вернуть их точкой нельзя; это написано рядом с
галочками, чтобы не было ложного ожидания.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QCheckBox, QFrame, QMessageBox,
)

from . import theme
from .widgets import Card, LineButton, PrimaryButton
from .tab_optimize import _FnWorker, _hint
from core import backup_manager, config


OPTIONS = [
    ("backup_windows_restore", "Точка восстановления Windows",
     "Checkpoint-Computer. Долго, Windows делает не чаще раза в сутки. "
     "Нужна для отката драйверов и обновлений."),
    ("backup_updates", "Обновления",
     "Список пакетов обслуживания. Вернуть обновление точкой нельзя."),
    ("backup_drivers", "Драйверы",
     "Список драйверов и их тип запуска. Файлы драйверов не копируются."),
    ("backup_processes", "Процессы",
     "Имена запущенных процессов на момент точки."),
    ("backup_memory", "Память",
     "Объём и занятость RAM. Это справка, а не снимок содержимого."),
    ("backup_services", "Службы",
     "Типы запуска служб. Нужны для настоящего отката служб."),
    ("backup_autostart", "Автозагрузка",
     "Записи автозапуска: имя, место, включена ли."),
    ("backup_bios", "BIOS (SCEWIN)",
     "Дамп настроек BIOS, если SCEWIN лежит в tools. Вернуть его "
     "точкой нельзя."),
]


class BackupsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._workers = []
        self._init_ui()
        self.refresh()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        head = Card()
        hl = QHBoxLayout(head)
        hl.setContentsMargins(16, 10, 16, 10)
        text = QVBoxLayout()
        text.setSpacing(1)
        t = QLabel("💾  Восстановление и бэкапы")
        t.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_TITLE}px; "
            f"font-weight: 700; background: transparent;")
        text.addWidget(t)
        text.addWidget(_hint(
            "Что снимать перед твиками. Точка создаётся до записи, "
            "а не после."))
        hl.addLayout(text, 1)

        self.btn_make = PrimaryButton("Создать точку")
        self.btn_make.setMinimumHeight(34)
        self.btn_make.clicked.connect(self._create)
        hl.addWidget(self.btn_make)
        root.addWidget(head)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; } "
            "QScrollArea > QWidget > QWidget { background: transparent; }")
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 6, 0)
        lay.setSpacing(8)

        title = QLabel("Что включать в снимок")
        title.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-weight: 700; "
            f"background: transparent;")
        lay.addWidget(title)

        settings = config.load_settings()
        self._checks = {}
        for key, label, hint in OPTIONS:
            box = QFrame()
            box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            box.setStyleSheet(f"""
                QFrame {{
                    background-color: rgba(99, 102, 241, 0.05);
                    border: 1px solid rgba(99, 102, 241, 0.14);
                    border-radius: {theme.RADIUS_SM}px;
                }}
            """)
            h = QHBoxLayout(box)
            h.setContentsMargins(14, 8, 14, 8)
            h.setSpacing(10)

            txt = QVBoxLayout()
            txt.setSpacing(1)
            name = QLabel(label)
            name.setStyleSheet(
                f"color: {theme.TEXT}; font-weight: 600; "
                f"background: transparent;")
            txt.addWidget(name)
            txt.addWidget(_hint(hint))
            h.addLayout(txt, 1)

            check = QCheckBox()
            check.setChecked(bool(settings.get(key, False)))
            check.toggled.connect(
                lambda state, k=key: config.set_setting(k, bool(state)))
            self._checks[key] = check
            h.addWidget(check)
            lay.addWidget(box)

        note = _hint(
            "⚠ Реестр, службы и план питания восстанавливаются из "
            "точки. Пакеты, драйверы, обновления, BIOS и удалённые "
            "файлы — нет: для них точка служит справкой.")
        lay.addWidget(note)

        title2 = QLabel("Точки восстановления")
        title2.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-weight: 700; "
            f"background: transparent; padding-top: 8px;")
        lay.addWidget(title2)

        self._list_box = QVBoxLayout()
        self._list_box.setSpacing(6)
        lay.addLayout(self._list_box)

        self._status = _hint("")
        lay.addWidget(self._status)
        lay.addStretch()

        scroll.setWidget(container)
        root.addWidget(scroll, 1)

    # ----------------------------------------------------------
    def _run(self, fn, callback):
        alive = []
        for w in self._workers:
            try:
                if w.isRunning():
                    alive.append(w)
            except RuntimeError:
                continue
        self._workers = alive
        worker = _FnWorker(fn, self)
        worker.done.connect(callback)
        worker.finished.connect(worker.deleteLater)
        self._workers.append(worker)
        worker.start()

    def stop_workers(self, timeout_ms: int = 3000) -> bool:
        """Дождаться создания/восстановления точки перед выходом."""
        for worker in list(self._workers):
            try:
                if worker.isRunning():
                    worker.wait(timeout_ms)
            except Exception:
                pass
        alive = []
        for worker in self._workers:
            try:
                if worker.isRunning():
                    alive.append(worker)
            except RuntimeError:
                continue
        self._workers = alive
        return not self._workers

    def _create(self):
        self.btn_make.setEnabled(False)
        self.btn_make.setText("Создаю…")

        def job():
            name = "Ручная точка Lumen"
            f = backup_manager.create_backup(name)
            return f

        def done(res):
            self.btn_make.setEnabled(True)
            self.btn_make.setText("Создать точку")
            if res.get("ok"):
                QMessageBox.information(
                    self, "Точка создана",
                    "Снимок сохранён. Восстановить из него можно "
                    "реестр, службы и план питания.")
            else:
                QMessageBox.warning(
                    self, "Не создано",
                    str(res.get("error")) or "Не удалось создать точку")
            self.refresh()

        self._run(job, done)

    def refresh(self):
        while self._list_box.count():
            item = self._list_box.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        try:
            points = backup_manager.list_backups()
        except Exception as e:
            self._status.setText(f"Список точек недоступен: {e}")
            return

        if not points:
            self._status.setText("Точек пока нет.")
            return

        self._status.setText(f"Точек: {len(points)}. "
                             f"Оригинал удалить нельзя.")
        for point in points:
            self._list_box.addWidget(self._point_row(point))

    def _point_row(self, point: dict) -> QWidget:
        row = QFrame()
        row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        row.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(20, 24, 34, 0.55);
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS_SM}px;
            }}
        """)
        h = QHBoxLayout(row)
        h.setContentsMargins(12, 8, 12, 8)
        h.setSpacing(8)

        text = QVBoxLayout()
        text.setSpacing(1)
        title = QLabel(("★  " if point.get("is_original") else "") +
                       str(point.get("name") or "Точка"))
        title.setStyleSheet(
            f"color: {theme.TEXT}; font-weight: 600; "
            f"background: transparent;")
        text.addWidget(title)
        text.addWidget(_hint(
            f"{point.get('date', '')} · {point.get('windows_version', '')}"))
        h.addLayout(text, 1)

        btn_restore = LineButton("Восстановить")
        btn_restore.setMinimumHeight(30)
        btn_restore.clicked.connect(
            lambda _=False, p=point: self._restore(p))
        h.addWidget(btn_restore)

        btn_del = LineButton("Удалить", danger=True)
        btn_del.setMinimumHeight(30)
        if point.get("is_original"):
            btn_del.setEnabled(False)
            btn_del.setToolTip("Оригинал удалить нельзя")
        btn_del.clicked.connect(
            lambda _=False, p=point: self._delete(p))
        h.addWidget(btn_del)
        return row

    def _restore(self, point: dict):
        if QMessageBox.question(
                self, "Восстановить",
                f"Восстановить из точки «{point.get('name')}»?\n\n"
                f"Вернутся реестр, службы и план питания. Пакеты, "
                f"драйверы и файлы — нет.",
                QMessageBox.StandardButton.Yes |
                QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return

        def callback(res):
            if not res.get("ok"):
                QMessageBox.warning(self, "Ошибка", str(res.get("error")))
                return
            ok, msg = res.get("result") or (False, "нет ответа")
            if ok:
                QMessageBox.information(self, "Восстановлено", msg)
            else:
                QMessageBox.warning(self, "Не восстановлено", msg)

        self._run(
            lambda: backup_manager.restore(point["file"]), callback)

    def _delete(self, point: dict):
        if QMessageBox.question(
                self, "Удалить точку",
                f"Удалить «{point.get('name')}»?",
                QMessageBox.StandardButton.Yes |
                QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        if backup_manager.delete_backup(point["file"]):
            self.refresh()
        else:
            QMessageBox.warning(self, "Не удалено",
                                "Точку удалить не удалось")

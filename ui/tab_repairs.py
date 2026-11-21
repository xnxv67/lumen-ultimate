"""
ui/tab_repairs.py
Второй этап: «Исправления».

⚠ Кнопка «Исправить» — не «сделать хорошо». У каждого ремонта
написано, что он меняет. Там, где обратного действия нет
(перерегистрация COM, SFC, Store), кнопка «Вернуть» отключена, а
рядом сказано, что остаётся только точка восстановления.

Ремонты, меняющие параметры загрузки (EAC, Hyper-V), помечены
опасными и требуют подтверждения.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QMessageBox, QFrame,
)

from . import theme
from .widgets import Card, LineButton, PrimaryButton
from .tab_optimize import _FnWorker, _hint, _badge, RISK_COLORS
from core import repairs


class RepairRow(QFrame):
    def __init__(self, spec: dict, parent=None):
        super().__init__(parent)
        self._spec = spec
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            RepairRow {{
                background-color: rgba(99, 102, 241, 0.05);
                border: 1px solid rgba(99, 102, 241, 0.14);
                border-radius: {theme.RADIUS_SM}px;
            }}
        """)
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 10, 14, 10)
        h.setSpacing(10)

        text = QVBoxLayout()
        text.setSpacing(2)
        title = QLabel(f"{spec['emoji']}  {spec['title']}")
        title.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; "
            f"font-weight: 600; background: transparent;")
        text.addWidget(title)
        text.addWidget(_hint(spec["hint"]))
        h.addLayout(text, 1)

        h.addWidget(_badge(repairs.RISK_LABELS.get(spec["risk"], spec["risk"]),
                           RISK_COLORS.get(spec["risk"], theme.TEXT_DIM)))

        self.btn_apply = PrimaryButton("Исправить")
        self.btn_apply.setMinimumHeight(32)
        h.addWidget(self.btn_apply)

        self.btn_undo = LineButton("Вернуть")
        self.btn_undo.setMinimumHeight(32)
        if not spec.get("undoable"):
            self.btn_undo.setEnabled(False)
            self.btn_undo.setToolTip(
                "У этого ремонта нет обратного действия — только точка "
                "восстановления")
        h.addWidget(self.btn_undo)


class RepairsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._workers = []
        self._init_ui()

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
        t = QLabel("🧰  Исправления")
        t.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_TITLE}px; "
            f"font-weight: 700; background: transparent;")
        text.addWidget(t)
        text.addWidget(_hint(
            "24 ремонта. Перед каждым создаётся точка восстановления. "
            "Где отката нет — это написано на кнопке «Вернуть»."))
        hl.addLayout(text, 1)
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

        for group, rows in repairs.groups().items():
            title = QLabel(group)
            title.setStyleSheet(
                f"color: {theme.TEXT_DIM}; font-size: {theme.FONT_MAIN}px; "
                f"font-weight: 700; background: transparent; "
                f"padding-top: 6px;")
            lay.addWidget(title)
            for spec in rows:
                row = RepairRow(spec)
                row.btn_apply.clicked.connect(
                    lambda _=False, s=spec: self._apply(s))
                row.btn_undo.clicked.connect(
                    lambda _=False, s=spec: self._undo(s))
                lay.addWidget(row)

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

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
        """
        Дождаться ремонта перед закрытием окна.

        ⚠ Возвращает False, если работа ещё идёт: закрывать окно
        посреди SFC/DISM нельзя — человек не увидит результат и
        решит, что ремонт не сработал.
        """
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

    def _confirm(self, spec: dict) -> bool:
        if spec["risk"] == "safe":
            return True
        word = "ОПАСНО" if spec["risk"] == "danger" else "ОСТОРОЖНО"
        answer = QMessageBox.question(
            self, "Подтверждение",
            f"{spec['title']}\n\n{word}. {spec['hint']}\n\n"
            f"Перед изменением будет создана точка восстановления. "
            f"Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def _apply(self, spec: dict):
        if not self._confirm(spec):
            return

        def callback(res):
            data = res.get("result") if res.get("ok") else res
            if isinstance(data, dict) and data.get("ok"):
                msg = data.get("message") or "Готово"
                if data.get("restart"):
                    msg += "\n\nНужна перезагрузка Windows."
                if not data.get("undoable"):
                    msg += ("\n\nОбратного действия нет: вернуть можно "
                            "из точки восстановления.")
                QMessageBox.information(self, spec["title"], msg)
            else:
                QMessageBox.warning(
                    self, spec["title"],
                    (data or {}).get("reason") or str(res.get("error")))

        self._run(
            lambda: repairs.apply(spec["id"], confirmed=True), callback)

    def _undo(self, spec: dict):
        if not spec.get("undoable"):
            QMessageBox.information(
                self, spec["title"],
                "У этого ремонта нет обратного действия. Вернуть систему "
                "можно из точки восстановления.")
            return
        if QMessageBox.question(
                self, "Вернуть",
                f"Вернуть изменения ремонта «{spec['title']}»?",
                QMessageBox.StandardButton.Yes |
                QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return

        def callback(res):
            data = res.get("result") if res.get("ok") else res
            if isinstance(data, dict) and data.get("ok"):
                QMessageBox.information(
                    self, spec["title"],
                    data.get("message") or "Изменения возвращены")
            else:
                QMessageBox.warning(
                    self, spec["title"],
                    (data or {}).get("reason") or str(res.get("error")))

        self._run(lambda: repairs.undo(spec["id"]), callback)

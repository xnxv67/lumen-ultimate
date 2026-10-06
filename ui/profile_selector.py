"""
ui/profile_selector.py
Выпадающий селектор профиля для топбара.
"""

from PyQt6.QtWidgets import (
    QWidget, QPushButton, QMenu, QMessageBox,
    QHBoxLayout, QProgressDialog, QApplication
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QAction

from . import theme
from core import profiles as _profiles


class ProfileSelector(QWidget):
    profile_applied = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._refresh_label()

    def _build_ui(self):
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        self.btn = QPushButton("⚖  Сбалансированный")
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn.setFixedHeight(30)
        self.btn.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(255, 255, 255, 0.05);
                color: {theme.TEXT};
                border: 1px solid rgba(255, 255, 255, 0.18);
                border-radius: {theme.RADIUS_SM}px;
                padding: 4px 14px;
                font-weight: 600;
                font-size: {theme.FONT_SMALL}px;
            }}
            QPushButton:hover {{
                background-color: rgba(255, 255, 255, 0.10);
                border-color: rgba(255, 255, 255, 0.35);
            }}
            QPushButton::menu-indicator {{ width: 0; }}
        """)
        self.btn.clicked.connect(self._show_menu)
        h.addWidget(self.btn)

    def _refresh_label(self):
        active = _profiles.get_active_profile()
        if active and active in _profiles.PROFILES:
            label = _profiles.PROFILES[active]["label"]
            self.btn.setText(label)
        else:
            self.btn.setText("⚖  Профиль")

    def _show_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: #1f1f1f;
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: {theme.RADIUS_SM}px;
                padding: 6px;
            }}
            QMenu::item {{
                padding: 8px 24px 8px 14px;
                border-radius: 6px;
                color: {theme.TEXT};
                font-size: {theme.FONT_MAIN}px;
            }}
            QMenu::item:selected {{
                background-color: rgba(255, 255, 255, 0.10);
            }}
        """)

        active = _profiles.get_active_profile()

        for pid in _profiles.list_profiles():
            p = _profiles.PROFILES[pid]
            label = p["label"]
            if pid == active:
                label = "● " + label
            act = QAction(label, menu)
            act.setToolTip(p["description"])
            act.triggered.connect(lambda _, i=pid: self._apply(i))
            menu.addAction(act)

        menu.addSeparator()

        act_revert = QAction("⟲  Откатить всё", menu)
        act_revert.triggered.connect(self._revert)
        menu.addAction(act_revert)

        pos = self.btn.mapToGlobal(self.btn.rect().bottomLeft())
        menu.exec(pos)

    def _make_progress(self, title: str) -> QProgressDialog:
        prog = QProgressDialog(title, "Отмена", 0, 100, self)
        prog.setWindowTitle("Lumen Ultimate")
        prog.setWindowModality(Qt.WindowModality.ApplicationModal)
        prog.setMinimumDuration(0)
        prog.setAutoClose(False)
        prog.setAutoReset(False)
        prog.setValue(0)
        prog.setMinimumWidth(360)
        prog.show()
        QApplication.processEvents()
        return prog

    def _apply(self, profile_id: str):
        p = _profiles.PROFILES[profile_id]
        reply = QMessageBox.question(
            self, "Применить профиль?",
            f"{p['label']}\n\n{p['description']}\n\n"
            "Применить сейчас?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        prog = self._make_progress("Применение профиля...")

        def cb(name, i, total):
            if prog.wasCanceled():
                return
            t = max(1, total)
            pct = int((i / t) * 100)
            prog.setValue(pct)
            prog.setLabelText(f"Применение: {name}...")
            QApplication.processEvents()

        try:
            result = _profiles.apply_profile(profile_id, progress_callback=cb)
        except Exception as e:
            prog.close()
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        prog.setValue(100)
        QApplication.processEvents()
        prog.close()

        try:
            from core import discord_rpc
            discord_rpc.update_from_profile(profile_id)
        except Exception:
            pass

        ok = len(result.get("ok", []))
        errs = result.get("errors", [])
        fixed = result.get("bypass_fixed", [])

        msg = f"{p['label']}\n\nПрименено модулей: {ok}"
        if fixed:
            msg += f"\n\n🛡  Обход блокировок: восстановлено {len(fixed)} параметров"
        if errs:
            msg += f"\n\n⚠  Ошибок: {len(errs)}"
            msg += "\n" + "\n".join(f"  • {e[0]}: {e[1][:60]}" for e in errs[:5])

        QMessageBox.information(self, "Профиль применён", msg)

        self._refresh_label()
        self.profile_applied.emit(profile_id)

    def _revert(self):
        reply = QMessageBox.question(
            self, "Откатить всё?",
            "Все твики будут отключены.\n\n"
            "Windows вернётся в состояние до Lumen.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        prog = self._make_progress("Откат твиков...")

        def cb(name, i, total):
            if prog.wasCanceled():
                return
            t = max(1, total)
            pct = int((i / t) * 100)
            prog.setValue(pct)
            prog.setLabelText(f"Откат: {name}...")
            QApplication.processEvents()

        try:
            _profiles.revert_profile(progress_callback=cb)
        except Exception as e:
            prog.close()
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        prog.setValue(100)
        QApplication.processEvents()
        prog.close()

        try:
            from core import discord_rpc
            discord_rpc.update(state="Не оптимизировано")
        except Exception:
            pass

        QMessageBox.information(self, "Готово", "Все твики отключены.")
        self._refresh_label()
        self.profile_applied.emit("")
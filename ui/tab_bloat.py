"""
ui/tab_bloat.py
Debloat: одна вкладка — две карточки (Windows + Edge).
Проверка elevation через попытку записи в HKLM\SOFTWARE.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import Card, LineButton, PrimaryButton


def _is_elevated() -> bool:
    """
    True если процесс реально elevated (не просто user в группе админов).
    IsUserAnAdmin() тут НЕ годится — он возвращает True даже без elevation.
    """
    try:
        import winreg
        k = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE", 0, winreg.KEY_WRITE
        )
        winreg.CloseKey(k)
        return True
    except (PermissionError, OSError):
        return False


class BloatCard(QFrame):
    """Карточка с двумя кнопками (Apply/Revert) и статусом."""

    def __init__(self, emoji: str, title: str, description: str,
                 module_name: str, parent=None):
        super().__init__(parent)
        self._module_name = module_name
        self._title = title

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(255, 255, 255, 0.03);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: {theme.RADIUS}px;
            }}
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)

        t = QLabel(f"{emoji}  {title}")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 1}px;
            font-weight: 700;
            background: transparent;
        """)
        head.addWidget(t, 1)

        self.counter = QLabel("")
        self.counter.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        head.addWidget(self.counter)

        lay.addLayout(head)

        d = QLabel(description)
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        lay.addWidget(d)

        # Плашка «нужен админ»
        self.admin_warn = QLabel("")
        self.admin_warn.setWordWrap(True)
        self.admin_warn.setVisible(False)
        self.admin_warn.setStyleSheet(f"""
            color: #ffb84d;
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
            padding: 4px 0;
        """)
        lay.addWidget(self.admin_warn)

        btns = QHBoxLayout()
        btns.setSpacing(8)

        self.btn_apply = PrimaryButton("Применить")
        self.btn_apply.setMinimumHeight(36)
        self.btn_apply.clicked.connect(self._apply)

        self.btn_revert = LineButton("Откатить")
        self.btn_revert.setMinimumHeight(36)
        self.btn_revert.clicked.connect(self._revert)

        btns.addWidget(self.btn_apply, 1)
        btns.addWidget(self.btn_revert, 1)
        lay.addLayout(btns)

        self._refresh()
        self._check_admin()

    def _get_module(self):
        from core import debloat, edge_tweaks
        if self._module_name == "debloat":
            return debloat
        if self._module_name == "edge":
            return edge_tweaks
        raise ValueError(self._module_name)

    def _check_admin(self):
        if not _is_elevated():
            self.admin_warn.setText(
                "⚠  Требуются права администратора — "
                "закрой Lumen и запусти от имени администратора."
            )
            self.admin_warn.setVisible(True)
            self.btn_apply.setEnabled(False)
            self.btn_revert.setEnabled(False)

    def _refresh(self):
        try:
            mod = self._get_module()
            status = mod.get_all_status()
            active = sum(1 for v in status.values() if v)
            total = len(status)
            if active == 0:
                self.counter.setText(f"0 / {total} активно")
                self.counter.setStyleSheet(f"""
                    color: {theme.TEXT_MUTED};
                    font-size: {theme.FONT_SMALL}px;
                    background: transparent;
                """)
            elif active == total:
                self.counter.setText(f"✓ все {total} активны")
                self.counter.setStyleSheet(f"""
                    color: #4caf50;
                    font-size: {theme.FONT_SMALL}px;
                    font-weight: 600;
                    background: transparent;
                """)
            else:
                self.counter.setText(f"{active} / {total} активно")
                self.counter.setStyleSheet(f"""
                    color: #ffb84d;
                    font-size: {theme.FONT_SMALL}px;
                    font-weight: 600;
                    background: transparent;
                """)
        except Exception as e:
            self.counter.setText(f"ошибка: {e}")

    def _apply(self):
        try:
            mod = self._get_module()
            res = mod.apply_all()
            self._refresh()

            ok = len(res.get("ok", []))
            failed = res.get("failed", [])

            if failed:
                QMessageBox.warning(
                    self, "Применено частично",
                    f"{self._title}: применено {ok}, пропущено {len(failed)}.\n\n"
                    "Пропущенные ключи защищены Windows "
                    "(TrustedInstaller ACL) — так и должно быть, "
                    "их нельзя изменить даже админом.\n\n"
                    "Пропущено:\n" + "\n".join(f"  • {x}" for x in failed[:10])
                )
            else:
                QMessageBox.information(
                    self, "Готово",
                    f"{self._title}: применено ({ok})."
                )
        except PermissionError:
            QMessageBox.warning(
                self, "Нет доступа",
                "Не хватает прав. Запусти Lumen от администратора."
            )
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))

    def _revert(self):
        try:
            mod = self._get_module()
            res = mod.revert_all()
            self._refresh()

            ok = len(res.get("ok", []))
            failed = res.get("failed", [])

            if failed:
                QMessageBox.warning(
                    self, "Откат частичный",
                    f"{self._title}: откачено {ok}, пропущено {len(failed)}."
                )
            else:
                QMessageBox.information(
                    self, "Готово",
                    f"{self._title}: откат выполнен ({ok})."
                )
        except PermissionError:
            QMessageBox.warning(
                self, "Нет доступа",
                "Не хватает прав. Запусти Lumen от администратора."
            )
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))


class BloatTab(QWidget):
    def __init__(self):
        super().__init__()
        self._init_ui()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        header = Card()
        header.setFixedHeight(60)
        hl = QVBoxLayout(header)
        hl.setContentsMargins(16, 10, 16, 10)
        hl.setSpacing(2)

        t = QLabel("🧹  Debloat — очистка Windows")
        t.setStyleSheet(f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; font-weight: 600; background: transparent;")
        hl.addWidget(t)

        d = QLabel("Убираем лишнее из Windows и Edge. Только безопасное и обратимое.")
        d.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; background: transparent;")
        hl.addWidget(d)

        root.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        lay.addWidget(BloatCard(
            "🪟", "Windows",
            "Toast-уведомления, Spotlight, подсказки в Пуске, "
            "рекламные предложения, news feed, автовоспроизведение Store.",
            "debloat",
        ))

        lay.addWidget(BloatCard(
            "🌐", "Microsoft Edge",
            "Боковая панель, Copilot, телеметрия, новости на новой вкладке, "
            "Shopping Assistant, Wallet, автовоспроизведение, tracking prevention.",
            "edge",
        ))

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)
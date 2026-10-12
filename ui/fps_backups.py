"""
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QPushButton, QMessageBox, QInputDialog
)
from PyQt6.QtCore import Qt

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle
from core import backup_manager


class BackupsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._init_ui()
        self._refresh()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # Инфо
        info = Card()
        info.setFixedHeight(60)
        info_lay = QVBoxLayout(info)
        info_lay.setContentsMargins(16, 8, 16, 8)
        info_lay.setSpacing(2)

        t = QLabel("🛡️  Точки восстановления")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        info_lay.addWidget(t)

        d = QLabel("Оригинал создаётся один раз и не удаляется")
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        info_lay.addWidget(d)

        root.addWidget(info)

        root.addWidget(SectionTitle("Сохранённые точки"))

        # Скролл со списком
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.list_lay = QVBoxLayout(self.container)
        self.list_lay.setContentsMargins(0, 0, 0, 0)
        self.list_lay.setSpacing(6)
        self.list_lay.addStretch()

        scroll.setWidget(self.container)
        root.addWidget(scroll, 1)

        # Кнопки внизу
        btns = QHBoxLayout()
        btns.setSpacing(8)

        btn_create = PrimaryButton("+ Создать точку")
        btn_create.clicked.connect(self._create_point)
        btns.addWidget(btn_create, 1)

        btn_cleanup = LineButton("Очистить старые")
        btn_cleanup.clicked.connect(self._cleanup)
        btns.addWidget(btn_cleanup)

        # ⚠ Кнопка возврата к состоянию ДО первого запуска Lumen.
        #
        # Снимок создавался при каждом первом запуске (launcher.py),
        # но функции восстановления в проекте не было: записать
        # да, восстановить нечем. reg.restore_values() существовал
        # и тоже не вызывался нигде.
        #
        # Теперь state_snapshot.restore_from_snapshot() есть, и эта
        # кнопка его вызывает. Без неё функция была бы мёртвой.
        btn_orig = LineButton("⟲  Вернуть как до установки")
        btn_orig.setToolTip(
            "Возвращает параметры к состоянию, которое было до "
            "первого запуска Lumen. Создаётся снимок при установке.")
        btn_orig.clicked.connect(self._restore_original)
        btns.addWidget(btn_orig)

        root.addLayout(btns)

    def _restore_original(self):
        """
        Полный откат к состоянию до первого запуска.

        ⚠ Отличается от восстановления из «точки»: точка — это
        созданный вручную момент, а здесь возвращается то, что было
        ДО установки программы.
        """
        from core import state_snapshot as ss

        snap = ss.load_snapshot()
        if not snap:
            QMessageBox.warning(
                self, "Снимка нет",
                "Снимок состояния не найден.\n\n"
                "Он создаётся при первом запуске Lumen. Похоже, "
                "файл удалён или программа запущена впервые.")
            return

        when = snap.get("created", "неизвестно")
        if not snap.get("raw"):
            QMessageBox.warning(
                self, "Снимок без исходных значений",
                f"Снимок создан {when}, но не содержит значений, "
                "которые можно вернуть.\n\n"
                "Так выглядит снимок, созданный старой версией "
                "программы. Пересоздать его можно удалением файла "
                "before_first_launch.json, но тогда он запишет уже "
                "изменённое состояние — толку не будет.")
            return

        n = sum(len(v) for v in snap.get("raw", {}).values())

        a = QMessageBox.question(
            self, "Вернуть как до установки?",
            f"Снимок создан {when}.\n"
            f"Будет возвращено значений: {n}.\n\n"
            "Параметры, которых до установки не было, будут удалены.\n"
            "Те, что были, получат прежние значения.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        res = ss.restore_from_snapshot()

        lines = [f"Восстановлено значений: {res['ok']}"]
        if res["failed"]:
            lines.append(f"Не получилось: {res['failed']}")
        if res["skipped"]:
            lines.append("")
            lines.append("Пропущено:")
            lines.extend(f"  · {s}" for s in res["skipped"][:12])
            if len(res["skipped"]) > 12:
                lines.append(f"  · ...ещё {len(res['skipped']) - 12}")

        lines.append("")
        lines.append("Перезагрузи ПК, чтобы изменения вступили в силу.")

        if res["ok"]:
            QMessageBox.information(self, "Готово", "\n".join(lines))
        else:
            QMessageBox.warning(self, "Частично", "\n".join(lines))

    def _refresh(self):
        while self.list_lay.count() > 1:
            it = self.list_lay.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        backups = backup_manager.list_backups()

        if not backups:
            empty = QLabel("Нет сохранённых точек.\nНажми «Создать точку».")
            empty.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_MAIN}px;
                padding: 40px;
                background: transparent;
            """)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.list_lay.insertWidget(0, empty)
            return

        for b in backups:
            row = self._make_row(b)
            self.list_lay.insertWidget(self.list_lay.count() - 1, row)

    def _make_row(self, b: dict) -> QFrame:
        row = QFrame()
        is_orig = b.get("is_original", False)

        if is_orig:
            border = theme.ACCENT
            bg = "rgba(186, 66, 255, 30)"
        else:
            border = theme.BORDER
            bg = theme.BG_SIDEBAR

        row.setStyleSheet(f"""
            QFrame {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: {theme.RADIUS}px;
            }}
        """)
        row.setFixedHeight(58)

        h = QHBoxLayout(row)
        h.setContentsMargins(14, 8, 14, 8)
        h.setSpacing(10)

        icon = "🔒" if is_orig else "📌"
        ic = QLabel(icon)
        ic.setStyleSheet("font-size: 18px; background: transparent;")
        h.addWidget(ic)

        txt = QVBoxLayout()
        txt.setSpacing(1)

        name_text = "ОРИГИНАЛ" if is_orig else (b["name"] or "Точка")

        n = QLabel(name_text)
        n.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        txt.addWidget(n)

        d = QLabel(b["date"])
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        txt.addWidget(d)

        h.addLayout(txt, 1)

        btn_restore = QPushButton("Восстановить")
        btn_restore.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_restore.setFixedHeight(28)
        btn_restore.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {theme.ACCENT};
                border: 1px solid {theme.ACCENT};
                border-radius: {theme.RADIUS}px;
                padding: 2px 12px;
                font-size: {theme.FONT_SMALL}px;
            }}
            QPushButton:hover {{
                background-color: {theme.ACCENT};
                color: #ffffff;
            }}
        """)
        btn_restore.clicked.connect(
            lambda _, f=b["file"], n=name_text: self._restore(f, n)
        )
        h.addWidget(btn_restore)

        if not is_orig:
            btn_del = QPushButton("✕")
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.setFixedSize(28, 28)
            btn_del.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {theme.TEXT_MUTED};
                    border: none;
                    border-radius: {theme.RADIUS}px;
                }}
                QPushButton:hover {{
                    background-color: {theme.DANGER};
                    color: #ffffff;
                }}
            """)
            btn_del.clicked.connect(
                lambda _, f=b["file"]: self._delete(f)
            )
            h.addWidget(btn_del)

        return row

    def _create_point(self):
        name, ok = QInputDialog.getText(
            self, "Создать точку",
            "Название (например «До гейминга»):"
        )
        if not ok:
            return
        backup_manager.create_backup(name or "Точка")
        self._refresh()
        QMessageBox.information(self, "Готово", "Точка создана.")

    def _restore(self, filename: str, name: str):
        a = QMessageBox.question(
            self, "Восстановить?",
            f"Восстановить состояние из «{name}»?\n\n"
            f"Все твики вернутся к этой точке.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return

        ok, msg = backup_manager.restore(filename)
        if ok:
            QMessageBox.information(
                self, "Готово",
                f"Восстановлено!\n{msg}\n\n"
                f"Перезагрузи ПК для полного эффекта."
            )
        else:
            # ⚠ Раньше здесь стояло QMessageBox.warning(self,
            # "Ошибка", msg) — но msg приходит из функции как
            # «Восстановлено с ошибками: N», то есть часть
            # настроек вернулась, часть нет. Заголовок «Ошибка»
            # противоречил тексту: человек видел «Восстановлено
            # с ошибками» и думал, что не восстановилось ничего.
            QMessageBox.warning(
                self, "Восстановлено частично", msg)

    def _delete(self, filename: str):
        a = QMessageBox.question(
            self, "Удалить?",
            "Удалить эту точку восстановления?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return
        backup_manager.delete_backup(filename)
        self._refresh()

    def _cleanup(self):
        a = QMessageBox.question(
            self, "Очистить?",
            "Удалить все точки кроме ОРИГИНАЛА?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if a != QMessageBox.StandardButton.Yes:
            return
        backup_manager.clear_old_backups()
        self._refresh()

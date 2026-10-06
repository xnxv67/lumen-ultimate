"""
ui/master_dialog.py
Диалог прогресса мастера + чекбокс осторожных + отчёт.
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QProgressBar, QPushButton, QScrollArea, QWidget, QMessageBox,
    QCheckBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from . import theme
from core import master


TWEAK_NAMES = {
    "ultimate": "Ultimate Power Plan",
    "hyperv": "Hyper-V OFF",
    "pstate": "Force P0-State",
    "bufferbloat_off": "Anti-BufferBloat",
    "mouse_1to1": "Мышь 1:1",
    "timer_resolution": "Timer Resolution + HPET",
    "msi_mode": "MSI Mode для GPU",
    "hags": "HAGS (Win 11)",
}


class MasterThread(QThread):
    progress = pyqtSignal(str, int, int)
    finished = pyqtSignal(dict)

    def __init__(self, mode: str, allow_warnings: bool = False):
        super().__init__()
        self.mode = mode
        self.allow_warnings = allow_warnings

    def run(self):
        try:
            if self.mode == "apply":
                result = master.apply_all(
                    progress_callback=lambda n, i, t: self.progress.emit(n, i, t),
                    allow_warnings=self.allow_warnings,
                )
            else:
                result = master.revert_all(
                    progress_callback=lambda n, i, t: self.progress.emit(n, i, t),
                )
            self.finished.emit(result)
        except Exception as e:
            print(f"[master_dialog] {e}")
            self.finished.emit({
                "ok": [],
                "errors": [("Общая ошибка", str(e))],
                "skipped": [],
            })


class MasterDialog(QDialog):
    def __init__(self, mode: str = "apply", parent=None):
        super().__init__(parent)
        self.mode = mode
        self.allow_warnings = False

        title = (
            "🔥 Применение всех твиков" if mode == "apply"
            else "⟲ Отключение всех твиков"
        )
        self.setWindowTitle(title)
        self.setMinimumSize(560, 620)
        self.setStyleSheet(f"QDialog {{ background-color: #1a1a1a; }}")

        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        # Заголовок
        title_text = (
            "🔥  Применение всех твиков" if self.mode == "apply"
            else "⟲  Отключение всех твиков"
        )
        title = QLabel(title_text)
        title.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 18px;
            font-weight: 700;
            background: transparent;
        """)
        layout.addWidget(title)

        sub = QLabel("Выбери опции и нажми «Запустить»")
        sub.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        layout.addWidget(sub)

        # Чекбокс осторожных
        if self.mode == "apply":
            options_card = QFrame()
            options_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            options_card.setStyleSheet("""
                QFrame {
                    background-color: rgba(139, 92, 246, 0.1);
                    border: 1px solid rgba(139, 92, 246, 0.28);
                    border-radius: 10px;
                }
            """)
            opt_lay = QVBoxLayout(options_card)
            opt_lay.setContentsMargins(16, 14, 16, 14)
            opt_lay.setSpacing(8)

            self.cb_warnings = QCheckBox("🟡  Применять осторожные твики")
            self.cb_warnings.setChecked(False)
            self.cb_warnings.setCursor(Qt.CursorShape.PointingHandCursor)
            self.cb_warnings.setStyleSheet(f"""
                QCheckBox {{
                    color: {theme.TEXT};
                    font-size: {theme.FONT_MAIN}px;
                    font-weight: 600;
                    background: transparent;
                    padding: 4px 0;
                    spacing: 10px;
                }}
                QCheckBox::indicator {{
                    width: 20px;
                    height: 20px;
                    border-radius: 4px;
                    border: 2px solid rgba(139, 92, 246, 0.35);
                    background-color: rgba(139, 92, 246, 0.1);
                }}
                QCheckBox::indicator:hover {{
                    border-color: rgba(139, 92, 246, 0.35);
                    background-color: rgba(139, 92, 246, 0.22);
                }}
                QCheckBox::indicator:checked {{
                    background-color: {theme.ACCENT};
                    border-color: {theme.ACCENT};
                    image: none;
                }}
            """)
            opt_lay.addWidget(self.cb_warnings)

            hint = QLabel(
                "По умолчанию применяются только 🟢 безопасные твики.\n"
                "🔴 опасные — заблокированы автоматически."
            )
            hint.setWordWrap(True)
            hint.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 11px;
                background: transparent;
            """)
            opt_lay.addWidget(hint)

            layout.addWidget(options_card)

        # Заголовок модулей
        modules_title = QLabel("МОДУЛИ")
        modules_title.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            font-weight: 700;
            letter-spacing: 1px;
            padding: 6px 0 4px 0;
            background: transparent;
        """)
        layout.addWidget(modules_title)

        # Скролл со списком
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        self.items_lay = QVBoxLayout(container)
        self.items_lay.setContentsMargins(0, 0, 0, 0)
        self.items_lay.setSpacing(6)

        self.module_labels = {}
        for name, _ in master.MODULES:
            row = QFrame()
            row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            row.setStyleSheet("""
                QFrame {
                    background-color: rgba(139, 92, 246, 0.1);
                    border: 1px solid rgba(139, 92, 246, 0.22);
                    border-radius: 6px;
                }
            """)
            row.setFixedHeight(38)

            h = QHBoxLayout(row)
            h.setContentsMargins(14, 4, 14, 4)

            icon = QLabel("⏸")
            icon.setFixedWidth(24)
            icon.setStyleSheet("font-size: 14px; background: transparent;")
            h.addWidget(icon)
            self.module_labels[name] = icon

            n = QLabel(name)
            n.setStyleSheet(f"""
                color: {theme.TEXT};
                font-size: {theme.FONT_MAIN}px;
                font-weight: 500;
                background: transparent;
            """)
            h.addWidget(n)
            h.addStretch()

            self.items_lay.addWidget(row)

        self.items_lay.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll, 1)

        # Прогресс
        self.progress = QProgressBar()
        self.progress.setMaximum(len(master.MODULES))
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: rgba(139, 92, 246, 0.16);
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background-color: {theme.ACCENT};
                border-radius: 3px;
            }}
        """)
        layout.addWidget(self.progress)

        # Статус
        self.status = QLabel("Готово к запуску")
        self.status.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        layout.addWidget(self.status)

        # Блок пропущенных
        self.skipped_card = QFrame()
        self.skipped_card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.skipped_card.setVisible(False)
        self.skipped_card.setStyleSheet("""
            QFrame {
                background-color: rgba(139, 92, 246, 0.1);
                border: 1px solid rgba(139, 92, 246, 0.28);
                border-radius: 8px;
            }
        """)
        self.skipped_lay = QVBoxLayout(self.skipped_card)
        self.skipped_lay.setContentsMargins(14, 12, 14, 12)
        self.skipped_lay.setSpacing(4)
        layout.addWidget(self.skipped_card)

        # Кнопки
        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch()

        self.btn_run = QPushButton("▶  Запустить")
        self.btn_run.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_run.setFixedHeight(40)
        self.btn_run.setMinimumWidth(150)
        self.btn_run.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.ACCENT};
                color: {theme.ACCENT_TEXT};
                border: none;
                border-radius: 8px;
                padding: 8px 22px;
                font-weight: 700;
                font-size: {theme.FONT_MAIN}px;
            }}
            QPushButton:hover {{
                background-color: {theme.ACCENT_HOVER};
            }}
            QPushButton:disabled {{
                background-color: rgba(139, 92, 246, 0.22);
                color: {theme.TEXT_MUTED};
            }}
        """)
        self.btn_run.clicked.connect(self._start)
        btns.addWidget(self.btn_run)

        self.btn_close = QPushButton("Закрыть")
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.setFixedHeight(40)
        self.btn_close.setMinimumWidth(110)
        self.btn_close.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(139, 92, 246, 0.1);
                color: {theme.TEXT};
                border: 1px solid rgba(139, 92, 246, 0.28);
                border-radius: 8px;
                padding: 8px 22px;
                font-size: {theme.FONT_MAIN}px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: rgba(139, 92, 246, 0.28);
                border-color: rgba(139, 92, 246, 0.35);
            }}
        """)
        self.btn_close.clicked.connect(self.reject)
        btns.addWidget(self.btn_close)

        layout.addLayout(btns)

    def _start(self):
        self.btn_run.setEnabled(False)
        self.btn_run.setText("⏳  Работаю...")

        self.allow_warnings = False
        if hasattr(self, "cb_warnings") and self.cb_warnings is not None:
            self.allow_warnings = self.cb_warnings.isChecked()

        self.skipped_card.setVisible(False)
        while self.skipped_lay.count():
            it = self.skipped_lay.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        for icon in self.module_labels.values():
            icon.setText("⏸")

        self.progress.setValue(0)
        self.status.setText("Запускаю...")

        self.thread = MasterThread(self.mode, allow_warnings=self.allow_warnings)
        self.thread.progress.connect(self._on_progress)
        self.thread.finished.connect(self._on_finished)
        self.thread.start()

    def _on_progress(self, name, index, total):
        self.progress.setValue(index)
        self.status.setText(f"Обработка: {name}...")

        if name in self.module_labels:
            self.module_labels[name].setText("✅")

    def _on_finished(self, result):
        self.progress.setValue(len(master.MODULES))
        self.btn_run.setEnabled(True)
        self.btn_run.setText("▶  Запустить снова")

        ok = len(result.get("ok", []))
        errors = result.get("errors", [])
        skipped = result.get("skipped", [])

        if not errors:
            self.status.setText(f"✅ Готово! Успешно: {ok} модулей")
            self.status.setStyleSheet(f"""
                color: {theme.SUCCESS};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
                font-weight: 600;
            """)
        else:
            self.status.setText(
                f"⚠️ Готово: {ok} успешно, {len(errors)} ошибок"
            )
            self.status.setStyleSheet(f"""
                color: {theme.DANGER};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
                font-weight: 600;
            """)

        if skipped:
            self._show_skipped(skipped)

        if self.mode == "revert":
            self._ask_reboot()

    def _show_skipped(self, skipped: list):
        self.skipped_card.setVisible(True)

        title = QLabel(f"⚠️  Не применено: {len(skipped)} твиков")
        title.setStyleSheet(f"""
            color: {theme.WARNING};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        self.skipped_lay.addWidget(title)

        warnings = [(tid, reason) for tid, level, reason in skipped if level == "warning"]
        blocked = [(tid, reason) for tid, level, reason in skipped if level == "blocked"]

        if warnings:
            h = QLabel("🟡 ОСТОРОЖНЫЕ:")
            h.setStyleSheet(f"""
                color: {theme.WARNING};
                font-size: {theme.FONT_SMALL}px;
                font-weight: 700;
                background: transparent;
                padding-top: 6px;
            """)
            self.skipped_lay.addWidget(h)

            for tid, reason in warnings:
                name = TWEAK_NAMES.get(tid, tid)
                lbl = QLabel(f"   • {name} — {reason}")
                lbl.setWordWrap(True)
                lbl.setStyleSheet(f"""
                    color: {theme.TEXT_DIM};
                    font-size: 11px;
                    background: transparent;
                """)
                self.skipped_lay.addWidget(lbl)

        if blocked:
            h = QLabel("🔴 ОПАСНЫЕ:")
            h.setStyleSheet(f"""
                color: {theme.DANGER};
                font-size: {theme.FONT_SMALL}px;
                font-weight: 700;
                background: transparent;
                padding-top: 6px;
            """)
            self.skipped_lay.addWidget(h)

            for tid, reason in blocked:
                name = TWEAK_NAMES.get(tid, tid)
                lbl = QLabel(f"   • {name} — {reason}")
                lbl.setWordWrap(True)
                lbl.setStyleSheet(f"""
                    color: {theme.TEXT_DIM};
                    font-size: 11px;
                    background: transparent;
                """)
                self.skipped_lay.addWidget(lbl)

        if warnings:
            tip = QLabel(
                "💡 Чтобы применить 🟡 — поставь галочку и нажми «Запустить снова»"
            )
            tip.setWordWrap(True)
            tip.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 10px;
                background: transparent;
                padding-top: 8px;
            """)
            self.skipped_lay.addWidget(tip)

    def _ask_reboot(self):
        reply = QMessageBox.question(
            self, "Перезагрузить ПК?",
            "Все твики откатаны.\n\n"
            "⚠️ Для полного эффекта требуется ПЕРЕЗАГРУЗКА.\n\n"
            "Перезагрузить сейчас (через 30 секунд)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                from core import system_actions
                system_actions.restart(30)
            except Exception as e:
                QMessageBox.warning(self, "Ошибка", str(e))

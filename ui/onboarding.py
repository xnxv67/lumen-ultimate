"""
ui/onboarding.py
Онбординг-визард: 3 экрана при первом запуске.
"""

from PyQt6.QtWidgets import (
    QDialog, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QPushButton, QStackedWidget, QGraphicsOpacityEffect
)
from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve, pyqtSignal
from PyQt6.QtGui import QPixmap, QPainter, QColor, QFont

from . import theme
from core import config, compat


class Onboarding(QDialog):
    """
    Визард первого запуска. Три экрана:
      1. Приветствие
      2. Детект системы
      3. Рекомендация профиля
    """

    profile_chosen = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Lumen Ultimate — добро пожаловать")
        self.setFixedSize(640, 520)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setStyleSheet(f"""
            QDialog {{
                background-color: #141414;
            }}
        """)

        # ⚠ Профиль определяется по железу, а не ставится вручную.
        #
        # Раньше здесь стоял _chosen_profile = "balanced" для
        # всех. То есть при первом запуске программа молча
        # выбирала «баланс» независимо от компьютера: и на
        # Ryzen 5 7500F с 15 ГБ, и на чём-то слабом. Пользователь
        # получал более осторожный профиль, чем машина выдерживает,
        # и объяснения этому не было нигде.
        #
        # Теперь выбор делает auto_tuner.detect_profile() — тот
        # же код, что и в основном применении, чтобы визард и
        # кнопка «Оптимизировать» не спорили друг с другом.
        self._detected_reason = ""
        self._chosen_profile = self._detect_profile_for_picker()

        self._init_ui()
        self._goto(0)

    # Профили auto_tuner и профили приложения называются
    # по-разному: «шутер» там, «максимум» здесь. Словари
    # разные, поэтому соответствие объявлено явно, а не
    # подставляется по совпадению имени.
    _TUNER_TO_APP = {
        "safe": "safe",
        "balanced": "balanced",
        "shooter": "aggressive",
    }

    def _detect_profile_for_picker(self) -> str:
        """Профиль, подходящий этому компьютеру, в терминах UI."""
        try:
            from core import auto_tuner
            name, reason = auto_tuner.detect_profile()
            self._detected_reason = reason
            return self._TUNER_TO_APP.get(name, "balanced")
        except Exception as e:
            print(f"[onboarding] профиль не определён: {e}")
            return "balanced"

    # ============================================================
    # UI
    # ============================================================
    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- Заголовок ---
        header = QFrame()
        header.setFixedHeight(64)
        header.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(139, 92, 246, 0.05);
                border-bottom: 1px solid rgba(139, 92, 246, 0.16);
            }}
        """)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(24, 0, 24, 0)

        logo = QLabel("◈  Lumen")
        logo.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 16px;
            font-weight: 800;
            background: transparent;
            letter-spacing: 1px;
        """)
        hl.addWidget(logo)
        hl.addStretch()

        self.step_label = QLabel("Шаг 1 / 3")
        self.step_label.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            font-weight: 600;
            background: transparent;
        """)
        hl.addWidget(self.step_label)

        root.addWidget(header)

        # --- Стек экранов ---
        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background: transparent;")
        root.addWidget(self.stack, 1)

        # ⚠ Визард оставлен на ОДНОЙ странице.
        #
        # Раньше их было три: приветствие → «комплектующие» →
        # выбор профиля. Страницу профиля удалили раньше, потому
        # что визард ничего не применял. Остались две, и обе
        # бесполезны: приветствие ни о чём не сообщает, а
        # «комплектующие» просто перечисляет процессор, память и
        # видеокарту — то, что и так видно в системе.
        #
        # Пользователь: «стартовое окно, где два раза надо
        # нажимать “Далее”, бесполезное». Правильно — нажимать
        # было нечего.
        #
        # Теперь это один экран с выбором профиля, и кнопка сразу
        # «Готово». Профиль при этом не выдумывается, а
        # определяется по железу — см. _detected_profile.
        self.stack.addWidget(self._make_page_profile())

        # --- Футер с кнопками ---
        footer = QFrame()
        footer.setFixedHeight(72)
        footer.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(139, 92, 246, 0.05);
                border-top: 1px solid rgba(139, 92, 246, 0.16);
            }}
        """)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(24, 0, 24, 0)
        fl.setSpacing(10)

        self.btn_skip = QPushButton("Пропустить")
        self.btn_skip.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_skip.setFixedHeight(38)
        self.btn_skip.setMinimumWidth(120)
        self.btn_skip.clicked.connect(self._skip)
        self.btn_skip.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                color: {theme.TEXT_MUTED};
                border: 1px solid rgba(139, 92, 246, 0.22);
                border-radius: 8px;
                padding: 6px 18px;
                font-size: {theme.FONT_MAIN}px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                color: {theme.TEXT};
                border-color: rgba(139, 92, 246, 0.35);
            }}
        """)
        fl.addWidget(self.btn_skip)

        fl.addStretch()

        self.btn_back = QPushButton("←  Назад")
        self.btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_back.setFixedHeight(38)
        self.btn_back.setMinimumWidth(110)
        self.btn_back.clicked.connect(self._back)
        self.btn_back.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(139, 92, 246, 0.1);
                color: {theme.TEXT};
                border: 1px solid rgba(139, 92, 246, 0.28);
                border-radius: 8px;
                padding: 6px 18px;
                font-size: {theme.FONT_MAIN}px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: rgba(139, 92, 246, 0.22);
                border-color: rgba(139, 92, 246, 0.35);
            }}
        """)
        fl.addWidget(self.btn_back)

        self.btn_next = QPushButton("Далее  →")
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next.setFixedHeight(38)
        self.btn_next.setMinimumWidth(140)
        self.btn_next.clicked.connect(self._next)
        self.btn_next.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.ACCENT};
                color: #000000;
                border: none;
                border-radius: 8px;
                padding: 6px 22px;
                font-size: {theme.FONT_MAIN}px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: #e8e8e8;
            }}
        """)
        fl.addWidget(self.btn_next)

        root.addWidget(footer)

    # ============================================================
    # ЭКРАН 1 — ПРИВЕТСТВИЕ
    # ============================================================

    def _make_advantage_tile(self, emoji: str, title: str, desc: str) -> QFrame:
        f = QFrame()
        f.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        f.setFixedSize(150, 120)
        f.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(139, 92, 246, 0.1);
                border: 1px solid rgba(139, 92, 246, 0.22);
                border-radius: 12px;
            }}
        """)
        v = QVBoxLayout(f)
        v.setContentsMargins(12, 14, 12, 14)
        v.setSpacing(4)
        v.setAlignment(Qt.AlignmentFlag.AlignCenter)

        e = QLabel(emoji)
        e.setAlignment(Qt.AlignmentFlag.AlignCenter)
        e.setStyleSheet("font-size: 26px; background: transparent;")
        v.addWidget(e)

        t = QLabel(title)
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(t)

        d = QLabel(desc)
        d.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(d)

        return f

    # ============================================================
    # ЭКРАН 2 — СИСТЕМА
    # ============================================================


    # ============================================================
    # ЭКРАН 3 — ПРОФИЛЬ
    # ============================================================
    def _make_page_profile(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(48, 32, 48, 32)
        lay.setSpacing(12)

        h = QLabel("Какой профиль поставить?")
        h.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 22px;
            font-weight: 800;
            background: transparent;
        """)
        lay.addWidget(h)

        sub = QLabel(
            "Можно поменять в любой момент — "
            "кнопка «⚖ Профиль» в верхней панели."
        )
        sub.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_MAIN}px;
            background: transparent;
            padding-bottom: 8px;
        """)
        lay.addWidget(sub)

        # Карточки профилей
        self.profile_cards = {}

        # ⚠ Было 4 профиля: Безопасный, Сбалансированный,
        # Агрессивный и ULTIMATE. Пользователь заметил, что
        # половина стала пустышками, и попросил оставить как
        # в настройках видеокарты — максимум, баланс и по
        # умолчанию.
        #
        # Пустышки потому, что профили перечисляют модули целиком,
        # а внутри модулей вредные твики вырезаны. «Агрессивный»
        # и ULTIMATE отличались от «Сбалансированного» почти ничем,
        # и четыре почти одинаковых варианта только запутывали.
        for pid, emoji, title, desc, _was_rec in [
            ("safe", "\U0001F4CB", "По умолчанию",
             "Только проверенное. Точно ничего не сломает.",
             False),
            ("balanced", "⚖", "Баланс",
             "Оптимум для большинства: Windows, видеокарта, сеть.",
             False),
            ("aggressive", "⚡", "Максимум",
             "Всё, что может ускорить. Карта греется сильнее.",
             False),
        ]:
            # ⚠ Рекомендуемым помечается профиль, определённый по
            # железу, а не зашитый. Раньше «рекомендация» стояла
            # жёстко на «по умолчанию», то есть на первом экране
            # подсказка говорила одно, а применялось другое.
            recommended = (pid == self._chosen_profile)
            card = self._make_profile_card(
                pid, emoji, title, desc, recommended)
            lay.addWidget(card)

        lay.addStretch()

        # ⚠ Почему именно этот профиль — прямой ответ на вопрос
        # «почему так?». Человек видит, что выбор сделан по его
        # железу, а не взят с потолка.
        if self._detected_reason:
            why = QLabel(f"📊 Для этого компьютера выбран "
                         f"профиль выше — {self._detected_reason}")
            why.setWordWrap(True)
            why.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
                padding-top: 6px;
            """)
            lay.addWidget(why)

        hint = QLabel(
            "💡 Ничего не применяется автоматически. Профиль только "
            "запомнится — включить его можно вручную кнопкой "
            "«⚡ Профиль» в верхней панели."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        lay.addWidget(hint)

        return page

    def _make_profile_card(self, pid: str, emoji: str, title: str,
                            desc: str, recommended: bool) -> QFrame:
        f = QFrame()
        f.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        f.setCursor(Qt.CursorShape.PointingHandCursor)
        f.setFixedHeight(72)

        def style_for(selected: bool) -> str:
            if selected:
                return f"""
                    QFrame {{
                        background-color: rgba(139, 92, 246, 0.22);
                        border: 2px solid {theme.ACCENT};
                        border-radius: 12px;
                    }}
                """
            return f"""
                QFrame {{
                    background-color: rgba(139, 92, 246, 0.1);
                    border: 1px solid rgba(139, 92, 246, 0.22);
                    border-radius: 12px;
                }}
                QFrame:hover {{
                    background-color: rgba(139, 92, 246, 0.16);
                    border-color: rgba(139, 92, 246, 0.35);
                }}
            """

        f.setStyleSheet(style_for(pid == self._chosen_profile))

        h = QHBoxLayout(f)
        h.setContentsMargins(16, 10, 16, 10)
        h.setSpacing(12)

        em = QLabel(emoji)
        em.setFixedWidth(32)
        em.setStyleSheet("font-size: 22px; background: transparent;")
        h.addWidget(em)

        txt = QVBoxLayout()
        txt.setSpacing(2)

        top = QHBoxLayout()
        top.setSpacing(8)

        t = QLabel(title)
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 1}px;
            font-weight: 700;
            background: transparent;
        """)
        top.addWidget(t)

        if recommended:
            badge = QLabel("РЕКОМЕНДУЕТСЯ")
            badge.setStyleSheet(f"""
                color: #4ade80;
                font-size: 9px;
                font-weight: 800;
                letter-spacing: 1px;
                background-color: rgba(74, 222, 128, 0.15);
                border: 1px solid rgba(74, 222, 128, 0.40);
                border-radius: 4px;
                padding: 2px 6px;
            """)
            top.addWidget(badge)

        top.addStretch()
        txt.addLayout(top)

        d = QLabel(desc)
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            background: transparent;
        """)
        txt.addWidget(d)

        h.addLayout(txt, 1)

        # индикатор выбора
        dot = QLabel("●" if pid == self._chosen_profile else "○")
        dot.setFixedWidth(20)
        dot.setStyleSheet(f"""
            color: {theme.ACCENT if pid == self._chosen_profile else theme.TEXT_MUTED};
            font-size: 18px;
            background: transparent;
        """)
        h.addWidget(dot)

        f._pid = pid
        f._dot = dot
        f._style_for = style_for

        # Click
        f.mousePressEvent = lambda ev, _f=f: self._select_profile(_f)

        self.profile_cards[pid] = f
        return f

    def _select_profile(self, card):
        pid = card._pid
        self._chosen_profile = pid

        for p, c in self.profile_cards.items():
            selected = (p == pid)
            c.setStyleSheet(c._style_for(selected))
            c._dot.setText("●" if selected else "○")
            c._dot.setStyleSheet(f"""
                color: {theme.ACCENT if selected else theme.TEXT_MUTED};
                font-size: 18px;
                background: transparent;
            """)

    # ============================================================
    # НАВИГАЦИЯ
    # ============================================================
    def _goto(self, idx: int):
        self.stack.setCurrentIndex(idx)
        last = self.stack.count() - 1
        self.step_label.setText(f"Шаг {idx + 1} / {last + 1}")

        self.btn_back.setVisible(idx > 0)
        self.btn_skip.setVisible(idx < last)

        if idx < last:
            self.btn_next.setText("Далее  →")
        else:
            self.btn_next.setText("✓  Готово")

        # Анимация появления
        widget = self.stack.widget(idx)
        eff = QGraphicsOpacityEffect()
        eff.setOpacity(0.0)
        widget.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity")
        anim.setDuration(220)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda: widget.setGraphicsEffect(None))
        anim.start()
        self._anim = anim

    def _next(self):
        idx = self.stack.currentIndex()
        last = self.stack.count() - 1
        if idx < last:
            self._goto(idx + 1)
        else:
            self._finish()

    def _back(self):
        idx = self.stack.currentIndex()
        if idx > 0:
            self._goto(idx - 1)

    def _skip(self):
        # Сохраняем что онбординг пройден (пропущен)
        try:
            s = config.load_settings()
            s["onboarding_done"] = True
            s["active_profile"] = ""
            config.save_settings(s)
        except Exception:
            pass
        self.reject()

    def _finish(self):
        try:
            s = config.load_settings()
            s["onboarding_done"] = True
            s["active_profile"] = self._chosen_profile
            config.save_settings(s)
        except Exception as e:
            print(f"[onboarding] save settings: {e}")

        # Сигнал один. Раньше слались и profile_chosen, и finished —
        # оба вызывали open_main, и главное окно открывалось дважды.
        self.accept()


# ============================================================
# ХЕЛПЕР
# ============================================================
def needs_onboarding() -> bool:
    """
    True — если юзер ещё не проходил визард.

    ⚠ Всегда False: первый экран убран по просьбе. Он
    спрашивал профиль при каждом запуске на чистой машине, а
    профиль сам по себе ничего не применяет (см.
    _remember_chosen_profile в launcher.py) — то есть экран
    спрашивал, не делая ничего.

    Сам визард и класс Onboarding оставлены: код вызова на
    месте, и если экран понадобится, достаточно вернуть здесь
    `not s.get("onboarding_done", False)`.
    """
    return False

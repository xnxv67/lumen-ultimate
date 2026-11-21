"""
ui/widgets.py
Кастомные виджеты + TweakRow (серая тема, стекло).
"""

from PyQt6.QtWidgets import (
    QWidget, QPushButton, QFrame, QLabel, QHBoxLayout, QVBoxLayout,
    QStackedWidget, QGraphicsOpacityEffect, QGraphicsDropShadowEffect
)
from PyQt6.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, QPoint,
    pyqtProperty, pyqtSignal, QSize, QTimer
)
from PyQt6.QtGui import QColor, QPainter, QCursor, QGuiApplication

from . import theme


# КАРТОЧКА
class Card(QFrame):
    def __init__(self, parent=None, shadow: bool = False):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            Card {{
                background-color: rgba(99, 102, 241, 0.1);
                border: 1px solid rgba(99, 102, 241, 0.22);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        if shadow:
            self._add_shadow()

    def _add_shadow(self):
        sh = QGraphicsDropShadowEffect(self)
        sh.setBlurRadius(28)
        sh.setOffset(0, 6)
        sh.setColor(QColor(0, 0, 0, 140))
        self.setGraphicsEffect(sh)


# ЛИНЕЙНАЯ КНОПКА
class LineButton(QPushButton):
    def __init__(self, text: str, parent=None, danger: bool = False):
        super().__init__(text, parent)
        self._danger = danger
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(theme.BUTTON_HEIGHT)
        self._apply_theme()

    def _apply_theme(self):
        if self._danger:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(239, 68, 68, 0.10);
                    color: #f87171;
                    border: 1px solid rgba(239, 68, 68, 0.35);
                    border-radius: {theme.RADIUS_SM}px;
                    padding: 7px 16px;
                    font-size: {theme.FONT_MAIN}px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background-color: rgba(239, 68, 68, 0.20);
                    border-color: #ef4444;
                    color: #ffffff;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(99, 102, 241, 0.1);
                    color: {theme.TEXT};
                    border: 1px solid rgba(99, 102, 241, 0.28);
                    border-radius: {theme.RADIUS_SM}px;
                    padding: 7px 16px;
                    font-size: {theme.FONT_MAIN}px;
                    font-weight: 500;
                }}
                QPushButton:hover {{
                    background-color: rgba(99, 102, 241, 0.22);
                    border-color: rgba(99, 102, 241, 0.35);
                }}
            """)


# ГЛАВНАЯ КНОПКА
class PrimaryButton(QPushButton):
    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(theme.BUTTON_HEIGHT + 4)
        self._apply_theme()

    def _apply_theme(self):
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {theme.ACCENT};
                color: {theme.ACCENT_TEXT};
                border: none;
                border-radius: {theme.RADIUS_SM}px;
                padding: 8px 20px;
                font-weight: 700;
                font-size: {theme.FONT_MAIN}px;
            }}
            QPushButton:hover {{
                background-color: {theme.ACCENT_HOVER};
            }}
            QPushButton:pressed {{
                background-color: {theme.ACCENT_PRESS};
            }}
        """)


# ПЕРЕКЛЮЧАТЕЛЬ
class ToggleSwitch(QWidget):
    toggled = pyqtSignal(bool)

    def __init__(self, parent=None, checked: bool = False):
        super().__init__(parent)
        self.setFixedSize(42, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._progress = 1.0 if checked else 0.0
        # ⚠ Состояние хранится отдельно от анимации.
        #
        # Раньше единственным источником правды был _progress,
        # а он менялся анимацией за 180 мс. Из-за этого сразу
        # после setChecked(True) isChecked() возвращал False —
        # состояние ещё не «доехало».
        #
        # На живом интерфейсе это выглядело как «переключатель не
        # двигается»: вкладка ставила состояние, а следующая же
        # проверка читала старое. И вообще любой код, который
        # спрашивает состояние сразу после установки, получал
        # неправду.
        #
        # Теперь _checked — правда сразу, _progress только рисует.
        self._checked = bool(checked)

        self._anim = QPropertyAnimation(self, b"progress")
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        theme.get_manager().theme_changed.connect(lambda _: self.update())

    def get_progress(self):
        return self._progress

    def set_progress(self, v):
        self._progress = v
        self.update()

    progress = pyqtProperty(float, get_progress, set_progress)

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, checked: bool, emit: bool = False):
        checked = bool(checked)
        changed = checked != self._checked
        self._checked = checked
        target = 1.0 if checked else 0.0
        self._anim.stop()
        self._anim.setStartValue(self._progress)
        self._anim.setEndValue(target)
        self._anim.start()
        # ⚠ _progress здесь намеренно не подменяем на target.
        # Анимация должна доехать плавно — человек заметил и
        # оценил, что переключатели двигаются мягко. Состояние
        # уже считается верным через _checked, поэтому читать
        # его можно сразу, не дожидаясь конца анимации.
        if emit and changed:
            self.toggled.emit(checked)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            new_state = not self.isChecked()
            self.setChecked(new_state)
            self.toggled.emit(new_state)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        h = rect.height()
        radius = h / 2

        on_color = QColor(theme.ACCENT)
        off_color = QColor("#2b2f45")

        p = self._progress
        track_color = QColor(
            int(off_color.red() + (on_color.red() - off_color.red()) * p),
            int(off_color.green() + (on_color.green() - off_color.green()) * p),
            int(off_color.blue() + (on_color.blue() - off_color.blue()) * p),
            int(255 * max(0.35, p)),
        )

        painter.setPen(QColor(theme.BORDER))
        painter.setBrush(track_color)
        painter.drawRoundedRect(rect, radius, radius)

        knob = h - 4
        padding = 2
        x_off = padding
        x_on = rect.width() - knob - padding
        knob_x = x_off + (x_on - x_off) * self._progress
        knob_y = (h - knob) / 2

        knob_color = QColor("#ffffff") if self.isChecked() else QColor("#c8cde0")
        painter.setBrush(knob_color)
        painter.drawEllipse(int(knob_x), int(knob_y), knob, knob)
        painter.end()


# СОВМЕСТИМЫЙ ТУМБЛЕР
class CompatToggle(QWidget):
    toggled = pyqtSignal(bool)

    def __init__(self, tweak_id: str, parent=None):
        super().__init__(parent)
        self.tweak_id = tweak_id

        try:
            from core import compat
            self._status, self._reason = compat.check_tweak(tweak_id)
        except Exception:
            self._status, self._reason = "ok", "Подходит"

        # ⚠ Раньше предупреждение пряталось только в подсказке
        # при наведении на кружок 8×8 пикселей. На практике это
        # значит «пользователь не узнает»: специально наводить
        # мышь на точку и ждать — никто этого не делает.
        #
        # Из 27 настроек с риском или блокировкой на этой машине
        # почти все показывались просто зелёным кружком.
        # Теперь причина видна сразу, без наведения.
        self.setFixedHeight(24)

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)

        self.indicator = QLabel()
        self.indicator.setFixedSize(8, 8)
        self.indicator.setStyleSheet(self._indicator_style())
        h.addWidget(self.indicator)

        if self._status == "warning":
            # короткая метка рядом с переключателем
            self._badge = QLabel("⚠")
            self._badge.setFixedWidth(16)
            self._badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._badge.setStyleSheet(
                "color: #f59e0b; font-size: 13px; background: transparent;")
            self._badge.setToolTip(self._reason)
            h.addWidget(self._badge)
        elif self._status == "blocked":
            self._badge = QLabel("🚫")
            self._badge.setFixedWidth(16)
            self._badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._badge.setStyleSheet(
                "color: #ef4444; font-size: 12px; background: transparent;")
            self._badge.setToolTip(self._reason)
            h.addWidget(self._badge)
        else:
            self._badge = None

        self.toggle = ToggleSwitch()
        self.toggle.toggled.connect(self._on_toggle)

        if self._status == "blocked":
            self.toggle.setEnabled(False)
            self.toggle.setCursor(Qt.CursorShape.ForbiddenCursor)
        else:
            self.toggle.setCursor(Qt.CursorShape.PointingHandCursor)

        h.addWidget(self.toggle)

        self.setToolTip(self._reason)

    def _indicator_style(self) -> str:
        color = {
            "ok": theme.SUCCESS,
            "warning": theme.WARNING,
            "blocked": theme.DANGER,
        }.get(self._status, theme.TEXT_MUTED)
        return f"QLabel {{ background-color: {color}; border-radius: 4px; }}"

    def _on_toggle(self, state: bool):
        # ⚠ Раньше статус warning просто пропускался: переключатель
        # взводился, настройка применялась, а причина риска жила
        # в подсказке кружка 8×8.
        #
        # Настройка не скрывается — правило проекта: вредное
        # исправляем, а не прячем. Но пользователь должен узнать
        # о риске до применения, а не после.
        if state and self._status == "warning":
            from PyQt6.QtWidgets import QMessageBox
            ans = QMessageBox.warning(
                self, "Внимание",
                f"{self._reason}\n\nПрименить всё равно?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if ans != QMessageBox.StandardButton.Yes:
                self.toggle.blockSignals(True)
                self.toggle.setChecked(False)
                self.toggle.blockSignals(False)
                return

        self.toggled.emit(state)

    def isChecked(self) -> bool:
        return self.toggle.isChecked()

    def setChecked(self, checked: bool):
        self.toggle.setChecked(checked)

    def blockSignals(self, b: bool):
        return self.toggle.blockSignals(b)


# TOOLTIP-ПЛАШКА
class HoverTip(QWidget):
    def __init__(self, text: str, parent=None):
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.ToolTip |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)

        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        lbl.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 12px;
            background: transparent;
        """)
        layout.addWidget(lbl)

        self.setStyleSheet("""
            HoverTip {
                background-color: #1f1f1f;
                border: 1px solid rgba(99, 102, 241, 0.35);
                border-radius: 6px;
            }
        """)
        self.setMaximumWidth(460)
        self.adjustSize()

    def show_at_cursor(self):
        try:
            pos = QCursor.pos()
            self.move(pos.x() + 15, pos.y() + 15)
            self.show()
            self.raise_()

            screen = QGuiApplication.primaryScreen()
            if screen:
                geo = screen.availableGeometry()
                my = self.geometry()
                if my.right() > geo.right():
                    self.move(geo.right() - my.width() - 5, my.y())
                if my.bottom() > geo.bottom():
                    self.move(my.x(), geo.bottom() - my.height() - 5)
        except Exception as e:
            print(f"[HoverTip] {e}")


# INFO-КНОПКА
class InfoButton(QPushButton):
    def __init__(self, tooltip_text: str, parent=None):
        super().__init__("?", parent)
        self._tip_text = tooltip_text
        self._tip = None

        self.setFixedSize(20, 20)
        self.setCursor(Qt.CursorShape.WhatsThisCursor)

        self.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(99, 102, 241, 0.16);
                color: {theme.TEXT_DIM};
                border: 1px solid rgba(99, 102, 241, 0.35);
                border-radius: 10px;
                font-size: 11px;
                font-weight: 700;
                padding: 0;
            }}
            QPushButton:hover {{
                background-color: rgba(99, 102, 241, 0.35);
                color: {theme.TEXT};
                border-color: rgba(99, 102, 241, 0.35);
            }}
        """)

    def enterEvent(self, event):
        try:
            if self._tip is None:
                self._tip = HoverTip(self._tip_text)
            self._tip.show_at_cursor()
        except Exception as e:
            print(f"[InfoButton] {e}")
        super().enterEvent(event)

    def leaveEvent(self, event):
        try:
            if self._tip:
                self._tip.hide()
        except Exception:
            pass
        super().leaveEvent(event)


# ЗАГОЛОВОК СЕКЦИИ
class SectionTitle(QLabel):
    def __init__(self, text: str, parent=None):
        super().__init__(text.upper(), parent)
        self.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: {theme.FONT_SMALL}px;
            font-weight: 700;
            letter-spacing: 1px;
            padding: 10px 4px 6px 4px;
            background: transparent;
        """)


# КНОПКА САЙДБАРА
class SidebarButton(QPushButton):
    """
    Кнопка раздела в сайдбаре.

    ⚠ Показывает количество включённых настроек: пользователь не мог
    понять, применено что-то или нет, пока не заходил внутрь вкладки.
    Теперь видно сразу с главного экрана.
    """

    def __init__(self, emoji: str, text: str, parent=None):
        self._emoji = emoji
        self._text = text
        self._count = None
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(32)
        self.setCheckable(True)
        self._apply_style(active=False)

    def set_active(self, active: bool):
        self._apply_style(active)
        self.setChecked(active)

    def set_count(self, n):
        """n — сколько настроек включено; None или 0 — ничего."""
        self._count = n
        self._refresh_text()

    def _refresh_text(self):
        if self._count:
            self.setText(f"  {self._emoji}   {self._text}   ·  {self._count}")
        else:
            self.setText(f"  {self._emoji}   {self._text}")

    def _apply_style(self, active: bool):
        if active:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: rgba(99, 102, 241, 0.28);
                    color: {theme.TEXT};
                    border: none;
                    border-left: 2px solid #6366f1;
                    border-radius: {theme.RADIUS_SM}px;
                    padding: 4px 10px;
                    text-align: left;
                    font-size: {theme.FONT_MAIN}px;
                    font-weight: 700;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {theme.TEXT_DIM};
                    border: none;
                    border-left: 2px solid transparent;
                    border-radius: {theme.RADIUS_SM}px;
                    padding: 4px 10px;
                    text-align: left;
                    font-size: {theme.FONT_MAIN}px;
                }}
                QPushButton:hover {{
                    background-color: rgba(99, 102, 241, 0.16);
                    color: {theme.TEXT};
                }}
            """)
        self._refresh_text()


# ANIMATED STACK
_ANIMATIONS_ENABLED = True


def set_animations(enabled: bool):
    """
    Глобальный выключатель переходов.

    ⚠ Нужен «режиму слабого ПК»: QGraphicsOpacityEffect считает
    отдельную текстуру при каждом переключении вкладки, и на
    встроенной графике это заметные подвисания.
    """
    global _ANIMATIONS_ENABLED
    _ANIMATIONS_ENABLED = bool(enabled)


def animations_enabled() -> bool:
    return _ANIMATIONS_ENABLED


def _can_fade(widget) -> bool:
    """
    Стоит ли анимировать появление этой вкладки.

    ⚠ Нет, если внутри есть QScrollArea.

    QGraphicsOpacityEffect перерисовывает виджет в offscreen-текстуру.
    Для простых виджетов это дёшево, для вкладки со скроллом внутри
    текстура считается неверно, и на экране остаётся пустое место.
    Проверено на вкладке приватности: два QScrollArea, и после
    перехода на неё ничего не было видно.

    Короче: красота перехода не стоит пустой вкладки.
    """
    try:
        from PyQt6.QtWidgets import QScrollArea
        if widget.findChild(QScrollArea) is not None:
            return False
    except Exception:
        return False
    return True


class AnimatedStack(QStackedWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._anim = None

    def setCurrentIndex(self, index: int):
        if index == self.currentIndex():
            return

        super().setCurrentIndex(index)

        # ⚠ «Режим слабого ПК» выключает эффект целиком: без него
        # вкладка показывается сразу, без текстуры и таймера.
        if not _ANIMATIONS_ENABLED:
            return

        widget = self.widget(index)
        if widget is None:
            return

        # ⚠ Раньше здесь всегда ставился QGraphicsOpacityEffect с
        # анимацией прозрачности 220 мс.
        #
        # На вкладке приватности это приводило к тому, что вкладка
        # открывалась пустой: QGraphicsOpacityEffect кеширует виджет
        # в текстуру, а у вкладки с QScrollArea внутри текстура
        # считается неверно и остаётся пустой. Эффект снимался по
        # сигналу finished — но если анимация не стартовала (окно
        # ещё не показано, или платформа не поддерживает композитинг),
        # сигнал не приходил, и прозрачность оставалась 0 навсегда.
        #
        # Пользователь видел пустую вкладку и писал, что приватность
        # «не открывается».
        #
        # Теперь анимация применяется не ко всем вкладкам, а только
        # к лёгким, и всегда со страховкой: даже если анимация не
        # завершится, прозрачность принудительно станет 1.

        if not _can_fade(widget):
            return

        eff = QGraphicsOpacityEffect()
        eff.setOpacity(0.0)
        widget.setGraphicsEffect(eff)

        def _finish():
            # ⚠ Страховка может сработать уже после того, как Qt
            # удалил эффект (например, вкладку закрыли или пересоздали).
            # Обращение к удалённому C++ объексу бросает
            # RuntimeError, и это роняло программу.
            try:
                if eff is not None:
                    eff.setOpacity(1.0)
                widget.setGraphicsEffect(None)
            except RuntimeError:
                # объект уже удалён Qt — ничего чинить не нужно
                pass

        self._anim = QPropertyAnimation(eff, b"opacity")
        self._anim.setDuration(220)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(_finish)
        self._anim.start()

        # если анимация по какой-то причине не дойдёт до конца,
        # страховка сработает по таймеру. 220 мс анимации + запас.
        QTimer.singleShot(400, _finish)


# TWEAK-ROW
class TweakRow(QFrame):
    COMPACT_MODE = False
    _instances = []

    def __init__(
        self,
        tweak_id: str,
        emoji: str,
        name: str,
        short: str = "",
        tooltip_text: str = "",
        on_toggle=None,
        value_widget=None,
        parent=None,
    ):
        super().__init__(parent)

        self.tweak_id = tweak_id
        self.emoji = emoji
        self.name = name
        self.short = short
        self.tooltip_text = tooltip_text
        self._on_toggle_cb = on_toggle
        # ⚠ Добавлено. Поле ввода есть не у каждой строки: у
        # большинства настроек включение и выключение — это две
        # разные команды, и числа между ними нет. Поле передаёт
        # тот, кому оно нужно, поэтому класс остаётся прежним для
        # всех существующих вызовов.
        self._value_widget = value_widget

        self._build_ui()
        TweakRow._instances.append(self)
        self._apply_mode()

    def _build_ui(self):
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            TweakRow {{
                background-color: rgba(99, 102, 241, 0.1);
                border: 1px solid rgba(99, 102, 241, 0.22);
                border-radius: {theme.RADIUS}px;
            }}
            TweakRow:hover {{
                background-color: rgba(99, 102, 241, 0.16);
                border-color: rgba(99, 102, 241, 0.35);
            }}
        """)

        self._main_layout = QHBoxLayout(self)
        self._main_layout.setSpacing(10)

        self._txt_layout = QVBoxLayout()
        self._txt_layout.setSpacing(2)

        name_row = QHBoxLayout()
        name_row.setSpacing(6)

        self._name_label = QLabel(f"{self.emoji}  {self.name}")
        self._name_label.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 600;
            background: transparent;
        """)
        name_row.addWidget(self._name_label)

        if self.tooltip_text:
            self._info_btn = InfoButton(self.tooltip_text)
            name_row.addWidget(self._info_btn)

        name_row.addStretch()
        self._txt_layout.addLayout(name_row)

        self._short_label = QLabel(self.short)
        self._short_label.setWordWrap(True)
        self._short_label.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        self._txt_layout.addWidget(self._short_label)

        self._main_layout.addLayout(self._txt_layout, 1)

        # ⚠ Поле входит между текстом и переключателем: глаз идёт
        # слева направо, значение относится к настройке, а
        # переключатель — это про неё же. Справа от него поле
        # выглядело бы частью следующей строки.
        if self._value_widget is not None:
            self._main_layout.addWidget(
                self._value_widget, 0, Qt.AlignmentFlag.AlignVCenter)

        self._toggle_widget = CompatToggle(self.tweak_id)
        self._toggle_widget.toggled.connect(self._handle_toggle)
        self._main_layout.addWidget(self._toggle_widget)

    def _apply_mode(self):
        compact = TweakRow.COMPACT_MODE

        if compact:
            self._short_label.setVisible(False)
            self._main_layout.setContentsMargins(12, 6, 12, 6)
            self._main_layout.setSpacing(8)
            self._txt_layout.setSpacing(0)
            self.setMinimumHeight(44)
            self.setMaximumHeight(44)
        else:
            self._short_label.setVisible(bool(self.short))
            self._main_layout.setContentsMargins(14, 10, 14, 10)
            self._main_layout.setSpacing(10)
            self._txt_layout.setSpacing(2)
            self.setMinimumHeight(72)
            self.setMaximumHeight(16777215)

        self.updateGeometry()
        self.update()

    def _handle_toggle(self, state: bool):
        if self._on_toggle_cb:
            try:
                self._on_toggle_cb(self.tweak_id, state)
            except Exception as e:
                print(f"[TweakRow] {self.tweak_id}: {e}")

    def isChecked(self) -> bool:
        return self._toggle_widget.isChecked()

    def setChecked(self, checked: bool):
        self._toggle_widget.blockSignals(True)
        self._toggle_widget.setChecked(checked)
        self._toggle_widget.blockSignals(False)

    def setTooltip_state_unknown(self):
        """
        Показать, что состояние прочитать не удалось.

        ⚠ Зачем. Раньше «не смогли прочитать» и «выключено» были
        одним и тем же: переключатель стоял в положении «выкл»,
        и человек делал вывод, что настройка не применена. На
        системе, где доступ к ветке реестра закрыт, это означает
        ложь в интерфейсе.

        Теперь такое состояние видно: переключатель не трогаем, а
        подсказка говорит, что здесь неопределённость. Человек
        хотя бы понимает, что не «всё выключено».
        """
        try:
            self._toggle_widget.setToolTip(
                "Состояние прочитать не удалось — "
                "переключатель не показывает, включено это или нет")
            self._name_label.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_MAIN}px;
                font-weight: 600;
                background: transparent;
            """)
        except Exception as e:
            print(f"[TweakRow] unknown state: {e}")

    def blockSignals(self, b: bool):
        return self._toggle_widget.blockSignals(b)

    @classmethod
    def set_compact_mode(cls, enabled: bool):
        cls.COMPACT_MODE = enabled
        for instance in list(cls._instances):
            try:
                instance._apply_mode()
            except Exception as e:
                print(f"[TweakRow] apply_mode: {e}")

    @classmethod
    def clear_instances(cls):
        cls._instances = []

    @classmethod
    def update_theme_all(cls):
        for instance in list(cls._instances):
            try:
                instance._apply_theme()
            except Exception as e:
                print(f"[TweakRow] apply_theme: {e}")


# ХЕЛПЕРЫ
def is_compact() -> bool:
    return TweakRow.COMPACT_MODE


def set_compact(enabled: bool):
    TweakRow.set_compact_mode(enabled)


def _esc(s: str) -> str:
    """Минимальное экранирование под HTML."""
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def build_tooltip(tweak: dict) -> str:
    """
    Собирает HTML-тултип для InfoButton.
    Структура:
      • Имя твика
      • Что делает
      • Где (путь в реестре / команда)
      • Было → Стало (если есть diff)
      • Требует ребута
    """
    try:
        from core import state_snapshot
    except ImportError:
        state_snapshot = None

    tid = tweak.get("id", "?")
    name = tweak.get("name", tid)
    path = tweak.get("path", "")
    short = tweak.get("short", "")
    default = tweak.get("default", "")
    restart = tweak.get("restart", False)

    # --- diff block ---
    diff_block = ""
    if state_snapshot:
        try:
            desc = state_snapshot.get_description(tid)
            if desc:
                # desc — "Где: ...\nValue: было  →  стало"
                lines = desc.splitlines()
                where = ""
                changes = []
                for line in lines:
                    if line.startswith("Где:"):
                        where = line[4:].strip()
                    else:
                        changes.append(line)

                if changes:
                    change_html = "<br>".join(_esc(c) for c in changes)
                    diff_block = f"""
                    <div style="margin-top:10px; padding:8px 10px;
                                background:rgba(99, 102, 241, 0.1);
                                border-left:2px solid #7a7a7a;
                                border-radius:3px;
                                font-family:Consolas,'Courier New',monospace;
                                font-size:11px; color:#cfcfcf;
                                line-height:1.5;">
                        {change_html}
                    </div>
                    """
                if where:
                    diff_block += f"""
                    <div style="margin-top:8px; font-size:11px; color:#8a8a8a;">
                        <b style="color:#b0b0b0;">Где:</b>
                        <span style="font-family:Consolas,'Courier New',monospace;">
                            {_esc(where)}
                        </span>
                    </div>
                    """
        except Exception as e:
            print(f"[build_tooltip] {tid}: {e}")

    # --- fallback path (если diff нет) ---
    path_block = ""
    if not diff_block and path and path != "не указан":
        path_block = f"""
        <div style="margin-top:8px; font-size:11px; color:#8a8a8a;">
            <b style="color:#b0b0b0;">Путь:</b>
            <span style="font-family:Consolas,'Courier New',monospace;">
                {_esc(path)}
            </span>
        </div>
        """

    # --- default ---
    default_block = ""
    if default and default != "не задано":
        default_block = f"""
        <div style="margin-top:6px; font-size:11px; color:#8a8a8a;">
            <b style="color:#b0b0b0;">По умолчанию:</b> {_esc(default)}
        </div>
        """

    # --- restart ---
    restart_block = ""
    if restart:
        restart_block = """
        <div style="margin-top:8px; font-size:11px; color:#ffb84d;">
            ⚠ Требует перезагрузки
        </div>
        """

    # --- short desc ---
    short_block = ""
    if short:
        short_block = f"""
        <div style="margin-top:6px; font-size:12px; color:#d0d0d0; line-height:1.5;">
            {_esc(short)}
        </div>
        """

    return f"""
    <div style="min-width:340px; max-width:440px;">
        <div style="font-size:13px; font-weight:700; color:#ffffff;">
            {_esc(name)}
        </div>
        {short_block}
        {diff_block}
        {path_block}
        {default_block}
        {restart_block}
    </div>
    """
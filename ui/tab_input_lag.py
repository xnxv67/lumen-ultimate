"""
Отдельная вкладка «Задержка ввода».

⚠ Раньше блок был приклеен к низу вкладки «Простые настройки».
Пользователь написал: «я говорил добавить отдельную вкладку инпут
лага и штука там не скроллится а приклеена к низу просто».

Это была моя ошибка в том, как я понял задачу. Он просил отдельную
вкладку, а я добавил секцию в конец существующей. И поставил её
вне прокрутки, поэтому на маленьком экране до неё не добраться.

Что здесь:

  Автонастройка — программа сама выбирает профиль по железу
  Три профиля вручную: шутер, баланс, безопасный
  Состояние трёх безопасных настроек
  Переключатели изоляции ядра и VBS с полным описанием
  Откат одной кнопкой

Чего здесь нет и почему:

  mitigations (Spectre v2) — на Zen 4 дефект отсутствует
    физически, выигрыш в пределах погрешности, а обход
    требует прав ядра. Пользователь предлагал выключить,
    отказали, аргументы в core/security_latency.py.

  useplatformclock — заставляет Windows считать время через
    HPET вместо TSC. На части плат HPET отстаёт, и система
    начинает подтормаживать. Используем только
    useplatformtick.

  ручной affinity прерываний — есть отдельная вкладка с
    разбором по устройствам. Здесь бы конфликтовало.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer

from . import theme
from .widgets import Card, LineButton, PrimaryButton, SectionTitle


class InputLagTab(QWidget):
    def __init__(self):
        super().__init__()
        self._shown = False
        self._init_ui()

    # ============================================================
    # ИНТЕРФЕЙС
    # ============================================================
    def _init_ui(self):
        self.setStyleSheet("background: transparent;")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # --- заголовок ---
        title = QLabel("🎯  Задержка ввода")
        title.setStyleSheet(f"""
            QLabel {{
                color: {theme.TEXT};
                font-size: 17px;
                font-weight: 800;
                background: transparent;
            }}
        """)
        root.addWidget(title)

        lead = QLabel(
            "Это про время между нажатием клавиши и картинкой на "
            "экране, а не про количество кадров. На FPS эти "
            "настройки почти не влияют.")
        lead.setWordWrap(True)
        lead.setStyleSheet(f"""
            QLabel {{
                color: {theme.TEXT_DIM};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            }}
        """)
        root.addWidget(lead)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; } "
            "QScrollArea > QWidget > QWidget "
            "{ background: transparent; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        lay.addWidget(self._build_profiles())
        lay.addWidget(self._build_state())
        lay.addWidget(self._build_security())
        lay.addWidget(self._build_revert())

        lay.addStretch()
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

    # ============================================================
    # ПРОФИЛИ
    # ============================================================
    def _build_profiles(self) -> QWidget:
        """Три профиля + автоматический выбор."""
        from core import auto_tuner as at

        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)

        v.addWidget(SectionTitle("Профиль под твой компьютер"))

        prof, why = at.detect_profile()
        auto = QLabel(f"{at.PROFILES[prof]['label']}\n{why}")
        auto.setWordWrap(True)
        auto.setStyleSheet(f"""
            QLabel {{
                color: {theme.TEXT_DIM};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            }}
        """)
        v.addWidget(auto)

        row = QHBoxLayout()
        row.setSpacing(8)

        for key in (at.SHOOTER, at.BALANCED, at.SAFE):
            cfg = at.PROFILES[key]
            # короткая подпись на кнопке
            short = {
                at.SHOOTER: "🎯 Шутер",
                at.BALANCED: "⚖️ Баланс",
                at.SAFE: "🛡 Безопасный",
            }.get(key, cfg["label"])

            btn = LineButton(short)
            btn.setToolTip(cfg["desc"])
            btn.clicked.connect(lambda _=None, k=key: self._apply(k))
            row.addWidget(btn, 1)

        v.addLayout(row)
        return card

    def _apply(self, profile_key: str):
        """Применение профиля."""
        from core import auto_tuner as at

        cfg = at.PROFILES[profile_key]
        reply = QMessageBox.question(
            self, "Настроить задержку ввода?",
            f"{cfg['label']}\n\n{cfg['desc']}\n\n"
            "Что изменится:\n"
            "• приоритет игровых потоков\n"
            "• системный таймер (нужна перезагрузка)\n"
            "• ожидание подтверждения в сети\n\n"
            "Ничего из этого не может сломать систему — "
            "всё обратимо кнопкой отката ниже.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        res = at.apply(profile_key)
        QMessageBox.information(self, "Готово", at.report(res))
        self._refresh_state()

    # ============================================================
    # СОСТОЯНИЕ
    # ============================================================
    def _build_state(self) -> QWidget:
        """Что настроено сейчас."""
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(8)

        v.addWidget(SectionTitle("Сейчас настроено"))
        self._state_box = QVBoxLayout()
        self._state_box.setSpacing(6)
        v.addLayout(self._state_box)

        self._refresh_state()
        return card

    def _refresh_state(self):
        """Перечитывает состояние.

        ⚠ Таймер читается через bcdedit — это запуск процесса,
        200–500 мс. Поэтому здесь только реестр, а таймер
        обновляется отдельно, с задержкой.
        """
        from core import input_lag as il

        while self._state_box.count():
            it = self._state_box.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        st = il.status_light()

        # ⚠ Раньше таймер здесь не читался вовсе: status_light()
        # отдаёт для него None, то есть «неизвестно». Значит
        # строка с аппаратным таймером всегда показывала «…».
        #
        # Теперь читаем, но только если есть права: bcdedit без
        # прав администратора отвечает кодом 1 и пустым выводом,
        # и timer_get() вернул бы False — то есть «выключено»
        # вместо «неизвестно». Это выглядело бы как выключенная
        # настройка, которую никто не трогал.
        if st.get("timer") is None and il.is_admin():
            try:
                st["timer"] = il.timer_get()
            except Exception:
                pass

        for key, title, _g, _o, _f, desc, _a in il.ITEMS:
            val = st.get(key)
            if val is None:
                mark, color = "…", theme.TEXT_MUTED
            elif val:
                mark, color = "✓", theme.SUCCESS
            else:
                mark, color = "·", theme.TEXT_MUTED

            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(10)

            dot = QLabel(mark)
            dot.setFixedWidth(14)
            dot.setStyleSheet(
                f"color: {color}; font-size: 14px; font-weight: 700; "
                f"background: transparent;")
            h.addWidget(dot)

            txt = QLabel(title)
            txt.setStyleSheet(
                f"color: {theme.TEXT}; font-size: {theme.FONT_SMALL}px; "
                f"background: transparent;")
            h.addWidget(txt, 1)

            d = QLabel(desc)
            d.setWordWrap(True)
            d.setStyleSheet(
                f"color: {theme.TEXT_MUTED}; "
                f"font-size: {theme.FONT_SMALL}px; "
                f"background: transparent;")
            h.addWidget(d, 2)

            row.setToolTip(desc)
            self._state_box.addWidget(row)

    # ============================================================
    # БЕЗОПАСНОСТЬ
    # ============================================================
    def _build_security(self) -> QWidget:
        """Изоляция ядра и VBS."""
        from core import security_latency as sl

        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)

        v.addWidget(SectionTitle("Защита Windows и задержка"))

        st = sl.status()
        if st["active"]:
            cost, why = sl.latency_cost()
            if cost == "есть":
                text = ("Защита включена и стоит задержки:\n" + why)
            else:
                text = "Защита включена."
        else:
            text = ("Изоляция ядра и VBS выключены — "
                    "по этой части задержка уже минимальна.")

        info = QLabel(text)
        info.setWordWrap(True)
        info.setStyleSheet(f"""
            QLabel {{
                color: {theme.TEXT_DIM};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            }}
        """)
        v.addWidget(info)

        row = QHBoxLayout()
        row.setSpacing(8)

        if st["active"]:
            btn = PrimaryButton("⚠  Отключить защиту")
            btn.setToolTip("Снижает безопасность. Спросит и покажет, чем.")
            btn.clicked.connect(self._disable_security)
        else:
            btn = LineButton("🛡  Вернуть защиту")
            btn.clicked.connect(self._enable_security)

        row.addWidget(btn)
        row.addStretch()
        v.addLayout(row)

        note = QLabel(
            "Mitigations от Spectre v2 не трогаются: на Zen 4 и "
            "Intel 12+ выигрыш от их отключения не отличим от "
            "погрешности, а риск настоящий.")
        note.setWordWrap(True)
        note.setStyleSheet(f"""
            QLabel {{
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            }}
        """)
        v.addWidget(note)

        return card

    def _disable_security(self):
        from core import security_latency as sl

        if sl.hvci_locked():
            QMessageBox.warning(
                self, "Заблокировано",
                "Изоляция ядра заблокирована политикой системы.\n\n"
                "Это бывает на рабочих и школьных компьютерах. "
                "Изменить нельзя.")
            return

        cost, why = sl.latency_cost()
        reply = QMessageBox.question(
            self, "Отключить защиту Windows?",
            sl.security_warning() + f"\n\nОжидаемый выигрыш: {why}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        ok, msg = sl.disable_both()
        if ok:
            QMessageBox.information(self, "Готово", msg)
            self._rebuild_security()
        else:
            QMessageBox.warning(self, "Не получилось", msg)

    def _enable_security(self):
        from core import security_latency as sl
        ok, msg = sl.enable_both()
        if ok:
            QMessageBox.information(self, "Готово", msg)
            self._rebuild_security()
        else:
            QMessageBox.warning(self, "Не получилось", msg)

    def _rebuild_security(self):
        """Перерисовывает карточку безопасности."""
        try:
            lay = self.layout()
            # находим карточку безопасности — она предпоследняя
            # перед отступом; проще перестроить всё
            for i in reversed(range(lay.count())):
                it = lay.itemAt(i)
                w = it.widget()
                if w and isinstance(w, QScrollArea):
                    inner = w.widget()
                    il = inner.layout()
                    while il.count():
                        it2 = il.takeAt(0)
                        w2 = it2.widget()
                        if w2:
                            w2.setParent(None)
                            w2.deleteLater()
                    il.addWidget(self._build_profiles())
                    il.addWidget(self._build_state())
                    il.addWidget(self._build_security())
                    il.addWidget(self._build_revert())
                    il.addStretch()
                    break
        except Exception as e:
            print(f"[input_lag] rebuild: {e}")

    # ============================================================
    # ОТКАТ
    # ============================================================
    def _build_revert(self) -> QWidget:
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(8)

        v.addWidget(SectionTitle("Откат"))

        hint = QLabel(
            "Возвращает приоритеты, таймер и сеть к заводским "
            "значениям. Безопасность эта кнопка не трогает — "
            "для неё отдельная кнопка выше.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"""
            QLabel {{
                color: {theme.TEXT_MUTED};
                font-size: {theme.FONT_SMALL}px;
                background: transparent;
            }}
        """)
        v.addWidget(hint)

        btn = LineButton("⟲  Вернуть всё как было")
        btn.clicked.connect(self._revert)
        v.addWidget(btn)

        return card

    def _revert(self):
        from core import auto_tuner as at

        reply = QMessageBox.question(
            self, "Вернуть настройки как было?",
            "Вернутся заводские значения:\n\n"
            "• приоритет игровых потоков\n"
            "• системный таймер (нужна перезагрузка)\n"
            "• ожидание подтверждения в сети\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        res = at.revert()
        lines = []
        if res["applied"]:
            lines.append("Возвращено:")
            lines.extend(f"  ✓ {a}" for a in res["applied"])
        if res["skipped"]:
            lines.append("")
            lines.append("Пропущено (нужны права администратора):")
            lines.extend(f"  · {a}" for a in res["skipped"])
        if res["failed"]:
            lines.append("")
            lines.append("Не получилось:")
            lines.extend(f"  ✗ {a}" for a in res["failed"])
        if res.get("restart"):
            lines.append("")
            lines.append("Нужна перезагрузка.")

        QMessageBox.information(self, "Готово", "\n".join(lines))
        self._refresh_state()

    # ============================================================
    # ПОКАЗ
    # ============================================================
    def showEvent(self, event):
        """
        Обновляет состояние при открытии.

        ⚠ Отложено на 200 мс: чтение состояния таймера
        запускает bcdedit, и делать это в showEvent значит
        подвисать переключение вкладки на полсекунды.
        """
        super().showEvent(event)
        if not self._shown:
            self._shown = True
            QTimer.singleShot(200, self._refresh_state)
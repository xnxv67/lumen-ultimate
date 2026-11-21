"""
ui/tab_optimize.py
Первый этап: 11 разделов оптимизации.

⚠ Разделы здесь не «11 кнопок, которые пишут всё сразу». Каждый
показывает ровно то, что меняет, и у каждой строки есть обратное
действие. Там, где откат невозможен (удаление пакета, очистка
кэша), это написано на карточке, а не выясняется постфактум.

Долгие операции (пакеты, устройства, планировщик) читаются в
фоновом потоке: окно не должно замирать на секунды от одного
переключения раздела.
"""

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea,
    QMessageBox, QListWidget, QListWidgetItem,
    QStackedWidget, QComboBox,
)

from . import theme
from .widgets import Card, LineButton, PrimaryButton, ToggleSwitch
from core import stage1, tweak_spec, tweak_store

RISK_COLORS = {
    "safe": theme.SUCCESS,
    "caution": theme.WARNING,
    "danger": theme.DANGER,
}


# ============================================================
# ФОНОВЫЕ ОПЕРАЦИИ
# ============================================================
class _FnWorker(QThread):
    done = pyqtSignal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self._fn = fn

    def run(self):
        try:
            self.done.emit({"ok": True, "result": self._fn()})
        except Exception as e:
            self.done.emit({"ok": False,
                            "error": f"{type(e).__name__}: {e}"})


def _badge(text: str, color: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet(
        f"color: {color}; background: {color}18; border: 1px solid "
        f"{color}55; border-radius: 8px; padding: 1px 8px; "
        f"font-size: {theme.FONT_SMALL}px; font-weight: 600;")
    return label


def _hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet(
        f"color: {theme.TEXT_MUTED}; font-size: {theme.FONT_SMALL}px; "
        f"background: transparent;")
    return label


class _Row(QFrame):
    """Строка списка: заголовок, описание и элементы справа."""

    def __init__(self, title: str, description: str = "", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            _Row {{
                background-color: rgba(99, 102, 241, 0.05);
                border: 1px solid rgba(99, 102, 241, 0.14);
                border-radius: {theme.RADIUS_SM}px;
            }}
        """)
        self.h = QHBoxLayout(self)
        self.h.setContentsMargins(12, 8, 12, 8)
        self.h.setSpacing(10)

        text = QVBoxLayout()
        text.setSpacing(1)
        self.title = QLabel(title)
        self.title.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_MAIN}px; "
            f"font-weight: 600; background: transparent;")
        text.addWidget(self.title)
        if description:
            text.addWidget(_hint(description))
        self.h.addLayout(text, 1)

    def add(self, widget):
        self.h.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)


# ============================================================
# ВКЛАДКА
# ============================================================
class OptimizeTab(QWidget):
    def __init__(self):
        super().__init__()
        self._built = set()
        self._pages = {}
        self._count_labels = {}
        self._workers = []
        self._init_ui()

    # ----------------------------------------------------------
    # Каркас
    # ----------------------------------------------------------
    def _init_ui(self):
        self.setStyleSheet("background: transparent;")
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        head = Card()
        head_lay = QHBoxLayout(head)
        head_lay.setContentsMargins(16, 10, 16, 10)
        head_lay.setSpacing(10)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        t = QLabel("⚡  Оптимизация и твики")
        t.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_TITLE}px; "
            f"font-weight: 700; background: transparent;")
        titles.addWidget(t)
        titles.addWidget(_hint(
            "11 разделов. Опасные строки помечены цветом и спрашивают "
            "подтверждение. У каждой обратимой настройки есть откат."))
        head_lay.addLayout(titles, 1)
        btn_refresh = LineButton("⟳  Обновить")
        btn_refresh.clicked.connect(self._refresh_current)
        head_lay.addWidget(btn_refresh)
        root.addWidget(head)

        body = QHBoxLayout()
        body.setSpacing(10)
        root.addLayout(body, 1)

        self.rail = QListWidget()
        self.rail.setFixedWidth(210)
        self.rail.setStyleSheet(f"""
            QListWidget {{
                background-color: rgba(12, 15, 24, 0.55);
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
                padding: 6px;
                outline: none;
            }}
            QListWidget::item {{
                color: {theme.TEXT_DIM};
                padding: 9px 8px;
                border-radius: {theme.RADIUS_SM}px;
            }}
            QListWidget::item:hover {{
                background-color: {theme.BG_HOVER};
                color: {theme.TEXT};
            }}
            QListWidget::item:selected {{
                background-color: {theme.ACCENT};
                color: {theme.ACCENT_TEXT};
                font-weight: 700;
            }}
        """)
        for sec in stage1.SECTIONS:
            item = QListWidgetItem(f"{sec['emoji']}  {sec['title']}")
            item.setData(Qt.ItemDataRole.UserRole, sec["id"])
            self.rail.addItem(item)
        self.rail.currentItemChanged.connect(self._on_rail)
        body.addWidget(self.rail)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background: transparent;")
        body.addWidget(self.stack, 1)

        self.rail.setCurrentRow(0)

    def _on_rail(self, current, _previous=None):
        if current is None:
            return
        key = current.data(Qt.ItemDataRole.UserRole)
        self._show(key)

    def _show(self, key: str):
        if key not in self._built:
            page = self._build_section(key)
            self._pages[key] = page
            self.stack.addWidget(page)
            self._built.add(key)
        self.stack.setCurrentWidget(self._pages[key])

    def _refresh_current(self):
        item = self.rail.currentItem()
        if item is None:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        old = self._pages.pop(key, None)
        if old is not None:
            self.stack.removeWidget(old)
            old.deleteLater()
        self._built.discard(key)
        self._show(key)

    # ----------------------------------------------------------
    # Общие помощники
    # ----------------------------------------------------------
    def _scroll(self, content: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; } "
            "QScrollArea > QWidget > QWidget { background: transparent; }")
        scroll.setWidget(content)
        return scroll

    def _page(self, key: str):
        conf = stage1.section(key)
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 6, 0)
        lay.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(8)
        title = QLabel(f"{conf.get('emoji', '')}  {conf.get('title', '')}")
        title.setStyleSheet(
            f"color: {theme.TEXT}; font-size: {theme.FONT_TITLE}px; "
            f"font-weight: 700; background: transparent;")
        top.addWidget(title)
        top.addStretch()
        lay.addLayout(top)
        lay.addWidget(_hint(conf.get("hint", "")))
        return content, lay

    @staticmethod
    def _alive(obj) -> bool:
        """
        Жив ли ещё виджет страницы.

        ⚠ «Обновить» удаляет страницу и строит заново. Фоновое
        чтение, начатое до этого, приходит уже в удалённые
        подписи — обращение к ним роняет слот. Проверка дешёвая,
        а без неё обновление во время загрузки оставляло
        трассировку в консоли вместо данных.
        """
        try:
            from PyQt6 import sip
            return obj is not None and not sip.isdeleted(obj)
        except Exception:
            return obj is not None

    def _run(self, fn, callback):
        """Выполнить в фоне и вернуть результат в поток интерфейса."""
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

    def _ask(self, risk: str, title: str) -> bool:
        label = tweak_spec.RISK_LABELS.get(risk, risk)
        text = f"{title}\n\nУровень: {label}."
        if risk == "danger":
            text += "\n\nЭто может лишить систему части функций. " \
                    "Продолжить?"
        answer = QMessageBox.question(
            self, "Подтверждение", text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def _report(self, title: str, result: dict):
        if result.get("ok"):
            QMessageBox.information(
                self, title,
                result.get("message") or result.get("reason") or "Готово")
        else:
            QMessageBox.warning(
                self, title,
                result.get("reason") or "Не удалось выполнить")

    # ----------------------------------------------------------
    # Раздел: декларативные твики
    # ----------------------------------------------------------
    def _build_tweaks(self, key: str) -> QWidget:
        content, lay = self._page(key)
        tweaks = stage1.tweaks_of(key)

        head = QHBoxLayout()
        head.setSpacing(8)
        # ⚠ Своя подпись у каждого раздела. Раньше все страницы
        # писали в один self._count_label, и переключение тумблера
        # в старом разделе обновляло счётчик последнего собранного.
        count_label = _hint("")
        self._count_labels[key] = count_label
        head.addWidget(count_label, 1)

        btn_apply = PrimaryButton("Применить раздел")
        btn_apply.setMinimumHeight(32)
        btn_apply.clicked.connect(lambda: self._apply_section(key))
        head.addWidget(btn_apply)

        btn_revert = LineButton("Откатить раздел")
        btn_revert.setMinimumHeight(32)
        btn_revert.clicked.connect(lambda: self._revert_section(key))
        head.addWidget(btn_revert)
        lay.addLayout(head)

        for spec in tweaks:
            lay.addWidget(self._tweak_row(spec))

        lay.addStretch()
        self._update_count(key)
        return self._scroll(content)

    def _tweak_row(self, spec) -> QWidget:
        row = _Row(spec.title, spec.short)
        risk_color = RISK_COLORS.get(spec.risk, theme.TEXT_DIM)
        row.add(_badge(tweak_spec.RISK_LABELS.get(spec.risk, spec.risk),
                       risk_color))

        status = _badge("…", theme.TEXT_MUTED)
        row.add(status)

        switch = ToggleSwitch(checked=False)
        try:
            state = tweak_spec.status(spec.id)
        except Exception as e:
            state = None
            status.setText("ошибка чтения")
            status.setToolTip(str(e))
        if state is True:
            switch.setChecked(True)
            status.setText("включено")
            status.setStyleSheet(
                f"color: {theme.SUCCESS}; background: transparent; "
                f"border: none; font-size: {theme.FONT_SMALL}px;")
        elif state is False:
            status.setText("выключено")
            status.setStyleSheet(
                f"color: {theme.TEXT_MUTED}; background: transparent; "
                f"border: none; font-size: {theme.FONT_SMALL}px;")
        else:
            status.setText("не прочитано")
            status.setStyleSheet(
                f"color: {theme.TEXT_MUTED}; background: transparent; "
                f"border: none; font-size: {theme.FONT_SMALL}px;")

        def on_toggle(checked, tid=spec.id, s=switch, st=status):
            if checked and spec.risk in ("caution", "danger"):
                if not self._ask(spec.risk, spec.title):
                    s.setChecked(False)
                    return
            s.setEnabled(False)
            st.setText("работаю…")

            def job():
                if checked:
                    return tweak_spec.apply(tid, confirmed=True)
                return tweak_spec.revert(tid, make_backup=True)

            def done(res):
                if not self._alive(s):
                    return
                s.setEnabled(True)
                data = res.get("result") if res.get("ok") else res
                if not isinstance(data, dict):
                    data = {"ok": False, "reason": str(res.get("error"))}
                if data.get("ok"):
                    s.setChecked(checked)
                    st.setText("включено" if checked else "выключено")
                else:
                    s.setChecked(not checked)
                    st.setText("не изменено")
                    QMessageBox.warning(
                        self, spec.title,
                        data.get("reason") or "Не удалось изменить")
                self._update_count(spec.section)

            switch.toggled.connect(on_toggle)
            row.add(switch)
            return row

    def stop_workers(self, timeout_ms: int = 3000) -> bool:
        """
        Дождаться фоновых чтений перед закрытием.

        ⚠ Зачем: построение разделов «Устройства», «Аудио»,
        «Задачи», «Выпиливание» и «Очистка» сразу запускает
        QThread. Если окно закрыть в этот момент, Qt уничтожает
        поток, который ещё работает, и процесс падает вместо
        выхода. Ждём, но не бесконечно: операция чтения, которая
        не уложилась в отведённое время, — отдельная проблема,
        и вешать закрытие из-за неё нельзя.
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
                # Поток уже удалён через deleteLater — это норма.
                continue
        self._workers = alive
        return not self._workers

    def _update_count(self, section_id: str):
        try:
            label = self._count_labels.get(section_id)
            if label is None:
                return
            n = sum(1 for t in stage1.tweaks_of(section_id)
                    if tweak_spec.status(t.id) is True)
            label.setText(
                f"Включено: {n} из {stage1.count(section_id)}")
        except Exception:
            pass

    def _apply_section(self, key: str):
        ids = stage1.ids_of(key)
        if not ids:
            return
        risky = [i for i in ids
                 if stage1.get(i) and stage1.get(i).risk != "safe"]
        if risky and not self._ask(
                "danger" if any(stage1.get(i).risk == "danger" for i in risky)
                else "caution", f"В разделе {len(risky)} осторожных настроек"):
            return

        def callback(res):
            data = res.get("result") if res.get("ok") else res
            if not isinstance(data, dict):
                data = {"ok": 0, "failed": [(str(res.get("error")), "")]}
            done = data.get("ok", 0) or 0
            failed = data.get("failed") or []
            if failed:
                QMessageBox.warning(
                    self, "Раздел применён не полностью",
                    f"Применено: {done}. Не удалось: {len(failed)}.\n\n"
                    + "\n".join(f"• {t}: {r}" for t, r in failed[:5]))
            else:
                QMessageBox.information(
                    self, "Готово", f"Применено настроек: {done}")
            self._refresh_current()

        self._run(lambda: tweak_spec.apply_many(ids, confirmed=True), callback)

    def _revert_section(self, key: str):
        ids = stage1.ids_of(key)
        if not ids:
            return
        if QMessageBox.question(
                self, "Откат раздела",
                f"Вернуть {len(ids)} настроек раздела к состоянию до "
                f"применения?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return

        def callback(res):
            data = res.get("result") if res.get("ok") else res
            if not isinstance(data, dict):
                data = {"ok": 0, "failed": [(str(res.get("error")), "")]}
            QMessageBox.information(
                self, "Откат",
                f"Возвращено: {data.get('ok', 0)}. "
                f"Не удалось: {len(data.get('failed') or [])}.")
            self._refresh_current()

        self._run(lambda: tweak_spec.revert_many(ids, make_backup=True),
                  callback)

    # ----------------------------------------------------------
    # Раздел 4: выпиливание
    # ----------------------------------------------------------
    def _build_debloat(self, key: str) -> QWidget:
        content, lay = self._page(key)
        status = _hint("Читаю список пакетов…")
        lay.addWidget(status)

        def job():
            from core import appx_manager
            return appx_manager.list_packages(force=False)

        def done(res):
            if not self._alive(status):
                return
            if not res.get("ok"):
                status.setText("Не удалось получить список: "
                               + str(res.get("error")))
                return
            pkgs = res.get("result") or []
            status.setText(f"Установлено пакетов: {len(pkgs)}. "
                           f"Удаление необратимо.")
            for pkg in pkgs:
                lay.insertWidget(lay.count() - 1, self._package_row(pkg))

        self._run(job, done)
        lay.addStretch()
        return self._scroll(content)

    def _package_row(self, pkg: dict) -> QWidget:
        reason = pkg.get("reason") or ""
        desc = reason or pkg.get("full", "")
        row = _Row(pkg.get("friendly") or pkg.get("name", ""), desc)
        row.add(_badge(tweak_spec.RISK_LABELS.get(pkg.get("risk", "safe"),
                                                  pkg.get("risk")),
                       RISK_COLORS.get(pkg.get("risk", "safe"), theme.TEXT_DIM)))

        btn = LineButton("Удалить", danger=pkg.get("risk") == "danger")
        btn.setMinimumHeight(30)

        def remove():
            if pkg.get("risk") == "danger":
                if not self._ask("danger", pkg.get("friendly", "")):
                    return
            if QMessageBox.question(
                    self, "Удалить пакет",
                    f"{pkg.get('friendly')}\n\nПакет будет удалён. "
                    f"Вернуть его можно только из Store, если файлов "
                    f"уже нет. Продолжить?",
                    QMessageBox.StandardButton.Yes |
                    QMessageBox.StandardButton.No
            ) != QMessageBox.StandardButton.Yes:
                return

            def callback(res):
                data = res.get("result") if res.get("ok") else res
                if isinstance(data, dict) and data.get("ok"):
                    QMessageBox.information(
                        self, "Удалено",
                        data.get("restore_hint") or "Пакет удалён")
                else:
                    QMessageBox.warning(
                        self, "Не удалено",
                        (data or {}).get("reason") or
                        str(res.get("error")) or "Windows отказала")
                self._refresh_current()

            self._run(lambda: __import__(
                "core.appx_manager", fromlist=["remove"]).remove(
                    pkg["name"]), callback)

        btn.clicked.connect(remove)
        row.add(btn)
        return row

    # ----------------------------------------------------------
    # Раздел 5: очистка
    # ----------------------------------------------------------
    def _build_cleanup(self, key: str) -> QWidget:
        from core import cleanup_manager

        content, lay = self._page(key)
        note = _hint("Кэш удаляется навсегда. Точка восстановления "
                     "фиксирует состояние системы, но не возвращает файлы.")
        lay.addWidget(note)

        sizes = {}

        def calc():
            return {a["id"]: cleanup_manager.size_of(a["id"])
                    for a in cleanup_manager.list_actions()}

        def calc_done(res):
            if not size_labels:
                return
            first = next(iter(size_labels.values()))
            if not self._alive(first):
                return
            if res.get("ok"):
                sizes.update(res.get("result") or {})
                for aid, label in size_labels.items():
                    label.setText(self._fmt(sizes.get(aid, 0)))

        size_labels = {}
        for action in cleanup_manager.list_actions():
            row = _Row(action["title"], action["hint"])
            row.add(_badge(
                tweak_spec.RISK_LABELS.get(action["risk"], action["risk"]),
                RISK_COLORS.get(action["risk"], theme.TEXT_DIM)))
            size = _hint("—")
            size_labels[action["id"]] = size
            row.add(size)

            btn = LineButton("Очистить",
                             danger=action["risk"] == "danger")
            btn.setMinimumHeight(30)

            def run(aid=action["id"], risk=action["risk"],
                    title=action["title"]):
                if risk in ("caution", "danger"):
                    if not self._ask(risk, title):
                        return

                def callback(res):
                    data = res.get("result") if res.get("ok") else res
                    if isinstance(data, dict) and data.get("ok"):
                        QMessageBox.information(
                            self, title,
                            data.get("reason") or
                            f"Удалено объектов: {data.get('deleted', 0)}")
                    else:
                        QMessageBox.warning(
                            self, "Не удалось",
                            (data or {}).get("reason") or
                            str(res.get("error")))
                    self._refresh_current()

                self._run(lambda: cleanup_manager.run(aid, confirmed=True),
                          callback)

            btn.clicked.connect(run)
            row.add(btn)
            lay.addWidget(row)

        lay.addStretch()
        self._run(calc, calc_done)
        return self._scroll(content)

    @staticmethod
    def _fmt(n: int) -> str:
        try:
            from core import disk_cleaner
            return disk_cleaner.format_size(int(n or 0))
        except Exception:
            return f"{n} Б"

    # ----------------------------------------------------------
    # Раздел 8: фоновая активность
    # ----------------------------------------------------------
    def _build_background(self, key: str) -> QWidget:
        from core import background_apps

        content, lay = self._page(key)
        status = _hint("Читаю автозагрузку…")
        lay.addWidget(status)

        def job():
            return background_apps.list_apps()

        def done(res):
            if not self._alive(status):
                return
            if not res.get("ok"):
                status.setText("Не удалось: " + str(res.get("error")))
                return
            groups = res.get("result") or {}
            total = sum(len(v) for v in groups.values())
            status.setText(f"Найдено записей: {total}. "
                           f"Отключение автозапуска обратимо.")
            for cat, rows in groups.items():
                if not rows:
                    continue
                conf = background_apps.CATEGORIES.get(cat, {})
                head = QLabel(f"{conf.get('emoji', '📦')}  "
                              f"{conf.get('title', cat)}")
                head.setStyleSheet(
                    f"color: {theme.TEXT_DIM}; font-weight: 700; "
                    f"background: transparent; padding-top: 4px;")
                lay.insertWidget(lay.count() - 1, head)
                for item in rows:
                    lay.insertWidget(lay.count() - 1,
                                     self._background_row(item))

        self._run(job, done)
        lay.addStretch()
        return self._scroll(content)

    def _background_row(self, item: dict) -> QWidget:
        kind = item.get("kind")
        title = item.get("friendly") or item.get("name", "")
        if kind == "package":
            desc = "Пакет. Удаляется в разделе «Выпиливание»."
        else:
            desc = item.get("command", "")[:120]
        row = _Row(title, desc)
        row.add(_badge(
            tweak_spec.RISK_LABELS.get(item.get("risk", "caution"),
                                       item.get("risk")),
            RISK_COLORS.get(item.get("risk", "caution"), theme.TEXT_DIM)))

        if kind == "package":
            btn = LineButton("Где удалить")
            btn.setMinimumHeight(28)
            btn.clicked.connect(lambda: QMessageBox.information(
                self, "Пакет",
                "Удаление пакетов — в разделе «Выпиливание»: там у "
                "каждого есть риск и подтверждение."))
            row.add(btn)
            return row

        switch = ToggleSwitch(checked=bool(item.get("enabled")))
        switch.setEnabled(item.get("enabled") is not None)

        def toggle(checked, data=item, sw=switch):
            if not checked and data.get("risk") == "danger":
                if not self._ask("danger", data.get("name", "")):
                    sw.setChecked(True)
                    return
            sw.setEnabled(False)

            def job():
                from core import background_apps
                if checked:
                    return background_apps.enable(data)
                return background_apps.disable(data, confirmed=True)

            def done(res):
                if not self._alive(sw):
                    return
                sw.setEnabled(True)
                out = res.get("result") if res.get("ok") else res
                if not isinstance(out, dict) or not out.get("ok"):
                    sw.setChecked(not checked)
                    QMessageBox.warning(
                        self, data.get("name", ""),
                        (out or {}).get("reason") or str(res.get("error")))
                else:
                    sw.setChecked(checked)

            self._run(job, done)

        switch.toggled.connect(toggle)
        row.add(switch)
        return row

    # ----------------------------------------------------------
    # Раздел 9: устройства
    # ----------------------------------------------------------
    def _build_devices(self, key: str) -> QWidget:
        from core import devices

        content, lay = self._page(key)
        status = _hint("Читаю устройства…")
        lay.addWidget(status)

        btn_all = LineButton("Вернуть все MSI")
        btn_all.setMinimumHeight(30)
        btn_all.clicked.connect(self._revert_all_msi)
        lay.addWidget(btn_all)

        def job():
            return devices.list_devices()

        def done(res):
            if not self._alive(status):
                return
            if not res.get("ok"):
                status.setText("Не удалось: " + str(res.get("error")))
                return
            groups = res.get("result") or {}
            total = sum(len(v) for v in groups.values())
            status.setText(f"Подключено устройств: {total}. "
                           f"MSI Mode меняется только по одному.")
            for gkey, rows in groups.items():
                if not rows:
                    continue
                emoji, title = devices.GROUPS.get(gkey, ("🧩", gkey))
                head = QLabel(f"{emoji}  {title}")
                head.setStyleSheet(
                    f"color: {theme.TEXT_DIM}; font-weight: 700; "
                    f"background: transparent; padding-top: 4px;")
                lay.insertWidget(lay.count() - 1, head)
                for dev in rows[:60]:
                    lay.insertWidget(lay.count() - 1,
                                     self._device_row(dev))

        self._run(job, done)
        lay.addStretch()
        return self._scroll(content)

    def _device_row(self, dev: dict) -> QWidget:
        from core import devices

        state = devices.msi_state(dev["instance"])
        state_text = ("включён" if state is True else
                      "выключен" if state is False else "не задано")
        row = _Row(dev.get("name", ""), dev.get("class", "") +
                   " · " + dev.get("status", ""))
        row.add(_hint(state_text))

        btn = LineButton("MSI")
        btn.setMinimumHeight(28)
        btn.setToolTip("MSI Mode требует перезагрузки и подходит не "
                       "каждому устройству")

        def toggle():
            if not self._ask("danger", f"MSI Mode: {dev.get('name')}"):
                return
            new_state = not bool(state)
            self._run(
                lambda: devices.set_msi(dev["instance"], new_state,
                                        confirmed=True),
                lambda res: self._after_device(res, dev["name"]))

        btn.clicked.connect(toggle)
        row.add(btn)
        return row

    def _after_device(self, res, name: str):
        data = res.get("result") if res.get("ok") else res
        if isinstance(data, dict) and data.get("ok"):
            QMessageBox.information(
                self, name,
                data.get("reason") or "Записано. Нужна перезагрузка.")
        else:
            QMessageBox.warning(
                self, name,
                (data or {}).get("reason") or str(res.get("error")))
        self._refresh_current()

    def _revert_all_msi(self):
        from core import devices
        keys = [k for k in tweak_store.list_applied() if k.startswith("msi::")]
        if not keys:
            QMessageBox.information(self, "MSI", "Нет изменённых устройств")
            return
        bad = []
        for k in keys:
            instance = k.split("msi::", 1)[1]
            r = devices.revert_msi(instance)
            if not r.get("ok"):
                bad.append(instance)
        if bad:
            QMessageBox.warning(self, "MSI",
                                f"Не вернулось устройств: {len(bad)}")
        else:
            QMessageBox.information(self, "MSI",
                                    f"Возвращено устройств: {len(keys)}")
        self._refresh_current()

    # ----------------------------------------------------------
    # Раздел 10: аудио
    # ----------------------------------------------------------
    def _build_audio(self, key: str) -> QWidget:
        from core import audio_manager

        content, lay = self._page(key)
        data = audio_manager.list_devices()
        self._audio_rate = QComboBox()
        self._audio_rate.addItems(["44100", "48000", "96000", "192000"])
        self._audio_rate.setCurrentText("48000")
        self._audio_bits = QComboBox()
        self._audio_bits.addItems(["16", "24", "32"])
        self._audio_bits.setCurrentText("24")

        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(_hint("Формат для выбранного устройства:"))
        top.addWidget(self._audio_rate)
        top.addWidget(QLabel("Гц"))
        top.addWidget(self._audio_bits)
        top.addWidget(QLabel("бит"))
        btn_hide = LineButton("Скрыть отключённые")
        btn_hide.setMinimumHeight(28)
        btn_hide.clicked.connect(self._hide_disconnected)
        top.addWidget(btn_hide)
        top.addStretch()
        lay.addLayout(top)

        for kind, title, emoji in (
                ("render", "Воспроизведение", "🔊"),
                ("capture", "Запись", "🎙")):
            rows = data.get(kind) or []
            head = QLabel(f"{emoji}  {title}")
            head.setStyleSheet(
                f"color: {theme.TEXT_DIM}; font-weight: 700; "
                f"background: transparent; padding-top: 6px;")
            lay.addWidget(head)
            if not rows:
                lay.addWidget(_hint("Устройств не найдено"))
            for dev in rows:
                lay.addWidget(self._audio_row(dev))

        lay.addStretch()
        return self._scroll(content)

    def _audio_row(self, dev: dict) -> QWidget:
        name = dev.get("name", "")
        desc = f"{dev.get('desc') or ''} · {dev.get('state')}"
        row = _Row(name, desc)

        btn_default = LineButton("По умолчанию")
        btn_default.setMinimumHeight(28)
        btn_default.clicked.connect(lambda: self._audio_default(dev))
        row.add(btn_default)

        btn_fmt = LineButton("Формат")
        btn_fmt.setMinimumHeight(28)
        btn_fmt.clicked.connect(lambda: self._audio_format(dev))
        row.add(btn_fmt)

        btn_rev = LineButton("Откат")
        btn_rev.setMinimumHeight(28)
        btn_rev.clicked.connect(lambda: self._audio_revert(dev))
        row.add(btn_rev)
        return row

    def _audio_default(self, dev):
        from core import audio_manager
        if QMessageBox.question(
                self, "Устройство по умолчанию",
                f"Сделать «{dev.get('name')}» устройством по умолчанию "
                f"для всех ролей?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        self._run(lambda: audio_manager.set_default(dev["id"]),
                  lambda res: self._after_audio(res, dev["name"]))

    def _audio_format(self, dev):
        from core import audio_manager
        rate = int(self._audio_rate.currentText())
        bits = int(self._audio_bits.currentText())
        if QMessageBox.question(
                self, "Формат звука",
                f"{dev.get('name')}\n\nПоставить {bits} бит / {rate} Гц? "
                f"Если драйвер не поддерживает, формат вернётся "
                f"обратно автоматически.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        self._run(lambda: audio_manager.set_format(dev["id"], rate, bits),
                  lambda res: self._after_audio(res, dev["name"]))

    def _audio_revert(self, dev):
        from core import audio_manager
        self._run(lambda: audio_manager.revert_format(dev["id"]),
                  lambda res: self._after_audio(res, dev["name"]))

    def _after_audio(self, res, name):
        data = res.get("result") if res.get("ok") else res
        if isinstance(data, dict) and data.get("ok"):
            QMessageBox.information(
                self, name, data.get("reason") or "Готово")
        else:
            QMessageBox.warning(
                self, name,
                (data or {}).get("reason") or str(res.get("error")))
        self._refresh_current()

    def _hide_disconnected(self):
        from core import audio_manager
        if not self._ask("caution",
                         "Скрыть все неактивные устройства в системе"):
            return
        self._run(lambda: audio_manager.hide_disconnected(confirmed=True),
                  lambda res: self._after_audio(res, "Аудио"))

    # ----------------------------------------------------------
    # Раздел 11: задачи
    # ----------------------------------------------------------
    def _build_tasks(self, key: str) -> QWidget:
        from core import task_manager

        content, lay = self._page(key)
        lay.addWidget(_hint(
            "Задачи читаются с планировщика. Отключение обратимо: "
            "прежнее состояние сохраняется перед изменением."))

        for area, conf in task_manager.AREAS.items():
            card = Card()
            card_lay = QVBoxLayout(card)
            card_lay.setContentsMargins(12, 10, 12, 10)
            card_lay.setSpacing(6)
            title = QLabel(f"{conf['title']}")
            title.setStyleSheet(
                f"color: {theme.TEXT}; font-weight: 700; "
                f"background: transparent;")
            card_lay.addWidget(title)
            card_lay.addWidget(_hint(conf["hint"]))
            holder = QVBoxLayout()
            holder.setSpacing(4)
            card_lay.addLayout(holder)

            btn = LineButton("Показать задачи")
            btn.setMinimumHeight(28)
            btn.clicked.connect(
                lambda _=False, a=area, h=holder, b=btn:
                self._load_tasks(a, h, b))
            card_lay.addWidget(btn)
            lay.addWidget(card)

        lay.addStretch()
        return self._scroll(content)

    def _load_tasks(self, area: str, holder: QVBoxLayout, button):
        from core import task_manager
        button.setEnabled(False)
        button.setText("Читаю…")

        def done(res):
            if not self._alive(button):
                return
            button.setEnabled(True)
            button.setText("Показать задачи")
            while holder.count():
                item = holder.takeAt(0)
                w = item.widget()
                if w is not None:
                    w.deleteLater()
            if not res.get("ok"):
                holder.addWidget(_hint("Ошибка: " + str(res.get("error"))))
                return
            tasks = res.get("result") or []
            if not tasks:
                holder.addWidget(_hint("Задач не найдено"))
                return
            for task in tasks:
                holder.addWidget(self._task_row(task))

        self._run(lambda: task_manager.targets(area), done)

    def _task_row(self, task: dict) -> QWidget:
        from core import task_manager
        row = _Row(task.get("name", ""), task.get("path", ""))
        switch = ToggleSwitch(checked=bool(task.get("enabled")))

        def toggle(checked, data=task, sw=switch):
            sw.setEnabled(False)

            def job():
                return task_manager.set_enabled(
                    data["path"], data["name"], checked)

            def done(res):
                if not self._alive(sw):
                    return
                sw.setEnabled(True)
                out = res.get("result") if res.get("ok") else res
                if not isinstance(out, dict) or not out.get("ok"):
                    sw.setChecked(not checked)
                    QMessageBox.warning(
                        self, data.get("name", ""),
                        (out or {}).get("reason") or str(res.get("error")))
                else:
                    sw.setChecked(checked)

            self._run(job, done)

        switch.toggled.connect(toggle)
        row.add(switch)
        return row

    # ----------------------------------------------------------
    # Фабрика
    # ----------------------------------------------------------
    def _build_section(self, key: str) -> QWidget:
        conf = stage1.section(key)
        kind = conf.get("kind", "tweaks")
        if kind == "tweaks":
            return self._build_tweaks(key)
        if kind == "debloat":
            return self._build_debloat(key)
        if kind == "cleanup":
            return self._build_cleanup(key)
        if kind == "background":
            return self._build_background(key)
        if kind == "devices":
            return self._build_devices(key)
        if kind == "audio":
            return self._build_audio(key)
        if kind == "tasks":
            return self._build_tasks(key)
        return self._build_tweaks(key)

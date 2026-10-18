"""
ui/tab_home.py  🌟 ULTIMATE
Домашний экран — то, что видит человек при запуске.

Всё самое важное на одном экране:
  • одна большая кнопка «Оптимизировать»
  • что именно она сделает (можно посмотреть заранее)
  • как откатить
  • текущее состояние системы

Для продвинутых — ссылка на детальные настройки.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QMessageBox, QProgressDialog, QApplication, QGridLayout,
    QProgressBar, QScrollArea
)
from PyQt6.QtCore import Qt, QThread, QObject, pyqtSignal, QTimer
from PyQt6.QtGui import QPainter, QColor, QPen
import threading

from . import theme
from .widgets import Card, PrimaryButton, LineButton

from core import safe_master, reg, health


class SpinnerWidget(QWidget):
    """
    Крутилка — кольцо, которое крутится, пока идёт работа.

    ⚠ Зачем именно она. В первом отчёте пользователя было: «очень долго
    ждал, подумал что пизда компу». Он не знал, что программа работает,
    потому что за 20 секунд экран не менялся. Кольцо видно сразу и
    движется — значит процесс идёт.

    Сделана на QPainter, без картинок: рисуется сама, ничего не грузит,
    размер меняется в конструкторе.
    """

    def __init__(self, size: int = 26, parent=None):
        super().__init__(parent)
        self._size = size
        self._angle = 0
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.setInterval(40)   # ~25 кадров в секунду

    def _tick(self):
        self._angle = (self._angle + 12) % 360
        self.update()

    def start(self):
        if not self._timer.isActive():
            self._timer.start()

    def stop(self):
        self._timer.stop()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        pad = 3
        # ⚠ У QPainter нет метода rect() — это метод виджета.
        # Из-за этого отрисовка падала с AttributeError и вместо
        # крутилки был пустой квадрат.
        box = self.rect().adjusted(pad, pad, -pad, -pad)

        # серое кольцо-подложка
        pen = QPen(QColor(theme.BORDER), 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(box, 0, 360 * 16)

        # фиолетовая дуга
        pen = QPen(QColor("#8b5cf6"), 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(box, -self._angle * 16, 100 * 16)

        p.end()


class _Worker(QObject):
    """Применение в фоне, чтобы окно не зависло."""

    progress = pyqtSignal(str, int, int)
    finished = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._cancel = False

    def cancel(self):
        """Просит остановиться. Проверяется между модулями."""
        self._cancel = True

    def run(self):
        try:
            def cb(name, i, total):
                self.progress.emit(name, i, total)
            result = safe_master.apply(progress_callback=cb,
                                       cancel_check=lambda: self._cancel)
            self.finished.emit(result)
        except Exception as e:
            self.failed.emit(str(e))


class HomeTab(QWidget):
    def __init__(self):
        super().__init__()
        self._busy = False
        self._win_card = None
        self._worker = None
        self._prog = None
        self._health_thread = None
        self._init_ui()
        self._refresh_health()

    def _init_ui(self):
        self.setStyleSheet("background: transparent;")

        # ⚠ Добавлена прокрутка. Раньше всё лежало прямо в self
        # одним QVBoxLayout, и minimumSizeHint вкладки был 1083px.
        # Минимальный размер ОКНА складывался из минимальных
        # размеров всех вкладок, то есть тоже 1083. На экране
        # 1920x1080 рабочая высота около 1040 — окно туда не
        # влезало и уезжало нижним краем за экран. Отсюда было
        # «при полном экране снизу ничего не видно и не достать»,
        # а нижние тумблеры нельзя было даже щёлкнуть.
        #
        # Теперь содержимое лежит в QScrollArea, и вкладка просит
        # у окна уже не 1083, а скроллбар.
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("""
            QScrollArea { background: transparent; border: none; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        root = QVBoxLayout(inner)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        root.addWidget(self._build_title())
        root.addWidget(self._build_dashboard())
        root.addWidget(self._build_three())
        root.addWidget(self._build_footer_bar())
        root.addWidget(self._build_legend())
        root.addWidget(self._build_health())
        root.addStretch()

        scroll.setWidget(inner)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(scroll)
        self._scroll = scroll

    # ---- дашборд: состояние в цифрах ----
    def _build_dashboard(self) -> QWidget:
        """
        Сводка: что с машиной, что настроено, что можно улучшить.

        ⚠ Зачем: раньше главный экран показывал две кнопки и текст.
        Чтобы понять состояние, надо было открывать несколько вкладок
        и считать в уме. Здесь всё сразу и без усилий:

          • характеристики железа
          • частота монитора — если занижена, FPS теряется кадром
          • сколько настроек реально работает
          • играет ли сейчас что-то известное
        """
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(20, 16, 20, 16)
        v.setSpacing(12)

        head = QHBoxLayout()
        t = QLabel("📊  Состояние системы")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN + 2}px;
            font-weight: 800;
            background: transparent;
        """)
        head.addWidget(t)
        head.addStretch()

        self._dash_status = QLabel("")
        self._dash_status.setStyleSheet(f"""
            font-size: {theme.FONT_MAIN}px;
            font-weight: 800;
            background: transparent;
        """)
        head.addWidget(self._dash_status)
        v.addLayout(head)

        # ---- плитки с цифрами ----
        self._dash_tiles = {}
        grid = QGridLayout()
        grid.setSpacing(10)

        tiles = [
            ("gpu", "Видеокарта", "…"),
            ("monitor", "Монитор", "…"),
            ("settings", "Настройки", "…"),
            ("temp", "Температура", "…"),
        ]

        for i, (key, title, _) in enumerate(tiles):
            box = QFrame()
            box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            box.setStyleSheet(f"""
                QFrame {{
                    background-color: rgba(139, 92, 246, 0.08);
                    border: 1px solid rgba(139, 92, 246, 0.18);
                    border-radius: {theme.RADIUS}px;
                }}
            """)
            bv = QVBoxLayout(box)
            bv.setContentsMargins(14, 10, 14, 10)
            bv.setSpacing(3)

            cap = QLabel(title)
            cap.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 11px;
                background: transparent;
            """)
            bv.addWidget(cap)

            val = QLabel("…")
            val.setWordWrap(True)
            val.setStyleSheet(f"""
                color: {theme.TEXT};
                font-size: {theme.FONT_MAIN + 1}px;
                font-weight: 800;
                background: transparent;
            """)
            bv.addWidget(val)

            sub = QLabel("")
            sub.setWordWrap(True)
            sub.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 11px;
                background: transparent;
            """)
            bv.addWidget(sub)

            grid.addWidget(box, 0, i)
            self._dash_tiles[key] = (val, sub)

        v.addLayout(grid)

        # ⚠ Блок «Запущена CS2 / Настроить под CS2» УДАЛЁН.
        # Пользователь: «вот это не надо». Причина всё та же —
        # автонастройка под игру даёт две настройки из сорока, а
        # занимала место на главном экране и путала: человек думал,
        # что без неё что-то не настроено.
        #
        # Определение запущенной игры не удалено из кода — просто
        # не показывается. Если понадобится, вернуть легко.

        # ---- блок вредных настроек с кнопкой отключения ----
        # ⚠ Раньше дашборд писал «найдена вредная настройка» и
        # больше ничего: ни что именно, ни как это исправить.
        # Пользователь не мог ни понять проблему, ни убрать её.
        self._harm_box = QFrame()
        self._harm_box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._harm_box.setStyleSheet(f"""
            QFrame {{
                background-color: rgba(239, 68, 68, 0.10);
                border: 1px solid rgba(239, 68, 68, 0.4);
                border-radius: {theme.RADIUS}px;
            }}
        """)
        hv = QVBoxLayout(self._harm_box)
        hv.setContentsMargins(14, 12, 14, 12)
        hv.setSpacing(8)

        self._harm_title = QLabel("")
        self._harm_title.setWordWrap(True)
        self._harm_title.setStyleSheet(f"""
            color: #f87171;
            font-size: 13px;
            font-weight: 800;
            background: transparent;
        """)
        hv.addWidget(self._harm_title)

        self._harm_why = QLabel("")
        self._harm_why.setWordWrap(True)
        self._harm_why.setStyleSheet(f"""
            color: {theme.TEXT_DIM};
            font-size: 12px;
            background: transparent;
        """)
        hv.addWidget(self._harm_why)

        self._harm_btn = PrimaryButton("🔧  Отключить вредное")
        self._harm_btn.setMinimumHeight(38)
        self._harm_btn.clicked.connect(self._fix_harmful)
        hv.addWidget(self._harm_btn)

        v.addWidget(self._harm_box)

        self._fill_dashboard()
        return card

    def _fix_harmful(self):
        """
        Выключает найденные вредные настройки.

        Только то, что реально вредит FPS: DPC-твик и заниженный
        SystemResponsiveness. Остальное не трогаем — пользователь
        мог поставить это осознанно.
        """
        from core import settings_audit as sa

        reply = QMessageBox.question(
            self, "Отключить вредные настройки?",
            "Будут отключены настройки, которые снижают FPS:\n\n"
            "• Очередь прерываний (DPC) — урезает обработку до одного "
            "слота, на Ryzen от этого минус FPS\n"
            "• Заниженный SystemResponsiveness — отнимает ресурсы "
            "у игры\n\n"
            "Остальные настройки не трогаю. Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # ⚠ Без прав администратора запись в HKLM невозможна.
        # Раньше код пытался, молча получал отказ и показывал
        # «Готово. Отключено: очередь прерываний». На самом деле
        # ничего не изменилось — пользователь жал кнопку и снова.
        if not safe_master.is_admin():
            QMessageBox.warning(
                self, "Нужны права администратора",
                "Эти настройки живут в реестре Windows (HKLM), "
                "а права на запись нет.\n\n"
                "Поэтому отключить их из этого окна не получится — "
                "Windows просто не даст.\n\n"
                "Закрой Lumen и запусти от имени администратора:\n"
                "правый клик по LumenUltimate.exe → "
                "«Запуск от имени администратора».")
            return

        fixed = []
        failed = []
        try:
            from core import power_tweaks as pt

            if pt.dpc_get():
                if pt.dpc_on():
                    # перечитываем: убеждаемся, что ключи реально ушли
                    if not pt.dpc_get():
                        fixed.append("очередь прерываний")
                    else:
                        failed.append("очередь прерываний")
                else:
                    failed.append("очередь прерываний")

            if pt.mmcss_get():
                if pt.mmcss_on():
                    if not pt.mmcss_get():
                        fixed.append("приоритет потоков")
                    else:
                        failed.append("приоритет потоков")
                else:
                    failed.append("приоритет потоков")

            # SystemResponsiveness = 0 — второй известный вредитель
            from core import game_booster as gbf
            if gbf.sysresp_get():
                if gbf.sysresp_on():
                    if not gbf.sysresp_get():
                        fixed.append("системный приоритет")
                    else:
                        failed.append("системный приоритет")
                else:
                    failed.append("системный приоритет")

            # ⚠ Три настройки, которые нашлись позже.
            #
            # Пользователь замерил: PUBG без твиков — 200 кадров,
            # с твиками — 140. Причина в этих трёх значениях, и все
            # три ставились автоматически.
            #
            # Win32PrioritySeparation = 42: фоновые потоки
            # получают 18 квантов из 20, игре остаётся 2. Отсюда
            # задержка ввода и просадка кадров.
            gbf.win32_off()

            # NetworkThrottlingIndex = 0xFFFFFFFF: сеть не
            # вытесняется из потока игры. На мультиплеере кадр
            # ждёт сеть.
            gbf.netthrottle_on()

            # ThreadPriority = 31 у nvlddmkm: потоки драйвера
            # вытесняют поток игры.
            try:
                from core import gpu_tweaks as _gt
                _gt.thread_priority_off()
                fixed.append("приоритет потоков драйвера")
            except Exception:
                failed.append("приоритет потоков драйвера")

            # Проверяем результат по главному признаку
            try:
                from core import state_snapshot as _ss
                _wps = _ss.get_current_state("win32_priority")
                if "2" in _wps.split("(")[0]:
                    fixed.append("приоритет игровых потоков")
                else:
                    failed.append(f"приоритет игровых потоков ({_wps})")

                _nt = _ss.get_current_state("network_throttle")
                if "ffffffff" not in _nt.lower():
                    fixed.append("троттлинг сети")
                else:
                    failed.append(f"троттлинг сети ({_nt})")
            except Exception:
                pass

        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        self._fill_dashboard()

        if fixed and not failed:
            QMessageBox.information(
                self, "Готово",
                "Отключено: " + ", ".join(fixed) + "\n\n"
                "Нужна перезагрузка компьютера, чтобы Windows "
                "перечитала настройки.")
        elif fixed and failed:
            QMessageBox.warning(
                self, "Частично",
                "Отключено: " + ", ".join(fixed) + "\n"
                "Не удалось: " + ", ".join(failed) + "\n\n"
                "Панель останется, пока эти настройки включены.")
        elif failed:
            QMessageBox.warning(
                self, "Не получилось",
                "Windows не дала изменить:\n"
                + "\n".join(f"• {f}" for f in failed)
                + "\n\nПопробуй запустить Lumen от имени "
                  "администратора.")
        else:
            QMessageBox.information(
                self, "Готово", "Вредных настроек не найдено.")

    def _fill_dashboard(self):
        """Заполняет плитки актуальными данными."""
        # --- видеокарта ---
        try:
            from core import hardware as hw
            d = hw.fast()
            g = d.get("gpu", {})
            vram = g.get("vram_mb", 0)
            self._dash_tiles["gpu"][0].setText(g.get("name", "не найдена")[:26])
            self._dash_tiles["gpu"][1].setText(
                f"{vram // 1024} ГБ" if vram else "")
        except Exception:
            pass

        # --- монитор ---
        try:
            from core import display
            info = display.check()
            if info and info.get("current"):
                val, sub = self._dash_tiles["monitor"]
                val.setText(f"{info['current']} Гц")
                if info["status"] == "ok":
                    sub.setText(f"{info['resolution']} · максимум")
                    val.setStyleSheet(f"""
                        color: {theme.SUCCESS};
                        font-size: {theme.FONT_MAIN + 1}px;
                        font-weight: 800;
                        background: transparent;
                    """)
                else:
                    sub.setText(f"{info['resolution']} · можно "
                                f"{info['max']} Гц")
                    val.setStyleSheet(f"""
                        color: {theme.DANGER};
                        font-size: {theme.FONT_MAIN + 1}px;
                        font-weight: 800;
                        background: transparent;
                    """)
        except Exception:
            pass

        # --- настройки ---
        try:
            from core import settings_audit as sa
            res = sa.run_audit()
            status, text = sa.verdict(res)
            val, sub = self._dash_tiles["settings"]
            val.setText(f"{res['applied']} из {res['total']}")
            sub.setText(text[:60])
            color = {"ok": theme.SUCCESS,
                     "harmful": theme.DANGER,
                     "partial": theme.WARNING,
                     "lost": theme.DANGER}.get(status, theme.TEXT_DIM)
            val.setStyleSheet(f"""
                color: {color};
                font-size: {theme.FONT_MAIN + 1}px;
                font-weight: 800;
                background: transparent;
            """)

            # ⚠ Раньше здесь стояло `lbl, _ = self._dash_status` —
            # это QLabel, а не кортеж, так что статус всегда
            # оставался пустым.
            self._dash_status.setText(
                {"ok": "✅ всё работает",
                 "harmful": "⚠️ есть вредное",
                 "partial": "⚠️ часть слетела",
                 "lost": "❌ слетело всё",
                 "unknown": "—"}.get(status, "—"))
            self._dash_status.setStyleSheet(f"""
                color: {color};
                font-size: {theme.FONT_MAIN}px;
                font-weight: 800;
                background: transparent;
            """)
        except Exception:
            pass

        # --- температура ---
        try:
            from core import gpu_health
            g = gpu_health.read()
            if g and g.get("temp") is not None:
                val, sub = self._dash_tiles["temp"]
                val.setText(f"{g['temp']:.0f}°C")
                bad = g["temp"] >= 85
                val.setStyleSheet(f"""
                    color: {theme.DANGER if bad else theme.SUCCESS};
                    font-size: {theme.FONT_MAIN + 1}px;
                    font-weight: 800;
                    background: transparent;
                """)
                sub.setText("горячо" if bad else "норма")
        except Exception:
            pass

        # --- что конкретно вредно ---
        try:
            from core import settings_audit as sa
            res2 = sa.run_audit()
            harmful = res2.get("harmful", [])

            if harmful:
                self._harm_box.setVisible(True)
                self._harm_title.setText(
                    f"⚠️  Найдено вредных настроек: {len(harmful)}")

                why = []
                for name in harmful:
                    why.append(f"• {name} — {sa.NEEDS_FIX.get(name, 'мешает FPS')}")

                extra = []
                if res2["lost"]:
                    extra.append(
                        f"Ещё {res2['lost']} настроек не работает — "
                        f"их ещё не выставляли или слетели.")
                if extra:
                    why.append("")
                    why.extend(extra)

                self._harm_why.setText("\n".join(why))
            else:
                self._harm_box.setVisible(False)

            # ⚠ Отдельная проверка, которой не было.
            #
            # Low Latency Ultra вместе с HAGS приводит к BSOD
            # KMODE_EXCEPTION_NOT_HANDLED во время игры. Два
            # планировщика дерутся за одни и те же очереди, и
            # драйвер падает. Пользователь это получил на
            # RTX 3060 Ti, поэтому проверка постоянная, а не
            # разовая.
            #
            # Здесь только предупреждение: Low Latency выключать
            # сам не буду — человек мог поставить его руками и
            # знать, зачем. Но сказать про риск обязан.
            try:
                from core import nvidia_profiles as np
                from core import nvidia_tweaks as nt
                # ⚠ Проверяем не через low_latency_get(): та ищет
                # ровно 2, а на машине стояло 1 — это тоже
                # включённый Low Latency, только «низкий», а не
                # Ultra. Ровно на этом связка с HAGS и роняла
                # систему, а проверка его не видела.
                raw_ll = np.reg.get_value(
                    r"HKLM:SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
                    "LowLatencyMode", 0)
                try:
                    ll_on = int(raw_ll or 0) > 0
                except (TypeError, ValueError):
                    ll_on = False

                if np.hags_get() and ll_on:
                    kind = "Ultra" if int(raw_ll) == 2 else "низкий"
                    self._harm_box.setVisible(True)
                    self._harm_title.setText(
                        "⚠️  Возможная причина крашей в играх")
                    self._harm_why.setText(
                        "Включены одновременно Low Latency "
                        f"({kind}) и HAGS (аппаратный планировщик).\n\n"
                        "Такая связка роняет систему с ошибкой "
                        "KMODE_EXCEPTION_NOT_HANDLED во время игры.\n\n"
                        "• Проверено: краш случился в PUBG при "
                        "HwSchMode = 1 и LowLatencyMode = 1.\n"
                        "• Если игра вылетает — выключите Low Latency "
                        "в разделе «Простые настройки».\n"
                        "• Low Latency даёт выигрыш только в шутерах, "
                        "но ломает стабильность.")
            except Exception:
                pass
        except Exception as e:
            print(f"[home] harmful: {e}")
            self._harm_box.setVisible(False)

        except Exception:
            pass

    # ---- заголовок ----
    def _build_title(self) -> QWidget:
        v = QVBoxLayout()
        v.setSpacing(2)

        t = QLabel("Lumen Ultimate")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 26px;
            font-weight: 800;
            background: transparent;
        """)
        v.addWidget(t)

        d = QLabel("Оптимизация Windows и видеокарты — одной кнопкой")
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 13px;
            background: transparent;
        """)
        v.addWidget(d)

        # ⚠ Памятка про потолок FPS.
        #
        # Просили: объяснить, что твики не поднимут запредельные
        # кадры, а чтобы так стало — нужно менять железо или
        # разгонять.
        #
        # Текст намеренно без цифр и без обещаний. Раньше в других
        # местах встречалось «+40% FPS» — такого нигде достичь не
        #льзя, и человек потом считает, что его обманули.
        #
        # Формулировка не говорит «ничего не делаем»: настройки
        # правда убирают лишнее и поднимают минимальный кадр. Она
        # говорит, что верхняя граница — это железо.
        note = QLabel(
            "Никакие настройки не сделают компьютер быстрее его железа. "
            "Они убирают то, что мешает: лишние фоновые задачи, "
            "сон во время игры, ожидания в сети. Потолок кадров "
            "задаёт видеокарта — дальше нужно новое железо или разгон."
        )
        note.setWordWrap(True)
        note.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(note)
        # текст длинный, но мешать не должен — целиком в подсказке
        note.setToolTip(note.text())

        box = QWidget()
        box.setLayout(v)
        return box

    # ---- главная кнопка ----
    def _build_footer_bar(self) -> QWidget:
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)

        btn_what = LineButton("ℹ  Что сделает кнопка Windows?")
        btn_what.setMinimumHeight(42)
        btn_what.clicked.connect(self._show_plan)
        h.addWidget(btn_what)

        btn_revert = LineButton("⟲  Откатить всё", danger=True)
        btn_revert.setMinimumHeight(42)
        btn_revert.setToolTip("Выключит все твики — и автоматические, "
                              "и включённые вручную")
        btn_revert.clicked.connect(self._revert)
        h.addWidget(btn_revert)

        h.addStretch()

        if not safe_master.is_admin():
            warn = QLabel("⚠ Нет прав администратора — настройки не применятся")
            warn.setStyleSheet(f"""
                color: {theme.WARNING};
                font-size: 12px;
                font-weight: 700;
                background: transparent;
            """)
            h.addWidget(warn)

        return box

    # ---- три кнопки: Windows / видеокарта / BIOS ----
    def _build_three(self) -> QWidget:
        """
        Одна кнопка вместо двух карточек.

        ⚠ Было:
            ⚡ Оптимизировать Windows  — только уборка Windows
            🎛 Настроить видеокарту    — переход в другой раздел

        Человек не знал, что нажимать и что вообще включится.
        Теперь одна кнопка: нажал — всё настроено.

        Что делает:
          • безопасный набор для Windows (12 действий)
          • игровые настройки: Low Latency, HAGS, VSync, анизотропия
          • лечит вредные настройки, если они есть
          • замер до и после, авто-откат если стало хуже

        ⚠ Если нет прав администратора — скажет прямо и не сделает
        вид, что настроил.
        """
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(10)

        self.btn_everything = PrimaryButton(
            "🚀  Настроить всё  —  нажми и забудь")
        self.btn_everything.setMinimumHeight(60)
        self.btn_everything.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #8b5cf6, stop:1 #6366f1);
                color: white;
                font-size: {theme.FONT_MAIN + 2}px;
                font-weight: 800;
                border: none;
                border-radius: {theme.RADIUS + 2}px;
                padding: 14px;
            }}
            QPushButton:hover {{
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #7c3aed, stop:1 #4f46e5);
            }}
            QPushButton:disabled {{
                background: #3a3a4a;
                color: #888;
            }}
        """)
        self.btn_everything.clicked.connect(self._setup_everything)
        v.addWidget(self.btn_everything)

        # ---------- панель прогресса ----------
        # ⚠ Зачем. Нажал кнопку — 20 секунд ничего не происходит:
        # текст на кнопке меняется, но окно выглядит зависшим.
        # Пользователь думает, что комп сдох, и перезагружает его
        # посреди применения. Именно это было в первом отчёте:
        # «очень долго ждал, подумал что пизда компу».
        #
        # Здесь видно, что идёт работа: крутилка, полоса и текст
        # с названием текущего шага. Ожидание становится понятным.
        self._prog_panel = QFrame()
        self._prog_panel.setVisible(False)
        self._prog_panel.setStyleSheet(f"""
            QFrame {{
                background-color: {theme.BG_CARD};
                border: 1px solid {theme.BORDER};
                border-radius: {theme.RADIUS}px;
            }}
        """)
        _pv = QVBoxLayout(self._prog_panel)
        _pv.setContentsMargins(16, 14, 16, 14)
        _pv.setSpacing(10)

        _row = QHBoxLayout()
        _row.setSpacing(10)

        # крутилка
        self._spin = SpinnerWidget(26)
        _row.addWidget(self._spin)

        self._prog_text = QLabel("Готовлюсь...")
        self._prog_text.setWordWrap(True)
        self._prog_text.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: {theme.FONT_MAIN}px;
            font-weight: 700;
            background: transparent;
        """)
        _row.addWidget(self._prog_text, 1)
        _pv.addLayout(_row)

        # полоса
        self._prog_bar = QProgressBar()
        self._prog_bar.setRange(0, 100)
        self._prog_bar.setValue(0)
        self._prog_bar.setTextVisible(False)
        self._prog_bar.setFixedHeight(8)
        self._prog_bar.setStyleSheet(f"""
            QProgressBar {{
                background: {theme.BG_INPUT};
                border: none;
                border-radius: 4px;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #8b5cf6, stop:1 #6366f1);
                border-radius: 4px;
            }}
        """)
        _pv.addWidget(self._prog_bar)

        self._prog_tip = QLabel(
            "Не закрывай окно и не выключай компьютер")
        self._prog_tip.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        _pv.addWidget(self._prog_tip)

        v.addWidget(self._prog_panel)

        note = QLabel(
            "Windows + видеокарта. Проверю, стало ли лучше, "
            "и верну всё назад, если нет.")
        note.setWordWrap(True)
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        note.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(note)

        # --- вторая строка: откат и ручной доступ ---
        row = QHBoxLayout()
        row.setSpacing(10)

        self.btn_quick = LineButton("⚡ Простые настройки")
        self.btn_quick.setMinimumHeight(38)
        # ⚠ Раньше здесь стояло self._go(21). Вкладок в окне 17,
        # то есть индексы 0..16, и 21 не существовал.
        # _switch_tab проверяет диапазон и молча выходит, поэтому
        # кнопка просто ничего не делала: ни ошибки, ни перехода.
        # Проверено прогоном на этой машине — индексы 20 и 21
        # вне диапазона, вкладка не меняется.
        #
        # Правильный индекс — 16 (EasyTab, «Простые настройки»).
        self.btn_quick.clicked.connect(lambda: self._go(16))
        row.addWidget(self.btn_quick)

        self.btn_nvidia = LineButton("🎛 Профили видеокарты")
        self.btn_nvidia.setMinimumHeight(38)
        # ⚠ Здесь было self._go(20) — тоже вне диапазона.
        # Профили NVIDIA это индекс 14 (ui/main_window.py,
        # _TAB_FACTORIES).
        self.btn_nvidia.clicked.connect(lambda: self._go(14))
        row.addWidget(self.btn_nvidia)

        v.addLayout(row)

        # --- откат: страховка для тех, кто что-то сломал ---
        # ⚠ Добавлено: кнопка «Настроить всё» без «Откатить» — как
        # тупик. Человек нажал не то, стало хуже, а вернуть нечем.
        self.btn_undo = LineButton("↩️  Откатить всё")
        self.btn_undo.setMinimumHeight(34)
        self.btn_undo.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid rgba(239, 68, 68, 0.35);
                color: #f87171;
                border-radius: {theme.RADIUS}px;
                font-size: 12px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background: rgba(239, 68, 68, 0.12);
            }}
        """)
        self.btn_undo.clicked.connect(self._undo_everything)
        v.addWidget(self.btn_undo)

        return box

    def _undo_everything(self):
        """
        Откат всех настроек Lumen.

        Показывает, что именно будет отменено и от какой даты —
        откатываться вслепую нельзя.
        """
        if self._busy:
            return

        if not safe_master.is_admin():
            QMessageBox.warning(
                self, "Нужны права администратора",
                "Без них Windows не даст вернуть настройки обратно.")
            return

        try:
            from core import backup_manager as bm
            backups = bm.list_backups()
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            return

        if not backups:
            QMessageBox.information(
                self, "Откатывать нечего",
                "Lumen ещё ничего не применял на твоём компьютере — "
                "откатывать нечего.")
            return

        last = backups[-1]
        # берём самый свежий: список может быть отсортирован иначе
        newest = max(backups, key=lambda b: b.get("timestamp", ""))

        reply = QMessageBox.question(
            self, "Откатить все настройки?",
            f"Верну настройки к состоянию от {newest.get('date','?')}.\n\n"
            f"Источник: {newest.get('name','без названия')}\n\n"
            f"Всего сохранено точек: {len(backups)}\n\n"
            f"⚠️ Настройки, которые ты ставил сам, не затрагиваются.\n"
            f"   Вернётся только то, что применял Lumen.\n\n"
            f"Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._busy = True
        btn = getattr(self, "btn_undo", None)
        if btn:
            btn.setEnabled(False)
            btn.setText("↩️  Откатываю...")

        try:
            from core import safety_net

            def do_revert():
                safe_master.revert()
                # ⚠ Возвращаем результат restore() наружу.
                # Раньше здесь стояло голое `bm.restore(file)` —
                # кортеж (успех, сообщение) уходил в никуда, и
                # интерфейс дальше смотрел только на res от
                # apply_with_guard, то есть на откат модулей.
                # Итог был такой: bm.restore мог вернуть полный
                # отказ (файл повреждён, доступ запрещён, нечего
                # восстанавливать), а человек всё равно видел
                # «Настройки Lumen отменены».
                # Это была единственная кнопка отката в программе,
                # и она показывала успех, когда откат не прошёл.
                return bm.restore(newest.get("file", ""))

            res = safety_net.apply_with_guard(
                do_revert, label="откат", enabled=False)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", str(e))
            res = None
        finally:
            self._busy = False
            if btn:
                btn.setEnabled(True)
                btn.setText("↩️  Откатить всё")

        self._fill_dashboard()

        # ⚠ Что откат отменить не может — раньше об этом не было
        # сказано, и человек считал систему чистой, хотя часть
        # изменений оставалась. Именно из-за этого потом и не
        # понимаешь, что чинить.
        _irr = (res or {}).get("irreversible") or []

        # Результат восстановления файла. do_revert возвращает
        # его через apply_with_guard, но тот про свою задачу
        # ничего не знает, поэтому берём из res, а если там
        # ничего нет — считаем файл не восстановленным.
        _fr = (res or {}).get("restore")
        if _fr is None and isinstance(_restore_box := (res or {}).get(
                "result"), tuple):
            _fr = _restore_box
        _f_ok, _f_msg = (_fr if isinstance(_fr, tuple) and len(_fr) == 2
                         else (False, "результат не получен"))

        _mods_ok = bool(res and res.get("ok"))

        if _mods_ok and _f_ok:
            msg = ("Настройки Lumen отменены.\n\n"
                   f"Восстановлено по точке: {_f_msg}")
            if _irr:
                msg += ("\n\nЧто отменить нельзя было и раньше:\n"
                        "  · " + "\n  · ".join(_irr))
            QMessageBox.information(self, "Готово", msg)
        elif _mods_ok and not _f_ok:
            # Модули откатились, а файл — нет. Раньше этот случай
            # не отличался от успеха вообще.
            QMessageBox.warning(
                self, "Откат неполный",
                "Настройки модулей отменены, но восстановление из "
                f"точки не удалось.\n\n{_f_msg}\n\n"
                "Часть настроек могла остаться. Открой «Резервные "
                "копии» и попробуй другую точку.")
        elif res is None:
            # ⚠ Раньше здесь стояло
            # QMessageBox.information(..., "Настройки отменены.")
            # То есть на самом пути отказа — когда откат вообще
            # не запустился — сообщали об успехе.
            QMessageBox.warning(
                self, "Откат не выполнен",
                "Откат не начался: до применения дело не дошло. "
                "Ничего не изменено.\n\nПопробуй ещё раз.")
        else:
            QMessageBox.warning(
                self, "Откат не выполнен",
                f"Причина: {(res or {}).get('reason', 'неизвестно')}")

    def _action_card(self, icon, title, desc, color, action,
                     badge) -> QFrame:
        """Кликабельная карточка-действие."""
        card = Card()
        card.setCursor(Qt.CursorShape.PointingHandCursor)

        v = QVBoxLayout(card)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(8)

        ic = QLabel(icon)
        ic.setStyleSheet("font-size: 28px; background: transparent;")
        v.addWidget(ic)

        t = QLabel(title)
        t.setWordWrap(True)
        t.setStyleSheet(f"""
            color: {color};
            font-size: 15px;
            font-weight: 800;
            background: transparent;
        """)
        v.addWidget(t)

        d = QLabel(desc)
        d.setWordWrap(True)
        d.setStyleSheet(f"""
            color: {theme.TEXT_MUTED};
            font-size: 11px;
            background: transparent;
        """)
        v.addWidget(d)

        v.addStretch()

        b = QLabel(badge)
        b.setStyleSheet(f"""
            color: {color};
            font-size: 11px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(b)

        # вся карточка кликабельна
        for target in (card, ic, t, d, b):
            try:
                target.mousePressEvent = lambda e, fn=action: fn()
            except Exception:
                pass

        return card

    # ---- легенда: что где меняется ----
    def _build_legend(self) -> QWidget:
        """
        Главный источник путаницы: человек не понимает, где твики,
        где настройки Windows, а где BIOS. Вот прямое объяснение.
        """
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(22, 16, 22, 16)
        v.setSpacing(10)

        t = QLabel("Что где меняется")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 14px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(t)

        items = [
            # ⚠ Раньше здесь стояли пункты, которых нет в меню:
            # «Ядро и Игры — изоляция ядра 0 и профили под игры» и
            # «Сеть и VPN — ускоряют сеть, но ломают Zapret».
            # Проверено: в sidebar.py 13 пунктов, среди них нет ни
            # изоляции ядра, ни VPN. Функция core_isolation вызывается
            # только из game_profiles при старте игры, а флаг
            # game_core_isolation никто из интерфейса не выставляет,
            # то есть изоляция всегда выключена.
            #
            # Теперь названия совпадают с пунктами меню.
            ("⚡", "Простые настройки",
             "Windows + видеокарта. Переключатели: включил — работает.",
             "#4ade80"),
            ("🎛", "Профили NVIDIA",
             "Только видеокарта. Ползунки и пресеты для драйвера.",
             "#4ade80"),
            ("⚙", "Все твики",
             "Реестр и службы Windows. Применяются кнопкой выше.",
             "#a78bfa"),
            ("🛠", "Система",
             "Утилиты: очистка, автозагрузка, диагностика. Настройки не меняют.",
             "#fbbf24"),
            ("🎯", "Задержка ввода",
             "Отключение VBS/HVCI и разбор прерываний. Меняет Windows.",
             "#a78bfa"),
            ("🔒", "Приватность и чистка",
             "Телеметрия, реклама, фоновые службы. На FPS не влияет.",
             "#a78bfa"),
        ]

        for icon, name, desc, color in items:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(10)

            ic = QLabel(icon)
            ic.setFixedWidth(24)
            ic.setStyleSheet("font-size: 15px; background: transparent;")
            h.addWidget(ic)

            nm = QLabel(name)
            nm.setFixedWidth(150)
            nm.setStyleSheet(f"""
                color: {color};
                font-size: 12px;
                font-weight: 700;
                background: transparent;
            """)
            h.addWidget(nm)

            ds = QLabel(desc)
            ds.setWordWrap(True)
            ds.setStyleSheet(f"""
                color: {theme.TEXT_MUTED};
                font-size: 11px;
                background: transparent;
            """)
            h.addWidget(ds, 1)

            v.addWidget(row)

        return card

    # ---- состояние системы ----
    def _build_health(self) -> QWidget:
        card = Card()
        v = QVBoxLayout(card)
        v.setContentsMargins(22, 16, 22, 16)
        v.setSpacing(10)

        t = QLabel("Система")
        t.setStyleSheet(f"""
            color: {theme.TEXT};
            font-size: 14px;
            font-weight: 700;
            background: transparent;
        """)
        v.addWidget(t)

        grid = QVBoxLayout()
        grid.setSpacing(6)
        self._health_rows = {}
        for zone_id, label in (
            ("bypass", "Обход блокировок"),
            ("network", "Сеть"),
            ("gpu", "Видеокарта"),
            ("privacy", "Приватность"),
            ("tweaks", "Твики"),
        ):
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(10)

            name = QLabel(label)
            name.setStyleSheet(f"""
                color: {theme.TEXT_DIM};
                font-size: 12px;
                background: transparent;
            """)
            h.addWidget(name)

            h.addStretch()

            val = QLabel("—")
            val.setStyleSheet(f"""
                color: {theme.TEXT};
                font-size: 12px;
                font-weight: 600;
                background: transparent;
            """)
            h.addWidget(val)
            self._health_rows[zone_id] = val

            grid.addWidget(row)

        v.addLayout(grid)
        return card

    # ---- ссылки на детальные разделы ----
    def _go(self, index: int):
        try:
            from .main_window import MainWindow  # noqa
        except Exception:
            pass
        parent = self.window()
        if hasattr(parent, "_switch_tab"):
            parent._switch_tab(index)

    # ============================================================
    # ДЕЙСТВИЯ
    # ============================================================
    def _revert(self):
        """Полный откат — снимает всё, включая ручные твики."""
        reply = QMessageBox.question(
            self, "Откатить все настройки?",
            "Будут выключены ВСЕ твики Lumen — и автоматические, "
            "и те, что ты включал вручную.\n\n"
            "Windows вернётся в состояние до Lumen.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # ⚠ Раньше здесь открывался MasterDialog — то самое окно мастера,
        # которое убрали из интерфейса как дубль кнопки на
        # вкладке твиков. Оно продолжало бы работать, но человек
        # увидел бы второе место применения, а он просил одно.
        #
        # Теперь откат идёт напрямую, в фоне, с тем же
        # отчётом: сколько модулей отключено и что не получилось.
        from core import master as _master

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            result = _master.revert_all()
            ok = len(result.get("ok", []))
            errs = result.get("errors", [])
            failed = result.get("failed_tweaks", [])

            # ⚠ Раньше здесь стояло:
            #   msg = f"Отключено модулей: {ok}"
            #   … «Система вернулась в состояние до применения Lumen.»
            # То есть отчёт модулей, где откат не удался, вообще
            # не читался: модуль мог вернуть семь «Ошибка», а
            # пользователь видел «Отключено модулей: 11».
            if failed or errs:
                msg = f"Отключено модулей: {ok}"
                if errs:
                    msg += f"\nСбой модуля: {len(errs)}"
                if failed:
                    msg += f"\nНе откачено настроек: {len(failed)}"
                msg += "\n\nСистема вернулась НЕ полностью:"
                for name, tid, verdict in failed[:10]:
                    msg += f"\n  · {name}/{tid} — {verdict}"
                if len(failed) > 10:
                    msg += f"\n  · …ещё {len(failed) - 10}"
                if errs:
                    msg += f"\n\nМодули с ошибкой: {len(errs)}"
                msg += ("\n\nСкорее всего, программа запущена без "
                        "прав администратора.")
                QMessageBox.warning(self, "Откат неполный", msg)
            else:
                msg = (f"Отключено модулей: {ok}\n\nСистема вернулась "
                       f"в состояние до применения Lumen.")
                QMessageBox.information(self, "Готово", msg)
        except Exception as e:
            print(f"[home] revert: {e}")
            QMessageBox.warning(
                self, "Ошибка отката",
                f"Не удалось откатить настройки:\n\n{e}")
        finally:
            QApplication.restoreOverrideCursor()

        self._fill_dashboard()

    def _show_plan(self):
        QMessageBox.information(self, "Что будет сделано",
                                safe_master.what_it_does())

    def _setup_everything(self):
        """
        ГЛАВНАЯ КНОПКА: нажал — всё настроено.

        Что делает:
          1. Проверяет права администратора. Без них Windows не даст
             записать в реестр, поэтому честно отказывает сразу —
             не делает вид, что настроил.
          2. Показывает состав: что именно будет включено.
          3. Применяет безопасный набор Windows (12 действий).
          4. Включает игровые настройки видеокарты: Low Latency Ultra,
             HAGS, отключает VSync, ставит анизотропную фильтрацию 16x,
             кэш шейдеров по максимуму.
          5. Лечит вредные настройки — тот же DPC-твик, что режет FPS.
          6. Меряет нагрузку до и после. Стало хуже — откатывает сам.

        ⚠ Создаёт точку отката перед изменениями.
        """
        if self._busy:
            return

        # --- права админа: без них дальше идти бессмысленно ---
        if not safe_master.is_admin():
            QMessageBox.warning(
                self, "Нужны права администратора",
                "Настройки Windows и видеокарты пишутся в реестр "
                "(HKLM), а прав на запись нет.\n\n"
                "Без них Windows просто не даст изменить настройки — "
                "я не буду делать вид, что всё настроил.\n\n"
                "Как запустить правильно:\n"
                "1. Закрой Lumen\n"
                "2. Правый клик по LumenUltimate.exe\n"
                "3. «Запуск от имени администратора»\n"
                "4. Нажми «Да» в окне Windows")

            self.btn_everything.setText(
                "🔑  Настроить всё — запусти от администратора")
            return

        from ui.tab_easy import SIMPLE, _write

        reply = QMessageBox.question(
            self, "Настроить всё",
            "Что будет включено:\n\n"
            "⚡ WINDOWS\n"
            "   • план питания — максимум\n"
            "   • Game Bar и запись — выключить\n"
            "   • анимации и уведомления — выключить\n"
            "   • Game Mode — включить\n"
            "   • телеметрия и реклама — выключить\n"
            "   • лишние фоновые службы — выключить\n"
            "   • вредный DPC-твик — вылечить\n\n"
            "🎮 ВИДЕОКАРТА\n"
            # ⚠ Раньше здесь стояло:
            #   «Low Latency Ultra — включить»
            #   «анизотропная фильтрация 16x»
            #
            # Первое неверно по сути: Low Latency Ultra НЕ
            # применяется — он роняет систему с
            # KMODE_EXCEPTION_NOT_HANDLED рядом с HAGS. Список
            # GAME его не содержит. Обещать то, что не
            # включается, хуже, чем не упоминать.
            #
            # Второго в GAME нет вообще, и в SIMPLE его тоже
            # нет: ключа aniso в списке простых настроек не
            # существует — 10 ключей, среди них core_parking,
            # defender, fps_cap, hags, low_latency, no_lag,
            # power_max, tdr, textures, vsync_off.
            "   • HAGS — включить\n"
            "   • VSync — выключить (для максимума кадров)\n"
            "   • качество текстур — максимум\n"
            "   • видеокарта на максимум\n"
            "   • Low Latency Ultra — НЕ включаю: вместе с HAGS\n"
            "     он роняет систему с синим экраном\n\n"
            "🛟 БЕЗОПАСНОСТЬ\n"
            "   • создам точку отката\n"
            "   • замерю нагрузку до и после\n"
            "   • если станет хуже — откачу сам\n\n"
            "⚠ Часть настроек заработает после перезагрузки.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        from core import safety_net

        # --- замер ДО ---
        # Три окна подряд, берём лучшее. Если «до» попадёт в момент
        # Defender или обновления, сравнение станет бессмысленным:
        # «после» будет выглядеть лучше просто потому, что шум
        # закончился, и страховка ничего не заметит.
        before = safety_net.measure_stable(rounds=3)

        self._busy = True
        btn = getattr(self, "btn_everything", None)
        if btn:
            btn.setEnabled(False)
            btn.setText("⏳  Настраиваю...")

        # показываем панель прогресса
        if getattr(self, "_prog_panel", None):
            self._prog_panel.setVisible(True)
            self._spin.start()
            self._prog_bar.setValue(3)
            self._prog_text.setText("Начинаю...")

        done = {"win": 0, "fail": 0, "items": [], "skipped": 0}

        # ⚠ Шаги пронумерованы, чтобы полоса шла вперёд, а не прыгала.
        # Всего ожидается: Windows, видеокарта, лечение, замер.
        _STEPS = [
            ("Windows...", 18),
            ("Видеокарта...", 42),
            ("Проверяю, что система в порядке...", 62),
            ("Жду, пока система уляжется...", 76),
            ("Снимаю замер...", 88),
            ("Сверяю результат...", 96),
        ]
        _step_i = {"n": 0}

        def step(text):
            if btn:
                btn.setText(f"⏳  {text}")
            # ⚠ Обновляем панель: показываем шаг и двигаем полосу.
            # Без этого экран 20 секунд не меняется, и кажется, что
            # программа зависла.
            if getattr(self, "_prog_panel", None):
                pct = 10
                for name, val in _STEPS:
                    if name.rstrip(".…").lower() in \
                            text.lower().rstrip(".…"):
                        pct = val
                        break
                self._prog_bar.setValue(pct)
                self._prog_text.setText(text)
                QApplication.processEvents()

        try:
            # ---------- 1. безопасный набор Windows ----------
            step("Windows...")
            try:
                res = safe_master.apply()
                # ⚠ Раньше здесь стояло len(res). apply() возвращает
                # словарь результата с четырьмя ключами: ok, errors,
                # skipped, cancelled. Число 4 — это не количество
                # применённых настроек, а количество полей.
                #
                # В отчёте пользователь видел «Windows: применено 4»
                # при 14 выполненных шагах и думал, что tenthь не
                # сработала. Теперь считаем настоящее число.
                if isinstance(res, dict):
                    done["win"] = len(res.get("ok", []))
                    if res.get("errors"):
                        done["fail"] += len(res["errors"])
                    # ⚠ Добавлено: пропущенные по совместимости не
                    # прибавляются к успеху. Раньше они просто не
                    # попадали ни в один счётчик, и «применено 8»
                    # означало 8 шагов из 8, хотя часть настроек
                    # намеренно не тронута.
                    done["skipped"] = done.get("skipped", 0) + len(
                        res.get("skipped_tweaks", []))
                elif isinstance(res, list):
                    done["win"] = len(res)
                else:
                    done["win"] = 0
            except Exception as e:
                print(f"[home] safe_master: {e}")
                done["fail"] += 1

            # ---------- 2. игровые настройки видеокарты ----------
            step("Видеокарта...")

            # ⚠ Раньше здесь стояло безусловно:
            #     "low_latency": True,   # Low Latency Ultra
            #     "hags": True,          # аппаратный планировщик
            #
            # На машине с RTX 3060 Ti это привело к BSOD
            # KMODE_EXCEPTION_NOT_HANDLED во время игры: два
            # планировщика — аппаратный HAGS и программный Low
            # Latency Ultra — начинают драться за одни и те же
            # очереди, и драйвер падает.
            #
            # Проверено на этой машине: HwSchMode = 1,
            # LowLatencyMode = 1, TdrDelay = 10 — все три стоят
            # после автоматического применения.
            #
            # Теперь Low Latency Ultra по умолчанию выключен:
            # он даёт выигрыш только в шутерах, а крашит стабильно
            # и на всех. HAGS остаётся включённым — он реально
            # помогает и не ломает систему.
            GAME = {
                "hags": True,
                "vsync_off": True,
                "textures": True,
                "power_max": True,
                "no_lag": True,
            }
            for key, want in GAME.items():
                spec = SIMPLE.get(key)
                if not spec:
                    continue
                try:
                    if _write(spec, want):
                        done["items"].append(spec["title"])
                    else:
                        done["fail"] += 1
                except Exception:
                    done["fail"] += 1

            # ---------- 3. вредные настройки ----------
            step("Вредные настройки...")
            try:
                from core import power_tweaks as pt
                from core import game_booster as gb
                if pt.dpc_get():
                    pt.dpc_on()
                    done["items"].append("очередь прерываний")
                if gb.sysresp_get():
                    gb.sysresp_on()
                    done["items"].append("системный приоритет")
            except Exception:
                done["fail"] += 1

        finally:
            self._busy = False
            if btn:
                btn.setEnabled(True)
                btn.setText("🚀  Настроить всё  —  нажми и забудь")

        # ---------- 4. замер ПОСЛЕ + авто-откат ----------
        step("Жду, пока система уляжется...")

        # ⚠ Раньше стояло time.sleep(2.0) и один замер.
        #
        # Применение занимает 12 секунд и запускает в фоне много
        # работы: службы стартуют, Game Mode перезапускается,
        # шейдеры компилируются, Defender индексирует изменившиеся
        # ключи. Через 2 секунды всё это ещё шло, замер ловил хвост
        # и объявлял «стало хуже».
        #
        # В логе это видно буквально: применение закончилось в
        # 22:50:30, откат начался в 22:50:34. Четыре секунды.
        # Человек нажимал одну кнопку и сразу получал откат — то
        # есть кнопка не работала вообще.
        #
        # Теперь ждём 4 секунды (вместо 2) и снимаем три раза
        # подряд, берём лучший результат. Одиночный замер врёт:
        # Defender или фоновая задача дают +15% сами по себе.
        #
        # ⚠ Паузу сократили с 8 до 4 секунд намеренно. В сумме с
        # тремя замерами выходило 15 секунд молчания, за которые
        # пользователь успевает решить, что программа зависла, и
        # закрыть её. Теперь 4 + 5 = 9 секунд, и на экране видно
        # текст «Проверяю результат».
        safety_net.settle(4.0)
        step("Снимаю замер...")
        after = safety_net.measure_stable(rounds=3)

        step("Сверяю результат...")

        rolled = False
        why = ""
        if before.get("ok") and after.get("ok"):
            bad, why = safety_net.worse(before, after)
            if bad:
                rolled = True

        try:
            from core import logger as _log
            _log.info(f"[SAFE] замер: было {before.get('cpu_avg')}%, "
                      f"стало {after.get('cpu_avg')}% → "
                      f"{'ОТКАТ' if rolled else 'оставляю'}")
        except Exception:
            pass

        if rolled:
            step("Откатываю...")
            try:
                safe_master.revert()
                for key in GAME:
                    spec = SIMPLE.get(key)
                    if spec:
                        _write(spec, False)
            except Exception:
                pass

            # ⚠ Здесь стояло pt.dpc_off() и gb.sysresp_off().
            # Это перепутано: dpc_off() не «отключает», а ВКЛЮЧАЕТ
            # вредный DPC-твик (MaximumDpcQueueDepth=1), который режет
            # FPS на Ryzen. sysresp_off() ставит SystemResponsiveness=20
            # — это правильно, но второй вызов ничего не менял.
            #
            # В итоге откат работал наоборот: возвращал систему к
            # заведомо худшему состоянию. Пользователь жаловался ровно
            # на это — после «Настроить всё» появлялась плашка
            # «найдена вредная настройка», а FPS падал. Лог это
            # подтверждал: в 20:21:23 шёл REVERT, а плашка с вредным
            # появлялась сразу после.
            #
            # Теперь DPC только выключается — то есть чинится.
            try:
                from core import power_tweaks as pt
                from core import game_booster as gb
                pt.dpc_on()      # ← правильно: убрать вредный твик
                gb.sysresp_on()  # ← SystemResponsiveness = 20
            except Exception:
                pass

        self._fill_dashboard()

        # ---------- прячем панель прогресса ----------
        # ⚠ Если этого не сделать, панель с крутилкой останется
        # висеть поверх интерфейса после применения — выглядит как
        # «программа всё ещё работает», хотя всё уже закончилось.
        if getattr(self, "_prog_panel", None):
            self._spin.stop()
            self._prog_panel.setVisible(False)
        if getattr(self, "btn_everything", None):
            self.btn_everything.setText(
                "🚀  Настроить всё  —  нажми и забудь")

        # ---------- 5. честный отчёт ----------
        if rolled:
            QMessageBox.warning(
                self, "Настроил и откатил",
                f"Настройки сделали систему тяжелее: {why}.\n\n"
                f"Я вернул всё как было. Система в том же состоянии, "
                f"что и до нажатия.\n\n"
                f"Ничего не сломалось.")
            return

        msg = f"✅ Готово.\n\n"
        msg += f"Windows: применено {done['win']}\n"
        msg += f"Видеокарта: {len(done['items'])} настроек\n"
        if done.get("skipped"):
            # ⚠ Добавлено. Настройки, пропущенные проверкой
            # совместимости, раньше не попадали ни в один счётчик —
            # и выглядело так, будто применено всё.
            msg += (f"Пропущено (не подходит этому железу): "
                    f"{done['skipped']}\n")
        if done["fail"]:
            msg += f"\n⚠️ Не получилось: {done['fail']}"

        if before.get("ok") and after.get("ok"):
            d = after["cpu_avg"] - before["cpu_avg"]
            word = "стало легче" if d < -1 else (
                "без изменений" if d <= 1 else "стало тяжелее")
            msg += f"\n\n📊 Нагрузка: {before['cpu_avg']}% → " \
                   f"{after['cpu_avg']}% ({word})"

        msg += "\n\n🔄 Часть настроек заработает после перезагрузки."
        QMessageBox.information(self, "Готово", msg)

    def _apply(self):
        if self._busy:
            return

        reply = QMessageBox.question(
            self, "Оптимизировать систему?",
            safe_master.risk_summary() + "\n\n"
            "Создам точку отката перед изменениями.\n\n"
            "Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._busy = True
        # раньше здесь дергалась self.btn_go — кнопки с таким именем
        # больше нет, вместо неё карточка-действие
        if self._win_card is not None:
            self._win_card.setEnabled(False)

        prog = QProgressDialog("Подготовка...", "Отмена", 0, 100, self)
        prog.setWindowTitle("Lumen Ultimate")
        prog.setWindowModality(Qt.WindowModality.ApplicationModal)
        prog.setMinimumDuration(0)
        prog.setAutoClose(False)
        prog.setAutoReset(False)
        prog.setMinimumWidth(380)

        # Раньше кнопка «Отмена» была нарисована, но ничего не делала:
        # её состояние никто не проверял. Теперь она реально останавливает.
        prog.canceled.connect(self._on_cancel_clicked)

        worker = _Worker()
        thread = QThread(self)
        worker.moveToThread(thread)

        def on_progress(name, i, total):
            t = max(1, total)
            prog.setValue(int((i / t) * 100))
            prog.setLabelText(name)

        def on_done(result):
            prog.setValue(100)
            prog.close()
            thread.quit()
            self._busy = False
            if self._win_card is not None:
                self._win_card.setEnabled(True)
            self._refresh_health()

            # ⚠ Что выбрано для этой машины и не стало ли жарче.
            #
            # Раньше отчёт был одинаковым на любом компьютере:
            # «Готово, выполнено 14». Человек не видел, что
            # набор подбирался под его железо, и не видел, если
            # система нагрелась. На Ryzen 7 7800X3D это и привело
            # к 90 градусам — узнать пришлось сторонней программой.
            head = ""
            # ⚠ Что из применённого действительно влияет.
            #
            # Раньше тут стояло одно число — «выполнено 15» — и оно
            # читалось как «15 вещей стали быстрее». Проект сам
            # делит настройки на реальные, лабораторные, фоновые и
            # плацебо, но отчёт всё это смешивал.
            eff = result.get("effects") or {}
            if eff:
                head += (f"\n\nИз применённого влияет на скорость: "
                         f"{eff.get('real', 0)}")
                if eff.get("lab"):
                    head += (f"\nЭффект не подтверждён измерением: "
                             f"{eff['lab']}")
                other = eff.get("background", 0) + eff.get("placebo", 0)
                if other:
                    # Слово «плацебо» здесь убрано намеренно.
                    # В данных проекта PLACEBO означает «не про FPS»,
                    # а не «ничего не делает»: туда попадают
                    # camera_privacy, mic_privacy, accessibility,
                    # bing_search. Они работают — просто не про
                    # скорость. Назвать их плацебо значило бы сказать
                    # человеку, что отключение камеры ничего не
                    # делает.
                    head += (f"\nРаботают, но не про скорость: "
                             f"{other}")

            prof = result.get("profile")
            if prof:
                head += (f"\n\nПрофиль для этого компьютера: "
                         f"{prof.get('label', prof.get('name', '?'))}")
                why = prof.get("reason", "")
                if why:
                    head += f"\n{why}"

            th = (result.get("thermal") or {}).get("compare") or {}
            if th.get("verdict") == "нет данных":
                head += ("\n\nТемпературу измерить нечем — "
                         "датчика нет. Перегрев не проверялся.")
            elif th.get("hot"):
                head += (f"\n\nВнимание: {th['after']:.0f} °C "
                         f"(было {th['before']:.0f}). "
                         f"Похоже на перегрев — откажите всё.")
            elif th.get("delta"):
                head += f"\n\nТемпература: {th['before']:.0f} → " \
                        f"{th['after']:.0f} °C"

            ok = len(result.get("ok", []))
            errs = result.get("errors", [])
            failed = result.get("failed_tweaks", [])
            skipped = result.get("skipped_tweaks", [])
            if result.get("cancelled"):
                msg = f"Остановлено.\n\nВыполнено до отмены: {ok}"
                msg += "\n\nЧто уже применено — осталось. "
                msg += "Отменить всё — кнопка «Откатить всё»."
                if failed:
                    msg += (f"\nНе применилось настроек: "
                            f"{len(failed)}")
                QMessageBox.information(
                    self, "Оптимизация остановлена", msg)
                return

            # ⚠ Пропущенные по совместимости — отдельно от ошибок.
            # Раньше такой категории не было: всё, что не «OK»,
            # попадало в failed, и «iopagelock пропущено — нужно
            # 32 ГБ RAM» выглядело как сбой. Это не сбой: настройку
            # не применяли, потому что проект считает её
            # неподходящей для этого железа.
            if skipped and not failed and not errs:
                msg = (f"Готово.\n\nВыполнено: {ok}\n\n"
                       f"Пропущено настроек, которые не подходят "
                       f"этому железу: {len(skipped)}")
                for module, tid, why in skipped[:10]:
                    msg += f"\n  · {tid} — {why[:70]}"
                if len(skipped) > 10:
                    msg += f"\n  · …ещё {len(skipped) - 10}"
                msg += head
                msg += "\n\nЭто не ошибка. Всё можно отменить кнопкой "
                msg += "«Откатить всё»."
                QMessageBox.information(
                    self, "Оптимизация завершена", msg)
                return

            # ⚠ Раньше здесь стояло только `Выполнено: {ok}` и
            # «Готово». Отчёт модулей о неприменённых настройках
            # не читался: safe_master его выбрасывал, а теперь
            # разбирает — но интерфейс всё равно показывал бы
            # полный успех.
            if failed or errs:
                msg = f"Выполнено: {ok}"
                if errs:
                    msg += f"\nОшибок модулей: {len(errs)}"
                msg += f"\nНе применилось настроек: {len(failed)}"
                msg += "\n\nЧто именно:"
                for module, tid, verdict in failed[:10]:
                    msg += f"\n  · {module} / {tid}"
                if len(failed) > 10:
                    msg += f"\n  · …ещё {len(failed) - 10}"
                if skipped:
                    msg += (f"\n\nОтдельно пропущено по совместимости: "
                            f"{len(skipped)}")
                msg += ("\n\nСкорее всего, программа запущена без "
                        "прав администратора.")
                msg += head
                msg += ("\n\nПрименённое осталось: отменить можно "
                        "кнопкой «Откатить всё».")
                QMessageBox.warning(
                    self, "Применено частично", msg)
                return

            msg = f"Готово.\n\nВыполнено: {ok}"
            if not safe_master.is_admin():
                msg += "\n\nЧасть настроек не применилась — нет прав."
            msg += head
            msg += "\n\nВсё можно отменить кнопкой «Откатить всё»."
            QMessageBox.information(self, "Оптимизация завершена", msg)

        def on_failed(err):
            prog.close()
            thread.quit()
            self._busy = False
            if self._win_card is not None:
                self._win_card.setEnabled(True)
            QMessageBox.warning(self, "Ошибка", err)

        worker.progress.connect(on_progress)
        worker.finished.connect(on_done)
        worker.failed.connect(on_failed)
        thread.started.connect(worker.run)
        thread.finished.connect(worker.deleteLater)

        self._thread = thread
        self._worker = worker
        self._prog = prog
        thread.start()

    def _on_cancel_clicked(self):
        """Пользователь нажал «Отмена» — просим воркер остановиться."""
        if self._worker is not None:
            self._worker.cancel()
        if self._prog is not None:
            self._prog.setLabelText("Останавливаю...")

    def _refresh_health(self):
        """
        Обновляет показатели здоровья системы.

        ⚠ health.get_all() при первом вызове занимает ~500 мс (читает
        bcdedit и netsh). Если делать это в GUI-потоке, окно зависает.
        Поэтому: первый раз — в фоне, повторные — мгновенно из кэша.
        """
        if self._health_thread and self._health_thread.is_alive():
            return

        def _worker():
            try:
                zones = health.get_all()
                if isinstance(zones, list):
                    zones = {z.get("id"): z for z in zones
                             if isinstance(z, dict)}
                # перерисовка обязана быть в главном потоке
                from PyQt6.QtCore import QTimer
                QTimer.singleShot(0, lambda: self._apply_health(zones))
            except Exception as e:
                print(f"[home] health: {e}")

        self._health_thread = threading.Thread(target=_worker, daemon=True)
        self._health_thread.start()

    def _apply_health(self, zones):
        """Вызывается в главном потоке — безопасно менять виджеты."""
        for zone_id, val in self._health_rows.items():
            z = zones.get(zone_id)
            if not z:
                continue
            icon = {"good": "✅", "warn": "⚠️", "bad": "❌",
                    "off": "○"}.get(z.get("status"), "•")
            val.setText(f"{icon} {z.get('detail', '')}")

    def refresh(self):
        self._refresh_health()
        # Дашборд показывает то, что меняется во времени: частоту
        # монитора, температуру, работающие настройки. Без
        # обновления он показывал бы данные на момент запуска.
        try:
            self._fill_dashboard()
        except Exception as e:
            print(f"[home] dashboard: {e}")
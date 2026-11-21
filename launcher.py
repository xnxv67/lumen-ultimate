"""
launcher.py — точка входа Lumen.
Проверка elevation + onboarding + bypass guard + Discord RPC.
"""

import sys


def fix_temp_dir():
    """
    Чинит TEMP/TMP перед запуском.

    ⚠ Зачем: если переменные окружения указывают в папку, куда нет
    прав (например, временная папка чужой сессии), PyInstaller не может
    создать свою _MEI-папку и падает с «Could not create temporary
    directory». Лечится просто: ставим TEMP/TMP в папку рядом с exe.

    Возвращает True если пришлось что-то менять.
    """
    import os
    import tempfile

    # Проверяем, что текущий TEMP пригоден для записи
    def _usable(path: str) -> bool:
        if not path:
            return False
        try:
            os.makedirs(path, exist_ok=True)
            probe = os.path.join(path, "_lumen_write_test")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
            return True
        except (OSError, PermissionError):
            return False

    candidates = []
    # 1. системная папка пользователя
    try:
        candidates.append(tempfile.gettempdir())
    except Exception:
        pass
    # 2. папка рядом с exe — гарантированно наша
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
    else:
        exe_dir = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(exe_dir, "tmp"))
    # 3. %LOCALAPPDATA%\Temp — стандартный путь Windows
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(os.path.join(local, "Temp"))

    changed = False
    for path in candidates:
        if not path:
            continue
        if not _usable(os.environ.get("TEMP", "")) or \
                not _usable(os.environ.get("TMP", "")):
            os.makedirs(path, exist_ok=True)
            if _usable(path):
                os.environ["TEMP"] = path
                os.environ["TMP"] = path
                tempfile.tempdir = path
                print(f"[launcher] TEMP -> {path}")
                changed = True
                break
    return changed


def is_admin() -> bool:
    """
    True если процесс реально elevated.
    НЕ используем IsUserAnAdmin — он врёт при UAC-фильтрации токена.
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


if not is_admin() and "--no-admin" not in sys.argv and "--force-no-admin" not in sys.argv:
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            0,
            "Lumen Ultimate требует прав администратора.\n\n"
            "Часть твиков (реестр HKLM, bcdedit, powercfg, netsh) не применится.\n\n"
            "Закройте и запустите от имени администратора:\n"
            "Правый клик по Lumen.exe → Запуск от имени администратора",
            "Lumen Ultimate - Требуются права администратора",
            0x10,
        )
    except Exception:
        pass
    print("=" * 60)
    print("Lumen работает БЕЗ прав администратора")
    print()
    print("Часть твиков НЕ применится:")
    print("  - bcdedit (Hyper-V, Timer, Boot timeout)")
    print("  - netsh (сеть, IPv6, Teredo)")
    print("  - powercfg (план питания, гибернация)")
    print("  - HKLM реестр")
    print()
    print("Рекомендуется запуск от имени администратора.")
    print("=" * 60)
    print()


import signal

# TEMP/TMP надо чинить ДО импорта PyQt6 и PyInstaller-рантайма:
# если папка недоступна, приложение падает ещё на старте.
fix_temp_dir()

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtCore import QTimer, Qt, QThread, pyqtSignal

from core import config, backup_manager, state_snapshot
from core import logger
from ui.main_window import MainWindow


def fix_hotkey():
    settings = config.load_settings()
    hk = settings.get("hotkey", "ctrl+alt+l")
    bad_chars = ["`", "'", '"', "ё"]
    if any(c in hk for c in bad_chars) or hk == "":
        settings["hotkey"] = "ctrl+alt+l"
        config.save_settings(settings)
        return "ctrl+alt+l"
    return hk


def _bypass_check_removed():
    """
    ⚠ УДАЛЕНО ПО ПРОСЬБЕ: проверка обхода блокировок при запуске.

    Что было: `check_bypass_guard()` и `_build_bypass_dialog()`.
    При каждом старте Lumen проверял, не выключил ли кто-то ECN,
    IPv6, TCP timestamps или autotuning, и если да — показывал
    окно «Обход блокировок сломан» со списком и кнопкой
    «Починить».

    Почему убрано. Твики ECN/IPv6/timestamps живут в ручном
    списке и включаются осознанно. Если человек их включил —
    он знает, зачем. А окно вылезало само, при каждом запуске, и
    предлагало снести его настройку без спроса, что именно
    этому человеку нужно.

    Плюс кнопка «Починить» молча возвращала DNS всех адаптеров
    на автоматический и меняла 6 глобальных параметров TCP —
    об этом было сказано в окне, но не в самом действии.

    Сами твики остались: IPv6, ECN, Teredo, timestamps, RSC, RSS,
    QoS, Anti-BufferBloat, форс-DNS, MPO — всё это по-прежнему
    доступно вручную в «Опасных настройках». Обход блокировок
    (Goodbye DPI, Zapret) мы не трогаем, он работает сам по себе.

    Молчаливый починки внутри «Применить всё» и «Откатить всё»
    (master.py) остались: они ничего не показывают и не мешают
    ручному выбору — просто приводят сеть к значениям Windows.
    """
    pass


def _remember_chosen_profile(profile_id: str, log):
    """
    Только запоминает выбор профиля. НИЧЕГО не применяет.

    Раньше здесь вызывался profiles.apply_profile(), и визард
    молча применял сотню твиков при первом запуске — система
    могла остаться в нерабочем состоянии. Теперь применение
    возможно только вручную: кнопкой «Применить ВСЁ» или
    отдельным тумблером, с бэкапом и возможностью отката.
    """
    if not profile_id:
        return
    try:
        from core import profiles
        profiles.set_active_profile(profile_id)
        log.info(f"[onboarding] профиль сохранён как активный (не применён): {profile_id}")

        try:
            from core import discord_rpc
            discord_rpc.update_from_profile(profile_id)
        except Exception:
            pass
    except Exception as e:
        log.error(f"[onboarding] remember profile: {e}")


def main():
    config.init()
    fix_hotkey()

    log = logger.init()
    logger.install_excepthook()
    logger.log_system_info()

    # Лицензия проверяется до создания окна: от неё зависит, какие
    # вкладки строить и запускать ли премиум-службы.
    try:
        from core import licensing
        _license_state = licensing.status()
        if _license_state.get("active"):
            log.info(f"[license] ключ принят: {_license_state.get('path')}")
        else:
            log.info(f"[license] демо-режим: {_license_state.get('reason')}")
    except Exception as e:
        log.warning(f"[license] проверка не удалась: {e}")

    # Инициализируем dry-run хук
    try:
        from core import dry_run
        dry_run.install_hook()
    except Exception:
        pass

    if is_admin():
        log.info("РЕЖИМ: администратор")
    else:
        log.warning("РЕЖИМ: ограниченный (НЕТ админ-прав)")
        # При отсутствии прав - всё ещё можно запустить, но твики требуют админ
        # Кнопки применения будут блокироваться в UI; здесь просто логируем

    # ⚠ Дампы при BSOD.
    #
    # Твик «Crash Dump OFF» отключал запись дампов ради
    # экономии места на диске. Экономия — несколько гигабайт,
    # цена — невозможность разобрать краш: пользователь поиграл
    # в PUBG, система упала с KMODE_EXCEPTION_NOT_HANDLED, а на
    # машине не оказалось ни Minidump, ни MEMORY.DMP. Виновник
    # остался неизвестным, потому что следов не было.
    #
    # Поэтому если дампы выключены — включаем их. Молча, один
    # раз, и только если прав хватает.
    if is_admin():
        try:
            from core import disk_tweaks as _dt
            if _dt.ensure_crash_dumps():
                log.info("[dumps] запись дампов при краше включена")
        except Exception as e:
            log.error(f"[dumps] {e}")

    app = QApplication(sys.argv)
    app.setApplicationName("Lumen Ultimate")
    app.setQuitOnLastWindowClosed(False)

    # ⚠ PIN спрашивается до всего остального: до визарда, до
    # создания снимка и до главного окна. Пока код не введён,
    # интерфейс не должен показывать ни профиль, ни твики.
    try:
        from core import pin as _pin
        if _pin.has_pin():
            from ui.pin_dialog import ask_pin
            if not ask_pin():
                log.info("[pin] вход отменён")
                return
            log.info("[pin] вход подтверждён")
    except Exception as e:
        log.error(f"[pin] {e}")
        QMessageBox.critical(
            None, "Lumen — PIN",
            "Не удалось проверить PIN. Приложение не откроется, "
            "чтобы не обходить защиту.\n\n"
            f"{type(e).__name__}: {e}\n\n"
            "Убрать PIN можно, очистив pin_hash в settings.json.")
        return

    # Discord Rich Presence
    try:
        from core import discord_rpc
        discord_rpc.init()
        log.info("[discord] RPC инициализация запущена")
    except Exception as e:
        log.error(f"[discord] init: {e}")

    settings = config.load_settings()

    try:
        if not state_snapshot.has_snapshot():
            state_snapshot.create_snapshot()
            log.info("Создан снимок состояния")
    except Exception as e:
        log.error(f"snapshot: {e}")

    if not backup_manager.has_original():
        # ⚠ «Пропускать вступление» скрывает именно это окно, а не
        # создание точки: без ORIGINAL откат не к чему привязать.
        if not config.get_setting("skip_intro", False):
            QMessageBox.information(
                None, "Lumen — первый запуск",
                "Добро пожаловать!\n\n"
                "Сейчас создам ОРИГИНАЛЬНУЮ точку восстановления."
            )
        try:
            backup_manager.create_original()
            log.info("Создан ОРИГИНАЛ")
        except Exception as e:
            log.error(f"create_original: {e}")

    refs = {"window": None, "onboarding": None, "main_opened": False}

    def start_ultimate_services(log):
        """Фоновые потили Ultimate: бустер, монитор игр, планировщик."""

        # Полная проверка железа идёт в фоне: она занимает ~1.2 секунды
        # из-за WMI. Сначала рисуем интерфейс по быстрым данным (27 мс),
        # потом уточняем. Иначе окно зависало бы на старте.
        def _hw_done():
            try:
                from core import verify
                cur = refs["window"].tabs.currentWidget() if refs["window"] else None
                for tab in (refs["window"].tabs.widget(i)
                            for i in range(refs["window"].tabs.count())
                            if refs["window"]):
                    if hasattr(tab, "refresh"):
                        try:
                            tab.refresh()
                        except Exception:
                            pass
                log.info("[ultimate] проверка железа завершена")
            except Exception as e:
                log.error(f"hw done: {e}")

        try:
            from core import verify
            verify.verify_hardware_full(on_done=_hw_done)
        except Exception as e:
            log.error(f"hw start: {e}")

        # ⚠ Премиум-службы — только с действующим ключом. Без него
        # Ultimate работает как Free: бустер, монитор игр и
        # планировщик не должны крутиться в фоне в демо-режиме.
        from core import licensing
        if not licensing.is_activated():
            log.info("[license] премиум-службы не запускаются: нет ключа")
            return

        try:
            from core import game_booster_ultimate as booster
            res = booster.check_stale_on_startup()
            if res.get("ok"):
                log.info(f"[ultimate] {res['msg']}")
        except Exception as e:
            log.error(f"[ultimate] booster recovery: {e}")

        try:
            from core import game_profiles as gp
            if gp.restart_monitor_on_startup():
                log.info("[ultimate] монитор игр запущен")
        except Exception as e:
            log.error(f"[ultimate] game profiles: {e}")

        try:
            from core import scheduler as sched
            if sched.start_on_boot():
                log.info("[ultimate] планировщик запущен")
        except Exception as e:
            log.error(f"[ultimate] scheduler: {e}")

    def _start_update_check(window, log):
        """
        Фоновая проверка обновлений при запуске.

        ⚠ В отдельном потоке: urllib с таймаутом 8 секунд в
        UI-потоке замораживал бы окно на старте. Результат
        возвращается сигналом, а не прямым вызовом QMessageBox
        из рабочего потока.
        """
        class _Checker(QThread):
            found = pyqtSignal(object)

            def run(self):
                try:
                    from core import updater
                    result = updater.check()
                except Exception as e:
                    result = {"ok": False,
                              "reason": f"{type(e).__name__}: {e}"}
                self.found.emit(result)

        checker = _Checker()

        def done(result):
            try:
                if result.get("ok") and result.get("update"):
                    log.info(f"[update] доступна {result.get('latest')}")
                    QMessageBox.information(
                        window, "Доступно обновление",
                        f"Установлена {result.get('current')}, на "
                        f"GitHub — {result.get('latest')}.\n\n"
                        f"Обновить можно в «Настройки программы» → "
                        f"«Проверить сейчас».")
                elif result.get("ok"):
                    log.info("[update] версия свежая")
                else:
                    log.info("[update] проверка не удалась: "
                             + str(result.get("reason", "")))
            except Exception as e:
                log.error(f"[update] ui: {e}")

        checker.found.connect(done)
        checker.finished.connect(checker.deleteLater)
        window._update_checker = checker   # держим ссылку
        checker.start()

    def open_main():
        # Визард шлёт два сигнала (profile_chosen и finished), поэтому
        # open_main вызывался дважды — открывалось второе окно поверх
        # первого, а потом ещё и Discord запускался повторно.
        if refs.get("main_opened"):
            return
        refs["main_opened"] = True
        try:
            log.info("Открываю главное окно...")
            window = MainWindow()
            window.show()

            # ⚠ Раньше было только show(). Окно создавалось, процесс
            # жил, лог писал «окно открыто» — но пользователь ничего
            # не видел: окно оставалось за другими или на фоне.
            # Добавил явный показ, подъём на передний план и
            # активацию, плюс нормализацию состояния окна.
            window.setWindowState(
                window.windowState() & ~window.windowState().WindowMinimized
            )
            window.raise_()
            window.activateWindow()
            window.setFocus()

            refs["window"] = window
            log.info("Главное окно открыто")

            QTimer.singleShot(300, lambda: start_ultimate_services(log))
            # ⚠ Убрано: проверка обхода блокировок при запуске.
            # Она показывала окно само, без спроса, и предлагала
            # вернуть ECN/IPv6/timestamps/autotuning к дефолту.
            # Твики остались доступны вручную — см.
            # _bypass_check_removed().

            try:
                from core import discord_rpc
                discord_rpc.update()
            except Exception:
                pass

            if config.get_setting("auto_update", True):
                _start_update_check(window, log)
        except Exception as e:
            log.error(f"open_main: {e}")
            import traceback
            traceback.print_exc()
            refs["main_opened"] = False   # разрешаем повторную попытку

    def show_onboarding():
        try:
            from ui.onboarding import Onboarding, needs_onboarding

            if not needs_onboarding():
                log.info("[onboarding] уже пройден, пропускаю")
                QTimer.singleShot(100, open_main)
                return

            log.info("[onboarding] показываю визард")
            wizard = Onboarding()
            refs["onboarding"] = wizard

            wizard.finished.connect(
                lambda res: QTimer.singleShot(100, open_main)
            )

            # ⚠ Раньше визард стартовал скрытым: окно создавалось,
            # но IsWindowVisible возвращал False, и пользователь видел
            # ни визард, ни главное окно — процесс жил, а интерфейса
            # не было. Причина в том, что exec() запускается из
            # QTimer.singleShot, то есть вне основного цикла событий
            # главного окна.
            wizard.show()
            wizard.raise_()
            wizard.activateWindow()
            wizard.exec()
        except Exception as e:
            log.error(f"onboarding: {e}")
            import traceback
            traceback.print_exc()
            QTimer.singleShot(100, open_main)

    QTimer.singleShot(150, show_onboarding)

    def on_quit():
        try:
            from core import discord_rpc
            discord_rpc.close()
        except Exception:
            pass

    app.aboutToQuit.connect(on_quit)

    signal.signal(signal.SIGINT, lambda *_: app.quit())

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
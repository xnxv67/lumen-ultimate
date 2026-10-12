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


if not is_admin() and "--no-admin" not in sys.argv:
    print("=" * 60)
    print("Lumen работает БЕЗ прав администратора")
    print()
    print("Часть твиков НЕ применится:")
    print("  - bcdedit (Hyper-V, Timer, Boot timeout)")
    print("  - netsh (сеть, IPv6, Teredo)")
    print("  - powercfg (план питания, гибернация)")
    print("  - HKLM реестр")
    print()
    print("Для полной работы запусти от админа:")
    print("  Win+X -> Терминал (Администратор)")
    print("  cd C:\\Users\\Вад\\Desktop")
    print("  python launcher.py")
    print("=" * 60)
    print()


import signal

# TEMP/TMP надо чинить ДО импорта PyQt6 и PyInstaller-рантайма:
# если папка недоступна, приложение падает ещё на старте.
fix_temp_dir()

from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtCore import QTimer, Qt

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


def _build_bypass_dialog(parent, text: str) -> QMessageBox:
    msg = QMessageBox(parent)
    msg.setWindowTitle("Обход блокировок сломан")
    msg.setIcon(QMessageBox.Icon.Warning)
    msg.setTextFormat(Qt.TextFormat.PlainText)

    body = (
        "Найдены твики, которые мешают обходу блокировок\n"
        "(Zapret / Goodbye DPI / VPN).\n\n"
        "Симптомы:\n"
        "  - медленный YouTube\n"
        "  - долгий коннект в Discord-чаты\n"
        "  - обрывы VPN, часть сайтов не открывается\n\n"
        + text + "\n\n"
        # ⚠ Раньше здесь было только «Починить сейчас?». Человек
        # не знал, что кнопка вернёт DNS на автоматический и
        # поменяет 6 глобальных параметров TCP — а если у него
        # был свой DNS или свои настройки сети, они пропадали.
        "Починить сейчас вернёт к значениям Windows:\n"
        "  • DNS всех адаптеров — на автоматический (DHCP)\n"
        "  • TCP: autotuning, ECN, timestamps, RSS, chimney, Teredo\n"
        "  • привязка IPv6 на всех адаптерах\n\n"
        "Если у тебя был свой DNS или свои настройки сети —\n"
        "после починки их придётся выставить заново.\n\n"
        "Починить сейчас?"
    )
    msg.setText(body)
    msg.setStandardButtons(
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    )
    msg.setDefaultButton(QMessageBox.StandardButton.Yes)
    return msg


def check_bypass_guard(log, parent=None):
    try:
        from core import bypass_guard
        if not bypass_guard.has_conflicts():
            log.info("[bypass] конфликтов нет")
            return

        log.warning("[bypass] найдены конфликты с обходом блокировок")
        text = bypass_guard.get_status_text()
        msg = _build_bypass_dialog(parent, text)
        reply = msg.exec()

        if reply == QMessageBox.StandardButton.Yes:
            fixed = bypass_guard.restore_all()
            log.info(f"[bypass] починено: {fixed}")
            QMessageBox.information(
                parent, "Готово",
                f"Починено пунктов: {len(fixed)}\n\n"
                "Перезапусти браузер и Discord — обход заработает корректно."
            )
    except Exception as e:
        log.error(f"bypass check: {e}", e)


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
        log.error(f"[onboarding] remember profile: {e}", e)


def main():
    config.init()
    fix_hotkey()

    log = logger.init()
    logger.install_excepthook()
    logger.log_system_info()

    if is_admin():
        log.info("РЕЖИМ: администратор")
    else:
        log.warning("РЕЖИМ: ограниченный (НЕТ админ-прав)")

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
            log.error(f"[dumps] {e}", e)

    app = QApplication(sys.argv)
    app.setApplicationName("Lumen Ultimate")
    app.setQuitOnLastWindowClosed(False)

    # Discord Rich Presence
    try:
        from core import discord_rpc
        discord_rpc.init()
        log.info("[discord] RPC инициализация запущена")
    except Exception as e:
        log.error(f"[discord] init: {e}", e)

    settings = config.load_settings()

    try:
        if not state_snapshot.has_snapshot():
            state_snapshot.create_snapshot()
            log.info("Создан снимок состояния")
    except Exception as e:
        log.error(f"snapshot: {e}", e)

    if not backup_manager.has_original():
        QMessageBox.information(
            None, "Lumen — первый запуск",
            "Добро пожаловать!\n\n"
            "Сейчас создам ОРИГИНАЛЬНУЮ точку восстановления."
        )
        try:
            backup_manager.create_original()
            log.info("Создан ОРИГИНАЛ")
        except Exception as e:
            log.error(f"create_original: {e}", e)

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
                log.error(f"hw done: {e}", e)

        try:
            from core import verify
            verify.verify_hardware_full(on_done=_hw_done)
        except Exception as e:
            log.error(f"hw start: {e}", e)
        try:
            from core import game_booster_ultimate as booster
            res = booster.check_stale_on_startup()
            if res.get("ok"):
                log.info(f"[ultimate] {res['msg']}")
        except Exception as e:
            log.error(f"[ultimate] booster recovery: {e}", e)

        try:
            from core import game_profiles as gp
            if gp.restart_monitor_on_startup():
                log.info("[ultimate] монитор игр запущен")
        except Exception as e:
            log.error(f"[ultimate] game profiles: {e}", e)

        try:
            from core import scheduler as sched
            if sched.start_on_boot():
                log.info("[ultimate] планировщик запущен")
        except Exception as e:
            log.error(f"[ultimate] scheduler: {e}", e)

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
            QTimer.singleShot(
                600,
                lambda: check_bypass_guard(log, parent=window)
            )

            try:
                from core import discord_rpc
                discord_rpc.update()
            except Exception:
                pass
        except Exception as e:
            log.error(f"open_main: {e}", e)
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
            log.error(f"onboarding: {e}", e)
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
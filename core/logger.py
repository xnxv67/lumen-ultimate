"""
core/logger.py
Логирование в файл + перехват ошибок.
"""

import sys
import logging
import traceback
from pathlib import Path
from datetime import datetime, timedelta

from . import config


LOGS_DIR = config.DATA_DIR / "logs"
MAX_DAYS = 7


_logger = None


def _cleanup_old_logs():
    if not LOGS_DIR.exists():
        return
    try:
        cutoff = datetime.now() - timedelta(days=MAX_DAYS)
        for f in LOGS_DIR.glob("lumen_ultimate_*.log"):
            try:
                name = f.stem
                date_str = name.replace("lumen_ultimate_", "")
                log_date = datetime.strptime(date_str, "%Y-%m-%d")
                if log_date < cutoff:
                    f.unlink()
            except Exception:
                continue
    except Exception:
        pass


def init() -> logging.Logger:
    global _logger

    if _logger is not None:
        return _logger

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    _cleanup_old_logs()

    date_str = datetime.now().strftime("%Y-%m-%d")
    log_file = LOGS_DIR / f"lumen_ultimate_{date_str}.log"

    logger = logging.getLogger("lumen_ultimate")
    logger.setLevel(logging.DEBUG)

    for h in list(logger.handlers):
        logger.removeHandler(h)

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S"
    )

    # Файловый хендлер — ВСЕГДА
    try:
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except Exception as e:
        print(f"[logger] file handler: {e}")

    # Консольный хендлер ТОЛЬКО в режиме разработки (не в .exe)
    if not getattr(sys, "frozen", False):
        try:
            ch = logging.StreamHandler(sys.stdout)
            ch.setLevel(logging.INFO)
            ch.setFormatter(fmt)
            logger.addHandler(ch)
        except Exception:
            pass

    _logger = logger
    logger.info("=" * 60)
    logger.info("Lumen ULTIMATE запущен")
    logger.info(f"Лог: {log_file}")

    return logger


def get_logger() -> logging.Logger:
    if _logger is None:
        return init()
    return _logger


def save_crash_report(exc_type, exc_value, exc_tb):
    """
    Сохранить отдельный файл с падением, если человек включил
    подробные отчёты.

    ⚠ Это именно файл на диске, а не отправка. Называть его
    «телеметрией» нельзя: никуда он не уходит, пока человек сам
    не приложит его к сообщению.
    """
    try:
        if not bool(config.get_setting("send_errors", False)):
            return None
    except Exception:
        return None

    try:
        import platform
        folder = LOGS_DIR / "errors"
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        path = folder / f"error_{stamp}.txt"

        lines = [
            "Lumen Ultimate — отчёт о сбое",
            f"Дата: {datetime.now().isoformat(timespec='seconds')}",
            f"Python: {platform.python_version()}",
            f"Система: {platform.platform()}",
            "",
            "=" * 60,
        ]
        lines += [line.rstrip() for line in traceback.format_exception(
            exc_type, exc_value, exc_tb)]
        path.write_text("\n".join(lines), encoding="utf-8")
        return path
    except Exception as e:
        print(f"[logger] crash report: {e}")
        return None


def install_excepthook():
    def _hook(exc_type, exc_value, exc_tb):
        logger = get_logger()
        logger.error("=" * 60)
        logger.error("НЕОБРАБОТАННОЕ ИСКЛЮЧЕНИЕ")
        logger.error("=" * 60)
        for line in traceback.format_exception(exc_type, exc_value, exc_tb):
            logger.error(line.rstrip())
        report = save_crash_report(exc_type, exc_value, exc_tb)
        if report is not None:
            logger.error(f"Отчёт сохранён: {report}")
        logger.error("=" * 60)

    sys.excepthook = _hook


def log_info(message: str):
    get_logger().info(message)


def log_debug(message: str):
    get_logger().debug(message)


def log_warning(message: str):
    get_logger().warning(message)


def log_error(message: str, exc: Exception = None):
    logger = get_logger()
    logger.error(message)
    if exc is not None:
        logger.error(traceback.format_exc())


def log_system_info():
    logger = get_logger()
    try:
        import platform
        logger.info(f"Windows: {platform.system()} {platform.release()} ({platform.version()})")
        logger.info(f"Python: {platform.python_version()}")

        try:
            import psutil
            logger.info(f"CPU: {psutil.cpu_count(logical=False)} ядер / {psutil.cpu_count(logical=True)} потоков")
            logger.info(f"RAM: {round(psutil.virtual_memory().total / (1024**3), 1)} ГБ")
        except Exception:
            pass

        try:
            from core import config as cfg
            settings = cfg.load_settings()
            logger.info(f"Тема: {settings.get('theme', 'dark')}")
            logger.info(f"Компактный: {settings.get('compact_mode', True)}")
        except Exception:
            pass
    except Exception as e:
        logger.error(f"system_info: {e}")


def open_logs_folder():
    try:
        import subprocess
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(f'explorer "{LOGS_DIR}"')
    except Exception as e:
        print(f"[logger] open folder: {e}")


def get_current_log_path() -> Path:
    date_str = datetime.now().strftime("%Y-%m-%d")
    return LOGS_DIR / f"lumen_ultimate_{date_str}.log"
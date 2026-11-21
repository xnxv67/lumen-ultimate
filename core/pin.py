"""
core/pin.py
PIN при запуске.

⚠ Здесь хранится не PIN, а его хеш. Соль случайная на каждый PIN,
поэтому одинаковые коды у разных людей дают разные записи.

Чего этот PIN не делает: он не шифрует данные и не защищает от
человека с доступом к файлам. Он закрывает окно от случайного
запуска. Про это сказано и в интерфейсе.

Забытый PIN убирается правкой `pin_hash` в settings.json — иначе
приложение осталось бы заблокированным навсегда при потере кода.
"""

import base64
import hashlib
import hmac
import os

from . import config


ITERATIONS = 120_000
PREFIX = "pbkdf2_sha256"


def _encode(pin: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), salt, ITERATIONS)
    return "$".join((
        PREFIX,
        str(ITERATIONS),
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    ))


def _decode(stored: str):
    parts = (stored or "").split("$")
    if len(parts) != 4 or parts[0] != PREFIX:
        return None
    try:
        return int(parts[1]), base64.b64decode(parts[2]), \
            base64.b64decode(parts[3])
    except (ValueError, TypeError):
        return None


def has_pin() -> bool:
    return bool(str(config.get_setting("pin_hash", "") or "").strip())


def set_pin(pin: str):
    config.set_setting("pin_hash", _encode(pin))


def clear_pin():
    config.set_setting("pin_hash", "")


def verify(pin: str) -> bool:
    """
    Проверить PIN.

    Возвращает False и на неверный код, и на испорченную запись.
    Пустой `pin_hash` означает «PIN не задан» — тогда проверять
    нечего, и вызывающий не должен показывать окно.
    """
    stored = str(config.get_setting("pin_hash", "") or "")
    parsed = _decode(stored)
    if parsed is None:
        return False
    iterations, salt, expected = parsed
    digest = hashlib.pbkdf2_hmac(
        "sha256", str(pin).encode("utf-8"), salt, iterations)
    return hmac.compare_digest(digest, expected)

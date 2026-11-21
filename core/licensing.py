"""
core/licensing.py
Офлайн-проверка лицензии Lumen Ultimate.

Формат ключа:
    LUMEN-<uuid4>-<подпись>

Подпись — первые 8 hex-символов HMAC-SHA256 от UUID. Без секрета
подделать ключ нельзя, а проверка не требует интернета и базы
выданных ключей внутри exe.

Файл лицензии: license.key рядом с LumenUltimate.exe (или путь в
переменной окружения LUMEN_LICENSE_FILE). В файле может быть
несколько строк — берётся первая непустая.

⚠ Это простая офлайн-схема, а не DRM. Она защищает от случайной
подмены ключа, но не от целенаправленного реверса exe. Для
коммерческой защиты следующего уровня нужна асимметричная подпись
(приватный ключ только у продавца) и сервер активации.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import sys
import uuid
from pathlib import Path

LICENSE_FILENAME = "license.key"

# Секрет подписи. Должен совпадать с тем, что использует
# generate_key.py. Менять только вместе с генератором и уже
# выданными ключами.
_SECRET = b"LumenUltimate-Offline-License-2026-4f9c2d7a1b8e5306"

_KEY_RE = re.compile(
    r"^LUMEN-"
    r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"
    r"-([0-9a-f]{8})$",
    re.IGNORECASE,
)


def app_dir() -> Path:
    """Папка, где лежит exe (или корень проекта при запуске из исходников)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def license_hint() -> str:
    """Путь, который видит пользователь в инструкции."""
    return str(app_dir() / LICENSE_FILENAME)


def save_hint() -> str:
    """Куда программа попробует сохранить ключ, выбранный вручную."""
    env = os.environ.get("LUMEN_LICENSE_FILE")
    if env:
        return env
    return str(app_dir() / LICENSE_FILENAME)


def _candidate_files() -> list[Path]:
    """Где искать license.key. Порядок важен: первое найденное побеждает."""
    files: list[Path] = []

    env = os.environ.get("LUMEN_LICENSE_FILE")
    if env:
        files.append(Path(env).expanduser())

    files.append(app_dir() / LICENSE_FILENAME)
    files.append(Path.cwd() / LICENSE_FILENAME)

    appdata = os.environ.get("APPDATA")
    if appdata:
        files.append(Path(appdata) / "Lumen" / LICENSE_FILENAME)

    # убираем дубли, сохраняя порядок
    unique: list[Path] = []
    seen: set[str] = set()
    for p in files:
        key = str(p).lower()
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def _first_line(text: str) -> str:
    for line in text.splitlines():
        line = line.strip().strip("\"'")
        if line:
            return line
    return ""


def _sign(uuid_part: str) -> str:
    digest = hmac.new(
        _SECRET, uuid_part.upper().encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return digest[:8].upper()


def make_key() -> str:
    """Сгенерировать новый подписанный ключ. Используется generate_key.py."""
    uuid_part = str(uuid.uuid4())
    return f"LUMEN-{uuid_part}-{_sign(uuid_part)}"


def mask_key(key: str) -> str:
    """Короткое представление ключа для лога: не пишем ключ целиком."""
    key = _first_line(key)
    if len(key) <= 8:
        return "***"
    return "…" + key[-4:]


def validate_key(text: str) -> tuple[bool, str]:
    """Проверить формат и подпись ключа."""
    key = _first_line(text)
    if not key:
        return False, "Файл ключа пуст."

    match = _KEY_RE.match(key)
    if not match:
        return False, (
            "Неверный формат ключа. Ожидается строка вида "
            "LUMEN-xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx-XXXXXXXX."
        )

    uuid_part, signature = match.group(1), match.group(2)
    if not hmac.compare_digest(signature.upper(), _sign(uuid_part)):
        return False, "Подпись ключа не совпадает. Ключ повреждён или подделан."

    return True, "Ключ действителен."


def status() -> dict:
    """Найти и проверить лицензию. Никогда не бросает исключение."""
    for path in _candidate_files():
        try:
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as e:
            return {
                "active": False,
                "path": str(path),
                "reason": f"Не удалось прочитать файл ключа: {e}",
            }

        ok, reason = validate_key(text)
        return {
            "active": ok,
            "path": str(path),
            "reason": reason,
        }

    return {
        "active": False,
        "path": None,
        "reason": (
            "Файл license.key не найден. Положите его рядом с "
            "LumenUltimate.exe и перезапустите программу."
        ),
    }


def is_activated() -> bool:
    """True, если найден и проверен действующий ключ."""
    return bool(status().get("active"))


def premium_enabled(feature: str = "") -> bool:
    """Совместимый по смыслу помощник: премиум включён только с ключом."""
    return is_activated()


def save_key(text: str) -> Path:
    """
    Сохранить ключ в первое доступное место.

    Сначала пробуем папку программы (как просит инструкция), затем
    %APPDATA%\\Lumen. Если папка exe защищена от записи, ключ всё
    равно будет найден при следующем запуске.
    """
    ok, reason = validate_key(text)
    if not ok:
        raise ValueError(reason)

    key = _first_line(text)
    targets: list[Path] = []

    env = os.environ.get("LUMEN_LICENSE_FILE")
    if env:
        targets.append(Path(env).expanduser())
    targets.append(app_dir() / LICENSE_FILENAME)

    appdata = os.environ.get("APPDATA")
    if appdata:
        targets.append(Path(appdata) / "Lumen" / LICENSE_FILENAME)

    last_error: OSError | None = None
    for target in targets:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(key + "\n", encoding="utf-8")
            return target
        except OSError as e:
            last_error = e

    raise OSError(
        "Не удалось сохранить ключ. Положите license.key рядом с "
        f"LumenUltimate.exe вручную.\n\n{last_error}"
    )

"""
core/updater.py
Проверка обновлений Lumen на GitHub.

⚠ Что здесь есть и чего нет:

  • `check()` только читает последний релиз через GitHub API и
    сравнивает номера версий. Ничего не скачивает.
  • `run_update()` запускает уже существующий `update.ps1`. Он
    закрывает Lumen, скачивает `Lumen.exe` и открывает заново.
  • Если файла `update.ps1` нет (например, исходники без сборки),
    возвращается причина, а не «обновление начато».

Сетевые ошибки не считаются обновлением: `ok=False` и текст
причины. Иначе недоступный GitHub выглядел бы как «всё свежее».
"""

import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from . import config, version


REPO = "xnxv67/lumen"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
TIMEOUT = 8


def _parts(text: str) -> tuple:
    """
    'v1.2.3' -> (1, 2, 3). Всё, что не число, отбрасывается.

    ⚠ Сравнение строками поставило бы 1.10.0 ниже 1.9.0. Здесь
    каждая часть — целое, а недостающие считаются нулями.
    """
    nums = re.findall(r"\d+", str(text or ""))
    return tuple(int(n) for n in nums[:4])


def _is_newer(latest: str, current: str) -> bool:
    a, b = _parts(latest), _parts(current)
    width = max(len(a), len(b))
    a += (0,) * (width - len(a))
    b += (0,) * (width - len(b))
    return a > b


def current_version() -> str:
    return str(getattr(version, "__version__", "0.0.0"))


def check() -> dict:
    """
    Есть ли версия новее установленной.

    Возвращает:
        {"ok": True, "update": bool, "current": ..., "latest": ...,
         "url": ...}
        {"ok": False, "reason": "..."}
    """
    current = current_version()
    request = urllib.request.Request(
        API, headers={
            "User-Agent": "Lumen-Updater",
            "Accept": "application/vnd.github+json",
        })
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"ok": False,
                "reason": f"GitHub ответил кодом {e.code}"}
    except urllib.error.URLError as e:
        return {"ok": False,
                "reason": f"Нет связи с GitHub: {e.reason}"}
    except (ValueError, OSError) as e:
        return {"ok": False, "reason": f"{type(e).__name__}: {e}"}

    tag = str(payload.get("tag_name") or "").strip() if isinstance(
        payload, dict) else ""
    if not tag:
        return {"ok": False, "reason": "В ответе нет tag_name"}

    return {
        "ok": True,
        "update": _is_newer(tag, current),
        "current": current,
        "latest": tag.lstrip("vV"),
        "url": payload.get("html_url") or "",
    }


def update_script() -> Path | None:
    """
    Где лежит update.ps1.

    Ищем рядом с exe (в собранной версии) и в корне проекта (в
    исходниках). Возвращаем первый существующий файл.
    """
    roots = []
    if getattr(sys, "frozen", False):
        roots.append(Path(sys.executable).resolve().parent)
    roots.append(config.BASE_DIR)
    for root in roots:
        candidate = Path(root) / "update.ps1"
        if candidate.is_file():
            return candidate
    return None


def run_update() -> dict:
    """Запустить update.ps1 отдельным процессом. Не ждёт его."""
    script = update_script()
    if script is None:
        return {"ok": False,
                "reason": "update.ps1 не найден рядом с программой. "
                          "Обнови вручную из GitHub."}

    flags = 0
    if sys.platform == "win32":
        # DETACHED_PROCESS: updater должен пережить закрытие Lumen,
        # иначе он убьёт сам себя и останется старая версия.
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | \
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)

    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(script)],
            cwd=str(script.parent),
            creationflags=flags,
            close_fds=True,
        )
    except Exception as e:
        return {"ok": False, "reason": f"{type(e).__name__}: {e}"}
    return {"ok": True, "script": str(script)}

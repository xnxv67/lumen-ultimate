"""
core/ps.py
Общий запуск PowerShell с предсказуемым результатом.

⚠ Зачем отдельно от tweak_spec._ps. Менеджерам разделов (пакеты,
устройства, звук, задачи) нужен JSON, который PowerShell печатает
в UTF-8. Если каждый модуль соберёт свою обёртку, рано или поздно
один забудет [Console]::OutputEncoding, и кириллица в названиях
устройств превратится в мусор — при этом код будет считать, что
всё в порядке.
"""

import json
import subprocess

from . import shell


PREFIX = ("$ProgressPreference='SilentlyContinue';"
          "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
          "$ErrorActionPreference='Stop';")


def run(script: str, timeout: int = 90) -> dict:
    """{"ok", "code", "out", "err"} — без исключений наружу."""
    try:
        r = shell.run(
            ["powershell", "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-Command", PREFIX + script],
            capture_output=True, text=True, timeout=timeout)
        return {
            "ok": getattr(r, "returncode", 1) == 0,
            "code": getattr(r, "returncode", 1),
            "out": (getattr(r, "stdout", "") or "").strip(),
            "err": (getattr(r, "stderr", "") or "").strip(),
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "code": -1, "out": "",
                "err": "PowerShell не ответил за отведённое время"}
    except Exception as e:
        return {"ok": False, "code": -1, "out": "",
                "err": f"{type(e).__name__}: {e}"}


def json_out(script: str, timeout: int = 90):
    """
    Выполнить и разобрать JSON. None — если ответ не JSON.

    ⚠ PowerShell печатает один объект как объект, а не массив.
    `ConvertTo-Json` без `-AsArray` на одном элементе даёт словарь.
    Обёртка `@(...)` решает это на стороне PowerShell.
    """
    r = run(script, timeout=timeout)
    if not r["ok"]:
        print(f"[ps] {r['err'][:200]}")
        return None
    text = r["out"].strip()
    if not text:
        return []
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        print(f"[ps] не JSON: {text[:200]}")
        return None


def as_list(data) -> list:
    if data is None:
        return []
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return data
    return []

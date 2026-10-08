"""
core/shell.py
Жёсткий фикс мигания: всегда CREATE_NO_WINDOW + STARTUPINFO SW_HIDE.
"""

import subprocess
import sys


CREATE_NO_WINDOW = 0x08000000


def _apply_hidden(kwargs: dict) -> dict:
    if sys.platform != "win32":
        return kwargs

    # STARTUPINFO с SW_HIDE
    if "startupinfo" not in kwargs:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kwargs["startupinfo"] = si

    # Всегда CREATE_NO_WINDOW
    kwargs["creationflags"] = kwargs.get("creationflags", 0) | CREATE_NO_WINDOW

    # Отключаем stdin
    if "stdin" not in kwargs:
        kwargs["stdin"] = subprocess.DEVNULL

    return kwargs


def run(cmd, **kwargs):
    kwargs = _apply_hidden(kwargs)
    return subprocess.run(cmd, **kwargs)


def run_shell(cmd, **kwargs):
    kwargs["shell"] = True
    return run(cmd, **kwargs)


def Popen(cmd, **kwargs):
    kwargs = _apply_hidden(kwargs)
    return subprocess.Popen(cmd, **kwargs)


def check_output(cmd, **kwargs):
    kwargs = _apply_hidden(kwargs)
    return subprocess.check_output(cmd, **kwargs)


def call(cmd, **kwargs):
    kwargs = _apply_hidden(kwargs)
    return subprocess.call(cmd, **kwargs)
"""
core/hotkey.py
Хоткей ОТКЛЮЧЁН — модуль keyboard вызывает мигание консоли в .exe.
"""


class Hotkey:
    """Заглушка — keyboard отключён."""

    def __init__(self, combination: str, callback):
        self.combination = combination
        self.callback = callback
        self._handle = None
        self._running = False

    def start(self) -> bool:
        return False

    def stop(self):
        pass

    def _on_press(self):
        pass


def try_start(combination: str, callback) -> None:
    """Хоткей ОТКЛЮЧЁН — возвращает None."""
    print("[Hotkey] ОТКЛЮЧЁН (мигание консоли)")
    return None
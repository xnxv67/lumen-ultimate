"""
ui/splash.py
LiteSplash — без WebEngine. Не мигает.
"""

from .splash_lite import LiteSplash


HAS_WEBENGINE = False


def create_splash():
    """Всегда LiteSplash — WebEngine убран."""
    return LiteSplash()
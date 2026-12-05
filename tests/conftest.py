import os
import sys
import types
import logging

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "py_modules"))
sys.path.insert(0, ROOT)


def install_fake_decky(settings_dir: str, home: str):
    """A stand-in for the `decky` module Decky Loader injects at runtime."""
    mod = types.ModuleType("decky")
    mod.DECKY_PLUGIN_SETTINGS_DIR = settings_dir
    mod.DECKY_USER_HOME = home
    mod.DECKY_USER = "nobody-test"
    mod.logger = logging.getLogger("decky-test")
    mod.events = []

    async def emit(event, *args):
        mod.events.append((event, *args))

    mod.emit = emit
    sys.modules["decky"] = mod
    return mod

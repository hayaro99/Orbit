"""Portable Windows startup with local diagnostics for a missing dependency."""

import os
import sys
import traceback
from pathlib import Path


def launch():
    folder = Path(__file__).resolve().parent
    runtime = folder.parent / "runtime"
    if os.name == "nt" and (runtime / "PySide6").is_dir():
        qt = runtime / "PySide6"
        os.environ["QT_PLUGIN_PATH"] = str(qt / "plugins")
        os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(qt / "plugins" / "platforms")
        os.environ["QT_QPA_PLATFORM"] = "windows"
        _dll_paths = [os.add_dll_directory(str(d)) for d in (qt, runtime / "shiboken6")]
    from main import run

    return run()


if __name__ == "__main__":
    try:
        sys.exit(launch())
    except Exception:
        if sys.platform != "win32":
            raise
        import ctypes

        details = traceback.format_exc()
        try:
            path = (
                Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "OrbitMaps" / "startup.log"
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(details, encoding="utf-8")
            details += "\nSaved to " + str(path)
        except OSError:
            pass
        ctypes.windll.user32.MessageBoxW(None, details, "Orbit could not start", 16)
        sys.exit(1)

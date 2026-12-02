"""Recycle one library file, with brief retries for Windows file sharing."""
import ctypes
import os
from pathlib import Path

from PySide6.QtCore import QFile


WINDOWS_WALLPAPERS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Web" / "Wallpaper"


def is_windows_wallpaper(path):
    return Path(path).is_relative_to(WINDOWS_WALLPAPERS)


def recycle_file(path, cancelled):
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(path)

    # The catalog worker is separate from the GUI thread's COM apartment.
    ole = ctypes.OleDLL("ole32")
    ole.CoInitializeEx(None, 2)
    try:
        for delay in (0, .15, .35, .65):
            if cancelled.wait(delay):
                raise OSError("The operation was cancelled.")
            file = QFile(path)
            if file.moveToTrash():
                return
            reason = file.errorString()
            if "0x80270021" in reason.lower() or "0x80070005" in reason.lower():
                raise PermissionError("Windows denied access to this file. You can exclude it from the picker.")
            if not source.exists():
                raise FileNotFoundError(path)
        if reason and reason != "Unspecified error":
            raise OSError(reason)
        raise OSError("Check that the file is in a writable folder and its drive supports the Recycle Bin.")
    finally:
        ole.CoUninitialize()


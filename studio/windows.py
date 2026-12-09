"""Native wallpaper COM interface and Qt integration for WM_HOTKEY."""
import ctypes as ct
from ctypes import wintypes as wt
from dataclasses import dataclass
from uuid import UUID

from PySide6.QtCore import QAbstractNativeEventFilter
from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class Monitor:
    device_id: str
    rectangle: tuple[int, int, int, int]


class DesktopWallpaper:
    def __init__(self):
        self.ole = ct.OleDLL("ole32")
        self.ole.CoTaskMemFree.argtypes = [ct.c_void_p]
        self.pointer = ct.c_void_p()
        self.ole.CoInitializeEx(None, 2)
        self._initialized = True
        try:
            self._connect()
        except OSError:
            self.ole.CoUninitialize()
            raise

    def _connect(self):
        clsid = self._guid("C2CF3110-460E-4FC1-B9D0-8A1C0C9CC4BD")
        iid = self._guid("B92B56A9-8B55-4E14-9A89-0199BBB6F93B")
        self.ole.CoCreateInstance(ct.byref(clsid), None, 4, ct.byref(iid), ct.byref(self.pointer))

    def _release(self):
        if self.pointer:
            self._method(2, ct.c_ulong)(self.pointer)
            self.pointer = ct.c_void_p()

    @staticmethod
    def _guid(value):
        return (ct.c_ubyte * 16).from_buffer_copy(UUID(value).bytes_le)

    def _method(self, slot, result, *arguments):
        table = ct.cast(self.pointer, ct.POINTER(ct.POINTER(ct.c_void_p))).contents
        return ct.WINFUNCTYPE(result, ct.c_void_p, *arguments)(table[slot])

    def _call(self, slot, signature, *arguments):
        if not self.pointer:
            self._connect()
        result = self._method(slot, ct.c_long, *signature)(self.pointer, *arguments)
        if result & 0xFFFFFFFF in (0x800706BA, 0x80010108, 0x80010007):
            self._release()
            self._connect()
            result = self._method(slot, ct.c_long, *signature)(self.pointer, *arguments)
        if result < 0:
            raise OSError(f"IDesktopWallpaper returned 0x{result & 0xFFFFFFFF:08X}")

    def monitors(self):
        count = ct.c_uint()
        self._call(6, (ct.POINTER(ct.c_uint),), ct.byref(count))
        monitors = []
        for index in range(count.value):
            address = ct.c_void_p()
            self._call(5, (ct.c_uint, ct.POINTER(ct.c_void_p)), index, ct.byref(address))
            try:
                device_id = ct.wstring_at(address)
            finally:
                self.ole.CoTaskMemFree(address)
            rect = wt.RECT()
            self._call(7, (ct.c_wchar_p, ct.POINTER(wt.RECT)), device_id, ct.byref(rect))
            if rect.right > rect.left and rect.bottom > rect.top:
                monitors.append(Monitor(device_id, (rect.left, rect.top, rect.right, rect.bottom)))
        return monitors

    def current(self, monitor):
        address = ct.c_void_p()
        self._call(4, (ct.c_wchar_p, ct.POINTER(ct.c_void_p)), monitor, ct.byref(address))
        try:
            return ct.wstring_at(address) if address.value else ""
        finally:
            self.ole.CoTaskMemFree(address)

    def position(self):
        value = ct.c_int()
        self._call(11, (ct.POINTER(ct.c_int),), ct.byref(value))
        return value.value

    def apply(self, path, monitor):
        self._call(3, (ct.c_wchar_p, ct.c_wchar_p), monitor, str(path))

    def close(self):
        self._release()
        if self._initialized:
            self.ole.CoUninitialize()
            self._initialized = False


class Hotkey(QAbstractNativeEventFilter):
    identifier = 0x5241

    def __init__(self, callback, shortcut="Ctrl+Alt+W"):
        super().__init__()
        self.callback = callback
        self.user = ct.WinDLL("user32", use_last_error=True)
        self.user.RegisterHotKey.argtypes = [wt.HWND, ct.c_int, wt.UINT, wt.UINT]
        self.user.UnregisterHotKey.argtypes = [wt.HWND, ct.c_int]
        self.window = QWidget()
        self.handle = int(self.window.winId())
        self.registered = False
        self.error = 0
        self.shortcut = ""
        try:
            self.configure(shortcut)
        except (ValueError, OSError):
            pass

    def configure(self, shortcut):
        modifiers = {"ctrl": (2, "Ctrl"), "alt": (1, "Alt"), "shift": (4, "Shift"), "win": (8, "Win")}
        *held, key = [part.strip().lower() for part in shortcut.split("+")]
        if not held or len(set(held)) != len(held) or any(part not in modifiers for part in held):
            raise ValueError("Use modifiers and one key, for example Ctrl+Alt+W.")
        if len(key) == 1 and key in "abcdefghijklmnopqrstuvwxyz0123456789":
            virtual_key = ord(key.upper())
        elif key in {f"f{number}" for number in range(1, 25)} and key != "f12":
            virtual_key = 0x6F + int(key[1:])
        else:
            raise ValueError("Choose a letter, digit or function key other than F12.")
        normalized = "+".join([label for part, (_, label) in modifiers.items() if part in held] + [key.upper()])
        if self.registered and normalized == self.shortcut:
            return normalized
        identifier = self.identifier ^ 1 if self.registered else self.identifier
        flags = 0x4000 | sum(modifiers[part][0] for part in held)
        if not self.user.RegisterHotKey(self.handle, identifier, flags, virtual_key):
            self.error = ct.get_last_error()
            raise OSError(f"{normalized} is unavailable (Windows error {self.error}).")
        if self.registered:
            self.user.UnregisterHotKey(self.handle, self.identifier)
        self.identifier = identifier
        self.registered = True
        self.error = 0
        self.shortcut = normalized
        return normalized

    def nativeEventFilter(self, kind, message):
        if kind in (b"windows_dispatcher_MSG", b"windows_generic_MSG"):
            event = wt.MSG.from_address(int(message))
            if self.registered and event.message == 0x0312 and event.hWnd == self.handle and event.wParam == self.identifier:
                self.callback()
                return True, 0
        return False, 0

    def close(self):
        if self.registered:
            self.user.UnregisterHotKey(self.handle, self.identifier)
            self.registered = False


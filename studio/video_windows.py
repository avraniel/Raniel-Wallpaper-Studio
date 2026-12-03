"""Windows desktop placement and power/fullscreen checks for a video surface."""
from contextlib import contextmanager
import ctypes as ct
from ctypes import wintypes as wt
from dataclasses import dataclass
import os

HWND = wt.HWND
UINT = wt.UINT
BOOL = wt.BOOL
LONGPTR = ct.c_ssize_t
ENUM_WINDOWS = ct.WINFUNCTYPE(BOOL, HWND, wt.LPARAM)
WS_CHILD = 0x40000000
WS_POPUP = 0x80000000
WS_EX_LAYERED = 0x80000
WS_EX_TRANSPARENT = 0x20
WS_EX_NOACTIVATE = 0x08000000
DESKTOP_CLASSES = {"Progman", "WorkerW", "SHELLDLL_DefView", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


@dataclass(frozen=True)
class DesktopHost:
    parent: int
    icons: int = 0


class PowerStatus(ct.Structure):
    _fields_ = [("ac", wt.BYTE), ("battery", wt.BYTE), ("percent", wt.BYTE),
                ("flags", wt.BYTE), ("remaining", wt.DWORD), ("full", wt.DWORD)]


class DesktopSurface:
    def __init__(self):
        self.user = ct.WinDLL("user32", use_last_error=True)
        self.kernel = ct.WinDLL("kernel32", use_last_error=True)
        self.bind("FindWindowW", HWND, wt.LPCWSTR, wt.LPCWSTR)
        self.bind("FindWindowExW", HWND, HWND, HWND, wt.LPCWSTR, wt.LPCWSTR)
        self.bind("EnumWindows", BOOL, ENUM_WINDOWS, wt.LPARAM)
        self.bind("IsWindow", BOOL, HWND)
        self.bind("GetParent", HWND, HWND)
        self.bind("GetWindowLongPtrW", LONGPTR, HWND, ct.c_int)
        self.bind("SetWindowLongPtrW", LONGPTR, HWND, ct.c_int, LONGPTR)
        self.bind("SetLayeredWindowAttributes", BOOL, HWND, wt.DWORD, wt.BYTE, wt.DWORD)
        self.bind("SetParent", HWND, HWND, HWND)
        self.bind("ScreenToClient", BOOL, HWND, ct.POINTER(wt.POINT))
        self.bind("ClientToScreen", BOOL, HWND, ct.POINTER(wt.POINT))
        self.bind("GetClientRect", BOOL, HWND, ct.POINTER(wt.RECT))
        self.bind("GetWindowDpiAwarenessContext", ct.c_void_p, HWND)
        self.bind("SetThreadDpiAwarenessContext", ct.c_void_p, ct.c_void_p)
        self.bind("SetWindowPos", BOOL, HWND, HWND, ct.c_int, ct.c_int, ct.c_int, ct.c_int, UINT)
        self.bind("GetForegroundWindow", HWND)
        self.bind("GetCursorPos", BOOL, ct.POINTER(wt.POINT))
        self.bind("GetWindowRect", BOOL, HWND, ct.POINTER(wt.RECT))
        self.bind("GetClassNameW", ct.c_int, HWND, wt.LPWSTR, ct.c_int)
        self.bind("GetWindowThreadProcessId", wt.DWORD, HWND, ct.POINTER(wt.DWORD))
        self.bind("SendMessageTimeoutW", LONGPTR, HWND, UINT, wt.WPARAM, wt.LPARAM,
                  UINT, UINT, ct.POINTER(ct.c_size_t))
        self.kernel.GetSystemPowerStatus.argtypes = [ct.POINTER(PowerStatus)]
        self.kernel.GetSystemPowerStatus.restype = BOOL

    def bind(self, name, result, *arguments):
        method = getattr(self.user, name)
        method.argtypes = arguments
        method.restype = result

    def find_host(self):
        progman = self.user.FindWindowW("Progman", None)
        if not progman:
            raise OSError("Windows Explorer’s desktop is unavailable.")
        host = self.locate_host(progman)
        if host is None:
            reply = ct.c_size_t()
            for step in (0, 1):
                self.user.SendMessageTimeoutW(progman, 0x052C, 0xD, step, 2, 300, ct.byref(reply))
            host = self.locate_host(progman)
        if host is None:
            raise OSError("Studio could not find a desktop layer behind the icons.")
        return host

    def locate_host(self, progman):
        icons = self.user.FindWindowExW(progman, None, "SHELLDLL_DefView", None)
        if icons and self.user.FindWindowExW(progman, None, "WorkerW", None):
            return DesktopHost(progman, icons)
        matches = []

        @ENUM_WINDOWS
        def visit(hwnd, _):
            if self.user.FindWindowExW(hwnd, None, "SHELLDLL_DefView", None):
                worker = self.user.FindWindowExW(None, hwnd, "WorkerW", None)
                if worker and not self.user.FindWindowExW(worker, None, "SHELLDLL_DefView", None):
                    matches.append(DesktopHost(worker))
                    return False
            return True

        self.user.EnumWindows(visit, 0)
        return matches[0] if matches else None

    @contextmanager
    def dpi_context(self, context):
        previous = self.user.SetThreadDpiAwarenessContext(context)
        if not previous:
            raise OSError("Windows could not select the desktop DPI context.")
        try:
            yield
        finally:
            self.user.SetThreadDpiAwarenessContext(previous)

    def creation_context(self, host):
        return self.dpi_context(self.user.GetWindowDpiAwarenessContext(host.parent))

    def attach(self, hwnd, host, bounds):
        style = self.user.GetWindowLongPtrW(hwnd, -16)
        extended = self.user.GetWindowLongPtrW(hwnd, -20)
        self.user.SetWindowLongPtrW(hwnd, -16, (style & ~WS_POPUP) | WS_CHILD)
        flags = WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
        self.user.SetWindowLongPtrW(hwnd, -20, extended | flags | (WS_EX_LAYERED if host.icons else 0))
        if host.icons and not self.user.SetLayeredWindowAttributes(hwnd, 0, 255, 2):
            raise ct.WinError(ct.get_last_error())
        self.user.SetParent(hwnd, host.parent)
        if self.user.GetParent(hwnd) != host.parent:
            raise OSError("Windows could not attach the video to the desktop.")
        self.place(hwnd, host, bounds)

    def place(self, hwnd, host, bounds):
        left, top, right, bottom = bounds
        with self.dpi_context(-4):  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
            start, end = wt.POINT(left, top), wt.POINT(right, bottom)
            if not (self.user.ScreenToClient(host.parent, ct.byref(start))
                    and self.user.ScreenToClient(host.parent, ct.byref(end))):
                raise OSError("The desktop layer is no longer available.")
            if not self.user.SetWindowPos(hwnd, host.icons or 1, start.x, start.y,
                                          end.x - start.x, end.y - start.y, 0x10 | 0x20):
                raise ct.WinError(ct.get_last_error())

    def fit_content(self, hwnd, host, bounds):
        with self.dpi_context(-4):
            rect = wt.RECT()
            if not self.user.GetWindowRect(hwnd, ct.byref(rect)):
                raise OSError("The desktop video window is no longer available.")
            actual = (rect.left, rect.top, rect.right, rect.bottom)
        if any(abs(a - b) > 1 for a, b in zip(actual, bounds)):
            self.place(hwnd, host, bounds)
        # QVideoWidget renders through nested native windows. The embedded
        # renderer must fill its parent regardless of Qt's cached scale factor.
        with self.creation_context(host):
            self.resize_children(hwnd)

    def resize_children(self, parent):
        bounds = wt.RECT()
        origin = wt.POINT()
        if not (self.user.GetClientRect(parent, ct.byref(bounds)) and
                self.user.ClientToScreen(parent, ct.byref(origin))):
            return
        width, height = bounds.right - bounds.left, bounds.bottom - bounds.top
        child = self.user.FindWindowExW(parent, None, None, None)
        while child:
            rect = wt.RECT()
            if self.user.GetWindowRect(child, ct.byref(rect)):
                actual = (rect.left, rect.top, rect.right, rect.bottom)
                expected = (origin.x, origin.y, origin.x + width, origin.y + height)
                if actual != expected:
                    if not self.user.SetWindowPos(child, None, 0, 0, width, height, 0x10 | 0x04):
                        raise ct.WinError(ct.get_last_error())
                self.resize_children(child)
            child = self.user.FindWindowExW(parent, child, None, None)

    def attached(self, hwnd, host):
        return bool(self.user.IsWindow(hwnd) and self.user.GetParent(hwnd) == host.parent
                    and (not host.icons or self.user.IsWindow(host.icons)))

    def cursor_point(self):
        point = wt.POINT()
        return (point.x, point.y) if self.user.GetCursorPos(ct.byref(point)) else None

    def on_battery(self):
        status = PowerStatus()
        return bool(self.kernel.GetSystemPowerStatus(ct.byref(status)) and status.ac == 0)

    def fullscreen(self, bounds):
        hwnd = self.user.GetForegroundWindow()
        if not hwnd:
            return False
        owner = wt.DWORD()
        self.user.GetWindowThreadProcessId(hwnd, ct.byref(owner))
        if owner.value == os.getpid():
            return False
        window_class = ct.create_unicode_buffer(256)
        self.user.GetClassNameW(hwnd, window_class, len(window_class))
        rect = wt.RECT()
        return (window_class.value not in DESKTOP_CLASSES
                and self.user.GetWindowRect(hwnd, ct.byref(rect))
                and covers_monitor((rect.left, rect.top, rect.right, rect.bottom), bounds))


def covers_monitor(rect, bounds):
    left, top, right, bottom = rect
    x1, y1, x2, y2 = bounds
    return left <= x1 + 2 and top <= y1 + 2 and right >= x2 - 2 and bottom >= y2 - 2

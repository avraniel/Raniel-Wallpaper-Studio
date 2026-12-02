"""Store the Wallhaven key using Windows user-scoped DPAPI."""
import base64
import ctypes as ct
from ctypes import wintypes as wt


class Blob(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("data", ct.POINTER(ct.c_ubyte))]


def transform(data, protect):
    crypt = ct.WinDLL("crypt32", use_last_error=True)
    local_free = ct.WinDLL("kernel32").LocalFree
    local_free.argtypes = [ct.c_void_p]
    local_free.restype = ct.c_void_p
    buffer = (ct.c_ubyte * len(data)).from_buffer_copy(data)
    source = Blob(len(data), buffer)
    result = Blob()
    function = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    function.argtypes = [ct.POINTER(Blob), ct.c_void_p, ct.c_void_p, ct.c_void_p,
                         ct.c_void_p, wt.DWORD, ct.POINTER(Blob)]
    if not function(ct.byref(source), None, None, None, None, 1, ct.byref(result)):
        raise ct.WinError(ct.get_last_error())
    try:
        return ct.string_at(result.data, result.size)
    finally:
        local_free(result.data)


def save_key(settings, value):
    if value:
        settings.setValue("wallhavenKey", base64.b64encode(transform(value.encode("ascii"), True)).decode("ascii"))
    else:
        settings.remove("wallhavenKey")
    settings.sync()


def read_key(settings):
    encrypted = settings.value("wallhavenKey", "")
    return transform(base64.b64decode(encrypted, validate=True), False).decode("ascii") if encrypted else ""


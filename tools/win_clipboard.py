"""A picture on the Windows clipboard (CF_DIB), safely.

Copy screen took the whole app down in 1.0.3 (bench, 2026-11-28: CalcSuite.exe ended in abort(),
fail-fast code 7, and nothing reached errors.log). The Win32 clipboard was used from Tk's own
thread through ctypes, which lets go of Python's lock during each call: EmptyClipboard() sends
the clipboard's old owner (Tk's own clipboard window, after Copy answer or any Tk copy) its
WM_DESTROYCLIPBOARD right there, on the same thread, and Tk's window procedure can run queued
Tcl events, our Python callbacks among them, with no Python thread state: Python's fatal error,
an abort. So:

- every clipboard call runs on a thread of its own that has no windows (put_dib): messages for
  Tk's windows reach Tk's thread through its normal message loop, never inside our call;
- each Win32 function has its argtypes and restype (64-bit handles), on our own WinDLL objects
  (never the shared ctypes.windll ones other modules configure);
- every return is checked, and memory Windows didn't take is freed.

make_dib() is pure (the self-test checks it); read_dib() reads the clipboard's CF_DIB back.
MIT licence (like the rest of the app).
"""

import struct
import sys
import threading

CF_DIB = 8
GMEM_MOVEABLE = 0x0002
_LOCK = threading.Lock()  # One clipboard job at a time


def make_dib(w, h, rgb, scale=1):
    """RGB bytes (w x h, top row first) -> a CF_DIB: BITMAPINFOHEADER + 24-bit rows, bottom row
    first, each row padded to 4 bytes; enlarged by a whole number (nearest neighbour)."""
    scale = max(1, int(scale))
    if w <= 0 or h <= 0 or len(rgb) < w * h * 3:
        raise ValueError("the picture is %d bytes, %d x %d needs %d" % (len(rgb), w, h, w * h * 3))
    sw, sh = w * scale, h * scale
    stride = (sw * 3 + 3) & ~3
    pad = b"\x00" * (stride - sw * 3)
    rows = []
    for y in range(h - 1, -1, -1):  # A DIB stores the bottom row first
        src = rgb[y * w * 3:(y + 1) * w * 3]
        bgr = bytearray(len(src))
        bgr[0::3], bgr[1::3], bgr[2::3] = src[2::3], src[1::3], src[0::3]
        if scale > 1:
            bgr = b"".join(bytes(bgr[i:i + 3]) * scale for i in range(0, len(bgr), 3))
        line = bytes(bgr) + pad
        rows.extend([line] * scale)
    head = struct.pack("<IiiHHIIiiII", 40, sw, sh, 1, 24, 0, stride * sh, 2835, 2835, 0, 0)
    return head + b"".join(rows)


def _api():
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32", use_last_error=True)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    u.OpenClipboard.argtypes = [wintypes.HWND]
    u.OpenClipboard.restype = wintypes.BOOL
    u.CloseClipboard.argtypes = []
    u.CloseClipboard.restype = wintypes.BOOL
    u.EmptyClipboard.argtypes = []
    u.EmptyClipboard.restype = wintypes.BOOL
    u.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u.SetClipboardData.restype = wintypes.HANDLE
    u.GetClipboardData.argtypes = [wintypes.UINT]
    u.GetClipboardData.restype = wintypes.HANDLE
    u.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    u.IsClipboardFormatAvailable.restype = wintypes.BOOL
    k.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k.GlobalAlloc.restype = wintypes.HGLOBAL
    k.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k.GlobalLock.restype = wintypes.LPVOID
    k.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    k.GlobalUnlock.restype = wintypes.BOOL
    k.GlobalFree.argtypes = [wintypes.HGLOBAL]
    k.GlobalFree.restype = wintypes.HGLOBAL
    k.GlobalSize.argtypes = [wintypes.HGLOBAL]
    k.GlobalSize.restype = ctypes.c_size_t
    return ctypes, u, k


def _open(u, tries=10):
    """OpenClipboard, retried a little: another program may hold it for a moment"""
    import time
    for _ in range(tries):
        if u.OpenClipboard(None):
            return True
        time.sleep(0.03)
    return False


def set_dib_now(dib):
    """Puts a CF_DIB on the clipboard. On a thread with no windows (put_dib); raises OSError."""
    if sys.platform != "win32":
        raise OSError("the picture clipboard is Windows only")
    ctypes, u, k = _api()
    handle = k.GlobalAlloc(GMEM_MOVEABLE, len(dib))
    if not handle:
        raise OSError("not enough memory for the picture (%d bytes)" % len(dib))
    given = False
    try:
        ptr = k.GlobalLock(handle)
        if not ptr:
            raise OSError("couldn't lock the picture's memory")
        try:
            ctypes.memmove(ptr, dib, len(dib))
        finally:
            k.GlobalUnlock(handle)
        if not _open(u):
            raise OSError("another program is using the clipboard: try again")
        try:
            if not u.EmptyClipboard():
                raise OSError("couldn't empty the clipboard (error %d)" % ctypes.get_last_error())
            if not u.SetClipboardData(CF_DIB, handle):
                raise OSError("the clipboard refused the picture (error %d)" % ctypes.get_last_error())
            given = True  # Windows owns it from here
        finally:
            u.CloseClipboard()
    finally:
        if not given:
            k.GlobalFree(handle)


def read_dib():
    """The clipboard's CF_DIB bytes, or None. (For the self-test; any thread.)"""
    if sys.platform != "win32":
        return None
    ctypes, u, k = _api()
    if not _open(u):
        raise OSError("another program is using the clipboard")
    try:
        if not u.IsClipboardFormatAvailable(CF_DIB):
            return None
        h = u.GetClipboardData(CF_DIB)
        if not h:
            return None
        p = k.GlobalLock(h)
        if not p:
            return None
        try:
            return ctypes.string_at(p, k.GlobalSize(h))
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def put_dib(dib, done=None):
    """set_dib_now on a thread of its own (never Tk's: see the top). done(error or None) is
    called on that thread when it's finished: hand window work to Tk. Returns the thread."""
    def work():
        err = None
        with _LOCK:
            try:
                set_dib_now(dib)
            except OSError as e:
                err = str(e) or e.__class__.__name__
            except Exception as e:  # Never takes the app down; the caller says what happened
                err = "%s: %s" % (e.__class__.__name__, e)
        if done is not None:
            done(err)
    th = threading.Thread(target=work, name="clipboard", daemon=True)
    th.start()
    return th


def put_picture(w, h, rgb, scale, done=None):
    """An RGB picture onto the clipboard, enlarged by scale, on its own thread (put_dib)"""
    return put_dib(make_dib(w, h, rgb, scale), done)

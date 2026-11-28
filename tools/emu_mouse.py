# SPDX-License-Identifier: MIT
"""The mouse on a PC copy's screen: the real calculator tabs' controls (wheel = up / down,
Shift+wheel = left / right, double click = ENTER, right click = CLEAR on the 84 / ESC on the
89, middle click = HOME on the 89, a click on an 84 menu line or an 89 toolbar tab), for the
emulator's window embedded in the tab.

The emulator's window is another program's (CEmu's Qt, TiEmu's GTK): its mouse messages go to
it, not to Tk, and Tk can't lay a see-through window over it. So, while the tab is the one
shown, CalcSuite is in front and the emulator shows its screen alone (not CEmu's panels or
TiEmu's own skin, whose keys are clicked for real), a low-level mouse hook (WH_MOUSE_LL, on
Tk's thread: it pumps the messages the hook needs) looks at the mouse over the screen's
rectangle only:

- the wheel and the right and middle buttons there are taken (the emulators would open their
  own menus on a right click: CEmu's and TiEmu's menus stay a right click away with CEmu's
  panels or TiEmu's skin on, and in "Open in its own window");
- left clicks go on to the emulator as before (a click gives it the keyboard) and are looked
  at too: a click on an 84 menu line or an 89 toolbar tab, two quick clicks (ENTER).

Everything else (anywhere outside that rectangle, another tab, another program in front) is
passed on untouched, and the hook is removed whenever it isn't needed. The callback only
notes the event (no Tcl call inside the hook); the tab's 50 ms watch does it, so the system's
mouse is never held up. The picture for the clicks (which line, which tab) is the screen's pixels in the tab
(BitBlt from the screen), shrunk by the zoom to the calculator's own size.
"""

import ctypes
import time
from ctypes import wintypes

WH_MOUSE_LL = 14
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0200, 0x0201, 0x0202
WM_RBUTTONDOWN, WM_RBUTTONUP, WM_MBUTTONDOWN, WM_MBUTTONUP = 0x0204, 0x0205, 0x0207, 0x0208
WM_MOUSEWHEEL, WM_MOUSEHWHEEL = 0x020A, 0x020E
WM_LBUTTONDBLCLK = 0x0203
TAKEN = (WM_RBUTTONDOWN, WM_RBUTTONUP, WM_MBUTTONDOWN, WM_MBUTTONUP, WM_MOUSEWHEEL, WM_MOUSEHWHEEL)


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


def decide(msg, inside):
    """Pure: (take it from the emulator, what it means) for a mouse message, inside: over the
    screen's rectangle. What it means: "wheel", "right", "middle", "left" or None."""
    if not inside:
        return False, None
    if msg in (WM_MOUSEWHEEL, WM_MOUSEHWHEEL):
        return True, "wheel"
    if msg == WM_RBUTTONDOWN:
        return True, "right"
    if msg == WM_MBUTTONDOWN:
        return True, "middle"
    if msg in (WM_RBUTTONUP, WM_MBUTTONUP):
        return True, None
    if msg == WM_LBUTTONDOWN:
        return False, "left"
    return False, None


class DoubleClicks(object):
    """Two left presses close in time and place are a double click (Windows' own settings)"""

    def __init__(self, ms=None, dx=4, dy=4):
        try:
            u = ctypes.windll.user32
            self.ms = ms or u.GetDoubleClickTime()
            self.dx, self.dy = max(dx, u.GetSystemMetrics(36) // 2), max(dy, u.GetSystemMetrics(37) // 2)
        except (AttributeError, OSError):
            self.ms, self.dx, self.dy = ms or 500, dx, dy
        self.last = None

    def press(self, x, y, t_ms):
        """True when this press makes a double click"""
        last, self.last = self.last, (x, y, t_ms)
        if last and t_ms - last[2] <= self.ms and abs(x - last[0]) <= self.dx and abs(y - last[1]) <= self.dy:
            self.last = None
            return True
        return False


class MouseHook(object):
    """A WH_MOUSE_LL hook while it's wanted. rect(): the screen rectangle (x0, y0, x1, y1) it
    looks at, or None (then nothing is looked at). on_event(kind, x, y, data): what was seen,
    handed to post(fn) (the tab's queue, done by its watch on Tk's thread)."""

    def __init__(self, rect, on_event, post):
        self.rect, self.on_event, self.post = rect, on_event, post
        self.handle = None
        self._proc = HOOKPROC(self._hook)  # Kept: the hook calls it
        self.u = ctypes.windll.user32
        self.u.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
        self.u.SetWindowsHookExW.restype = wintypes.HHOOK
        self.u.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        self.u.CallNextHookEx.restype = ctypes.c_ssize_t
        self.u.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
        self.area = None  # The rectangle, refreshed by want() (the hook reads only this)

    def want(self, on):
        """Hooked while on (the tab's watch calls this every few ms)"""
        if on:
            self.area = self.rect()
            on = self.area is not None
        if on and self.handle is None:
            k = ctypes.windll.kernel32
            k.GetModuleHandleW.restype = wintypes.HMODULE
            self.handle = self.u.SetWindowsHookExW(WH_MOUSE_LL, self._proc, k.GetModuleHandleW(None), 0)
        elif not on and self.handle is not None:
            self.u.UnhookWindowsHookEx(self.handle)
            self.handle = None

    def _hook(self, code, wparam, lparam):
        try:
            if code == 0 and self.area is not None:
                info = ctypes.cast(lparam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                x, y = info.pt.x, info.pt.y
                x0, y0, x1, y1 = self.area
                take, kind = decide(int(wparam), x0 <= x < x1 and y0 <= y < y1)
                if kind is not None:
                    data = ctypes.c_short(info.mouseData >> 16).value if kind == "wheel" else info.time
                    self.post(lambda: self.on_event(kind, x, y, data))
                if take:
                    return 1
        except Exception:
            pass
        return self.u.CallNextHookEx(None, code, wparam, lparam)


def grab(hwnd, w, h, zoom):
    """A window's own pixels (PrintWindow: what it draws, even under another window), w x h,
    shrunk by zoom: (w // zoom, h // zoom, rgb bytes), the picture calc_models' click() reads;
    None when it can't be had"""
    try:
        u, g = ctypes.windll.user32, ctypes.windll.gdi32
        vp = ctypes.c_void_p
        u.GetDC.restype, u.GetDC.argtypes = vp, [vp]
        u.ReleaseDC.argtypes = [vp, vp]
        u.PrintWindow.argtypes = [vp, vp, ctypes.c_uint]
        g.CreateCompatibleDC.restype, g.CreateCompatibleDC.argtypes = vp, [vp]
        g.CreateCompatibleBitmap.restype, g.CreateCompatibleBitmap.argtypes = vp, [vp, ctypes.c_int, ctypes.c_int]
        g.SelectObject.restype, g.SelectObject.argtypes = vp, [vp, vp]
        g.GetDIBits.argtypes = [vp, vp, ctypes.c_uint, ctypes.c_uint, vp, vp, ctypes.c_uint]
        g.DeleteObject.argtypes = [vp]
        g.DeleteDC.argtypes = [vp]
        hdc = u.GetDC(None)
        mdc = g.CreateCompatibleDC(hdc)
        bmp = g.CreateCompatibleBitmap(hdc, w, h)
        old = g.SelectObject(mdc, bmp)
        ok = u.PrintWindow(hwnd, mdc, 3)  # PW_CLIENTONLY | PW_RENDERFULLCONTENT

        class BIH(ctypes.Structure):
            _fields_ = [("size", ctypes.c_uint32), ("w", ctypes.c_int32), ("h", ctypes.c_int32),
                        ("planes", ctypes.c_uint16), ("bits", ctypes.c_uint16), ("comp", ctypes.c_uint32),
                        ("img", ctypes.c_uint32), ("xp", ctypes.c_int32), ("yp", ctypes.c_int32),
                        ("used", ctypes.c_uint32), ("imp", ctypes.c_uint32)]
        bi = BIH(40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        buf = ctypes.create_string_buffer(w * h * 4)
        g.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
        g.SelectObject(mdc, old)
        g.DeleteObject(bmp)
        g.DeleteDC(mdc)
        u.ReleaseDC(None, hdc)
        if not ok:
            return None
    except (AttributeError, OSError, ctypes.ArgumentError):
        return None
    return shrink(buf.raw, w, h, zoom)


def shrink(bgra, w, h, zoom):
    """BGRA pixels w x h -> (w // zoom, h // zoom, rgb bytes): each zoom x zoom block's middle
    pixel (the emulators draw whole blocks: nearest neighbour)"""
    zoom = max(1, int(zoom))
    nw, nh = w // zoom, h // zoom
    out = bytearray(nw * nh * 3)
    half = zoom // 2
    k = 0
    for y in range(nh):
        row = (y * zoom + half) * w
        for x in range(nw):
            i = (row + x * zoom + half) * 4
            out[k], out[k + 1], out[k + 2] = bgra[i + 2], bgra[i + 1], bgra[i]
            k += 3
    return nw, nh, bytes(out)


def now_ms():
    return int(time.monotonic() * 1000)

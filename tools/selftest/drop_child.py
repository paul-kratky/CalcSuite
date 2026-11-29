"""A child process for picture_checks.dropping(): a Tk window with picture_load.DropTarget gets
Explorer-style drops (a real HDROP posted as WM_DROPFILES) while Python bindings keep firing.

Before 1.0.5 the drop's window procedure called Tk's after() from inside Tk's own event
dispatch, and the app aborted (exit 0xC0000409, "PyEval_RestoreThread ... thread state is
NULL") on the next Python callback. It runs in its own process because that crash takes the
whole interpreter with it. Prints "DROPS n" and exits 0 when it survives.

    python -I tools/selftest/drop_child.py <a file to drop>
"""

import ctypes
import os
import sys
from ctypes import wintypes

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

import tkinter as tk  # noqa: E402

import picture_load as pl  # noqa: E402

WM_DROPFILES = 0x0233
GHND = 0x42  # GMEM_MOVEABLE | GMEM_ZEROINIT, as Explorer's HDROP is


def post_drop(hwnd, path):
    """A DROPFILES block (wide paths, double-NUL ended) posted to hwnd; the target's
    DragFinish frees it, as with a real drop"""
    k, u = ctypes.WinDLL("kernel32"), ctypes.WinDLL("user32")
    k.GlobalAlloc.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    k.GlobalLock.restype = ctypes.c_void_p
    u.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
    blob = (20).to_bytes(4, "little") + b"\0" * 12 + (1).to_bytes(4, "little") + (path + "\0\0").encode("utf-16-le")
    h = k.GlobalAlloc(GHND, len(blob))
    p = k.GlobalLock(h)
    ctypes.memmove(p, blob, len(blob))
    k.GlobalUnlock(h)
    u.PostMessageW(hwnd, WM_DROPFILES, h, None)


def main(path):
    root = tk.Tk()
    root.geometry("200x150+40+40")
    canvas = tk.Canvas(root)
    canvas.pack(fill="both", expand=True)
    canvas.bind("<Motion>", lambda e: None)  # Python callbacks for Tk to run after each drop
    got = []
    targets = [pl.DropTarget(w, got.append) for w in (root, canvas)]
    if not all(t.ok for t in targets):
        print("NO DROP TARGET")
        return 2

    def drop():
        post_drop(canvas.winfo_id(), path)
        for _ in range(10):
            root.after(1, lambda: canvas.event_generate("<Motion>", x=5, y=5))

    for ms in (200, 200, 400):
        root.after(ms, drop)
    root.after(1500, root.destroy)
    root.mainloop()
    print("DROPS %d %s" % (len(got), all(g == [path] for g in got)))
    return 0


if __name__ == "__main__":
    sys.exit(main(os.path.abspath(sys.argv[1])))

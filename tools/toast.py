"""A short note at the bottom of a window: "Saved screenshot: ti84-....png - Open folder".

show(window, text, path) places it centred at the window's bottom edge for a few seconds (a
new one replaces the one showing); with a path, "Open folder" opens Explorer with that file
selected. Errors are drawn in red and stay longer. Tk's thread only. MIT licence.
"""

import os
import subprocess
import tkinter as tk

import ui_theme as th

SECONDS = 7
ERROR_SECONDS = 12
_shown = {}  # A window's Tk path -> (frame, after job)


def open_folder(path):
    """Explorer at the file (selected), or at its folder"""
    try:
        if os.path.isfile(path):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        else:
            os.startfile(os.path.dirname(path) if not os.path.isdir(path) else path)
        return True
    except OSError:
        return False


def hide(window):
    key = str(window)
    old = _shown.pop(key, None)
    if old is not None:
        frame, job = old
        try:
            if job is not None:
                frame.after_cancel(job)
            frame.destroy()
        except tk.TclError:
            pass


def show(window, text, path=None, error=False, seconds=None):
    """The note at the bottom of window (a Tk or Toplevel); returns its frame"""
    hide(window)
    colour = th.RED if error else th.MINT
    f = tk.Frame(window, bg=th.PANEL2, highlightthickness=1, highlightbackground=colour, bd=0)
    tk.Label(f, text=text, bg=th.PANEL2, fg=th.FG, font=th.BODY, padx=12, pady=7).pack(side="left")
    if path:
        link = tk.Label(f, text="Open folder", bg=th.PANEL2, fg=th.MINT, font=(th.FONT, 10, "underline"),
                        cursor="hand2", padx=4, pady=7)
        link.pack(side="left")
        link.bind("<Button-1>", lambda e: open_folder(path))
        f.link = link
    x = tk.Label(f, text="✕", bg=th.PANEL2, fg=th.DIM, cursor="hand2", padx=10, pady=7)
    x.pack(side="left")
    x.bind("<Button-1>", lambda e: hide(window))
    f.text = text
    f.place(relx=0.5, rely=1.0, y=-14, anchor="s")
    f.lift()
    secs = seconds or (ERROR_SECONDS if error else SECONDS)
    job = f.after(int(secs * 1000), lambda: hide(window))
    _shown[str(window)] = (f, job)
    return f


def current(window):
    """The note showing on window (its frame: .text, .link), or None"""
    got = _shown.get(str(window))
    return got[0] if got else None

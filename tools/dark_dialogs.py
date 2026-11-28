# SPDX-License-Identifier: MIT
"""CalcSuite's own message boxes and question boxes, dark like the rest of the window.

Tk's tkinter.messagebox and tkinter.simpledialog show Windows' own light boxes. These have the
same names, take the same arguments and give back the same values:

    showinfo, showwarning, showerror, askquestion, askokcancel, askyesno, askyesnocancel,
    askretrycancel                          (tkinter.messagebox)
    askstring, askinteger, askfloat         (tkinter.simpledialog)

install() puts them in place of Tk's in those two modules, so every `messagebox.askyesno(...)`
in CalcSuite gets the dark one without changing the call. mirror.App does it before its first
window, and the tools that run on their own (python tools/editor.py, ...) at their start.

A box: a small modal window over its parent (the main window, a popped-out tab, a tool's
window), centred on it, kept on its screen; a dark title bar, our own smooth icon (question,
info, the warning's amber triangle, the error's red disc), the message wrapped at a readable
width (a very long one scrolls). Keys: Enter presses the button with the focus (the default
button to begin with), Esc is Cancel / No / OK (what closing the window means), Tab and the
arrow keys move between the buttons, a button's first letter presses it, Ctrl+C copies the text.

The file picker (tkinter.filedialog) stays Windows' own.

MIT licence (like the rest of the app).
"""

import math
import tkinter as tk
import tkinter.messagebox as _mb
import tkinter.simpledialog as _sd

import ui_theme as th

# Tk's names for the icons, the kinds of box and the buttons (tkinter.messagebox's constants)
ERROR, INFO, QUESTION, WARNING = "error", "info", "question", "warning"
ABORTRETRYIGNORE, OK, OKCANCEL = "abortretryignore", "ok", "okcancel"
RETRYCANCEL, YESNO, YESNOCANCEL = "retrycancel", "yesno", "yesnocancel"
ABORT, RETRY, IGNORE, CANCEL, YES, NO = "abort", "retry", "ignore", "cancel", "yes", "no"

BUTTONS = {OK: (OK,), OKCANCEL: (OK, CANCEL), YESNO: (YES, NO), YESNOCANCEL: (YES, NO, CANCEL),
           RETRYCANCEL: (RETRY, CANCEL), ABORTRETRYIGNORE: (ABORT, RETRY, IGNORE)}
LABELS = {OK: "OK", CANCEL: "Cancel", YES: "Yes", NO: "No", RETRY: "Retry", ABORT: "Abort",
          IGNORE: "Ignore"}


def escape_answer(kind):
    """What Esc and the window's close button answer: Cancel, else No, else the only button"""
    names = BUTTONS[kind]
    for n in (CANCEL, NO, IGNORE):
        if n in names:
            return n
    return names[0]


MSG_NAMES = ("showinfo", "showwarning", "showerror", "askquestion", "askokcancel", "askyesno",
             "askyesnocancel", "askretrycancel")
ASK_NAMES = ("askstring", "askinteger", "askfloat")
ORIGINAL = {n: getattr(_mb, n) for n in MSG_NAMES}   # Tk's own (the self-test compares)
ORIGINAL.update({n: getattr(_sd, n) for n in ASK_NAMES})

current = None      # The box on screen (its Toplevel), for the self-test
current_box = None  # And its _Box (enter(), escape(), move(), buttons)

WRAP = 420   # The message's width at 100% (pixels)
ICON = 32    # The icon's size at 100%


# ---- Our icons: drawn on a 32 x 32 grid, smooth edges (4 x 4 samples a pixel, no Pillow) ----
def _seg_d2(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    ll = dx * dx + dy * dy
    t = 0.0 if not ll else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / ll))
    ex, ey = px - ax - t * dx, py - ay - t * dy
    return ex * ex + ey * ey


def _question_mark():
    pts = []
    for k in range(0, 15):
        t = math.radians(190 + k * 15.5)
        pts.append((16 + 5.2 * math.cos(t), 12.4 + 5.2 * math.sin(t)))
    pts += [(16, 17.6), (16, 19.4)]
    return [("poly", pts, 1.65), ("dot", (16, 24.2), 2.0)]


TRIANGLE = ((16, 4.6), (28.6, 26.6), (3.4, 26.6))
GLYPHS = {
    QUESTION: _question_mark(),
    INFO: [("dot", (16, 9.6), 2.1), ("poly", [(16, 14.2), (16, 23.4)], 1.65)],
    WARNING: [("poly", [(16, 11.6), (16, 18.8)], 1.6), ("dot", (16, 23.0), 1.9)],
    ERROR: [("poly", [(11.2, 11.2), (20.8, 20.8)], 1.7), ("poly", [(20.8, 11.2), (11.2, 20.8)], 1.7)],
}
COLOURS = {QUESTION: th.FG, INFO: th.FG, WARNING: th.WARN, ERROR: th.RED}


def _in_shape(kind, x, y):
    if kind == WARNING:  # A triangle with round corners: inside it, or within 2.4 of its edges
        (ax, ay), (bx, by), (cx, cy) = TRIANGLE
        d1 = (x - bx) * (ay - by) - (ax - bx) * (y - by)
        d2 = (x - cx) * (by - cy) - (bx - cx) * (y - cy)
        d3 = (x - ax) * (cy - ay) - (cx - ax) * (y - ay)
        if not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0)):
            return True
        r2 = 2.4 * 2.4
        return (_seg_d2(x, y, ax, ay, bx, by) <= r2 or _seg_d2(x, y, bx, by, cx, cy) <= r2 or
                _seg_d2(x, y, cx, cy, ax, ay) <= r2)
    return (x - 16) ** 2 + (y - 16) ** 2 <= 14.6 ** 2  # A disc


def _in_glyph(kind, x, y):
    for part in GLYPHS[kind]:
        if part[0] == "dot":
            (cx, cy), r = part[1], part[2]
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                return True
        else:
            pts, hw = part[1], part[2]
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                if _seg_d2(x, y, ax, ay, bx, by) <= hw * hw:
                    return True
    return False


_masks = {}
_images = {}


def icon_mask(kind, size):
    """A list of size*size (shape, glyph) coverages 0..1: the icon's coloured shape and the
    mark cut out of it (drawn in the background's colour)"""
    key = (kind, size)
    if key not in _masks:
        ss = 4
        f = 32.0 / (size * ss)
        out = []
        for y in range(size):
            for x in range(size):
                shape = glyph = 0
                for sy in range(ss):
                    gy = (y * ss + sy + 0.5) * f
                    for sx in range(ss):
                        gx = (x * ss + sx + 0.5) * f
                        if _in_shape(kind, gx, gy):
                            shape += 1
                            glyph += _in_glyph(kind, gx, gy)
                n = float(ss * ss)
                out.append((shape / n, glyph / n))
        _masks[key] = out
    return _masks[key]


def icon_image(widget, kind, bg, scale=1.0):
    """The icon (question, info, warning, error) on bg as a PhotoImage, ICON pixels at 100%"""
    size = max(16, int(round(ICON * scale)))
    key = (id(widget.tk), kind, bg, size)
    img = _images.get(key)
    if img is not None:
        return img
    fc, bc = th._rgb(COLOURS[kind]), th._rgb(bg)
    rows, shades = [], {}
    cover = icon_mask(kind, size)
    for y in range(size):
        row = []
        for shape, glyph in cover[y * size:(y + 1) * size]:
            a = shape - glyph
            hexed = shades.get(a)
            if hexed is None:
                hexed = shades[a] = "#%02x%02x%02x" % tuple(
                    int(round(f * a + b * (1 - a))) for f, b in zip(fc, bc))
            row.append(hexed)
        rows.append("{" + " ".join(row) + "}")
    img = tk.PhotoImage(master=widget, width=size, height=size)
    img.put(" ".join(rows))
    _images[key] = img
    return img


# ---- Where a box goes ----
def ui_scale(widget):
    try:
        return max(1.0, float(widget.winfo_fpixels("1i")) / 96.0)
    except (tk.TclError, ValueError):
        return 1.0


def work_area(widget, x, y):
    """The work area (screen less the taskbar) of the monitor at (x, y): (left, top, right, bottom)"""
    try:
        import ctypes
        from ctypes import wintypes

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.restype = wintypes.HMONITOR
        user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        mon = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)  # MONITOR_DEFAULTTONEAREST
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if mon and user32.GetMonitorInfoW(mon, ctypes.byref(info)):
            r = info.rcWork
            if r.right > r.left and r.bottom > r.top:
                return r.left, r.top, r.right, r.bottom
    except (AttributeError, OSError, ValueError):
        pass
    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight()


def place(win, over, w, h):
    """(x, y) for a w x h window centred over `over` (a shown window, else the screen), inside
    the work area of that monitor"""
    if over is not None:
        cx = over.winfo_rootx() + over.winfo_width() // 2
        cy = over.winfo_rooty() + over.winfo_height() // 2
    else:
        cx, cy = win.winfo_pointerx(), win.winfo_pointery()
    left, top, right, bottom = work_area(win, cx, cy)
    if over is None:
        cx, cy = (left + right) // 2, (top + bottom) // 2
    x = cx - w // 2
    y = cy - h // 2 - (0 if over is None else int(h * 0.1))  # A little above the middle
    x = max(left, min(x, right - w))
    y = max(top, min(y, bottom - h - 32))  # 32: room for the title bar's own height
    return x, y


def _owner(parent):
    """The window a box belongs to: parent's toplevel, or Tk's main window (made, hidden, when
    there is none yet, like Tk's own boxes do)"""
    if parent is None:
        parent = getattr(tk, "_default_root", None)
        if parent is None:
            parent = tk.Tk()
            parent.withdraw()
    try:
        return parent.winfo_toplevel()
    except (AttributeError, tk.TclError):
        return parent


def _shown(top):
    try:
        return bool(top.winfo_viewable()) and top.state() not in ("iconic", "withdrawn")
    except tk.TclError:
        return False


class _Box(object):
    """One modal box: a body (icon, message, detail or an entry), a row of buttons"""

    def __init__(self, title, parent):
        global current, current_box
        self.owner = _owner(parent)
        self.over = self.owner if _shown(self.owner) else None
        self.scale = ui_scale(self.owner)
        self.answer = None
        self.buttons = {}
        self.order = []
        self.default = None
        self.text_for_copy = title or ""
        w = self.win = tk.Toplevel(self.owner)
        w.withdraw()
        w.title(title or "")
        w.configure(bg=th.BG)
        w.resizable(False, False)
        if self.over is not None:
            w.transient(self.over)  # On top of it, no taskbar button of its own
        w.protocol("WM_DELETE_WINDOW", self.escape)
        w.bind("<Escape>", lambda e: self.escape())
        w.bind("<Return>", self.enter)
        w.bind("<KP_Enter>", self.enter)
        w.bind("<Control-c>", self.copy)
        w.bind("<Control-C>", self.copy)
        for key in ("<Left>", "<Up>"):
            w.bind(key, lambda e: self.move(-1))
        for key in ("<Right>", "<Down>"):
            w.bind(key, lambda e: self.move(1))
        self.top = tk.Frame(w, bg=th.PANEL)
        self.top.pack(fill="both", expand=True)
        tk.Frame(w, bg=th.LINE, height=1).pack(fill="x")
        self.row = tk.Frame(w, bg=th.BG)
        self.row.pack(fill="x")
        current, current_box = w, self

    def px(self, n):
        return int(round(n * self.scale))

    def add_buttons(self, names, default, letters=True):
        inner = tk.Frame(self.row, bg=th.BG)
        inner.pack(side="right", padx=self.px(14), pady=self.px(12))
        for k, name in enumerate(names):
            b = tk.Button(inner, text=LABELS.get(name, name), command=lambda n=name: self.done(n),
                          bg="#26282e" if name == default else th.PANEL2, fg=th.FG,
                          activebackground=th.ACTIVE, activeforeground="#ffffff", relief="flat",
                          bd=0, padx=self.px(14), pady=self.px(5), cursor="hand2", takefocus=1,
                          highlightthickness=max(1, self.px(2)), highlightcolor=th.ACCENT,
                          highlightbackground=th.BG, font=th.BODY)
            b.configure(width=max(7, len(b.cget("text")) + 1))
            b.pack(side="left", padx=(0 if k == 0 else self.px(8), 0))
            b.bind("<FocusIn>", lambda e: e.widget.configure(fg="#ffffff"))
            b.bind("<FocusOut>", lambda e: e.widget.configure(fg=th.FG))
            self.buttons[name] = b
            self.order.append(name)
        self.default = default if default in self.buttons else names[0]
        first = {}
        for name in names if letters else ():
            first.setdefault(LABELS.get(name, name)[0].lower(), name)
        for ch, name in first.items():  # A button's first letter presses it (like Windows' boxes)
            self.win.bind(ch, lambda e, n=name: self.done(n))

    def move(self, step):
        w = self.win.focus_lastfor()
        names = [n for n in self.order]
        if isinstance(w, tk.Entry) or not names:
            return None
        k = next((i for i, n in enumerate(names) if self.buttons[n] is w), names.index(self.default))
        self.buttons[names[(k + step) % len(names)]].focus_set()
        return "break"

    def enter(self, ev=None):
        w = self.win.focus_lastfor()
        for name, b in self.buttons.items():
            if b is w:
                self.done(name)
                return "break"
        self.done(self.default)
        return "break"

    def escape(self):
        self.done(self.escape_answer)

    def copy(self, ev=None):
        if isinstance(self.win.focus_lastfor(), tk.Entry):
            return None
        try:
            self.win.clipboard_clear()
            self.win.clipboard_append(self.text_for_copy)
        except tk.TclError:
            pass
        return "break"

    def done(self, name):
        if not self.accept(name):
            return
        self.answer = name
        try:
            if getattr(self, "front_job", None):
                self.win.after_cancel(self.front_job)
        except tk.TclError:
            pass
        try:
            self.win.grab_release()
        except tk.TclError:
            pass
        try:
            self.win.destroy()
        except tk.TclError:
            pass

    def accept(self, name):
        """A box with an entry checks the value first (False: stays open)"""
        return True

    def keep_front(self):
        """While it's open: CalcSuite's keyboard stays in the box. A click on the window under
        it brings the box back to the front (like Windows' own boxes). Only while CalcSuite is
        the app in front (focus_get is None otherwise): it never takes the focus from another app."""
        try:
            if not self.win.winfo_exists():
                return
            f = self.win.focus_get()
            if f is not None and f.winfo_toplevel() is not self.win:
                self.win.lift()
                self.win.focus_force()
                self.win.focus_lastfor().focus_set()
            self.front_job = self.win.after(150, self.keep_front)
        except (tk.TclError, KeyError, AttributeError):
            pass

    def run(self, focus):
        global current, current_box
        w = self.win
        w.update_idletasks()
        ww, wh = w.winfo_reqwidth(), w.winfo_reqheight()
        x, y = place(w, self.over, ww, wh)
        if self.over is not None:  # +x+y places the frame: its border is left of the inside
            try:
                x -= max(0, min(16, self.over.winfo_rootx() - self.over.winfo_x()))
            except tk.TclError:
                pass
        w.geometry("+%d+%d" % (x, y))
        th.dark_title_bar_when_shown(w)
        w.deiconify()
        w.lift()
        try:
            focus.focus_set()
        except tk.TclError:
            pass
        try:
            before = w.grab_current()  # A window of ours that had the grab gets it back after
        except (tk.TclError, KeyError):
            before = None
        try:
            w.wait_visibility()
            w.grab_set()   # Modal: the rest of CalcSuite waits for the answer
        except tk.TclError:
            pass
        self.keep_front()
        try:
            w.wait_window()
        finally:
            if current is w:
                current = current_box = None
        if before is not None and before is not w:
            try:
                if before.winfo_exists():
                    before.grab_set()
            except tk.TclError:
                pass
        try:
            if self.over is not None:
                self.over.focus_set()
        except tk.TclError:
            pass
        return self.answer


class MessageBox(_Box):
    def __init__(self, title, message, icon, kind, default=None, parent=None, detail=None):
        _Box.__init__(self, title, parent)
        self.kind = kind if kind in BUTTONS else OK
        self.escape_answer = escape_answer(self.kind)
        icon = icon if icon in COLOURS else INFO
        message = "" if message is None else str(message)
        detail = None if detail is None else str(detail)
        self.text_for_copy = "\n\n".join(t for t in (title, message, detail) if t)
        p = self.px
        body = tk.Frame(self.top, bg=th.PANEL)
        body.pack(fill="both", expand=True, padx=p(20), pady=(p(18), p(16)))
        tk.Label(body, image=icon_image(body, icon, th.PANEL, self.scale), bg=th.PANEL, bd=0
                 ).pack(side="left", anchor="n", padx=(0, p(16)))
        texts = tk.Frame(body, bg=th.PANEL)
        texts.pack(side="left", fill="both", expand=True)
        self.message_widget = self.text_area(texts, message, th.FG, th.BODY, p(WRAP))
        if detail:
            self.detail_widget = self.text_area(texts, detail, th.DIM, th.HINT, p(WRAP), pady=(p(8), 0))
        self.add_buttons(BUTTONS[self.kind], default)

    def text_area(self, parent, text, fg, font, wrap, pady=(0, 0)):
        """A label wrapped at `wrap` pixels; a message too tall for the screen scrolls instead"""
        lab = tk.Label(parent, text=text, bg=th.PANEL, fg=fg, font=font, justify="left", anchor="w",
                       wraplength=wrap)
        lab.pack(fill="x", pady=pady)
        lab.update_idletasks()
        top, bottom = work_area(lab, lab.winfo_pointerx(), lab.winfo_pointery())[1::2]
        limit = int((bottom - top) * 0.6)
        if lab.winfo_reqheight() <= limit:
            return lab
        lab.destroy()
        holder = tk.Frame(parent, bg=th.PANEL)
        holder.pack(fill="both", expand=True, pady=pady)
        import tkinter.font as tkfont
        f = tkfont.Font(root=parent, font=font)
        lines = max(5, limit // max(1, f.metrics("linespace")))
        txt = tk.Text(holder, wrap="word", bg=th.PANEL, fg=fg, font=font, relief="flat", bd=0,
                      highlightthickness=0, width=max(20, wrap // max(1, f.measure("0"))), height=lines,
                      insertbackground=fg, selectbackground="#2b2b33", takefocus=0, cursor="arrow")
        sb = tk.Scrollbar(holder, orient="vertical", command=txt.yview)
        try:
            from tkinter import ttk
            sb.destroy()
            sb = ttk.Scrollbar(holder, orient="vertical", command=txt.yview,
                               style="Calc.Vertical.TScrollbar")
        except tk.TclError:
            pass
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.insert("1.0", text)
        txt.configure(state="disabled")
        txt.bind("<MouseWheel>", lambda e: txt.yview_scroll(-1 if e.delta > 0 else 1, "units") or "break")
        self.scrolls = txt
        return txt

    def show(self):
        return self.run(self.buttons[self.default])


def _show(title=None, message=None, _icon=None, _type=None, **options):
    icon = options.get("icon", _icon)
    kind = options.get("type", _type)
    box = MessageBox(title, message, icon, kind, default=options.get("default"),
                     parent=options.get("parent"), detail=options.get("detail"))
    return box.show()


# ---- tkinter.messagebox's functions (the same arguments and answers) ----
def showinfo(title=None, message=None, **options):
    return _show(title, message, INFO, OK, **options)


def showwarning(title=None, message=None, **options):
    return _show(title, message, WARNING, OK, **options)


def showerror(title=None, message=None, **options):
    return _show(title, message, ERROR, OK, **options)


def askquestion(title=None, message=None, **options):
    return _show(title, message, QUESTION, YESNO, **options)


def askokcancel(title=None, message=None, **options):
    return _show(title, message, QUESTION, OKCANCEL, **options) == OK


def askyesno(title=None, message=None, **options):
    return _show(title, message, QUESTION, YESNO, **options) == YES


def askyesnocancel(title=None, message=None, **options):
    s = _show(title, message, QUESTION, YESNOCANCEL, **options)
    if s == CANCEL:
        return None
    return s == YES


def askretrycancel(title=None, message=None, **options):
    return _show(title, message, WARNING, RETRYCANCEL, **options) == RETRY


# ---- tkinter.simpledialog's askstring / askinteger / askfloat ----
class AskBox(_Box):
    def __init__(self, title, prompt, convert, what, initialvalue=None, minvalue=None, maxvalue=None,
                 parent=None, show=None):
        _Box.__init__(self, title, parent)
        self.convert, self.what = convert, what
        self.minvalue, self.maxvalue = minvalue, maxvalue
        self.value = None
        self.escape_answer = CANCEL
        self.text_for_copy = "\n\n".join(t for t in (title, prompt) if t)
        p = self.px
        body = tk.Frame(self.top, bg=th.PANEL)
        body.pack(fill="both", expand=True, padx=p(20), pady=(p(18), p(14)))
        tk.Label(body, text="" if prompt is None else str(prompt), bg=th.PANEL, fg=th.FG, font=th.BODY,
                 justify="left", anchor="w", wraplength=p(WRAP)).pack(fill="x")
        self.var = tk.StringVar(master=body, value="" if initialvalue is None else str(initialvalue))
        opts = dict(textvariable=self.var, bg=th.PANEL2, fg=th.FG, insertbackground=th.FG, relief="flat",
                    bd=p(4), highlightthickness=1, highlightbackground=th.LINE, highlightcolor=th.ACCENT,
                    selectbackground="#2b2b33", selectforeground="#ffffff", font=th.BODY, width=40)
        if show is not None:
            opts["show"] = show
        self.entry = tk.Entry(body, **opts)
        self.entry.pack(fill="x", pady=(p(8), 0))
        self.problem = tk.Label(body, text="", bg=th.PANEL, fg=th.RED, font=th.HINT, anchor="w",
                                justify="left", wraplength=p(WRAP))
        self.problem.pack(fill="x", pady=(p(4), 0))
        self.add_buttons((OK, CANCEL), OK, letters=False)
        self.entry.select_range(0, "end")
        self.entry.icursor("end")

    def accept(self, name):
        if name != OK:
            self.value = None
            return True
        try:
            value = self.convert(self.var.get())
        except ValueError:
            self.say("Not %s: type one, then OK." % self.what)
            return False
        if self.minvalue is not None and value < self.minvalue:
            self.say("The smallest allowed is %s." % self.minvalue)
            return False
        if self.maxvalue is not None and value > self.maxvalue:
            self.say("The largest allowed is %s." % self.maxvalue)
            return False
        self.value = value
        return True

    def say(self, text):
        self.problem.configure(text=text)
        self.entry.focus_set()
        self.entry.select_range(0, "end")

    def enter(self, ev=None):
        if self.win.focus_lastfor() is self.entry:
            self.done(OK)
            return "break"
        return _Box.enter(self, ev)

    def show(self):
        self.run(self.entry)
        return self.value


def _ask(title, prompt, convert, what, **kw):
    allowed = ("initialvalue", "minvalue", "maxvalue", "parent", "show")
    return AskBox(title, prompt, convert, what, **{k: v for k, v in kw.items() if k in allowed}).show()


def askstring(title, prompt, **kw):
    return _ask(title, prompt, str, "a text", **kw)


def askinteger(title, prompt, **kw):
    return _ask(title, prompt, lambda s: int(s.strip()), "a whole number", **kw)


def askfloat(title, prompt, **kw):
    return _ask(title, prompt, lambda s: float(s.strip().replace(",", ".")), "a number", **kw)


# ---- Putting them in place of Tk's ----
def install():
    """Ours in place of Tk's in tkinter.messagebox and tkinter.simpledialog. Only where Tk's own
    is still there: a stand-in put there first (a self-test's) stays. Safe to call again."""
    me = globals()
    for n in MSG_NAMES:
        if getattr(_mb, n) is ORIGINAL[n]:
            setattr(_mb, n, me[n])
    for n in ASK_NAMES:
        if getattr(_sd, n) is ORIGINAL[n]:
            setattr(_sd, n, me[n])


def installed():
    me = globals()
    return all(getattr(_mb, n) is me[n] for n in MSG_NAMES) and all(getattr(_sd, n) is me[n] for n in ASK_NAMES)


def uninstall():
    for n in MSG_NAMES:
        setattr(_mb, n, ORIGINAL[n])
    for n in ASK_NAMES:
        setattr(_sd, n, ORIGINAL[n])

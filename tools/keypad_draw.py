# SPDX-License-Identifier: MIT
"""The Keypad section of the side panel: CalcSuite's own drawing of a calculator's keypad (the
TI-84 Plus CE, the TI-89 Titanium, the TI-Nspire CX II), every key clickable. Used on the real
calculators' tabs (a click goes the way the Keys panel's keys go: Mirror.press, the sticky
modifiers through Mirror.arm) and on the PC copy tabs (a click goes to CEmu / TiEmu as the PC key
their key map turns into that key). Under each key, small and dim, the PC key that presses it
there, so the keypad teaches the keyboard too.

Our own drawing: the real layouts and key colours, the 2nd / alpha (and the 89's diamond)
labels in their colours; no TI logo, wordmark or photo. Pure Tk, no Pillow: rounded keys with
antialiased corners (small supersampled PhotoImages, cached), Tk's own smooth text; laid out from
the panel's width, so it's as sharp at any size or DPI.

Each key is a dict: id, label, kind (its colour), s2 / sa / sd (its 2nd, alpha and diamond
labels), name (the calculator key name calc_models.code_for knows, or None), mod (a sticky
modifier: "2nd", "alpha", "diamond", "shift", "ctrl"), emu ((Windows virtual-key code, shift),
the emulator's PC key) and emu_label (how that PC key is written).
"""

import tkinter as tk

FONT = "Segoe UI"
COL = {
    "bg": "#0e0e10", "dark": "#34363b", "dark_fg": "#f2f2f2", "light": "#e6e6e3", "light_fg": "#141416",
    "top": "#cfd1d4", "top_fg": "#141416", "blue": "#3f8ee0", "blue_fg": "#ffffff",
    "green": "#73b13c", "green_fg": "#ffffff", "white": "#f4f4f2", "white_fg": "#141416",
    "shadow": "#050506", "blue_txt": "#6eb0ff", "green_txt": "#93d057", "alpha_txt": "#d6d6da",
    "hint": "#6c6e75", "pressed": "#ff7a3d", "disabled": "#202125", "plate": "#26282c",
}

VK = {"enter": 0x0D, "tab": 0x09, "esc": 0x1B, "del": 0x2E, "ins": 0x2D, "home": 0x24, "end": 0x23,
      "pgup": 0x21, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28, "back": 0x08, "alt": 0x12,
      "shift": 0x10, "ctrl": 0x11, "caps": 0x14, "scroll": 0x91, "add": 0x6B, "sub": 0x6D, "mul": 0x6A,
      "div": 0x6F, "comma": 0xBC, "period": 0xBE, "minus": 0xBD, "equals": 0xBB, "lbr": 0xDB, "rbr": 0xDD,
      "bslash": 0xDC, "semi": 0xBA, "quote": 0xDE, "grave": 0xC0}


def _k(id_, label, kind="dark", s2="", sa="", sd="", name=None, mod=None, emu=None, emu_label=""):
    return {"id": id_, "label": label, "kind": kind, "s2": s2, "sa": sa, "sd": sd, "name": name, "mod": mod,
            "emu": emu, "emu_label": emu_label}


def _c(ch):
    """A letter or digit key on the PC: its virtual-key code (no shift)"""
    return (ord(ch.upper()), False)


def _fn(n):
    return (0x6F + n, False)


# ---- The TI-84 Plus CE (CEmu: its "CEmu" key preset, gui/qt/keymap.cpp) ----
TI84 = {
    "top": [_k("yequ", "y=", "top", "stat plot", "f1", name="y=", emu=_fn(1), emu_label="F1"),
            _k("window", "window", "top", "tblset", "f2", name="window", emu=_fn(2), emu_label="F2"),
            _k("zoom", "zoom", "top", "format", "f3", name="zoom", emu=_fn(3), emu_label="F3"),
            _k("trace", "trace", "top", "calc", "f4", name="trace", emu=_fn(4), emu_label="F4"),
            _k("graph", "graph", "top", "table", "f5", name="graph", emu=_fn(5), emu_label="F5")],
    "mods": [[_k("2nd", "2nd", "blue", mod="2nd", emu=(VK["semi"], False), emu_label=";"),
              _k("mode", "mode", "dark", "quit", name="mode", emu=(VK["home"], False), emu_label="Home"),
              _k("del", "del", "dark", "ins", name="del", emu=(VK["del"], False), emu_label="Delete")],
             [_k("alpha", "alpha", "green", "A-lock", mod="alpha", emu=(VK["quote"], False), emu_label="'"),
              _k("xton", "X,T,θ,n", "dark", "link", name="x", emu=(VK["minus"], True), emu_label="_"),
              _k("stat", "stat", "dark", "list", name="stat", emu=(VK["end"], False), emu_label="End")]],
    "rows": [
        [_k("math", "math", "dark", "test", "A", name="math", emu=_c("A"), emu_label="A"),
         _k("apps", "apps", "dark", "angle", "B", name="apps", emu=_c("B"), emu_label="B"),
         _k("prgm", "prgm", "dark", "draw", "C", name="prgm", emu=_c("C"), emu_label="C"),
         _k("vars", "vars", "dark", "distr", name="vars", emu=(VK["bslash"], True), emu_label="|"),
         _k("clear", "clear", "dark", name="clear", emu=(VK["esc"], False), emu_label="Esc")],
        [_k("inv", "x⁻¹", "dark", "matrix", "D", name="inverse", emu=_c("D"), emu_label="D"),
         _k("sin", "sin", "dark", "sin⁻¹", "E", name="sin", emu=_c("E"), emu_label="E"),
         _k("cos", "cos", "dark", "cos⁻¹", "F", name="cos", emu=_c("F"), emu_label="F"),
         _k("tan", "tan", "dark", "tan⁻¹", "G", name="tan", emu=_c("G"), emu_label="G"),
         _k("pow", "^", "dark", "π", "H", name="^", emu=_c("H"), emu_label="H")],
        [_k("sq", "x²", "dark", "√", "I", name="square", emu=_c("I"), emu_label="I"),
         _k("comma", ",", "dark", "EE", "J", name=",", emu=_c("J"), emu_label="J"),
         _k("lpar", "(", "dark", "{", "K", name="(", emu=_c("K"), emu_label="K"),
         _k("rpar", ")", "dark", "}", "L", name=")", emu=_c("L"), emu_label="L"),
         _k("div", "÷", "white", "e", "M", name="/", emu=_c("M"), emu_label="M")],
        [_k("log", "log", "dark", "10ˣ", "N", name="log", emu=_c("N"), emu_label="N"),
         _k("7", "7", "light", "u", "O", name="7", emu=_c("7"), emu_label="7"),
         _k("8", "8", "light", "v", "P", name="8", emu=_c("8"), emu_label="8"),
         _k("9", "9", "light", "w", "Q", name="9", emu=_c("9"), emu_label="9"),
         _k("mul", "×", "white", "[", "R", name="*", emu=_c("R"), emu_label="R")],
        [_k("ln", "ln", "dark", "eˣ", "S", name="ln", emu=_c("S"), emu_label="S"),
         _k("4", "4", "light", "L4", "T", name="4", emu=_c("4"), emu_label="4"),
         _k("5", "5", "light", "L5", "U", name="5", emu=_c("5"), emu_label="5"),
         _k("6", "6", "light", "L6", "V", name="6", emu=_c("6"), emu_label="6"),
         _k("sub", "−", "white", "]", "W", name="-", emu=_c("W"), emu_label="W")],
        [_k("sto", "sto→", "dark", "rcl", "X", name="sto", emu=_c("X"), emu_label="X"),
         _k("1", "1", "light", "L1", "Y", name="1", emu=_c("1"), emu_label="1"),
         _k("2", "2", "light", "L2", "Z", name="2", emu=_c("2"), emu_label="2"),
         _k("3", "3", "light", "L3", "θ", name="3", emu=_c("3"), emu_label="3"),
         _k("add", "+", "white", "mem", "“", name="+", emu=(VK["add"], False), emu_label="+")],
        [_k("on", "on", "dark", "off", emu=_fn(12), emu_label="F12"),
         _k("0", "0", "light", "catalog", "␣", name="0", emu=_c("0"), emu_label="0"),
         _k("dot", ".", "light", "i", ":", name=".", emu=(VK["period"], False), emu_label="."),
         _k("neg", "(−)", "light", "ans", "?", name="neg", emu=(VK["grave"], True), emu_label="~"),
         _k("enter", "enter", "white", "entry", "solve", name="enter", emu=(VK["enter"], False), emu_label="Enter")],
    ],
    "title": "TI-84 Plus CE",
}

# ---- The TI-89 Titanium (TiEmu: its skins\ti89.map) ----
TI89 = {
    "top": [_k("f1", "F1", "top", "F6", sd="Y=", name="f1", emu=_fn(1), emu_label="F1"),
            _k("f2", "F2", "top", "F7", sd="WINDOW", name="f2", emu=_fn(2), emu_label="F2"),
            _k("f3", "F3", "top", "F8", sd="GRAPH", name="f3", emu=_fn(3), emu_label="F3"),
            _k("f4", "F4", "top", sd="TblSet", name="f4", emu=_fn(4), emu_label="F4"),
            _k("f5", "F5", "top", sd="TABLE", name="f5", emu=_fn(5), emu_label="F5")],
    "mods": [[_k("2nd", "2nd", "blue", mod="2nd", emu=(VK["alt"], False), emu_label="Alt"),
              _k("shift", "⇧", "dark", mod="shift", emu=(VK["shift"], False), emu_label="Shift"),
              _k("esc", "ESC", "dark", "QUIT", name="esc", emu=(VK["esc"], False), emu_label="Esc")],
             [_k("diamond", "◆", "green", mod="diamond", emu=(VK["ctrl"], False), emu_label="Ctrl"),
              _k("alpha", "alpha", "white", mod="alpha", emu=(VK["caps"], False), emu_label="Caps"),
              _k("apps", "APPS", "dark", "SWITCH", name="apps", emu=_fn(9), emu_label="F9")]],
    "rows": [
        [_k("home", "HOME", "dark", "CUST", name="home", emu=(VK["home"], False), emu_label="Home"),
         _k("mode", "MODE", "dark", name="mode", emu=(VK["grave"], False), emu_label="`"),
         _k("catalog", "CATALOG", "dark", "i", name="catalog", emu=_fn(6), emu_label="F6"),
         _k("back", "←", "dark", "INS", sd="DEL", name="backspace", emu=(VK["back"], False), emu_label="Backspace"),
         _k("clear", "CLEAR", "dark", name="clear", emu=(VK["del"], False), emu_label="Delete")],
        [_k("x", "X", "dark", "LN", name="x", emu=_c("X"), emu_label="X"),
         _k("y", "Y", "dark", "SIN", name="y", emu=_c("Y"), emu_label="Y"),
         _k("z", "Z", "dark", "COS", name="z", emu=_c("Z"), emu_label="Z"),
         _k("t", "T", "dark", "TAN", name="t", emu=_c("T"), emu_label="T"),
         _k("pow", "^", "dark", "π", name="^", emu=(VK["pgup"], False), emu_label="PgUp")],
        [_k("eq", "=", "dark", sa="A", name="=", emu=(VK["equals"], False), emu_label="="),
         _k("lpar", "(", "dark", "{", "B", name="(", emu=(VK["lbr"], False), emu_label="["),
         _k("rpar", ")", "dark", "}", "C", name=")", emu=(VK["rbr"], False), emu_label="]"),
         _k("comma", ",", "dark", "[", "D", name=",", emu=(VK["comma"], False), emu_label=","),
         _k("div", "÷", "dark", "]", "E", name="/", emu=(VK["div"], False), emu_label="/ pad")],
        [_k("pipe", "|", "dark", sa="F", name="|", emu=(VK["bslash"], False), emu_label="\\"),
         _k("7", "7", "light", sa="G", name="7", emu=_c("7"), emu_label="7"),
         _k("8", "8", "light", sa="H", name="8", emu=_c("8"), emu_label="8"),
         _k("9", "9", "light", sa="I", name="9", emu=_c("9"), emu_label="9"),
         _k("mul", "×", "dark", "√", "J", name="*", emu=(VK["mul"], False), emu_label="* pad")],
        [_k("ee", "EE", "dark", sa="K", name="ee", emu=(VK["ins"], False), emu_label="Insert"),
         _k("4", "4", "light", sa="L", name="4", emu=_c("4"), emu_label="4"),
         _k("5", "5", "light", sa="M", name="5", emu=_c("5"), emu_label="5"),
         _k("6", "6", "light", sa="N", name="6", emu=_c("6"), emu_label="6"),
         _k("sub", "−", "dark", "VAR-LINK", "O", name="-", emu=(VK["sub"], False), emu_label="- pad")],
        [_k("sto", "STO▸", "dark", "RCL", "P", name="sto", emu=(VK["tab"], False), emu_label="Tab"),
         _k("1", "1", "light", sa="Q", name="1", emu=_c("1"), emu_label="1"),
         _k("2", "2", "light", sa="R", name="2", emu=_c("2"), emu_label="2"),
         _k("3", "3", "light", sa="S", name="3", emu=_c("3"), emu_label="3"),
         _k("add", "+", "dark", "CHAR", "U", name="+", emu=(VK["add"], False), emu_label="+ pad")],
        [_k("on", "ON", "dark", "OFF", name="on", emu=(VK["scroll"], False), emu_label="ScrLk"),
         _k("0", "0", "light", sa="V", name="0", emu=_c("0"), emu_label="0"),
         _k("dot", ".", "light", sa="W", name=".", emu=(VK["period"], False), emu_label="."),
         _k("neg", "(−)", "light", "ANS", "space", name="neg", emu=(VK["minus"], False), emu_label="-"),
         _k("enter", "ENTER", "dark", "ENTRY", sd="≈", name="enter", emu=(VK["enter"], False), emu_label="Enter")],
    ],
    "title": "TI-89 Titanium",
}

# ---- The TI-Nspire CX II (the real calculator only: no emulator) ----
NSPIRE = {
    "top": [_k("esc", "esc", "dark", name="esc"), _k("tab", "tab", "dark", name="tab"),
            _k("home", "⌂ on", "dark", name="home"), _k("doc", "doc", "dark", name="doc"),
            _k("menu", "menu", "dark", name="menu")],
    "mods": [[_k("ctrl", "ctrl", "blue", mod="ctrl"), _k("shift", "shift", "dark", mod="shift"),
              _k("var", "var", "dark", name="var")],
             [_k("del", "del", "dark", name="backspace"), _k("catalog", "catalog", "dark", name="catalog"),
              _k("click", "click", "dark", name="click")]],
    "rows": [
        [_k("eq", "=", "dark", name="="), _k("pow", "^", "dark", name="^"), _k("sq", "x²", "dark", name="square"),
         _k("exp", "eˣ", "dark", name="exp"), _k("ten", "10ˣ", "dark", name="tenpower")],
        [_k("lpar", "(", "dark", name="("), _k("rpar", ")", "dark", name=")"), _k("sin", "sin", "dark", name="sin"),
         _k("cos", "cos", "dark", name="cos"), _k("tan", "tan", "dark", name="tan")],
        [_k("ee", "EE", "dark", name="ee"), _k("7", "7", "light", name="7"), _k("8", "8", "light", name="8"),
         _k("9", "9", "light", name="9"), _k("mul", "×", "white", name="*")],
        [_k("pi", "π", "dark", name="pi"), _k("4", "4", "light", name="4"), _k("5", "5", "light", name="5"),
         _k("6", "6", "light", name="6"), _k("sub", "−", "white", name="-")],
        [_k("comma", ",", "dark", name=","), _k("1", "1", "light", name="1"), _k("2", "2", "light", name="2"),
         _k("3", "3", "light", name="3"), _k("add", "+", "white", name="+")],
        [_k("div", "÷", "white", name="/"), _k("0", "0", "light", name="0"), _k("dot", ".", "light", name="."),
         _k("neg", "(−)", "light", name="neg"), _k("enter", "enter", "white", name="enter")],
    ],
    "title": "TI-Nspire CX II",
}

KEYPADS = {"ti84": TI84, "ti89": TI89, "nspire": NSPIRE}
ARROWS = {"up": (VK["up"], False, "↑"), "down": (VK["down"], False, "↓"), "left": (VK["left"], False, "←"),
          "right": (VK["right"], False, "→")}


def arrow_key(name):
    vk, sh, glyph = ARROWS[name]
    return _k(name, glyph, "dark", name=name, emu=(vk, sh), emu_label=glyph)


def all_keys(model):
    """Every key of a model's keypad (the arrows too), in drawing order"""
    spec = KEYPADS[model]
    out = list(spec["top"])
    for row in spec["mods"] + spec["rows"]:
        out += row
    return out + [arrow_key(n) for n in ARROWS]


# ---- Proportions (parts of the keypad's width; 5 columns) ----
COLS = 5
KEY_H, TOP_H, LABEL_H, HINT_H, GAP = 0.074, 0.060, 0.036, 0.034, 0.006


def height_for(model, w):
    spec = KEYPADS[model]
    rows = len(spec["rows"]) + len(spec["mods"])
    return int(w * (0.02 + LABEL_H + TOP_H + HINT_H + GAP + rows * (LABEL_H + KEY_H + HINT_H + GAP) + 0.02))


# ---- Antialiased rounded shapes ----
_IMAGES = {}


def _rgb(c):
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def mix(a, b, t):
    return "#%02x%02x%02x" % tuple(int(round(x * t + y * (1 - t))) for x, y in zip(_rgb(a), _rgb(b)))


def corner(master, r, fill, bg, which, ss=4):
    """A r x r corner of a rounded rectangle (which: nw, ne, sw, se), fill on bg, antialiased"""
    key = (id(master.tk), r, fill, bg, which)
    img = _IMAGES.get(key)
    if img is not None:
        try:  # Made by this Tk (another Tk in the same process: a self-test's second window)
            if img.tk is master.tk:
                master.tk.call("image", "width", img.name)
                return img
        except tk.TclError:
            pass
    img = tk.PhotoImage(master=master, width=r, height=r)
    rows = []
    for j in range(r):
        row = []
        for i in range(r):
            inside = 0
            for sj in range(ss):
                for si in range(ss):
                    x, y = i + (si + 0.5) / ss, j + (sj + 0.5) / ss
                    dx = (r - x) if which in ("nw", "sw") else x
                    dy = (r - y) if which in ("nw", "ne") else y
                    if dx * dx + dy * dy <= r * r:
                        inside += 1
            row.append(mix(fill, bg, inside / float(ss * ss)))
        rows.append("{" + " ".join(row) + "}")
    img.put(" ".join(rows))
    _IMAGES[key] = img
    return img


def rounded(c, x0, y0, x1, y1, r, fill, bg, tags=()):
    """A filled rounded rectangle with antialiased corners (bg: what's under the corners)"""
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    r = int(max(1, min(r, (x1 - x0) // 2, (y1 - y0) // 2)))
    c.create_rectangle(x0 + r, y0, x1 - r, y1, fill=fill, outline="", tags=tags)
    c.create_rectangle(x0, y0 + r, x0 + r, y1 - r, fill=fill, outline="", tags=tags)
    c.create_rectangle(x1 - r, y0 + r, x1, y1 - r, fill=fill, outline="", tags=tags)
    for which, x, y in (("nw", x0, y0), ("ne", x1 - r, y0), ("sw", x0, y1 - r), ("se", x1 - r, y1 - r)):
        c.create_image(x, y, image=corner(c, r, fill, bg, which), anchor="nw", tags=tags)


# ---- The keypad ----
class Keypad(object):
    """A model's keypad on its own Canvas, following its width. press(key) gets the clicked
    key's dict; hint(key) is the small PC-key text under it ("" for none); usable(key): False
    draws it dimmed and ignores it (a key the target can't press). Sticky modifiers: lit (a set
    of "2nd" / "alpha" / ...) shows which are on; local=True keeps that state here (an emulator:
    on until the next key), else the caller sets it (a real calculator: Mirror.armed)."""

    def __init__(self, parent, model, press, hint=None, usable=None, local=True, bg=None):
        self.model, self.press_cb = model, press
        self.hint = hint or (lambda k: "")
        self.usable = usable or (lambda k: True)
        self.local = local
        self.bg = bg or COL["bg"]
        self.spec = KEYPADS[model]
        self.canvas = tk.Canvas(parent, bg=self.bg, highlightthickness=0, bd=0, height=200)
        self.keys = {}     # tag -> (key, x0, y0, x1, y1, fill)
        self.lit = set()
        self.width = 0
        self.canvas.bind("<Configure>", self._configure)

    def _configure(self, ev):
        if abs(ev.width - self.width) > 2:
            self.draw(ev.width)

    def draw(self, w):
        c = self.canvas
        self.width = w
        c.delete("all")
        self.keys = {}
        c.configure(height=height_for(self.model, w))
        cw = w / float(COLS)
        kh, th_, lb, hb, gap = w * KEY_H, w * TOP_H, w * LABEL_H, w * HINT_H, w * GAP
        y = w * 0.02 + lb
        for i, k in enumerate(self.spec["top"]):
            self._key(k, i * cw, y, cw, th_, hb)
        y += th_ + hb + gap
        top_of_arrows = y
        for row in self.spec["mods"]:
            y += lb
            for i, k in enumerate(row):
                self._key(k, i * cw, y, cw, kh, hb)
            y += kh + hb + gap
        self._arrows(3 * cw, top_of_arrows, 2 * cw, y - top_of_arrows)
        for row in self.spec["rows"]:
            y += lb
            for i, k in enumerate(row):
                self._key(k, i * cw, y, cw, kh, hb)
            y += kh + hb + gap
        self.show_lit()

    def _key(self, k, x, y, cw, h, hb):
        c = self.canvas
        pad = cw * 0.08
        x0, x1, y0, y1 = int(x + pad), int(x + cw - pad), int(y), int(y + h)
        tag = "key_" + k["id"]
        ok = self.usable(k)
        fill = COL[k["kind"]] if ok else COL["disabled"]
        fg = COL.get(k["kind"] + "_fg", COL["dark_fg"]) if ok else COL["hint"]
        r = max(4, int(h * 0.30))
        rounded(c, x0, y0 + 2, x1, y1 + 2, r, COL["shadow"], self.bg, (tag,))
        rounded(c, x0, y0, x1, y1, r, fill, self.bg, (tag, tag + "_face"))
        size = max(9, int(h * (0.44 if len(k["label"]) <= 3 else 0.32)))
        c.create_text((x0 + x1) // 2, (y0 + y1) // 2, text=k["label"], fill=fg, font=(FONT, -size, "bold"),
                      tags=(tag, tag + "_text"))
        small = max(8, int(h * 0.29))
        ly = y0 - small * 0.72
        if k["s2"]:
            c.create_text(x0, ly, text=k["s2"], anchor="w", fill=COL["blue_txt"], font=(FONT, -small), tags=(tag,))
        if k["sd"]:
            mid = bool(k["s2"] or k["sa"])
            c.create_text((x0 + x1) // 2 if mid else x0, ly, text=k["sd"], anchor="center" if mid else "w",
                          fill=COL["green_txt"], font=(FONT, -small), tags=(tag,))
        if k["sa"]:
            c.create_text(x1, ly, text=k["sa"], anchor="e",
                          fill=COL["green_txt"] if self.model == "ti84" else COL["alpha_txt"],
                          font=(FONT, -small), tags=(tag,))
        hint = self.hint(k) if ok else ""
        if hint:
            c.create_text((x0 + x1) // 2, y1 + 2 + hb * 0.5, text=hint, fill=COL["hint"],
                          font=(FONT, -max(8, int(hb * 0.78))), tags=(tag,))
        self.keys[tag] = (k, x0, y0, x1, y1, fill)
        if ok:
            self._bind(tag)

    def _bind(self, tag):
        c = self.canvas
        c.tag_bind(tag, "<ButtonPress-1>", lambda e, t=tag: self.press(t))
        c.tag_bind(tag, "<Enter>", lambda e: c.configure(cursor="hand2"))
        c.tag_bind(tag, "<Leave>", lambda e: c.configure(cursor=""))

    def _arrows(self, x, y, w, h):
        c = self.canvas
        d = min(w * 0.86, h * 0.96)
        cx, cy = x + w / 2.0, y + h / 2.0
        rounded(c, cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2, d / 2, COL["plate"], self.bg, ("plate",))
        s = d * 0.27
        for name, (ax, ay) in (("up", (cx, cy - d * 0.31)), ("down", (cx, cy + d * 0.31)),
                               ("left", (cx - d * 0.31, cy)), ("right", (cx + d * 0.31, cy))):
            k = arrow_key(name)
            tag = "key_" + name
            x0, y0, x1, y1 = int(ax - s / 2), int(ay - s / 2), int(ax + s / 2), int(ay + s / 2)
            ok = self.usable(k)
            fill = COL["dark"] if ok else COL["disabled"]
            rounded(c, x0, y0, x1, y1, max(3, int(s * 0.3)), fill, COL["plate"], (tag, tag + "_face"))
            c.create_text(ax, ay, text={"up": "▲", "down": "▼", "left": "◀", "right": "▶"}[name],
                          fill=COL["dark_fg"], font=(FONT, -max(8, int(s * 0.42))), tags=(tag, tag + "_text"))
            self.keys[tag] = (k, x0, y0, x1, y1, fill)
            if ok:
                self._bind(tag)

    # ---- pressing ----
    def _paint(self, tag, colour):
        c = self.canvas
        c.delete(tag + "_over")
        k, x0, y0, x1, y1, fill = self.keys[tag]
        if colour == fill:
            return
        under = COL["plate"] if k["id"] in ARROWS else self.bg
        rounded(c, x0, y0, x1, y1, max(3, int((y1 - y0) * 0.3)), colour, under, (tag, tag + "_over"))
        c.tag_raise(tag + "_text")
        self._bind(tag)

    def press(self, tag):
        """A click on a key: the pressed look, then the callback; sticky modifiers"""
        if tag not in self.keys:
            return
        k = self.keys[tag][0]
        self._paint(tag, COL["pressed"])
        try:
            self.press_cb(k)
        finally:
            if self.local:
                if k["mod"]:
                    self.lit ^= {k["mod"]}
                elif self.lit:
                    self.lit = set()  # The next key uses 2nd / alpha up, as on the calculator
            self.canvas.after(130, self.show_lit)

    def set_lit(self, mods):
        self.lit = set(m for m in mods if m)
        self.show_lit()

    def show_lit(self):
        for tag, (k, x0, y0, x1, y1, fill) in list(self.keys.items()):
            if k["mod"] and k["mod"] in self.lit:
                self._paint(tag, mix("#ffffff", fill, 0.38))
            else:
                self._paint(tag, fill)


# ---- The emulator tab's screen ----
LCD = {"ti84": (320, 240), "ti89": (160, 100)}


def screen_fit(model, w, h, margin=16, zoom=None):
    """The emulator's screen in a w x h tab: the biggest whole zoom of its LCD that fits
    (crisp: TiEmu zooms by whole numbers, CEmu's 100 / 200 / 300 % are whole too), centred.
    zoom: that one (an emulator that can't rescale while it runs). Returns (zoom, (x, y, w, h)),
    the zoom as the emulator takes it: TiEmu's factor, CEmu's percentage."""
    lw, lh = LCD[model]
    if zoom:
        n = max(1, int(zoom) // 100) if model == "ti84" else int(zoom)
    else:
        n = max(1, min((w - 2 * margin) // lw, (h - 2 * margin) // lh, 8))
    cw, ch = lw * n, lh * n
    return (n * 100 if model == "ti84" else n), ((w - cw) // 2, (h - ch) // 2, cw, ch)

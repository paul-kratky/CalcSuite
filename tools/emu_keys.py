# SPDX-License-Identifier: MIT
"""A calculator key code -> the keys a person presses on the keypad for it, so the PC copy's
emulator can be typed into the way the real calculator is over its link.

The real calculators take their OS's key codes over USB (ti84_keys.py, ti89_keys.py): one code
types sqrt( or ≤ at once. CEmu and TiEmu only have a keypad (CalcSuite presses its keys with
the PC keys their key maps turn into calculator keys: keypad_draw's "emu"), so each code here
becomes the presses that type the same thing on the calculator itself: a 2nd or alpha (the
89's diamond, shift) and then the key, or a menu and its item (the TI-84 Plus CE's ≤ is
2nd TEST 6, as in TI's guidebook).

A press is a keypad_draw key id ("2nd", "sq", "up", ...) or "vk:NN", a PC key by its Windows
virtual-key code (TiEmu's letter keys: its key map presses alpha with the letter's key).

Tried in CalcSuite's CEmu 2.0 (TI-84 Plus CE OS 5.4) and TiEmu 3.03 (TI-89 Titanium AMS 3.10),
2026-11-28: digits, letters, 2nd and alpha keys, the 84's TEST menu items, the 89's 2nd,
diamond and shift characters (∫( ≠ ≤ < B ' ° ∠ " \\ ln( π ans(1) ℯ^( ). Pure: the self-test
runs it.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(HERE, "ti84_cli")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import ti84_keys  # noqa: E402
import ti89_keys  # noqa: E402

# ---- The TI-84 Plus CE ----
_ALPHA84 = {"A": "math", "B": "apps", "C": "prgm", "D": "inv", "E": "sin", "F": "cos", "G": "tan",
            "H": "pow", "I": "sq", "J": "comma", "K": "lpar", "L": "rpar", "M": "div", "N": "log",
            "O": "7", "P": "8", "Q": "9", "R": "mul", "S": "ln", "T": "4", "U": "5", "V": "6",
            "W": "sub", "X": "sto", "Y": "1", "Z": "2"}
_CHARS84 = {"+": ["add"], "-": ["sub"], "*": ["mul"], "/": ["div"], "^": ["pow"], "(": ["lpar"],
            ")": ["rpar"], ",": ["comma"], ".": ["dot"], "[": ["2nd", "mul"], "]": ["2nd", "sub"],
            "{": ["2nd", "lpar"], "}": ["2nd", "rpar"], " ": ["alpha", "0"], ":": ["alpha", "dot"],
            '"': ["alpha", "add"], "?": ["alpha", "neg"]}
_MATH = ["math", "wait"]
_TEST = ["2nd", "math", "wait"]
_NAMED84 = {
    "enter": ["enter"], "right": ["right"], "left": ["left"], "up": ["up"], "down": ["down"],
    "clear": ["clear"], "del": ["del"], "ins": ["2nd", "del"], "quit": ["2nd", "mode"],
    "y=": ["yequ"], "window": ["window"], "zoom": ["zoom"], "trace": ["trace"], "graph": ["graph"],
    "mode": ["mode"], "math": ["math"], "apps": ["apps"], "prgm": ["prgm"], "vars": ["vars"],
    "stat": ["stat"], "table": ["2nd", "graph"], "tblset": ["2nd", "window"], "format": ["2nd", "zoom"],
    "catalog": ["2nd", "0"], "matrix": ["2nd", "inv"], "list": ["2nd", "stat"], "test": _TEST,
    "angle": ["2nd", "apps"], "draw": ["2nd", "prgm"], "distr": ["2nd", "vars"], "calc": ["2nd", "trace"],
    "mem": ["2nd", "add"], "statplot": ["2nd", "yequ"],
    "sto": ["sto"], "neg": ["neg"], "ee": ["2nd", "comma"], "x": ["xton"], "pi": ["2nd", "pow"],
    "inverse": ["inv"], "sin": ["sin"], "cos": ["cos"], "tan": ["tan"], "square": ["sq"],
    "sqrt": ["2nd", "sq"], "ln": ["ln"], "exp": ["2nd", "ln"], "log": ["log"], "tenpower": ["2nd", "log"],
    "ans": ["2nd", "neg"], "theta": ["alpha", "3"], "i": ["2nd", "dot"], "conste": ["2nd", "div"],
    "colon": ["alpha", "dot"],
    # Menu items (OS 5.4, MathPrint): MATH 1:▶Frac ... 3:³ 4:³√( 5:ˣ√ 8:nDeriv( 9:fnInt(;
    # MATH > NUM 1:abs(; MATH > CMPLX 3:imag(; MATH > PROB 4:!; 2nd TEST 1:= ... 6:≤;
    # TEST > LOGIC 1:and 2:or 3:xor 4:not(; 2nd ANGLE 1:° 3:ʳ
    "fnint": _MATH + ["9"], "nderiv": _MATH + ["8"], "cube": _MATH + ["3"], "cuberoot": _MATH + ["4"],
    "xroot": _MATH + ["5"], "abs": _MATH + ["right", "1"], "imag": _MATH + ["right", "right", "3"],
    "factorial": _MATH + ["right", "right", "right", "4"],
    "test=": _TEST + ["1"], "test!=": _TEST + ["2"], "test>": _TEST + ["3"], "test>=": _TEST + ["4"],
    "test<": _TEST + ["5"], "test<=": _TEST + ["6"], "and": _TEST + ["right", "1"],
    "or": _TEST + ["right", "2"], "xor": _TEST + ["right", "3"], "not": _TEST + ["right", "4"],
    "degree": ["2nd", "apps", "wait", "1"], "radian": ["2nd", "apps", "wait", "3"],
}


def _table84():
    out = {}
    for ch, code in ti84_keys.CHAR.items():
        if ch.isdigit():
            seq = [ch]
        elif ch.upper() in _ALPHA84:
            seq = ["alpha", _ALPHA84[ch.upper()]]
        else:
            seq = _CHARS84.get(ch)
        if seq is not None:
            out.setdefault(code, seq)
    for name, code in ti84_keys.NAMED.items():
        seq = _NAMED84.get(name)
        if seq is not None:
            out.setdefault(code, seq)
    return out


# ---- The TI-89 Titanium ----
_SECOND, _SHIFT, _DIAMOND = 4096, 8192, 16384
# Codes a key gives by itself (keypad_draw ids)
_BASE89 = {13: "enter", 257: "back", 258: "sto", 263: "clear", 264: "esc", 265: "apps", 266: "mode",
           267: "on", 268: "f1", 269: "f2", 270: "f3", 271: "f4", 272: "f5", 277: "home", 278: "catalog",
           337: "up", 338: "left", 340: "down", 344: "right", 173: "neg", 149: "ee",
           ord("="): "eq", ord("("): "lpar", ord(")"): "rpar", ord(","): "comma", ord("/"): "div",
           ord("|"): "pipe", ord("*"): "mul", ord("-"): "sub", ord("+"): "add", ord("^"): "pow",
           ord("."): "dot", ord("x"): "x", ord("y"): "y", ord("z"): "z", ord("t"): "t"}
for _d in "0123456789":
    _BASE89[ord(_d)] = _d
# Characters and keys that are a 2nd or diamond of another key (TI's TI-89 Titanium guidebook;
# the ones marked * tried in TiEmu)
_MORE89 = {
    273: ["2nd", "f1"], 274: ["2nd", "f2"], 275: ["2nd", "f3"],            # F6 F7 F8
    259: ["2nd", "y"], 260: ["2nd", "z"], 261: ["2nd", "t"], 262: ["2nd", "x"],  # sin( cos( tan( ln(*
    276: ["2nd", "neg"],                                                    # ans(1)*
    22: ["sto"],                                                           # →
    ord("'"): ["2nd", "eq"], 176: ["2nd", "pipe"], 159: ["2nd", "ee"],     # ' ° ∠ *
    ord("{"): ["2nd", "lpar"], ord("}"): ["2nd", "rpar"], ord("["): ["2nd", "comma"],
    ord("]"): ["2nd", "div"], ord(";"): ["2nd", "9"], ord(":"): ["2nd", "4"],
    ord('"'): ["2nd", "1"], ord("\\"): ["2nd", "2"], ord("<"): ["2nd", "0"], ord(">"): ["2nd", "dot"],
    140: ["2nd", "pow"], 151: ["2nd", "catalog"],                         # π* 𝑖
    157: ["diamond", "eq"], 156: ["diamond", "0"], 158: ["diamond", "dot"],  # ≠ ≤ ≥ *
    136: ["diamond", "pow"], 190: ["diamond", "catalog"], ord("!"): ["diamond", "div"],  # θ ∞ !
    ord(" "): ["alpha", "neg"],
}
_MODS89 = ((_DIAMOND, "diamond"), (_SHIFT, "shift"), (_SECOND, "2nd"))
VK_A = 0x41


def presses_89(code):
    """A TI-89 Titanium key code -> its presses, or None"""
    if code in _MORE89:
        return list(_MORE89[code])
    if code in _BASE89:
        return [_BASE89[code]]
    base = code
    for bit, name in _MODS89:
        if base & bit and base - bit in _BASE89:
            return [name, _BASE89[base - bit]]
    if 97 <= code <= 122:  # a-z: TiEmu's letter keys (its key map presses alpha with the key)
        return ["vk:%d" % (VK_A + code - 97)]
    if 65 <= code <= 90:   # A-Z: shift, then the letter
        low = presses_89(code + 32)
        return ["shift"] + low if low else None
    return None


def presses_84(code):
    """A TI-84 Plus CE key code -> its presses, or None"""
    return list(_T84[code]) if code in _T84 else None


_T84 = _table84()

# Sequences of codes typed as one key on the calculator itself (the 89's ◆X types ℯ^( whole)
PHRASES = {"ti89": [((150, ord("^"), ord("(")), ["diamond", "x"])]}


def presses(slug, codes):
    """Key codes -> (the presses, [codes that have none]); the presses as one list"""
    out, missing = [], []
    one = presses_84 if slug == "ti84" else presses_89
    i = 0
    codes = list(codes)
    while i < len(codes):
        for seq, keys in PHRASES.get(slug, ()):
            if tuple(codes[i:i + len(seq)]) == seq:
                out += keys
                i += len(seq)
                break
        else:
            got = one(codes[i])
            if got is None:
                missing.append(codes[i])
            else:
                out += got
            i += 1
    return out, missing


def can_type(slug, code):
    return (presses_84 if slug == "ti84" else presses_89)(code) is not None

"""Self-test for remote control and captures (bench, 2026-11-28): the 89's diamond key codes and
every built-in macro's codes, the Keys panel's clickable rows and calculator keys (sticky 2nd /
alpha / diamond / ctrl / shift, Shift+Esc = QUIT), More on every model's tab, Copy screen on
the real Windows clipboard (read back, never on Tk's thread), crisp screenshots and recordings
at a whole-number scale, PPM pixels that start with a space-like byte, and the saved-file note.

    python -I tools/selftest/input_checks.py      (run_selftest.py runs it too)

No calculator: the App runs with its links faked and no USB scan.
"""

import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
for _p in (TOOLS, os.path.join(TOOLS, "nspire_cli"), os.path.join(TOOLS, "ti84_cli")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def check(ok, what):
    print("%-4s %s" % ("PASS" if ok else "FAIL", what))
    return 0 if ok else 1


# ---- Key codes: what each screen's key is on each model ----
# The codes come from the calculators' own tables: TI-OS key codes for the 84 Plus CE (TILP
# keys83p.h), AMS for the 89 (TIGCC compat.h: on the TI-89 diamond adds 16384, 2nd 4096;
# 8192 is shift), TILP keysnsp.h for the Nspire
SCREENS = {
    "ti84": {"quit": 0x40, "y=": 0x49, "window": 0x48, "graph": 0x44, "table": 0x4A,
             "mode": 0x45, "stat": 0x31, "enter": 0x05, "matrix": 0x37, "prgm": 0x2D, "mem": 0x36},
    "ti89": {"home": 277, "quit": 4096 + 264, "esc": 264, "y=": 16384 + 268, "window": 16384 + 269,
             "graph": 16384 + 270, "tblset": 16384 + 271, "table": 16384 + 272, "mode": 266,
             "var-link": 4096 + 45, "approx": 16384 + 13, "del": 16384 + 257, "ins": 4096 + 257,
             "switch": 4096 + 265, "f6": 273},
    "nspire": {"home": 0x00FD00, "a": 0x616600, "b": 0x624600, "esc": 0x1B9600, "menu": 0x003600},
}
GO_TO = {  # Each built-in "Go to" macro: its codes, in order
    "ti84": {"Home": [0x40], "Y=": [0x49], "WINDOW": [0x48], "TABLE": [0x4A], "MODE": [0x45],
             "STAT EDIT": [0x31, 0x05], "MATRIX": [0x37], "PRGM": [0x2D], "MEM": [0x36]},
    "ti89": {"Home": [277], "Y=": [16652], "WINDOW": [16653], "GRAPH": [16654], "TABLE": [16656],
             "Var-Link": [4141], "MODE": [266]},
    "nspire": {"Home": [0x00FD00], "Scratchpad: Calculate": [0x00FD00, 0x616600],
               "Scratchpad: Graph": [0x00FD00, 0x624600]},
}


def code_checks():
    import calc_models as cm
    import macros as mc
    f = 0
    for slug, table in SCREENS.items():
        calc = cm.BY_SLUG[slug]
        bad = {k: calc.code_for(k) for k, v in table.items() if calc.code_for(k) != v}
        f += check(not bad, "key codes (%s): each screen's key is the model's own code %s" % (slug, bad or ""))
    import ti89_keys
    f += check(all(v < 16384 or v - 16384 in (268, 269, 270, 271, 272, 13, 257)
                   for v in ti89_keys.NAMED.values()) and
               not any(8192 <= v < 16384 for v in ti89_keys.NAMED.values()),
               "89: no key uses 8192 (shift on an 89; TILP's table is the TI-92 Plus's)")
    for slug, table in GO_TO.items():
        got = {}
        for m in mc.builtins(slug):
            if m.get("go"):
                segs = mc.plan(slug, m["steps"])
                got[m["name"][6:]] = [c for kind, v in segs if kind == "keys" for c in v]
        f += check(got == table, "built-in Go to macros (%s): codes are the screen's keys%s" % (
            slug, "" if got == table else " (got %s)" % {k: v for k, v in got.items() if table.get(k) != v}))
    return f


# ---- The Keys panel's calculator keys and modifiers (pure) ----
def pad_checks():
    import calc_models as cm
    f = 0
    for calc in cm.CALCS:
        f += check(calc.PAD_KEYS and calc.PAD_MODS and all(calc.code_for(n) is not None for n in calc.PAD_KEYS),
                   "calculator keys (%s): every key has a code" % calc.slug)
        targets = [k for d in calc.MODIFIED.values() for v in d.values()
                   for k in (v[1] if isinstance(v, tuple) else [v])]  # A (label, [keys]) sequence too
        f += check(all(calc.code_for(v) is not None for v in targets),
                   "calculator keys (%s): every 2nd/alpha/diamond/ctrl key has a code" % calc.slug)
        rows = [k for _g, rs in calc.key_groups() for _pc, _c, k in rs if k]
        f += check(all(calc.keys_for_keysym(k) for k in rows),
                   "Keys panel (%s): every row with a PC key presses calculator keys when clicked" % calc.slug)
    f += check(cm.Ti84.modified("2nd", "mode") == "quit" and cm.Ti84.modified("2nd", "graph") == "table" and
               cm.Ti84.modified("alpha", "math") == "A" and cm.Ti84.modified("2nd", "clear") is None,
               "84: 2nd MODE = QUIT, 2nd GRAPH = TABLE, alpha MATH = A, 2nd CLEAR none")
    f += check(cm.Ti89.code_for(cm.Ti89.modified("2nd", "esc")) == 4360 and
               cm.Ti89.code_for(cm.Ti89.modified("diamond", "f3")) == 16654 and
               cm.Ti89.modified("2nd", "f1") == "f6" and cm.Ti89.modified("diamond", "esc") is None,
               "89: 2nd ESC = QUIT, diamond F3 = GRAPH, 2nd F1 = F6")
    f += check(cm.Nspire.modified("ctrl", "esc") == "ctrl+esc" and cm.Nspire.modified("ctrl", "s") == "ctrl+s" and
               cm.Nspire.modified("shift", "a") == "A" and cm.Nspire.modified("ctrl", "doc") is None,
               "Nspire: ctrl esc, ctrl S, shift a = A; ctrl doc none")
    for calc in (cm.Ti84, cm.Ti89):
        f += check(calc.shift_keys.get("Shift+Escape") == ["quit"] and
                   any(k == "Shift+Escape" for _g, rs in calc.key_groups() for _pc, _c, k in rs) and
                   calc.describe_press("Shift+Escape", "", ["quit"]) == "Shift+Esc → 2nd QUIT",
                   "%s: Shift+Esc is 2nd QUIT, shown in the Keys panel" % calc.slug)
    f += check(cm.Ti84.pad_tip("mode") == "Click to press MODE (2nd: QUIT)" and
               cm.Ti89.pad_tip("f3") == "Click to press F3 (2nd: F8, ◆: GRAPH)",
               "calculator keys: tooltips say what 2nd and diamond make of a key")
    return f


# ---- A Mirror with no link thread: arm, press, Shift+Esc ----
class _Var(object):
    def __init__(self, v):
        self.v = v

    def get(self):
        return self.v

    def set(self, v):
        self.v = v


def bare_mirror(slug):
    import calc_models as cm
    import mirror
    m = mirror.Mirror.__new__(mirror.Mirror)
    m.calc = cm.BY_SLUG[slug]
    m.session = object()
    m.keys_on = _Var(True)
    m.armed, m.armed_listeners, m.listeners = None, [], []
    m.history, m.last_press = [], _Var("")
    m.lines, m.said = [], []
    m.views = []
    m.queue = lambda line, note=None, done=None, progress=None: m.lines.append(line)
    m.set_status = lambda text: m.said.append(text)
    return m


class _Ev(object):
    def __init__(self, keysym, state=0, char=""):
        self.keysym, self.state, self.char = keysym, state, char


def mirror_key_checks():
    f = 0
    m = bare_mirror("ti84")
    m.arm("2nd")
    m.press(["mode"])
    f += check(m.lines == ["keys 40"] and m.armed is None, "84: 2nd (armed), then MODE presses QUIT (0x40); 2nd is off again")
    m.lines = []
    m.arm("2nd")
    m.arm("2nd")
    f += check(m.armed is None, "a modifier clicked twice is off")
    m.arm("2nd")
    m.press(["clear"])
    f += check(not m.lines and m.armed is None and "no such key" in m.said[-1],
               "84: 2nd CLEAR presses nothing and says why")
    m.on_key(_Ev("Escape", 0x1))
    f += check(m.lines == ["key 40"] and m.history[-1] == "2nd QUIT", "84: Shift+Esc on the PC presses 2nd QUIT")
    m.lines = []
    m.arm("2nd")
    m.on_key(_Ev("F5"))  # F5 = GRAPH; 2nd GRAPH = TABLE
    f += check(m.lines == ["key 4a"], "84: 2nd armed, then F5 on the PC presses TABLE")
    m = bare_mirror("ti89")
    m.arm("diamond")
    m.press(["f3"])
    f += check(m.lines == ["keys %x" % 16654], "89: diamond, then F3 presses GRAPH (16654)")
    m.lines = []
    m.on_key(_Ev("Escape", 0x1))
    f += check(m.lines == ["key %x" % 4360], "89: Shift+Esc presses 2nd ESC = QUIT")
    m.lines = []
    m.session = None
    m.press(["home"])
    f += check(not m.lines and "isn't connected" in m.said[-1], "a click with no calculator says so")
    m = bare_mirror("nspire")
    m.arm("ctrl")
    m.press(["esc"])
    f += check(m.lines == ["keys %06x" % 0x00EF00], "Nspire: ctrl, then esc presses ctrl esc")
    m.lines = []
    m.arm("shift")
    m.on_key(_Ev("a", 0, "a"))
    f += check(m.lines == ["key %06x" % 0x416600], "Nspire: shift armed, then a typed on the PC is A")
    return f


# ---- Captures: whole-number scales, PPM parsing, PNG and GIF sizes ----
def _png_size_and_pixel(path, x, y):
    with open(path, "rb") as fh:
        data = fh.read()
    w, h = struct.unpack(">II", data[16:24])
    idat, i = b"", 8
    while i < len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        if data[i + 4:i + 8] == b"IDAT":
            idat += data[i + 8:i + 8 + n]
        i += 12 + n
    raw = zlib.decompress(idat)
    row = raw[y * (w * 3 + 1) + 1:(y + 1) * (w * 3 + 1)]
    return w, h, row[x * 3:x * 3 + 3]


def capture_checks():
    import mirror
    import nspire_link
    import recorder
    f = 0
    d = tempfile.mkdtemp(prefix="calcsuite_captures_")
    try:
        # A frame whose first pixel bytes look like spaces (0x0c 0x20 0x0a): split() ate them
        w, h = 4, 2
        rgb = bytes([0x0c, 0x20, 0x0a, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
                     16, 17, 18, 19, 20, 21])
        ppm = os.path.join(d, "f.ppm")
        with open(ppm, "wb") as fh:
            fh.write(b"P6\n4 2\n255\n" + rgb)
        f += check(recorder.read_ppm(ppm) == (w, h, rgb), "PPM: pixels that start with space-like bytes are kept")
        png = os.path.join(d, "f.png")
        nspire_link.ppm_to_png(ppm, png, 4)
        pw, ph, px = _png_size_and_pixel(png, 3, 0)
        _w2, _h2, px2 = _png_size_and_pixel(png, 4, 7)
        f += check((pw, ph) == (16, 8) and px == rgb[:3] and px2 == rgb[15:18],
                   "screenshot PNG: 4x, nearest neighbour (each pixel a crisp 4 x 4 block)")
        for slug, want in (("ti84", 4), ("ti89", 6), ("nspire", 2)):
            m = bare_mirror(slug)
            f += check(m.capture_scale() == want, "capture scale (%s): %dx the calculator's pixels" % (slug, want))

        class View(object):
            big, zoom = True, (7, 1)
        m = bare_mirror("ti89")
        m.views = [View()]
        f += check(m.capture_scale() == 7, "capture scale: never smaller than the mirror shows it")
        View.zoom = (9, 2)  # x 4.5 on the 84: 5x
        m = bare_mirror("ti84")
        m.views = [View()]
        f += check(m.capture_scale() == 5, "capture scale: a half-step zoom (x 4.5) rounds up to 5x")
        rec = recorder.Recorder(4, gif_scale=2)
        rec.add(ppm)
        gif = rec._gif(os.path.join(d, "r.gif"), [0.5])
        with open(gif, "rb") as fh:
            gw, gh = struct.unpack("<HH", fh.read(10)[6:10])
        f += check((gw, gh) == (8, 4) and rec.scale == 4, "recording: the GIF at its own scale, the MP4's kept")
        src = open(recorder.__file__, encoding="utf-8").read()
        f += check("flags=neighbor" in src and "self.scale, self.scale" in src,
                   "recording: the MP4 is enlarged by ffmpeg with nearest neighbour")
        f += check(mirror.recording_names(["x/ti84-1.mp4", "x/ti84-1.gif"]) == "ti84-1 (GIF and MP4)",
                   "recording: its note names the file and the kinds")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return f


# ---- The clipboard: a DIB built right, put on the real clipboard and read back ----
CLIP_SCRIPT = r'''
import sys, time, ctypes
sys.path[:0] = [%(tools)r]
import tkinter as tk
import win_clipboard as wc
r = tk.Tk(); r.geometry("160x60+40+40")
try:
    prev = r.clipboard_get()
except tk.TclError:
    prev = None
r.clipboard_clear(); r.clipboard_append("calcsuite selftest"); r.update()  # Tk owns the clipboard
ticks = [0]
def tick():
    ticks[0] += 1
    r.after(1, tick)
r.after(1, tick)
rgb = bytes(range(256)) * (160 * 100 * 3 // 256) + bytes(160 * 100 * 3 %% 256)
want = wc.make_dib(160, 100, rgb, 6)
out = {}
def during_menu():  # Copy screen from a menu: Tk runs its timers in the menu's own loop
    wc.put_dib(want, lambda err: out.setdefault("err", err))
    t0 = time.time()
    while "err" not in out and time.time() - t0 < 10:
        r.update()
        time.sleep(0.01)
    ctypes.windll.user32.EndMenu()
m = tk.Menu(r, tearoff=0); m.add_command(label="Copy screen")
def post():
    r.after(300, during_menu)
    m.tk_popup(60, 60)
    r.after(100, finish)
def finish():
    got = wc.read_dib()
    print("ERR" if out.get("err") else "SET", out.get("err"))
    print("SAME" if got == want else "DIFF %%s %%s" %% (len(got or b""), len(want)))
    if prev is not None:
        r.clipboard_clear(); r.clipboard_append(prev); r.update()
    r.destroy()
r.after(200, post)
r.after(20000, r.destroy)
r.mainloop()
print("ENDED")
'''


def clipboard_checks():
    import win_clipboard as wc
    f = 0
    rgb = bytes([255, 0, 0, 0, 255, 0, 0, 0, 255])  # 3 x 1: red, green, blue
    dib = wc.make_dib(3, 1, rgb, 2)
    head = struct.unpack("<IiiHHIIiiII", dib[:40])
    stride = (6 * 3 + 3) & ~3
    f += check(head[:5] == (40, 6, 2, 1, 24) and head[6] == stride * 2 and len(dib) == 40 + stride * 2 and
               dib[40:46] == b"\x00\x00\xff" * 2 and dib[46:52] == b"\x00\xff\x00" * 2,
               "clipboard picture: a 24-bit DIB, bottom row first, BGR, rows padded, 2x crisp")
    try:
        wc.make_dib(3, 2, rgb, 1)
        f += check(False, "clipboard picture: a frame cut short is refused")
    except ValueError:
        f += check(True, "clipboard picture: a frame cut short is refused")
    if sys.platform != "win32":
        print("SKIP the real clipboard (not Windows)")
        return f
    d = tempfile.mkdtemp(prefix="calcsuite_clip_")
    try:
        script = os.path.join(d, "clip.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write(CLIP_SCRIPT % {"tools": TOOLS})
        try:
            p = subprocess.run([sys.executable, "-I", script], capture_output=True, text=True, timeout=60)
            out = p.stdout
        except subprocess.TimeoutExpired:
            out, p = "timed out", None
        ok = p is not None and p.returncode == 0 and "SET None" in out and "SAME" in out and "ENDED" in out
        f += check(ok, "Copy screen: a 960 x 600 picture on the real Windows clipboard (Tk owning it, from a "
                   "menu) and read back the same; the process lives on")
        if not ok:
            print(out, p.stderr if p is not None else "", "exit", p.returncode if p is not None else None)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return f


# ---- The window: Keys panel clicks, More on every tab, Copy screen, Screenshot's note ----
def window_checks():
    try:
        import tkinter as tk
        import ctypes
        import mirror
        import nspire_link
        import macros_ui
        import toast
    except Exception as e:
        print("SKIP the window (%s)" % e)
        return 0

    class NoCalc(object):
        def __init__(self, *a, **k):
            raise nspire_link.LinkError(4, ["ERR faked: no calculator (selftest)"])
    f = 0
    saved = (mirror.App.scan_loop, nspire_link.Session, mirror.Mirror.check_driver, macros_ui.box_for,
             mirror.KIT)
    d = tempfile.mkdtemp(prefix="calcsuite_input_win_")
    mirror.App.scan_loop = lambda self: None
    nspire_link.Session = NoCalc
    mirror.Mirror.check_driver = lambda self: None
    orig_box = macros_ui.box_for
    macros_ui.box_for = lambda m, folder=None: orig_box(m, folder or d)
    mirror.KIT = d  # Screenshots go to <d>/captures
    try:
        app = mirror.App()
    except Exception as e:
        (mirror.App.scan_loop, nspire_link.Session, mirror.Mirror.check_driver, macros_ui.box_for,
         mirror.KIT) = saved
        print("SKIP the window (no window: %s)" % e)
        return 0
    try:
        root = app.root
        root.geometry("1400x860+0+0")
        for calc in mirror.CALCS:
            app.add(calc)
        root.update()
        for calc in mirror.CALCS:
            tab, m = app.tabs[calc.pid], app.mirrors[calc.pid]
            said = []
            m.set_status = lambda t, o=m.set_status, s=said: (s.append(t), o(t))
            app.show_tab(calc.pid)
            root.update()
            keys = tab.panel.sections.get("Keys")
            f += check(keys is not None and len(keys.pad) == len(calc.PAD_KEYS) and
                       set(keys.mod_buttons) == {mod for _l, mod in calc.PAD_MODS} and
                       set(keys.rows) == {k for _g, rs in calc.key_groups() for _pc, _c, k in rs if k},
                       "Keys panel (%s): the calculator keys and every PC-key row are clickable" % calc.slug)
            keysym = calc.menus[0]
            keys.click_row(keysym)
            f += check(said and "isn't connected" in said[-1],
                       "Keys panel (%s): a click with no calculator says it isn't connected" % calc.slug)
            mod = calc.PAD_MODS[0][1]
            m.arm(mod)
            root.update()
            f += check(str(keys.mod_buttons[mod].cget("bg")) == mirror.th.ACCENT and keys.armed_note.cget("text"),
                       "Keys panel (%s): an armed modifier is lit and says so" % calc.slug)
            m.arm(None)
            # More: its entries, posted and closed (on every model)
            labels = [tab.more.entrycget(i, "label") for i in range(int(tab.more.index("end")) + 1)
                      if tab.more.type(i) == "command"]
            posted = []
            root.after(400, lambda: (posted.append(1), ctypes.windll.user32.EndMenu()))
            tab.show_more()
            root.update()
            f += check(labels[:3] == ["Copy screen", "Paste text", "Reconnect"] and posted,
                       "More (%s): Copy screen, Paste text, Reconnect...; it opens and closes" % calc.slug)
            # Copy screen and Screenshot on a faked frame
            w, h = (160, 100) if calc.slug == "ti89" else (320, 240)
            with open(m.frame_path, "wb") as fh:
                fh.write(b"P6\n%d %d\n255\n" % (w, h) + bytes([0x20, 0x0c, 0x80]) * (w * h))
            tab.more.invoke(0)
            t0 = time.time()
            while time.time() - t0 < 10 and not any("Screen copied" in t or "Couldn't" in t for t in said):
                mirror_pump(root)
            f += check(any("Screen copied (%d x %d)" % (w * m.capture_scale(), h * m.capture_scale()) in t
                           for t in said),
                       "More > Copy screen (%s): copied at the capture scale, the window lives on" % calc.slug)
            tab.main_buttons["Screenshot"].invoke()
            mirror_pump(root)
            note = toast.current(tab.frame.winfo_toplevel())
            shots = sorted(os.listdir(os.path.join(d, "captures")))
            f += check(note is not None and note.text.startswith("Saved screenshot: " + calc.slug) and
                       hasattr(note, "link") and shots and shots[-1].startswith(calc.slug) and
                       any(t.startswith("Saved screenshot: " + calc.slug) for t in said),
                       "Screenshot (%s): a note with Open folder, the status line names the file" % calc.slug)
            if os.environ.get("CALCSUITE_SHOTS"):
                _shot(root, os.path.join(os.environ["CALCSUITE_SHOTS"], "input-%s.png" % calc.slug))
            try:
                os.remove(m.frame_path)
            except OSError:
                pass
        note = toast.show(root, "Couldn't save the recording: disk full", error=True)
        f += check(str(note.cget("highlightbackground")) == mirror.th.RED and not hasattr(note, "link"),
                   "a failed save: a red note, no Open folder")
    finally:
        for m in list(app.mirrors.values()):  # The link threads end before the real link is back
            m.running = False
        time.sleep(0.6)
        (mirror.App.scan_loop, nspire_link.Session, mirror.Mirror.check_driver, macros_ui.box_for,
         mirror.KIT) = saved
        mirror.APP = None
        try:
            app.root.destroy()
        except Exception:
            pass
        shutil.rmtree(d, ignore_errors=True)
    return f


def mirror_pump(root, seconds=0.3):
    import mirror
    t0 = time.time()
    while time.time() - t0 < seconds:
        while not mirror._TK_QUEUE.empty():
            fn, args = mirror._TK_QUEUE.get()
            fn(*args)
        root.update()
        time.sleep(0.02)


def _shot(root, path):
    try:
        from PIL import ImageGrab
        root.update()
        x, y, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
        ImageGrab.grab((x, y, x + w, y + h), all_screens=True).save(path)
    except Exception as e:
        print("note: no screenshot (%s)" % e)


def shortcut_menu_checks():
    """alpha + the CE's top row (its OS 5 shortcut menus, no link key code of their own) goes
    through the full menus: alpha Y= is MATH then left (the FRAC tab) (bench, 2026-11-28)"""
    from calc_models import Ti84
    f = 0
    f += check(Ti84.modified_keys("alpha", "y=") == ["math", "left"],
               "CE alpha + Y=: the FRAC menu as MATH, left (FRAC tab)")
    f += check(Ti84.modified_keys("alpha", "trace") == ["vars", "right"] and
               Ti84.modified_keys("alpha", "window") == ["math"],
               "CE alpha + TRACE: VARS, Y-VARS tab; alpha + WINDOW: MATH")
    f += check(Ti84.modified_keys("alpha", "zoom") is None and Ti84.modified("alpha", "y=") is None,
               "CE alpha + ZOOM (quick matrix) has no route; modified() stays single-key")
    f += check(Ti84.modified_keys("2nd", "mode") == ["quit"] and Ti84.modified_keys("alpha", "math") == ["A"],
               "CE single-key combinations unchanged (2nd MODE = QUIT, alpha MATH = A)")
    f += check("FRAC menu" in Ti84.pad_tip("y="), "CE Keys panel tooltip names the FRAC menu")
    return f


def main():
    f = code_checks() + shortcut_menu_checks()
    f += pad_checks()
    f += mirror_key_checks()
    f += capture_checks()
    f += clipboard_checks()
    f += window_checks()
    return f


if __name__ == "__main__":
    n = main()
    print("\n%s" % ("ALL PASSED" if not n else "%d FAILURE(S)" % n))
    sys.exit(1 if n else 0)

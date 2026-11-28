"""The PC copy tab's side panel with the emulator as its target, without a real CEmu or TiEmu:

- emu_keys: every Symbols button, the Functions panel's key plans (the 84), the built-in
  macros and the editor's run keys become keypad presses; the presses for some known codes
- emu_target: keys go to the emulator's window as its key map's PC keys, in order; ls answers
  an empty list; CEmu gets files through its command line (--id, --send, --no-reset) and a
  program started with --launch; TiEmu through its Quick send file (a TI-89 group read back)
  and F10; the mouse (wheel, clicks, a toolbar tab)
- emu_tabs: the screen's zoom for a tab's size (Fit, picked, never more than fits), the
  clock in CEmu's saved state, the side panel's sections (no Files, Data, Info; no Get all)
- emu_mouse: what the hook takes, double clicks, the picture shrunk by the zoom
- emulator_files: TiEmu's Quick send in its tiemu.ini
- macros_ui: the calculator's tab and its PC copy's share the model's macros
- editor: the PC copies are Send to targets next to the calculators

    python -I tools/selftest/emu_panel_checks.py
"""

import os
import shutil
import struct
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)


def check(ok, what):
    print("%-4s %s" % ("PASS" if ok else "FAIL", what))
    return 0 if ok else 1


# ---- emu_keys ----
def keys_checks():
    import calc_models
    import emu_keys as ek
    import macros
    import reference
    f = 0
    f += check(ek.presses("ti84", [0xFE0F])[0] == ["2nd", "math", "wait", "6"],
               "84 keys: <= is 2nd TEST 6 (the menu given time to open)")
    f += check(ek.presses("ti84", [0x9A, 0xBE, 0x40])[0] == ["alpha", "math", "2nd", "sq", "2nd", "mode"],
               "84 keys: A is alpha MATH, sqrt( is 2nd x^2, QUIT is 2nd MODE")
    f += check(ek.presses("ti89", [4151, 97, 65, 156, 16652])[0] ==
               ["2nd", "7", "vk:65", "shift", "vk:65", "diamond", "0", "diamond", "f1"],
               "89 keys: integral 2nd 7, a (TiEmu's A key), A (shift), <= (diamond 0), Y= (diamond F1)")
    f += check(ek.presses("ti89", [150, ord("^"), ord("(")])[0] == ["diamond", "x"],
               "89 keys: e^( is one key (diamond X), not e ^ (")
    f += check(ek.presses("ti89", [142])[1] == [142], "89 keys: Sigma (no key of its own) is said to be missing")
    bad = []
    for slug in ("ti84", "ti89"):
        calc = calc_models.BY_SLUG[slug]
        for sym, _w, keys, _n in calc.SYMBOLS:
            if keys is None or (slug == "ti89" and "sigma" in keys):  # Sigma: the CHAR menu only
                continue
            codes = calc_models.symbol_codes(calc, keys)
            if ek.presses(slug, codes)[1]:
                bad.append((slug, sym))
        for m in macros.BUILTIN[slug]:
            codes = [macros.code_of(slug, s["key"]) for s in m["steps"]]
            if ek.presses(slug, codes)[1]:
                bad.append((slug, m["name"]))
    ref = reference.load("ti84")
    for e in ref.get("entries") or ref.get("commands") or []:
        kind, what, _n = reference.insert_plan("ti84", e)
        if kind == "keys":
            codes = [calc_models.Ti84.resolve(k) for k in what]
            if None in codes or ek.presses("ti84", codes)[1]:
                bad.append(("ti84", e["name"]))
    f += check(not bad, "every Symbols button, built-in macro and 84 Functions key plan types on the keypad%s" % (
        ": not %s" % ascii(bad[:6]) if bad else ""))
    import keypad_draw as kd
    ids = {s: {k["id"] for k in kd.all_keys(s)} for s in ("ti84", "ti89")}
    unknown = set()
    for slug, table in (("ti84", ek._T84.values()), ("ti89", list(ek._BASE89.values()) + [x for v in ek._MORE89.values()
                                                                                          for x in v])):
        for seq in table:
            for p in (seq if isinstance(seq, list) else [seq]):
                if p != "wait" and not p.startswith("vk:") and p not in ids[slug]:
                    unknown.add((slug, p))
    f += check(not unknown, "every press is a key of the drawn keypad%s" % (": not %s" % sorted(unknown) if unknown else ""))
    return f


# ---- emu_target ----
class FakeWin(object):
    def __init__(self):
        self.posted, self.typed, self.focused = [], [], 0
        self.u = self

    def alive(self, hwnd):
        return True

    def post_key(self, hwnd, vk, up=False):
        self.posted.append((vk, up))
        return True

    def send_key(self, vk, shift=False, up=False):
        self.typed.append((vk, shift, up))
        return True

    def GetAsyncKeyState(self, vk):
        return 0


class FakeSession(object):
    def __init__(self):
        import emu_host as eh
        self.state, self.hwnd = eh.EMBEDDED, 77

    def running(self):
        return True

    def focus(self):
        return True

    def fit(self):
        pass


class FakeApp(object):
    def __init__(self, root):
        self.root = root
        self.current = None


class FakeTab(object):
    def __init__(self, root, slug, rom=None):
        import tkinter as tk
        import emu_tabs
        self.app = FakeApp(root)
        self.slug, self.spec = slug, emu_tabs.SPECS[slug]
        self.key, self.name = self.spec["key"], self.spec["emulator"]
        self.frame = tk.Frame(root)
        self.status = tk.StringVar(master=self.frame, value="")
        self.session, self.win, self.rom, self.gone = FakeSession(), FakeWin(), rom, False

    def press_calc_key(self, k):
        pass


def wait_for(root, cond, s=8):
    t0 = time.time()
    while time.time() - t0 < s and not cond():
        root.update()
        time.sleep(0.01)
    return cond()


def target_checks(root):
    import emu_target as et
    import emu_host as eh
    import calc_files as cf
    import calc_models
    import emulator_files
    import pc_copy
    f = 0
    saved = (et.HOLD_S, et.GAP_S, et.MENU_WAIT_S, eh.popen_detached, pc_copy.cemu_path,
             emulator_files.tiemu_quicksend_file)
    tmp = tempfile.mkdtemp(prefix="zz_emupanel_")
    try:
        et.HOLD_S = et.GAP_S = et.MENU_WAIT_S = 0.0
        tab = FakeTab(root, "ti84")
        t = et.EmuTarget(tab)
        f += check(t.calc.title == "TI-84 Plus CE (PC copy)" and t.calc.slug == "ti84" and t.connected(),
                   "target: the 84's model titled as the PC copy; connected while CEmu runs")
        done = []
        t.queue("keys %x %x" % (0x9A, 0xFE0F), None, lambda c, l: done.append(c))
        wait_for(root, lambda: done)
        downs = [vk for vk, up in tab.win.posted if not up]
        f += check(done == [0] and downs == [0xDE, 0x41, 0xBA, 0x41, 0x36],
                   "target: A <= pressed in CEmu as ' A ; A 6 (alpha MATH, 2nd MATH 6), each released")
        tab.win.posted[:] = []
        done[:] = []
        t.queue("key %x" % 0xB4, None, lambda c, l: done.append(c))  # X,T,theta,n: CEmu's _ (shifted)
        wait_for(root, lambda: done)
        f += check(tab.win.typed == [(0xBD, True, False), (0xBD, True, True)] and not tab.win.posted,
                   "target: a shifted CEmu key (X,T,theta,n is _) is typed for real with Shift")
        res = []
        t.queue("ls", None, lambda c, l: res.append((c, l)))
        t.queue("keys fffff", None, lambda c, l: res.append((c, l)))
        wait_for(root, lambda: len(res) == 2)
        f += check(res[0] == (0, []) and res[1][0] != 0 and res[1][1][0].startswith("ERR"),
                   "target: ls answers an empty list; a key the keypad can't type is refused")
        # CEmu: files and a program started through its command line
        cmds = []

        class P(object):
            def wait(self, timeout=None):
                return 0
        eh.popen_detached = lambda cmd, env=None: cmds.append(cmd) or P()
        pc_copy.cemu_path = lambda: "C:\\zz\\CEmu.exe"
        prog = os.path.join(tmp, "ZZHI.8xp")
        with open(prog, "wb") as fh:
            fh.write(cf.program_8xp('Disp "HI"', "ZZHI"))
        got = []
        t.send_files([prog], lambda ok, msg: got.append((ok, msg)))
        t.queue("launch ZZHI", None, lambda c, l: got.append(c))
        wait_for(root, lambda: len(got) == 2)
        import emu_tabs
        f += check(cmds and cmds[0][:3] == ["C:\\zz\\CEmu.exe", "--id", emu_tabs.CEMU_ID] and
                   cmds[0][3:] == ["--send", os.path.normpath(prog), "--no-reset"] and got[0][0],
                   "target: CEmu gets files with --id CalcSuite --send FILE --no-reset")
        f += check(len(cmds) == 2 and cmds[1][3:] == ["--launch", "ZZHI"] and got[1] == 0,
                   "target: the editor's Send and run starts the program with CEmu's --launch")
        # The mouse: a real tab's rules
        tab.win.posted[:] = []
        t.on_wheel(-240, False)
        t.on_button("right")
        wait_for(root, lambda: len([1 for _v, up in tab.win.posted if not up]) >= 3)
        downs = [vk for vk, up in tab.win.posted if not up]
        f += check(downs == [0x28, 0x28, 0x1B], "mouse: the wheel down twice is down down, a right click CLEAR (84)")
        t.stop()
        # TiEmu: Quick send
        tab9 = FakeTab(root, "ti89")
        t9 = et.EmuTarget(tab9)
        qs = os.path.join(tmp, "send", "calcsuite-send.89g")
        emulator_files.tiemu_quicksend_file = lambda run_root=None: qs
        p1, p2 = os.path.join(tmp, "zza.89p"), os.path.join(tmp, "zzb.89p")
        for p, n in ((p1, "zza"), (p2, "zzb")):
            with open(p, "wb") as fh:
                fh.write(cf.program_89p("%s()\nPrgm\nDisp \"hi\"\nEndPrgm" % n, n)[2])
        got = []
        t9.send_files([p1, p2], lambda ok, msg: got.append((ok, msg)))
        wait_for(root, lambda: got)
        try:
            names = [n for _f, n, _t, _a, _d in cf.read_ti89(open(qs, "rb").read())]
        except (OSError, ValueError):
            names = []
        f += check(got and got[0][0] and names == [b"zza", b"zzb"] and
                   [vk for vk, up in tab9.win.posted if not up] == [0x79],
                   "target: TiEmu gets the files as one TI-89 group in its Quick send file, then F10")
        tab9.win.posted[:] = []
        got = []
        t9.queue("setclock", None, lambda c, l: got.append(c))
        wait_for(root, lambda: got)
        try:
            ent = cf.read_ti89(open(qs, "rb").read())
        except (OSError, ValueError):
            ent = []
        tt = time.mktime((2026, 11, 28, 18, 30, 5, 0, 0, -1))
        f += check(got == [0] and len(ent) == 1 and ent[0][1:3] == (b"clock", 0x18) and
                   [vk for vk, up in tab9.win.posted if not up] == [0x79] and
                   et.clock_data_89(tt) == bytes((0, 0, 7, 234, 11, 28, 18, 30, 5, 1, 12, 255)),
                   "clock: TiEmu's 89 gets the PC's date and time as TI's link sets it (Clock, type 0x18) by Quick send")
        tab9.win.posted[:] = []
        frame = (160, 100, bytes(160 * 100 * 3))
        t9.on_click(30, 5)  # No picture: six equal tabs, x 30 is F2
        t9.on_button("middle")
        wait_for(root, lambda: len([1 for _v, up in tab9.win.posted if not up]) >= 2)
        f += check([vk for vk, up in tab9.win.posted if not up] == [0x71, 0x24] and
                   calc_models.Ti89.click(30, 50, frame) is None,
                   "mouse: a click on the 89's toolbar presses its F key (F2), the middle button HOME")
        t9.stop()
    finally:
        (et.HOLD_S, et.GAP_S, et.MENU_WAIT_S, eh.popen_detached, pc_copy.cemu_path,
         emulator_files.tiemu_quicksend_file) = saved
        shutil.rmtree(tmp, ignore_errors=True)
    return f


# ---- emu_tabs: zoom, clock ----
def tab_checks():
    import emu_tabs as et
    f = 0
    f += check(et.pick_zoom("ti84", "fit", 672, 671) == 200 and et.pick_zoom("ti84", "fit", 1382, 911) == 300 and
               et.pick_zoom("ti84", "fit", 2862, 1271) == 400 and et.pick_zoom("ti84", "fit", 300, 200) == 100,
               "zoom: CEmu's screen at 200 % in a 1210 x 800 window's tab, 300 % at 1920 x 1040, 400 % at the most")
    f += check(et.pick_zoom("ti89", "fit", 672, 671) == 4 and et.pick_zoom("ti89", "fit", 1382, 911) == 8 and
               et.pick_zoom("ti89", 3, 1382, 911) == 3 and et.pick_zoom("ti84", 4, 672, 671) == 200,
               "zoom: TiEmu's 4x and 8x; a picked size stays, never more than fits")
    f += check(et.zoom_text("ti84", 200, "fit") == "Fit 200%" and et.zoom_text("ti89", 3, 3) == "3x",
               "zoom: the bar says Fit 200% or the size picked")
    rtc = bytes((149, 0, 22, 13, 0)) + bytes(9) + struct.pack("<HHH", 0, 5511, 0) + et.RTC_REVISION
    image = b"\xCE\xCE\x17\x00" + bytes(1000) + et.RTC_REVISION + bytes(50) + rtc + bytes(300)
    off = et.find_rtc(image)
    t = time.mktime((2026, 11, 28, 18, 9, 42, 0, 0, -1))
    new = et.set_rtc(image, t)
    f += check(off == image.index(rtc) and list(new[off + 2:off + 5]) == [42, 9, 18] and len(new) == len(image) and
               new[:off + 2] == image[:off + 2] and new[off + 5:] == image[off + 5:],
               "clock: CEmu's saved clock found (not a stray revision) and set to the PC's time of day, nothing else")
    try:
        et.set_rtc(bytes(500))
        ok = False
    except ValueError:
        ok = True
    f += check(ok, "clock: a saved state without a clock is left alone (ValueError)")
    return f


def mouse_checks():
    import emu_mouse as em
    f = 0
    f += check(em.decide(em.WM_MOUSEWHEEL, True) == (True, "wheel") and em.decide(em.WM_RBUTTONDOWN, True) ==
               (True, "right") and em.decide(em.WM_RBUTTONUP, True) == (True, None) and
               em.decide(em.WM_LBUTTONDOWN, True) == (False, "left") and
               em.decide(em.WM_MOUSEWHEEL, False) == (False, None) and em.decide(em.WM_MOUSEMOVE, True) == (False, None),
               "hook: takes the wheel and right / middle buttons over the screen only; left clicks go on")
    d = em.DoubleClicks(ms=500, dx=4, dy=4)
    d.ms, d.dx, d.dy = 500, 4, 4
    f += check(not d.press(10, 10, 1000) and d.press(12, 11, 1300) and not d.press(12, 11, 1400) and
               not d.press(40, 11, 1500), "hook: two quick clicks close together are a double click")
    px = bytearray(4 * 4 * 4)
    for y in range(4):
        for x in range(4):
            i = (y * 4 + x) * 4
            px[i:i + 4] = bytes((x * 10, y * 10, 99, 0))
    w, h, rgb = em.shrink(bytes(px), 4, 4, 2)
    f += check((w, h) == (2, 2) and rgb[:3] == bytes((99, 10, 10)),
               "hook: the screen's picture shrunk by the zoom (each block's middle pixel, as RGB)")
    return f


def ini_checks():
    import emulator_files as ef
    tmp = tempfile.mkdtemp(prefix="zz_emupanel_")
    try:
        ini = os.path.join(tmp, "tiemu.ini")
        with open(ini, "w") as fh:
            fh.write("version=3.03\nqs_enabled=0\nqs_file=old\ncpu_rate=-1\n")
        ef.set_tiemu_ini(ini, "C:\\zz\\a.img", skin=False, zoom=3, quicksend="C:\\zz\\send.89g")
        text = open(ini, encoding="latin-1").read()
        return check("qs_enabled=1" in text and "qs_file=C:\\zz\\send.89g" in text and "qs_file=old" not in text and
                     "cpu_rate=-1" in text and text.count("qs_enabled") == 1,
                     "tiemu.ini: Quick send on with CalcSuite's file (F10 sends it), TiEmu's other settings kept")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def panel_checks(root):
    import emu_tabs
    import emu_target as et
    import macros_ui
    import ui_panels as up
    f = 0
    tmp = tempfile.mkdtemp(prefix="zz_emupanel_")
    saved_box = macros_ui.box_for
    try:
        tab = FakeTab(root, "ti84")
        tab.target = et.EmuTarget(tab)
        macros_ui.box_for = lambda m, folder=None: saved_box(m, tmp)
        panel = emu_tabs.EmuPanel(root, tab)
        for name in emu_tabs.EmuPanel.SECTIONS:
            panel.show(name)
            root.update()
        progs = panel.sections["Get programs"]
        texts = [w.cget("text") for w in progs.bar.winfo_children()]
        f += check(set(panel.SECTIONS) == {"Keypad", "Keys", "Symbols", "Functions", "Get programs", "Macros", "Guide"}
                   and "Get all..." not in texts and "Download and send" in texts and progs.m is tab.target,
                   "panel: Symbols, Functions, Get programs and Macros on the PC copy's tab (no Files, Data, Info, "
                   "Get all); their target is the emulator")
        f += check(panel.sections["Guide"].m is None and up.calc_key(tab.target) == "emu:ti84",
                   "panel: the PC copies guide has no Send; the PC copy's sent marks are its own")
        sec = panel.sections["Macros"]
        f += check(any(m["name"] == "Go to MODE" for m in sec.box.macros) and "straight into the emulator" in
                   sec.rec_note.get(), "panel: the 84's macros (Go to ...) and how recording works on a PC copy")
        # The calculator's tab and the PC copy's share the macros file
        class M(object):
            pass
        real = M()
        import calc_models
        real.calc = calc_models.Ti84
        a = macros_ui.MacroBox(real, tmp)
        b = sec.box
        import macros as mc
        a.macros.append(mc.new_macro("ti84", "zz shared", [{"key": "enter", "wait_ms": 0}]))
        a.store()
        f += check(any(m["name"] == "zz shared" for m in b.macros),
                   "macros: one saved on the calculator's tab shows on the PC copy's at once")
        tab.target.stop()
    finally:
        macros_ui.box_for = saved_box
        shutil.rmtree(tmp, ignore_errors=True)
    return f


def editor_checks():
    import editor
    import calc_models

    class T(object):
        def __init__(self, slug, emu, on):
            self.calc = calc_models.BY_SLUG[slug]
            if emu:
                import emu_target
                self.calc = emu_target.model_for(slug)
                self.is_emulator = True
            self.on, self.info = on, {}

        def connected(self):
            return self.on

    class Ed(object):
        pass
    ed = Ed()
    real84, emu84, emu89 = T("ti84", False, True), T("ti84", True, True), T("ti89", True, False)
    ed.mirrors = [emu84, real84, emu89]
    out = editor.Editor._targets(ed)
    labels = [l for l, _m, _g in out]
    ok = labels[0] == "TI-84 Plus CE" and labels[1] == "TI-84 Plus CE (PC copy)" and \
        labels[2] == "TI-89 Titanium (PC copy) - not running" and "TI-89 Titanium (not plugged in)" in labels
    f = check(ok, "editor: Send to lists the PC copies after the calculators (a closed one: not running)")
    ed.target = lambda: emu84
    ed.lang = "ti84"
    f += check(editor.Editor.run_keys(ed, emu84, "ZZHI") == ["launch ZZHI"],
               "editor: Send and run on CEmu starts the program with its own --launch")
    return f


def main():
    f = keys_checks() + tab_checks() + mouse_checks() + ini_checks() + editor_checks()
    try:
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
    except Exception as e:
        print("SKIP the panel and the target (no Tk here: %s)" % e)
        return f
    try:
        f += target_checks(root)
        f += panel_checks(root)
    finally:
        try:
            root.destroy()
        except Exception:
            pass
    return f


if __name__ == "__main__":
    n = main()
    print("ALL PASSED" if not n else "%d FAILED" % n)
    sys.exit(1 if n else 0)

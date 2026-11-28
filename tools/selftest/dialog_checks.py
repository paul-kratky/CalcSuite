"""The dark boxes (dark_dialogs.py: the same answers as Tk's messagebox and simpledialog, modal,
gone after, long text wrapped, installed in place of Tk's) and the PC copy tab's start page
(a ROM found elsewhere on this PC, Make a PC copy, Import a ROM file), with fake folders, the USB
scan faked and no calculator touched.

    python -I tools/selftest/dialog_checks.py
"""

import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(KIT, "tools"))
sys.path.insert(0, HERE)


def check(ok, what):
    print("%-4s %s" % ("PASS" if ok else "FAIL", what))
    return 0 if ok else 1


def when_open(root, fn, out=None):
    """fn(box) once the next box is on screen and has the grab (polled: no focus or keys needed)"""
    import dark_dialogs as dd

    def poll():
        w = dd.current
        try:
            ready = w is not None and w.winfo_exists() and w.winfo_viewable() and w.grab_current() is w
        except Exception:
            ready = False
        if ready:
            if out is not None:
                out.append(w)
            root.after(30, lambda: fn(dd.current_box))
        else:
            root.after(30, poll)
    root.after(30, poll)


def tk_answer(name, button, **options):
    """What Tk's own function answers when that button is pressed (its _show faked)"""
    import tkinter.messagebox as mb
    import dark_dialogs as dd
    saved = mb._show
    mb._show = lambda *a, **k: button
    try:
        return dd.ORIGINAL[name]("t", "m", **options)
    finally:
        mb._show = saved


KINDS = {"showinfo": "ok", "showwarning": "ok", "showerror": "ok", "askquestion": "yesno",
         "askokcancel": "okcancel", "askyesno": "yesno", "askyesnocancel": "yesnocancel",
         "askretrycancel": "retrycancel"}
TK_DEFAULT = {"ok": "ok", "okcancel": "ok", "yesno": "yes", "yesnocancel": "yes", "retrycancel": "retry"}


def box_checks():
    try:
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
    except Exception as e:
        print("SKIP the dark boxes (no Tk here: %s)" % e)
        return 0
    import tkinter.messagebox as mb
    import tkinter.simpledialog as sd
    import dark_dialogs as dd
    import ui_theme as th
    f = 0
    try:
        # Installed in place of Tk's, and only where Tk's own was there
        dd.uninstall()
        stand_in = lambda *a, **k: "zz"  # noqa: E731
        mb.askyesno = stand_in
        dd.install()
        f += check(mb.askyesno is stand_in and mb.askokcancel is dd.askokcancel and sd.askstring is dd.askstring,
                   "dark boxes: install() replaces Tk's functions, a stand-in put there first stays")
        mb.askyesno = dd.ORIGINAL["askyesno"]
        dd.install()
        dd.install()
        f += check(dd.installed(), "dark boxes: every messagebox and simpledialog function is ours (install twice is fine)")

        # Each button, Enter and Esc: the same answer as Tk's
        bad = []
        opened = []
        for name, kind in KINDS.items():
            fn = getattr(mb, name)
            for button in dd.BUTTONS[kind]:
                when_open(root, lambda box, b=button: box.buttons[b].invoke(), opened)
                got = fn("Title", "A message", parent=root)
                if got != tk_answer(name, button) or type(got) is not type(tk_answer(name, button)):
                    bad.append((name, button, got))
            when_open(root, lambda box: box.enter(), opened)
            got = fn("Title", "Enter", parent=root)
            if got != tk_answer(name, TK_DEFAULT[kind]):
                bad.append((name, "Enter", got))
            when_open(root, lambda box: box.escape(), opened)
            got = fn("Title", "Esc", parent=root)
            if got != tk_answer(name, dd.escape_answer(kind)):
                bad.append((name, "Esc", got))
        f += check(not bad, "dark boxes: every function gives Tk's answer for each button, Enter and Esc %s" % (bad or ""))
        f += check(dd.escape_answer("yesno") == "no" and dd.escape_answer("okcancel") == "cancel" and
                   dd.escape_answer("yesnocancel") == "cancel" and dd.escape_answer("ok") == "ok",
                   "dark boxes: Esc is Cancel, else No, else OK")
        f += check(opened and all(not w.winfo_exists() for w in opened) and dd.current is None,
                   "dark boxes: each box had the grab (modal) and is destroyed after")

        # default=, icon=, detail= honoured; Tab / arrows move between the buttons
        seen = {}

        def look(box):
            seen["default"] = box.default
            seen["focus"] = box.win.focus_lastfor() is box.buttons["no"]
            seen["detail"] = str(box.detail_widget.cget("text"))
            seen["bg"] = str(box.win.cget("bg"))
            box.enter()
        when_open(root, look)
        got = mb.askyesno("Delete?", "Delete ZZTEST?", icon="warning", default="no", detail="It can't be undone.",
                          parent=root)
        f += check(got is False and seen.get("default") == "no" and seen.get("focus") and
                   seen.get("detail") == "It can't be undone." and seen.get("bg") == th.BG,
                   "dark boxes: default='no' has the focus (Enter answers No), detail shown, dark")

        def tab(box):
            box.move(1)
            seen["moved"] = box.win.focus_lastfor() is box.buttons["cancel"]
            box.enter()
        when_open(root, tab)
        got = mb.askokcancel("Send?", "Send it?", parent=root)
        f += check(got is False and seen.get("moved"), "dark boxes: Tab/arrow moves to Cancel, Enter then presses it")

        # Long text wraps; a very long one scrolls
        def size(box):
            w = box.message_widget
            seen["wrap"] = (w.winfo_class(), int(w.cget("wraplength")) if w.winfo_class() == "Label" else 0,
                            w.winfo_reqwidth(), w.winfo_reqheight())
            seen["fits"] = box.win.winfo_reqwidth() < box.owner.winfo_screenwidth()
            box.escape()
        when_open(root, size)
        mb.showinfo("Long", "word " * 400, parent=root)
        cls, wrap, w, h = seen["wrap"]
        # A screen too short for it (CI's virtual one) shows it in a scrolling box instead
        wrapped = cls == "Label" and wrap >= dd.WRAP and w <= wrap + 4 and h > 60
        scrolled = cls == "Text"
        f += check((wrapped or scrolled) and seen["fits"],
                   "dark boxes: a long message wraps (or scrolls on a short screen): %s %d px (%dx%d)"
                   % (cls, wrap, w, h))
        when_open(root, size)
        mb.showinfo("Very long", "\n".join("line %d of a very long list" % k for k in range(400)), parent=root)
        f += check(seen["wrap"][0] == "Text", "dark boxes: a message taller than the screen scrolls")

        # Centred over a shown parent, inside the screen
        top = tk.Toplevel(root)
        top.geometry("500x400+150+120")
        top.update()
        where = {}

        def place(box):
            box.win.update_idletasks()
            where["box"] = (box.win.winfo_rootx(), box.win.winfo_rooty(), box.win.winfo_width(), box.win.winfo_height())
            where["parent"] = (top.winfo_rootx(), top.winfo_rooty(), top.winfo_width(), top.winfo_height())
            box.escape()
        when_open(root, place)
        mb.showwarning("Here", "Over its window", parent=top)
        bx, by, bw, bh = where["box"]
        px, py, pw, ph = where["parent"]
        f += check(abs((bx + bw // 2) - (px + pw // 2)) <= 3 and py <= by and by + bh <= py + ph + 40 and bx >= 0,
                   "dark boxes: centred over the window it belongs to (a popped-out tab, a tool's window) %r %r"
                   % (where["box"], where["parent"]))
        x, y = dd.place(top, None, 300, 200)
        l, t, r, b = dd.work_area(top, x, y)
        f += check(l <= x and x + 300 <= r and t <= y and y + 200 <= b, "dark boxes: with no window shown, on the screen")
        top.destroy()

        # simpledialog: askstring / askinteger
        def typed(text, then="ok"):
            def go(box):
                box.var.set(text)
                if then == "ok":
                    box.buttons["ok"].invoke()
                    if box.win.winfo_exists():  # Stayed open (not a number): say why, then Esc
                        seen["problem"] = str(box.problem.cget("text"))
                        box.escape()
                else:
                    box.escape()
            return go
        when_open(root, typed("ZZNEW"))
        a = sd.askstring("Rename", "New name:", initialvalue="ZZOLD", parent=root)
        when_open(root, typed("ZZNEW", "esc"))
        b = sd.askstring("Rename", "New name:", parent=root)
        when_open(root, lambda box: box.enter())
        c = sd.askstring("Rename", "New name:", initialvalue="ZZKEEP", parent=root)
        when_open(root, typed("42"))
        d = sd.askinteger("Number", "How many?", parent=root)
        seen["problem"] = ""
        when_open(root, typed("abc"))
        e = sd.askinteger("Number", "How many?", parent=root)
        f += check(a == "ZZNEW" and b is None and c == "ZZKEEP" and d == 42 and e is None and
                   "whole number" in seen["problem"],
                   "dark boxes: askstring / askinteger: OK, Enter, Esc, a wrong number stays open saying why")

        # Our icons: smooth edges, the warning amber and the error red
        imgs = {k: dd.icon_image(root, k, th.PANEL) for k in ("question", "info", "warning", "error")}
        mask = dd.icon_mask("warning", 32)
        f += check(all(i.width() == 32 for i in imgs.values()) and any(0 < s - g < 1 for s, g in mask) and
                   dd.COLOURS["warning"] == th.WARN and dd.COLOURS["error"] == th.RED,
                   "dark boxes: our own icons, antialiased; warning amber, error red")
    finally:
        dd.install()
        try:
            root.destroy()
        except Exception:
            pass
    return f


# ---- The PC copy tab's start page ----
def t89_rom(fill=0x11):
    import pc_copy as pc
    t89 = bytearray(b"\x00" * pc.T89_ROM_SIZE)
    t89[0:8] = b"\x00\x4c\x00\x00\x00\x81\x21\x88"
    t89[8:0x100] = bytes([fill]) * (0x100 - 8)
    return bytes(t89)


def ce_rom():
    import pc_copy as pc
    from pc_copy_checks import ce_appvars
    return pc.assemble_ce_rom(ce_appvars())[0]


def fake_pc(tmp):
    """A fake user folder: an older release's ROM under Downloads, a source run's in Documents,
    a CE ROM, a copy of the same ROM, a file that isn't a ROM; and this folder's own (empty) ROMs"""
    home = os.path.join(tmp, "home")

    def put(rel, data, meta=None, when=None):
        p = os.path.join(home, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as fh:
            fh.write(data)
        if meta is not None:
            with open(os.path.splitext(p)[0] + ".json", "w", encoding="utf-8") as fh:
                json.dump(meta, fh)
        if when:
            os.utime(p, (when, when))
        return p
    now = time.time()
    rel_rom = put("Downloads\\CalcSuite-1.0.3-win64\\CalcSuite\\CalcSuite files\\backups\\roms\\ti89t-2026-11-28.rom",
                  t89_rom(0x11), {"os": "3.10", "model": "TI-89 Titanium"}, now - 60)
    doc_rom = put("Documents\\CalcSuite\\backups\\roms\\ti89t-2026-11-20.rom", t89_rom(0x22), None, now - 86400 * 8)
    put("Desktop\\old\\CalcSuite\\CalcSuite files\\backups\\roms\\ti89t-copy.rom", t89_rom(0x11), None, now - 30)
    put("Desktop\\old\\CalcSuite\\CalcSuite files\\backups\\roms\\ti84ce-2026-11-01.rom", ce_rom())
    put("Desktop\\old\\CalcSuite\\CalcSuite files\\backups\\roms\\zz-notarom.rom", b"\x00" * 4194304)
    put("Downloads\\deep\\a\\b\\c\\d\\CalcSuite files\\backups\\roms\\ti89t-too-deep.rom", t89_rom(0x33))
    here = os.path.join(tmp, "this", "CalcSuite files")
    os.makedirs(os.path.join(here, "backups", "roms"))
    places = {"roms": [os.path.join(home, "Documents", "CalcSuite", "backups", "roms")],
              "trees": [(os.path.join(home, s), 4) for s in ("Downloads", "Desktop", "Documents")],
              "local": [(os.path.join(tmp, "local", "CalcSuite"), 3)]}
    return home, here, places, rel_rom, doc_rom


def find_checks():
    import pc_copies
    f = 0
    tmp = tempfile.mkdtemp(prefix="zz_found_")
    try:
        home, here, places, rel_rom, doc_rom = fake_pc(tmp)
        sp = pc_copies.search_places(home=home, local=os.path.join(tmp, "local"), here=os.path.join(tmp, "this"))
        f += check(os.path.join(home, "Documents", "CalcSuite", "backups", "roms") in sp["roms"] and
                   (os.path.join(home, "Downloads"), pc_copies.SEARCH_DEPTH) in sp["trees"] and
                   (os.path.join(home, "Desktop"), pc_copies.SEARCH_DEPTH) in sp["trees"] and
                   (tmp, 3) in sp["trees"] and sp["local"] == [(os.path.join(tmp, "local", "CalcSuite"), 3)],
                   "ROMs on this PC: looks in Documents\\CalcSuite, Downloads, the Desktop, beside this folder, LOCALAPPDATA")
        t0 = time.time()
        found = pc_copies.find_other_roms("ti89", places, here_roms=os.path.join(here, "backups", "roms"))
        took = time.time() - t0
        paths = [r["path"] for r in found]
        f += check(paths == [rel_rom, doc_rom] and found[0]["os"] == "3.10" and found[1]["os"] == "" and
                   all(r["check"]["ok"] for r in found) and took < 3,
                   "ROMs on this PC: the 89 ROMs found, newest first, checked, the OS from their .json; a CE ROM, a "
                   "file that isn't a ROM, a second copy of one and one too deep left out (%.2f s)" % took)
        line = pc_copies.found_line(found[0])
        f += check(line.startswith("TI-89 Titanium, OS 3.10, ") and "4.0 MB" in line,
                   "ROMs on this PC: each listed with model, OS, date and size (%s)" % line)
        ce = pc_copies.find_other_roms("ti84", places, here_roms=os.path.join(here, "backups", "roms"))
        f += check(len(ce) == 1 and ce[0]["slug"] == "ti84", "ROMs on this PC: the CE's ROMs for the CE")
        roms_here = os.path.join(here, "backups", "roms")
        dest = pc_copies.adopt_rom(found[0], folder=roms_here)
        meta = json.load(open(os.path.splitext(dest)[0] + ".json", encoding="utf-8"))
        f += check(os.path.dirname(dest) == roms_here and os.path.basename(dest) == "ti89t-2026-11-28.rom" and
                   open(dest, "rb").read() == open(rel_rom, "rb").read() and meta["os"] == "3.10" and
                   meta["copied_from"] == rel_rom and meta["check"]["ok"] and meta["backup"] is None,
                   "Use this one: the ROM and its .json copied into this folder's ROMs, checked")
        f += check(pc_copies.adopt_rom(found[0], folder=roms_here) == dest and
                   len([n for n in os.listdir(roms_here) if n.endswith(".rom")]) == 1,
                   "Use this one twice: no second copy")
        f += check([r["path"] for r in pc_copies.find_other_roms("ti89", places, here_roms=roms_here)] == [doc_rom],
                   "ROMs on this PC: one already in this folder isn't offered again")
        open(doc_rom, "wb").write(b"zz" * 100)
        try:
            pc_copies.adopt_rom(found[1], folder=roms_here)
            ok = False
        except ValueError:
            ok = True
        f += check(ok, "Use this one: a ROM that changed since and is no ROM now is refused")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return f


def start_page_checks(shots=None):
    """The real window (no USB scan): the 89's PC copy tab with no ROM here opens on its start page"""
    try:
        import tkinter as tk
        import mirror
    except Exception as e:
        print("SKIP the start page (%s)" % e)
        return 0
    import calc_backup as cb  # noqa: F401
    import dark_dialogs as dd
    import emu_host as eh
    import paths
    import pc_copies
    import pc_copy
    from tkinter import messagebox
    import pc_copy_checks as pcc
    f = 0
    tmp = tempfile.mkdtemp(prefix="zz_start_")
    home, here, places, rel_rom, doc_rom = fake_pc(tmp)
    saved = dict(scan=mirror.App.scan_loop, driver=mirror.Mirror.check_driver, files=paths._files,
                 places=pc_copies.search_places, tiemu=pc_copy.tiemu_path, cemu=pc_copy.cemu_path,
                 conn=pc_copies.connected_mirror, ask=messagebox.askokcancel, pick=pc_copies.filedialog.askopenfilename,
                 popen=eh.popen_detached)
    mirror.App.scan_loop = lambda self: None        # Never the real USB scan
    mirror.Mirror.check_driver = lambda self: None  # Never the real driver setup
    paths._files = here
    pc_copies.search_places = lambda *a, **k: places
    pc_copy.tiemu_path = lambda: None  # The emulator "isn't here": nothing is started
    pc_copy.cemu_path = lambda: None
    eh.popen_detached = lambda *a, **k: (_ for _ in ()).throw(OSError("zz: nothing is started in the self-test"))
    app = None
    try:
        try:
            app = mirror.App()
        except Exception as e:
            print("SKIP the start page (no window: %s)" % e)
            return 0
        root = app.root
        f += check(dd.installed(), "the app installs the dark boxes before its first window")
        root.geometry("1250x760+0+0")
        if not shots:
            root.withdraw()
        root.update()
        tab = app.open_emulator_tab("ti89", None)
        page = tab.start_page
        for _ in range(100):
            root.update()
            if page is not None and page.found is not None:
                break
            time.sleep(0.03)
        texts = [_text(w) for w in pcc_widgets(page.frame)] if page else []
        f += check(page is not None and page.found is not None and [r["path"] for r in page.found] == [rel_rom, doc_rom]
                   and texts.count("Use this one") == 2 and "Import a ROM file..." in texts and
                   any("TI-89 Titanium, OS 3.10" in t for t in texts),
                   "PC copy tab, no ROM here: the start page lists the ROMs found on this PC (Use this one), "
                   "Make a PC copy, Import a ROM file")
        f += check(str(page.make_btn.cget("state")) == "disabled" and
                   "Plug in the TI-89 Titanium" in str(page.make_note.cget("text")),
                   "start page: Make a PC copy is greyed, saying plug in the TI-89 Titanium")
        if shots:
            shots(root, "start_page")

        # Make a PC copy: asks first (the dark box), only it
        asked, made = [], []
        fake = pcc.FakeMirror("ti89")
        pc_copies.connected_mirror = lambda app_, slug: fake if slug == "ti89" else None
        sec = pcc.FakeSection(root, fake)
        tab.section = sec
        page.check_make()
        root.update()
        f += check(str(page.make_btn.cget("state")) == "normal" and not page.make_note.cget("text"),
                   "start page: with the TI-89 Titanium plugged in, Make a PC copy can be pressed")
        if shots:
            shots(root, "start_page_plugged_in")
            when_open(root, lambda box: (shots(box.win, "start_page_confirm"), box.escape()))
            page.make()
        page.on_make = lambda s: made.append(s)
        messagebox.askokcancel = lambda *a, **k: asked.append(a[0]) or False
        page.make()
        f += check(asked == ["Start the PC copy?"] and not made, "Make a PC copy: asks first; Cancel makes nothing")
        messagebox.askokcancel = lambda *a, **k: asked.append(a[0]) or True
        page.make()
        f += check(made == [sec], "Make a PC copy: OK starts it with the plugged-in calculator")
        page.on_make = tab.start_page_make

        # Import a ROM file: the wrong model refused, the right one copied in
        ce_path = os.path.join(tmp, "zz-ce.rom")
        open(ce_path, "wb").write(ce_rom())
        pc_copies.filedialog.askopenfilename = lambda **k: ce_path
        page.import_file()
        f += check("TI-84 Plus CE ROM, not a TI-89 Titanium one" in page.status.get() and tab.rom is None and
                   not [n for n in os.listdir(os.path.join(here, "backups", "roms")) if n.endswith(".rom")],
                   "Import a ROM file: another model's ROM isn't taken, saying why")

        # Use this one: checked, copied into this folder, the tab opens it
        n_asked = len(asked)
        btn = [w for w in pcc_widgets(page.frame) if getattr(w, "cget", None) and _text(w) == "Use this one"][0]
        btn.invoke()
        for _ in range(100):
            root.update()
            if tab.start_page is None:
                break
            time.sleep(0.03)
        roms_here = os.path.join(here, "backups", "roms")
        f += check(tab.start_page is None and tab.rom == os.path.join(roms_here, "ti89t-2026-11-28.rom") and
                   os.path.isfile(tab.rom) and os.path.isfile(os.path.splitext(tab.rom)[0] + ".json") and
                   len(asked) == n_asked,
                   "Use this one: copied into this folder's ROMs (with its .json), no question; the tab opens it")
        f += check([r["path"] for r in pc_copies.roms("ti89")] == [tab.rom],
                   "after Use this one: it's this folder's PC copy (PC copies lists it)")
        if shots:
            shots(root, "after_use")
    finally:
        (mirror.App.scan_loop, mirror.Mirror.check_driver, paths._files, pc_copies.search_places, pc_copy.tiemu_path,
         pc_copy.cemu_path, pc_copies.connected_mirror, messagebox.askokcancel, pc_copies.filedialog.askopenfilename,
         eh.popen_detached) = (
            saved["scan"], saved["driver"], saved["files"], saved["places"], saved["tiemu"], saved["cemu"],
            saved["conn"], saved["ask"], saved["pick"], saved["popen"])
        if app is not None:
            try:
                for t in list(app.emus.values()):
                    t.gone = True
                app.root.destroy()
            except Exception:
                pass
        shutil.rmtree(tmp, ignore_errors=True)
    return f


def _text(w):
    try:
        return str(w.cget("text"))
    except Exception:
        return ""


def pcc_widgets(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out += pcc_widgets(c)
    return out


def main(shots=None):
    return box_checks() + find_checks() + start_page_checks(shots)


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    failures = main()
    print("\n%s" % ("ALL PASSED" if not failures else "%d FAILURE(S)" % failures))
    sys.exit(1 if failures else 0)

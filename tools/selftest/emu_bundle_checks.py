# SPDX-License-Identifier: MIT
"""The PC copies' emulators as files and their tabs' new parts, without the network, a real
emulator or a calculator: emulator_files (pins, layout, TiEmu's copy and ini, status), the
session's stray docks, Qt's frame margins and the no-fight re-centring, CEmu's settings (the
screen-only layout every start, the geometry Qt 6 accepts on any screen), the Keypad (every
drawn key a real key name / emulator key, clicks, sticky modifiers), pc_copies (import a ROM),
and the main window with no calculator: PC copies lists the ROMs and Open makes the tab with a
faked emulator process.

    python -I tools/selftest/emu_bundle_checks.py
"""

import json
import os
import shutil
import struct
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
for p in (TOOLS, HERE, os.path.join(TOOLS, "nspire_cli"), os.path.join(TOOLS, "ti84_cli"),
          os.path.join(TOOLS, "third_party_py")):
    if p not in sys.path:
        sys.path.insert(0, p)


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    return 0 if ok else 1


def files_checks():
    import emulator_files as ef
    f = 0
    ok = all(p["url"].startswith("https://") and len(p["sha256"]) == 64 and int(p["size"]) > 0 and p.get("licence")
             for p in ef.PINS.values())
    f += check(ok and set(ef.PINS) >= {"cemu", "tiemu", "innoextract", "gtk", "libglade", "libxml2"},
               "every emulator download is pinned: https URL, size, SHA-256, licence")
    f += check(ef.pe_arch(sys.executable) in ("x64", "x86") and "KERNEL32.dll".lower() in
               [d.lower() for d in ef.pe_imports(sys.executable)], "the PE reader: machine and import table")
    tmp = tempfile.mkdtemp(prefix="zz_emufiles_")
    try:
        # A GTK bundle, libglade and libxml2 zip as GNOME's, made up: what's kept of them
        gz, lz, xz = (os.path.join(tmp, n) for n in ("gtk.zip", "glade.zip", "xml.zip"))
        with zipfile.ZipFile(gz, "w") as z:
            for n in ("bin/libgtk-win32-2.0-0.dll", "bin/gtk-demo.exe", "etc/gtk-2.0/gdk-pixbuf.loaders",
                      "lib/gtk-2.0/2.10.0/engines/libwimp.dll", "lib/gtk-2.0/include/gdkconfig.h", "include/gtk.h",
                      "share/themes/MS-Windows/gtk-2.0/gtkrc", "share/doc/gtk+-2.16.6/COPYING", "share/doc/x/README"):
                z.writestr(n, "zz")
        for path, name in ((lz, "libglade-2.0-0.dll"), (xz, "libxml2-2.dll")):
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("bin/" + name, "zz")
                z.writestr("manifest/" + name + ".mft", "zz")
        out = ef.arrange_gtk(gz, lz, xz, os.path.join(tmp, "gtk2"))
        have = sorted(os.path.relpath(os.path.join(dp, n), out).replace("\\", "/")
                      for dp, _d, fn in os.walk(out) for n in fn)
        f += check(have == ["bin/libglade-2.0-0.dll", "bin/libgtk-win32-2.0-0.dll", "bin/libxml2-2.dll",
                            "etc/gtk-2.0/gdk-pixbuf.loaders", "etc/gtk-2.0/gtkrc", "lib/gtk-2.0/2.10.0/engines/libwimp.dll",
                            "manifest/libglade-2.0-0.dll.mft", "manifest/libxml2-2.dll.mft",
                            "share/doc/gtk+-2.16.6/COPYING", "share/themes/MS-Windows/gtk-2.0/gtkrc"],
                   "the GTK runtime: its DLLs, etc, engines, the MS-Windows theme and the licences; no tools or headers")
        # TiEmu's installer's files ({app} and {cf}\LPG Shared), made up
        app = os.path.join(tmp, "unpacked", "app")
        libs = os.path.join(tmp, "unpacked", "commonfiles", "LPG Shared", "libs")
        usb = os.path.join(tmp, "unpacked", "commonfiles", "LPG Shared", "drivers", "usb")
        for d in (app, os.path.join(app, "skins"), libs, usb):
            os.makedirs(d, exist_ok=True)
        for n in ("tiemu.exe", "SDL.dll", "License.txt", "unins000.exe", "tiemups.dll"):
            open(os.path.join(app, n), "w").write("zz")
        open(os.path.join(app, "skins", "ti89t.skn"), "w").write("zz")
        for n in ef.TILP_LIBS + ("libglade-2.0-0.dll", "libxml2.dll"):
            open(os.path.join(libs, n), "w").write("zz")
        open(os.path.join(usb, "libusb0.dll"), "w").write("zz")
        tdir = ef.arrange_tiemu(app, libs, os.path.join(usb, "libusb0.dll"), os.path.join(tmp, "TiEmu"))
        names = set(os.listdir(tdir))
        f += check({"tiemu.exe", "SDL.dll", "License.txt", "skins", "libusb0.dll"} | set(ef.TILP_LIBS) <= names and
                   not names & {"unins000.exe", "tiemups.dll", "libglade-2.0-0.dll", "libxml2.dll"},
                   "TiEmu's folder: its program, skins, TiLP's libraries and libusb0 beside it; not the "
                   "uninstaller, the OLE server or TiLP's old libglade/libxml2")
        # Its copy in the cache (TiEmu writes beside its exe), made again only when the bundle changes
        run_root = os.path.join(tmp, "run")
        exe = ef.tiemu_program((tdir, out), run_root)
        open(os.path.join(os.path.dirname(exe), "tiemu.ini"), "w").write("version=3.03\nskin=1\nkeys_file=zz\n")
        exe2 = ef.tiemu_program((tdir, out), run_root)
        f += check(exe == exe2 and os.path.isfile(exe) and os.path.isfile(os.path.join(os.path.dirname(exe), "tiemu.ini")),
                   "TiEmu runs from its copy in the cache; what it wrote there stays")
        env = ef.tiemu_env(out, exe)
        f += check(env["PATH"].split(os.pathsep)[:2] == [os.path.dirname(exe), os.path.join(out, "bin")] and
                   env["HOME"] == env["USERPROFILE"] and env["HOME"].startswith(run_root),
                   "TiEmu's own environment: its folder and the GTK runtime first; HOME in the cache")
        # The ROM -> image once, the ini naming it with the view
        rom = os.path.join(tmp, "zz89.rom")
        open(rom, "wb").write(b"zz")
        calls = []

        def fake_run(cmd, **k):
            calls.append(cmd)
            img = ef.tiemu_image(exe, rom)
            os.makedirs(os.path.dirname(img), exist_ok=True)
            open(img, "wb").write(b"img")

            class R(object):
                returncode = 0
            return R()
        cmd, env = ef.tiemu_prepare(rom, run=fake_run, src=(tdir, out), run_root=run_root, skin=False, zoom=5)
        ef.tiemu_prepare(rom, run=fake_run, src=(tdir, out), run_root=run_root, skin=False, zoom=5)
        ini = open(os.path.join(os.path.dirname(exe), "tiemu.ini"), encoding="latin-1").read().splitlines()
        f += check(len(calls) == 1 and calls[0][1:] == ["--import", "-rom=" + rom] and cmd == [exe] and
                   "img_file=" + ef.tiemu_image(exe, rom) in ini and "skin=0" in ini and
                   "view_mode=custom (5.00)" in ini and "keys_file=zz" in ini and ini.count("skin=0") == 1,
                   "TiEmu: the ROM made into its image once (--import), tiemu.ini names it, screen alone at 5x, "
                   "its other settings kept")
        # status(): bundled when the packaged app has them
        bundle = os.path.join(tmp, "bundle")
        shutil.copytree(tdir, os.path.join(bundle, "TiEmu"))
        shutil.copytree(out, os.path.join(bundle, "gtk2"))
        os.makedirs(os.path.join(bundle, "CEmu"))
        open(os.path.join(bundle, "CEmu", "CEmu.exe"), "w").write("zz")
        ef.write_manifest(bundle, ("cemu", "tiemu", "gtk", "libglade", "libxml2"))
        saved = ef.bundled_root
        ef.bundled_root = lambda: bundle
        try:
            s84, s89 = ef.status("ti84"), ef.status("ti89")
            f += check(s84["ready"] and s84["bundled"] and s89["ready"] and s89["bundled"] and
                       ef.cemu_exe() == os.path.join(bundle, "CEmu", "CEmu.exe") and
                       json.load(open(os.path.join(bundle, "emulators.json")))["parts"]["cemu"]["version"] == "2.0",
                       "the packaged app's emulators are found and said to come with CalcSuite")
        finally:
            ef.bundled_root = saved
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return f


def session_checks():
    import emu_host as eh
    from emu_checks import FakeWin, FakeProc
    f = 0
    win = FakeWin()
    s = eh.EmuSession(win, lambda: (900, 700, 600), lambda: FakeProc(5151), title_re=r"^CEmu",
                      clock=lambda: 1.0, strays=("Variables", "Settings"), keep_frame=True,
                      sizer=lambda w, h: (640, 480))
    s.start()
    win.add(10, 5151, "CEmu | CalcSuite", w=656, h=519)
    win.add(11, 5151, "Variables")
    win.add(12, 5151, "Settings")
    win.add(13, 5151, "Error")  # A message box: never touched
    for h in (11, 12, 13):
        win.wins[h]["owner"] = 10
    s.poll()
    f += check(s.state == eh.EMBEDDED and not win.wins[11]["visible"] and not win.wins[12]["visible"] and
               win.wins[13]["visible"] and win.wins[10]["visible"] and s.hidden_strays == ["Variables", "Settings"],
               "session: CEmu's floating docks are hidden (not its window, not a message box)")
    f += check(s.margins == (16, 39) and win.wins[10]["rect"] == (30, 60, 656, 519),
               "session: a Qt window gets the frame Qt still counts (16 x 39) on top of its size, at the same place")
    return f


def settings_checks():
    import emu_tabs as et
    f = 0
    geo = et.cemu_geometry()
    f += check(struct.unpack(">i", geo[4 + 4 + 32 + 4 + 2:4 + 4 + 32 + 4 + 2 + 4])[0] == 0,
               "CEmu's saved geometry has screen width 0 (Qt 6 then restores it on any screen)")
    tmp = tempfile.mkdtemp(prefix="zz_cemu_")
    try:
        rom = os.path.join(tmp, "zz.rom")
        open(rom, "wb").write(b"zz")
        ini = et.prepare_cemu_settings(rom, tmp, panels=False, scale=200)
        text = open(ini, encoding="utf-8").read()
        # CEmu saved its own layout since (all its docks): the next start writes ours again
        text = et.ini_set(text, {"Window/state": "zz-everything", "Screen/skin": "true"})
        open(ini, "w", encoding="utf-8").write(text)
        et.prepare_cemu_settings(rom, tmp, panels=False, scale=300)
        text = open(ini, encoding="utf-8").read()
        f += check(et.ini_get(text, "Window/state") == et.qt_bytearray(et.cemu_screen_state(960, 720)) and
                   et.ini_get(text, "Screen/skin") == "false" and et.ini_get(text, "Screen/scale") == "300",
                   "CEmu: its screen alone, without its skin, at the tab's scale, written again every start")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    sw, sh = et.tiemu_size(1000, 700, True)
    f += check(et.tiemu_size(800, 900, False) == (800, 500) and sw <= 1000 and 695 <= sh <= 700 and
               et.tiemu_size(220, 492, True)[0] == 219,
               "TiEmu's size: whole zooms of the screen; the skin fits (never exactly 1x or 2x)")
    return f


def keypad_checks():
    import calc_models as cm
    import keypad_draw as kd
    f = 0
    calcs = {c.slug: c for c in cm.CALCS}
    bad = []
    for model in ("ti84", "ti89", "nspire"):
        mods = set(m for _l, m in calcs[model].PAD_MODS)
        for k in kd.all_keys(model):
            if k["mod"]:
                if k["mod"] not in mods and (model, k["id"]) != ("ti89", "shift"):
                    bad.append((model, k["id"], "mod"))
            elif k["name"] is not None and calcs[model].code_for(k["name"]) is None:
                bad.append((model, k["id"], k["name"]))
            elif k["name"] is None and (model, k["id"]) not in (("ti84", "on"),):
                bad.append((model, k["id"], "no name"))
            if model != "nspire" and not (k["emu"] and isinstance(k["emu"][0], int) and k["emu_label"]):
                bad.append((model, k["id"], "emu"))
    f += check(not bad, "the keypads: every key a key name the calculator knows (or its modifier) and, on the "
               "84 and 89, the emulator's PC key %s" % (bad[:6] or ""))
    ids = [k["id"] for k in kd.all_keys("ti89")]
    f += check(len(ids) == len(set(ids)) and {"f1", "2nd", "diamond", "alpha", "home", "enter", "up"} <= set(ids),
               "the 89's keypad: F1..F5, 2nd, diamond, alpha, HOME, ENTER, the arrows; no key twice")
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    try:
        got = []
        pad = kd.Keypad(root, "ti84", lambda k: got.append(k["id"]), hint=lambda k: k["emu_label"], local=True)
        pad.canvas.pack()
        pad.draw(420)
        root.update()
        pad.press("key_2nd")
        lit_after_mod = set(pad.lit)
        pad.press("key_math")
        f += check(got == ["2nd", "math"] and lit_after_mod == {"2nd"} and not pad.lit,
                   "a click presses the key it's on; 2nd stays lit until the next key")
        hints = [pad.canvas.itemcget(i, "text") for i in pad.canvas.find_withtag("key_graph")
                 if pad.canvas.type(i) == "text"]
        f += check("F5" in hints and "graph" in hints and "table" in hints,
                   "a key shows its label, its 2nd label and the PC key under it (graph: table, F5)")
        real = kd.Keypad(root, "ti89", lambda k: got.append(k), local=False,
                         usable=lambda k: k["id"] != "shift")
        real.canvas.pack()
        real.draw(400)
        real.press("key_shift")  # Not usable: no binding, nothing happens
        real.set_lit({"diamond"})
        real.press("key_2")
        f += check(real.lit == {"diamond"} and got[-1]["id"] == "2",
                   "a real calculator's keypad: its lit modifier is the caller's (Mirror.armed), not the click's")
        import ui_panels
        c84 = calcs["ti84"]
        f += check(ui_panels.pc_hint(c84, "graph") == "F5" and ui_panels.pc_hint(c84, "7") == "7",
                   "the PC key under a real calculator's key comes from its Keys table (graph: F5)")
    finally:
        import time
        time.sleep(0.2)
        root.update()  # The keys' pressed look ends (their after() jobs) before the window goes
        root.destroy()
    return f


def import_checks():
    import pc_copies
    import pc_copy as pc
    from pc_copy_checks import ce_appvars
    f = 0
    tmp = tempfile.mkdtemp(prefix="zz_import_")
    try:
        rom, _ = pc.assemble_ce_rom(ce_appvars())
        p = os.path.join(tmp, "zzce.rom")
        open(p, "wb").write(rom)
        res = pc_copies.import_rom(p, copy=False)
        f += check(res["slug"] == "ti84" and res["meta"]["check"]["ok"], "Import a ROM file: a CE ROM is known as one")
        t89 = bytearray(b"\x00" * pc.T89_ROM_SIZE)
        t89[0:8] = b"\x00\x4c\x00\x00\x00\x81\x21\x88"
        t89[8:0x100] = b"\x11" * (0x100 - 8)
        open(p, "wb").write(bytes(t89))
        f += check(pc_copies.import_rom(p, copy=False)["slug"] == "ti89", "Import a ROM file: an 89 Titanium ROM too")
        open(p, "wb").write(b"zz" * 100)
        try:
            pc_copies.import_rom(p, copy=False)
            ok = False
        except ValueError as e:
            ok = "isn't a TI-84 Plus CE or TI-89 Titanium ROM" in str(e)
        f += check(ok, "Import a ROM file: anything else is refused, saying why")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return f


def nocalc_app_checks():
    """Zero calculators (the scan faked): PC copies is there, lists the ROMs, Open makes the tab"""
    import time
    import tkinter as tk
    import emu_host as eh
    import mirror
    import pc_copies
    import pc_copy
    from emu_checks import FakeProc
    f = 0
    saved = (mirror.App.scan_loop, mirror.Mirror.check_driver, pc_copies.roms, pc_copy.cemu_path,
             eh.popen_detached, eh.Win32.windows_of)
    mirror.App.scan_loop = lambda self: None   # Never the real USB scan
    mirror.Mirror.check_driver = lambda self: None  # Never the real driver setup
    rom84 = {"path": "C:\\zz\\ti84ce-zz.rom", "model": "ti84", "size": 4194304, "made": time.time(),
             "info": {"os": "5.4.0", "check": {"ok": True}, "backup": None}}
    pc_copies.roms = lambda slug=None: [rom84] if slug in (None, "ti84") else []
    pc_copy.cemu_path = lambda: "C:\\zz\\CEmu.exe"
    started = []
    eh.popen_detached = lambda cmd, env=None: started.append(cmd) or FakeProc(6161)
    eh.Win32.windows_of = lambda self, pid: []
    app = None
    try:
        app = mirror.App()
        app.root.withdraw()
        app.root.update()
        f += check(not app.mirrors and str(app.pccopies_btn.cget("text")) == "PC copies",
                   "no calculator: the main window has PC copies beside Write a program")
        panel = app.open_pc_copies()
        app.root.update()
        texts = []

        def walk(w):
            for c in w.winfo_children():
                try:
                    texts.append(str(c.cget("text")))
                except tk.TclError:
                    pass
                walk(c)
        walk(panel)
        f += check(any("ti84ce-zz.rom" in t for t in texts) and "Import a ROM file..." in texts and
                   "Show ROMs folder" in texts, "PC copies lists the saved ROMs, Import a ROM file, Show ROMs folder")
        opens = [c for c in [None] if False]

        def find(w, label):
            for c in w.winfo_children():
                try:
                    if str(c.cget("text")) == label:
                        opens.append(c)
                except tk.TclError:
                    pass
                find(c, label)
        find(panel, "Open")
        opens[0].invoke()
        for _ in range(20):
            app.root.update()
            time.sleep(0.05)
        tab = app.emus.get("emu:ti84")
        f += check(tab is not None and started and started[0][0] == "C:\\zz\\CEmu.exe" and
                   tab.session is not None and tab.session.pid() == 6161,
                   "Open: the PC copy tab, CEmu started (faked) with that ROM; no calculator touched")
        makes = []
        find(panel, "Make a PC copy of the TI-84 Plus CE...")
    finally:
        (mirror.App.scan_loop, mirror.Mirror.check_driver, pc_copies.roms, pc_copy.cemu_path,
         eh.popen_detached, eh.Win32.windows_of) = saved
        if app is not None:
            try:
                for t in list(app.emus.values()):
                    t.gone = True
                app.root.destroy()
            except tk.TclError:
                pass
    return f


def main():
    return files_checks() + session_checks() + settings_checks() + keypad_checks() + import_checks() + \
        nocalc_app_checks()


if __name__ == "__main__":
    n = main()
    print("ALL PASSED" if not n else "%d FAILED" % n)
    sys.exit(1 if n else 0)

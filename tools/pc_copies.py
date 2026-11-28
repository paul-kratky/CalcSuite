# SPDX-License-Identifier: MIT
"""PC copies without hunting for them: the "PC copy" section of a calculator's side panel (its
latest ROM, Make a PC copy, Open my PC copy, the emulator's state) and the main window's "PC
copies" tab (every saved ROM with Open, Make a PC copy for a plugged-in calculator, Import a ROM
file..., Show ROMs folder). Opening a PC copy never needs or touches a real calculator.

The emulators come with the release (emulator_files.py); run from the source, the section says
what would be downloaded, from where to where, and downloads it only on a click.
"""

import datetime
import os
import threading
import time
import tkinter as tk
from tkinter import filedialog

import ui_theme as th

TITLES = {"ti84": "TI-84 Plus CE", "ti89": "TI-89 Titanium"}
EMULATOR = {"ti84": "CEmu", "ti89": "TiEmu"}


def log_error(where):
    try:
        import mirror
        mirror.log_error(where)
    except Exception:
        pass


# ---- ROMs (pure enough for the self-test) ----
def roms(slug=None):
    """pc_copy.list_roms without making folders when there's none yet"""
    import ui_panels
    if slug:
        return ui_panels.existing_roms(slug)
    return ui_panels.existing_roms("ti84") + ui_panels.existing_roms("ti89")


def rom_summary(r):
    """One line about a ROM: its date, OS, size and whether it checked out"""
    import calc_files as cf
    info = r.get("info") or {}
    check = info.get("check") or {}
    ok = check.get("ok")
    return "%s%s, %s%s" % (
        time.strftime("%Y-%m-%d %H:%M", time.localtime(r["made"])),
        ", OS %s" % info["os"] if info.get("os") else "", cf.human_size(r.get("size", 0)),
        "" if ok is None else (", checked" if ok else ", the check failed: %s" % check.get("why", "?")))


def import_rom(path, copy=True):
    """A ROM file the user has (dumped another way) into CalcSuite files\\backups\\roms, after
    the same checks a PC copy's dump gets (pc_copy.check_ce_rom / check_89t_rom). Returns
    {"slug", "path", "meta"}; raises ValueError when it's no TI-84 Plus CE or TI-89 Titanium ROM."""
    import pc_copy
    with open(path, "rb") as fh:
        data = fh.read(pc_copy.CE_ROM_SIZE + 1)
    ce = pc_copy.check_ce_rom(data)
    t89 = pc_copy.check_89t_rom(data)
    if ce["ok"]:
        slug, check = "ti84", ce
    elif t89["ok"]:
        slug, check = "ti89", t89
    else:
        raise ValueError("it isn't a TI-84 Plus CE or TI-89 Titanium ROM (as a CE ROM: %s; as an 89 ROM: %s)"
                         % (ce["why"], t89["why"]))
    if not copy:
        return {"slug": slug, "path": None, "meta": {"check": check}}
    out, meta = pc_copy._write_rom(slug, data, {
        "model": TITLES[slug], "os": "", "imported": datetime.datetime.now().isoformat(timespec="seconds"),
        "imported_from": os.path.basename(path), "check": check, "backup": None})
    return {"slug": slug, "path": out, "meta": meta}


def connected_mirror(app, slug):
    """The plugged-in, connected calculator of that model in the main window, or None"""
    for m in getattr(app, "mirrors", {}).values():
        if m.calc.slug == slug and getattr(m, "session", None) is not None:
            return m
    return None


def label(parent, text, fg=None, bold=False, bg=None, pady=(0, 4)):
    w = tk.Label(parent, text=text, bg=bg or th.PANEL, fg=fg or th.FG, anchor="w", justify="left",
                 wraplength=400, font=(th.FONT, 10, "bold") if bold else None)
    w.pack(fill="x", pady=pady)
    return w


def link(parent, text, fn, bg=None):
    a = tk.Label(parent, text=text, bg=bg or th.PANEL, fg=th.MINT, cursor="hand2", anchor="w",
                 font=(th.FONT, 9, "underline"))
    a.pack(fill="x", pady=(2, 4))
    a.bind("<Button-1>", lambda e: fn())
    return a


class EmulatorBox(object):
    """The emulator's state: here (comes with CalcSuite, or downloaded), its version and where;
    or what a download would be, with a Download button and its progress"""

    def __init__(self, parent, slug, bg=None, on_ready=None):
        import emulator_files as ef
        import paths
        self.slug, self.bg, self.on_ready = slug, bg or th.PANEL, on_ready
        self.frame = tk.Frame(parent, bg=self.bg)
        st = ef.status(slug)
        name = st["name"]
        extra = " and the GTK+ 2 runtime it needs" if slug == "ti89" else ""
        if st["ready"]:
            label(self.frame, "%s %s (%s) %s%s: ready. Nothing is installed on Windows; it's in %s." % (
                name, st["version"], st["licence"], "comes with CalcSuite" if st["bundled"] else "was downloaded",
                extra, paths.shown(st["where"])), fg=th.DIM, bg=self.bg)
            return
        label(self.frame, "%s isn't here yet. %s %s (%s, from its makers%s, about %d MB) will be downloaded "
              "into CalcSuite's own folder (%s), checked against the SHA-256 pinned in CalcSuite. Nothing is "
              "installed on Windows." % (name, name, st["version"], st["licence"], extra, st["download_mb"],
                                         paths.shown(st["where"])), fg=th.DIM, bg=self.bg)
        row = tk.Frame(self.frame, bg=self.bg)
        row.pack(fill="x")
        self.btn = th.button(row, "Download %s" % name, self.download)
        self.btn.pack(side="left")
        self.status = tk.StringVar(master=self.frame, value="")
        tk.Label(self.frame, textvariable=self.status, bg=self.bg, fg=th.ACCENT, anchor="w", justify="left",
                 wraplength=400).pack(fill="x", pady=(4, 0))

    def download(self):
        import pc_copy
        self.btn.configure(state="disabled")
        self.status.set("Downloading...")
        model = "84" if self.slug == "ti84" else "89"
        root = self.frame.winfo_toplevel()

        def report(stage, text, done=None, total=None):
            if text:
                if total and done is not None and "%" not in text:
                    text = "%s (%d%%)" % (text, 100 * min(done, total) // total)
                root.after(0, lambda: self.alive() and self.status.set(text))

        def run():
            try:
                pc_copy.get_emulator(model, report)
                msg = "Ready."
            except Exception as e:
                log_error("downloading the %s emulator" % TITLES[self.slug])
                msg = "Didn't work: %s" % e
            root.after(0, lambda: self.done(msg))
        threading.Thread(target=run, daemon=True).start()

    def alive(self):
        try:
            return bool(self.frame.winfo_exists())
        except tk.TclError:
            return False

    def done(self, msg):
        if not self.alive():
            return
        self.status.set(msg)
        try:
            self.btn.configure(state="normal")
        except tk.TclError:
            pass
        if msg == "Ready." and self.on_ready:
            self.on_ready()


# ---- The side panel's PC copy section (a calculator's tab) ----
class PcCopySection(object):
    """The calculator's PC copy: its latest ROM, Make a PC copy, Open my PC copy, Test in PC copy
    (84), the emulator's state and the guide. The Nspire's says why there's none."""

    def __init__(self, panel, parent):
        import ui_panels
        self.panel, self.m = panel, panel.m
        self.frame = tk.Frame(parent, bg=th.PANEL)
        outer, inner = ui_panels.scrolled(self.frame)
        outer.pack(fill="both", expand=True)
        self.inner = inner
        self.body = tk.Frame(inner, bg=th.PANEL)
        self.body.pack(fill="x")
        self.pc_dialog = None
        self.build_pc_copy()

    def manager(self):
        """The calculator's file manager (PcCopyDialog backs up and restores through it)"""
        import ui_panels
        if "Files" not in self.panel.sections:
            self.panel.sections["Files"] = ui_panels.FilesSection(self.panel, self.panel.body)
        return self.m.manager

    def build_pc_copy(self):
        import ui_panels
        b = self.body
        for c in b.winfo_children():
            c.destroy()
        slug = self.m.calc.slug
        if slug not in ui_panels.PC_COPY:
            label(b, "No PC copy for the TI-Nspire CX II: reading its ROM needs Ndless on the handheld, which "
                  "CalcSuite doesn't install, and its emulator (Firebird) needs files TI doesn't let anyone "
                  "share. The TI-84 Plus CE and the TI-89 Titanium have one.", fg=th.DIM)
            return
        emu = EMULATOR[slug]
        label(b, "A copy of this calculator that runs on the PC, in %s, made from its own ROM: try things, "
              "test programs, use it when the calculator is in your bag." % emu)
        ui_panels.heading(b, "Your latest ROM")
        found = roms(slug)
        if found:
            label(b, rom_summary(found[0]))
            label(b, os.path.basename(found[0]["path"]) + (" (%d in all)" % len(found) if len(found) > 1 else ""),
                  fg=th.DIM)
        else:
            label(b, "None yet: Make a PC copy reads it from the calculator (about %s)."
                  % ui_panels.PC_COPY[slug]["time"], fg=th.DIM)
        row = tk.Frame(b, bg=th.PANEL)
        row.pack(fill="x", pady=(6, 0))
        th.button(row, "Make a PC copy...", lambda: self.pc_copy("make")).pack(side="left")
        if found:
            th.button(row, "Open my PC copy", lambda: self.pc_copy("open")).pack(side="left", padx=(6, 0))
        if slug == "ti84":
            row2 = tk.Frame(b, bg=th.PANEL)
            row2.pack(fill="x", pady=(6, 0))
            th.button(row2, "Test in PC copy...", self.test_in_pc_copy).pack(side="left")
            label(b, "Test in PC copy: in the Program editor, a program runs in CEmu and its screen is checked.",
                  fg=th.DIM, pady=(4, 0))
        ui_panels.heading(b, "The emulator")
        EmulatorBox(b, slug, on_ready=self.build_pc_copy).frame.pack(fill="x")
        ui_panels.heading(b, "More")
        link(b, "All your PC copies (any calculator, no cable needed)", self.all_copies)
        link(b, "The PC copies guide (keys, sending files, saving the state)",
             lambda: ui_panels.open_bundled_pdf(ui_panels.EMULATOR_GUIDE_PDF, b))
        ui_panels.bind_wheel(b, self.inner)

    def pc_copy(self, mode):
        """Make a PC copy / Open my PC copy: the calculator's "(PC copy)" tab"""
        import ui_panels
        app = self.panel.app
        if hasattr(app, "pc_copy_tab"):
            app.pc_copy_tab(self, mode)
            return
        d = self.pc_dialog
        if d is not None and d.alive():
            d.win.lift()
            return
        self.pc_dialog = ui_panels.PcCopyDialog(self, mode)

    def test_in_pc_copy(self):
        app = self.panel.app
        if hasattr(app, "open_editor_tab"):
            ed = app.open_editor_tab(self.m)
            try:
                ed.set_status("Write or open a TI-84 Plus CE program, then Test in PC copy (it runs in CEmu)")
            except Exception:
                pass

    def all_copies(self):
        app = self.panel.app
        if hasattr(app, "open_pc_copies"):
            app.open_pc_copies()


# ---- The main window's "PC copies" tab: every ROM, no calculator needed ----
class PcCopiesPanel(object):
    def __init__(self, parent, app):
        import ui_panels
        self.app = app
        self.frame = tk.Frame(parent, bg=th.BG)
        outer, inner = ui_panels.scrolled(self.frame)
        outer.pack(fill="both", expand=True, padx=14, pady=10)
        self.inner = inner
        self.status = tk.StringVar(master=self.frame, value="")
        self.build()

    def build(self):
        import ui_panels
        b = self.inner
        for c in b.winfo_children():
            c.destroy()
        th.heading(b, "PC copies").pack(fill="x", pady=(4, 4))
        label(b, "Your calculators running on this PC, in CEmu (TI-84 Plus CE) and TiEmu (TI-89 Titanium), from "
              "their own ROMs. Open one any time: no calculator or cable needed.", fg=th.DIM)
        tk.Label(b, textvariable=self.status, bg=th.PANEL, fg=th.ACCENT, anchor="w", justify="left",
                 wraplength=700).pack(fill="x", pady=(4, 4))
        row = tk.Frame(b, bg=th.PANEL)
        row.pack(fill="x", pady=(4, 8))
        th.button(row, "Import a ROM file...", self.import_file).pack(side="left")
        th.button(row, "Show ROMs folder", self.show_folder).pack(side="left", padx=(6, 0))
        self.make_buttons = {}
        for slug in ("ti84", "ti89"):
            ui_panels.heading(b, TITLES[slug])
            found = roms(slug)
            if not found:
                label(b, "No PC copy yet.", fg=th.DIM)
            for r in found:
                line = tk.Frame(b, bg=th.PANEL)
                line.pack(fill="x", pady=2)
                th.button(line, "Open", lambda r=r, s=slug: self.open(s, r)).pack(side="left")
                tk.Label(line, text="%s   %s" % (rom_summary(r), os.path.basename(r["path"])), bg=th.PANEL,
                         fg=th.FG, anchor="w").pack(side="left", padx=(8, 0))
            mrow = tk.Frame(b, bg=th.PANEL)
            mrow.pack(fill="x", pady=(6, 2))
            m = connected_mirror(self.app, slug)
            btn = th.button(mrow, "Make a PC copy of the %s..." % TITLES[slug], lambda s=slug: self.make(s))
            btn.pack(side="left")
            self.make_buttons[slug] = btn
            if m is None:
                btn.configure(state="disabled")
                tk.Label(mrow, text="Plug in the %s and switch it on to make one." % TITLES[slug], bg=th.PANEL,
                         fg=th.DIM).pack(side="left", padx=(8, 0))
            EmulatorBox(b, slug, on_ready=self.build).frame.pack(fill="x", pady=(4, 0))
        ui_panels.heading(b, "More")
        link(b, "The PC copies guide", lambda: ui_panels.open_bundled_pdf(ui_panels.EMULATOR_GUIDE_PDF, b))
        ui_panels.bind_wheel(b, self.inner)

    def open(self, slug, r):
        """Opens that ROM's PC copy in its emulator tab (no calculator involved)"""
        self.app.open_emulator_tab(slug, r["path"], (r.get("info") or {}).get("backup"))

    def make(self, slug):
        m = connected_mirror(self.app, slug)
        if m is None:
            self.status.set("Plug in the %s and switch it on first." % TITLES[slug])
            return
        tab = self.app.tabs.get(m.calc.pid)
        if tab is None:
            return
        self.app.show_tab(m.calc.pid)
        tab.panel.show("PC copy")
        sec = tab.panel.sections.get("PC copy")
        if sec is not None:
            sec.pc_copy("make")

    def import_file(self):
        path = filedialog.askopenfilename(parent=self.frame.winfo_toplevel(), title="Import a ROM file",
                                          filetypes=[("ROM files", "*.rom *.bin"), ("All files", "*.*")])
        if not path:
            return
        try:
            res = import_rom(path)
        except (OSError, ValueError) as e:
            self.status.set("Not imported: %s" % e)
            return
        self.build()
        self.status.set("Imported as %s (%s). Open opens it." % (os.path.basename(res["path"]), TITLES[res["slug"]]))

    def show_folder(self):
        import pc_copy
        import ui_panels
        folder = pc_copy.roms_folder()
        found = roms()
        if found:
            ui_panels.show_in_folder(found[0]["path"])
        else:
            import subprocess
            try:
                subprocess.Popen(["explorer", os.path.normpath(folder)])
            except OSError:
                pass

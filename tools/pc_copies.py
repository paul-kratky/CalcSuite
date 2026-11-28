# SPDX-License-Identifier: MIT
"""PC copies without hunting for them: the "PC copy" section of a calculator's side panel (its
latest ROM, Make a PC copy, Open my PC copy, the emulator's state) and the main window's "PC
copies" tab (every saved ROM with Open, Make a PC copy for a plugged-in calculator, Import a ROM
file..., Show ROMs folder). Opening a PC copy never needs or touches a real calculator.

The emulators come with the release (emulator_files.py); run from the source, the section says
what would be downloaded, from where to where, and downloads it only on a click.
"""

import datetime
import json
import os
import queue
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


# ---- ROMs elsewhere on this PC (another CalcSuite folder, a run from the source) ----
SEARCH_DEPTH = 4      # Folders down from Downloads, Desktop, Documents to a "CalcSuite files"
SEARCH_DIRS = 6000    # At most this many folders looked into in all
SEARCH_SECONDS = 4.0  # And no longer than this
SKIP_DIRS = {"node_modules", "appdata", "windows", "program files", "program files (x86)", "__pycache__",
             "site-packages", "$recycle.bin", "system volume information", "_internal", ".git"}


def _norm(path):
    return os.path.normcase(os.path.abspath(path))


def search_places(home=None, local=None, here=None):
    """Where other ROMs may be: {"roms": folders holding ROMs, "trees": [(folder, depth)] to
    search for "CalcSuite files\\backups\\roms", "local": [(folder, depth)] to search for any
    .rom}. home: the user's folder; local: %LOCALAPPDATA%; here: this CalcSuite's folder
    (paths.app_dir(): other CalcSuite folders beside it). Nothing on the network, nothing written."""
    import paths
    real = home is None
    home = home or os.path.expanduser("~")
    local = local if local is not None else os.environ.get("LOCALAPPDATA", "")
    here = here if here is not None else paths.app_dir()
    roms_dirs = [os.path.join(home, "Documents", "CalcSuite", "backups", "roms")]  # A run from the source
    bases = [home, os.path.join(home, "OneDrive")]
    if real and os.environ.get("OneDrive"):
        bases.append(os.environ["OneDrive"])
    trees = []
    for base in bases:
        for sub in ("Downloads", "Desktop", "Documents"):
            trees.append((os.path.join(base, sub), SEARCH_DEPTH))
    if here:
        trees.append((os.path.dirname(here), 3))  # Other CalcSuite folders beside this one
    locs = [(os.path.join(local, "CalcSuite"), 3)] if local else []
    return {"roms": roms_dirs, "trees": trees, "local": locs}


def _walk(root, depth, want, budget, inside=False):
    """Folders under root (at most depth levels down) for which want(entry) is true; budget:
    [folders left, deadline]. A folder that's wanted isn't looked into (inside: it is)."""
    out = []
    stack = [(root, 0)]
    while stack and budget[0] > 0 and time.time() < budget[1]:
        folder, level = stack.pop()
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        budget[0] -= 1
        for e in entries:
            try:
                if not e.is_dir(follow_symlinks=False):
                    continue
            except OSError:
                continue
            if want(e):
                out.append(e.path)
                if not inside:
                    continue
            if level + 1 < depth and not e.name.startswith((".", "$")) and e.name.lower() not in SKIP_DIRS:
                stack.append((e.path, level + 1))
    return out


def _rom_files(folder, deep=0, budget=None):
    """The 4 MB .rom / .bin files in folder (and its subfolders, deep levels down)"""
    import pc_copy
    folders = [folder]
    if deep:
        folders += _walk(folder, deep, lambda e: True, budget or [SEARCH_DIRS, time.time() + SEARCH_SECONDS],
                         inside=True)
    out = []
    for f in folders:
        try:
            for e in os.scandir(f):
                if e.name.lower().endswith((".rom", ".bin")) and e.is_file() and \
                        e.stat().st_size == pc_copy.CE_ROM_SIZE:
                    out.append(e.path)
        except OSError:
            continue
    return out


def check_rom_file(path):
    """(slug, check, data) of a ROM file: slug "ti84" / "ti89" when pc_copy's checks pass, else None"""
    import pc_copy
    with open(path, "rb") as fh:
        data = fh.read(pc_copy.CE_ROM_SIZE + 1)
    ce = pc_copy.check_ce_rom(data)
    if ce["ok"]:
        return "ti84", ce, data
    t89 = pc_copy.check_89t_rom(data)
    if t89["ok"]:
        return "ti89", t89, data
    return None, {"ok": False, "why": "as a CE ROM: %s; as an 89 ROM: %s" % (ce["why"], t89["why"])}, data


def find_other_roms(slug, places=None, here_roms=None, seconds=SEARCH_SECONDS):
    """ROMs of the model (slug) elsewhere on this PC, newest first: [{"path", "slug", "size",
    "made", "os", "info", "folder", "sha256", "check"}]. Each is checked (pc_copy.check_ce_rom /
    check_89t_rom); one already in this folder's ROMs (here_roms), or found twice, is left out.
    For a worker (it reads the files); quick: depth- and time-limited, no network."""
    import calc_backup as cb
    import pc_copy
    places = places or search_places()
    here_roms = here_roms or os.path.join(cb.backups_root(), "roms")
    here = _norm(here_roms)
    budget = [SEARCH_DIRS, time.time() + seconds]
    folders = list(places.get("roms", []))
    for root, depth in places.get("trees", []):
        if os.path.isdir(root):
            for d in _walk(root, depth, lambda e: e.name.lower() == "calcsuite files", budget):
                folders.append(os.path.join(d, "backups", "roms"))
    files, seen_dirs = [], set()
    for d in folders:
        if _norm(d) == here or _norm(d) in seen_dirs or not os.path.isdir(d):
            continue
        seen_dirs.add(_norm(d))
        files += _rom_files(d)
    for root, depth in places.get("local", []):
        if os.path.isdir(root):
            files += [f for f in _rom_files(root, depth, budget) if _norm(os.path.dirname(f)) != here]
    known = set()
    if os.path.isdir(here_roms):
        for f in _rom_files(here_roms):
            try:
                with open(f, "rb") as fh:
                    known.add(pc_copy.sha256_bytes(fh.read()))
            except OSError:
                pass
    out, seen = [], set()
    for f in files:
        if _norm(f) in seen:
            continue
        seen.add(_norm(f))
        try:
            got, check, data = check_rom_file(f)
        except OSError:
            continue
        if got != slug:
            continue
        sha = pc_copy.sha256_bytes(data)
        if sha in known:
            continue
        known.add(sha)
        info = {}
        try:
            with open(os.path.splitext(f)[0] + ".json", encoding="utf-8") as fh:
                info = json.load(fh)
        except (OSError, ValueError):
            pass
        if not isinstance(info, dict):
            info = {}
        out.append({"path": f, "slug": got, "size": len(data), "made": os.path.getmtime(f),
                    "os": str(info.get("os") or ""), "info": info, "folder": os.path.dirname(f),
                    "sha256": sha, "check": check})
    out.sort(key=lambda r: r["made"], reverse=True)
    return out


def found_line(r):
    """One line about a ROM found elsewhere: model, OS, date, size"""
    import calc_files as cf
    return "%s, %s, %s, %s" % (TITLES.get(r["slug"], r["slug"]),
                               "OS %s" % r["os"] if r.get("os") else "OS not known",
                               time.strftime("%Y-%m-%d %H:%M", time.localtime(r["made"])), cf.human_size(r["size"]))


def adopt_rom(r, folder=None):
    """Copies a ROM found elsewhere (find_other_roms) into this folder's ROMs with its .json
    (made when it had none), after checking it again. Returns the new path (the one already
    here when it's the same ROM); raises ValueError when it's no good ROM of that model now,
    OSError when it can't be read or copied."""
    import pc_copy
    got, check, data = check_rom_file(r["path"])
    if got != r["slug"]:
        raise ValueError("%s isn't a %s ROM (%s)" % (os.path.basename(r["path"]), TITLES[r["slug"]],
                                                     check.get("why") or "it's another model's"))
    sha = pc_copy.sha256_bytes(data)
    folder = folder or pc_copy.roms_folder()
    os.makedirs(folder, exist_ok=True)
    prefix = pc_copy.ROM_PREFIX[r["slug"]]
    name = os.path.basename(r["path"])
    if not name.lower().endswith(".rom") or not name.startswith(prefix):
        name = "%s-%s.rom" % (prefix, time.strftime("%Y-%m-%d", time.localtime(r["made"])))
    stem = os.path.splitext(name)[0]
    dest, n = os.path.join(folder, name), 2
    while os.path.exists(dest):
        try:
            with open(dest, "rb") as fh:
                if pc_copy.sha256_bytes(fh.read()) == sha:
                    return dest  # Already here
        except OSError:
            pass
        dest = os.path.join(folder, "%s_%d.rom" % (stem, n))
        n += 1
    tmp = dest + ".part"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, dest)
    try:
        os.utime(dest, (time.time(), r["made"]))  # Its date stays the dump's
    except OSError:
        pass
    meta = dict(r.get("info") or {})
    meta.setdefault("model", TITLES[r["slug"]])
    meta.setdefault("os", r.get("os") or "")
    meta.update({"file": os.path.basename(dest), "size": len(data), "sha256": sha, "check": check,
                 "copied_from": r["path"], "copied": datetime.datetime.now().isoformat(timespec="seconds"),
                 "backup": None,  # The other folder's backup stays there: this copy boots the ROM alone
                 "note": "Your own calculator's ROM, for your own use on this PC. Don't share it: "
                         "it is TI's copyrighted software."})
    with open(os.path.splitext(dest)[0] + ".json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1)
    return dest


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
            label(b, "None in this folder yet: Make a PC copy uses a ROM found on this PC, reads it from the "
                  "calculator (about %s) or imports a ROM file." % ui_panels.PC_COPY[slug]["time"], fg=th.DIM)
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
                line = tk.Frame(b, bg=th.PANEL)
                line.pack(fill="x", pady=2)
                th.button(line, "Get a PC copy...", lambda s=slug: self.app.open_emulator_tab(s, None)
                          ).pack(side="left")
                tk.Label(line, text="No PC copy in this folder yet: use a ROM found on this PC, make one or "
                         "import a ROM file.", bg=th.PANEL, fg=th.DIM, anchor="w").pack(side="left", padx=(8, 0))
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


# ---- The PC copy tab's start page: no ROM of that model in this folder yet ----
class StartPage(object):
    """What a "(PC copy)" tab shows while this CalcSuite folder has no ROM of its model: use a
    ROM found elsewhere on this PC (another CalcSuite folder, a run from the source), make one
    from the plugged-in calculator, or import a ROM file. In the tab, no window of its own.

    tab: the EmuTab (its app, slug and section); on_rom(path): a ROM is here now (the tab starts
    the emulator); on_make(section): make one (after Start the PC copy? was answered OK)."""

    def __init__(self, parent, tab, on_rom, on_make, places=None):
        import ui_panels
        self.tab, self.app, self.slug = tab, tab.app, tab.slug
        self.title = TITLES[self.slug]
        self.on_rom, self.on_make = on_rom, on_make
        self.places = places
        self.found = None       # The ROMs found elsewhere (None: still looking)
        self.inbox = queue.SimpleQueue()  # Workers never call Tk: drain() runs what they put here
        self.gone = False
        self.busy = False
        self.frame = tk.Frame(parent, bg=th.PANEL)
        self.frame.bind("<Destroy>", lambda e: setattr(self, "gone", True) if e.widget is self.frame else None,
                        add="+")
        outer, inner = ui_panels.scrolled(self.frame)
        outer.pack(fill="both", expand=True, padx=18, pady=12)
        self.inner = inner
        self.status = tk.StringVar(master=self.frame, value="")
        b = inner
        th.heading(b, "Your PC copy of the %s" % self.title).pack(fill="x", pady=(4, 4))
        label(b, "This CalcSuite folder has no ROM of the %s yet. A PC copy runs the calculator's own ROM (its "
              "operating system) in %s. Three ways to get one:" % (self.title, EMULATOR[self.slug]), fg=th.DIM)
        tk.Label(b, textvariable=self.status, bg=th.PANEL, fg=th.ACCENT, anchor="w", justify="left",
                 wraplength=640).pack(fill="x", pady=(2, 2))
        ui_panels.heading(b, "Use a ROM found on this PC")
        self.found_box = tk.Frame(b, bg=th.PANEL)
        self.found_box.pack(fill="x")
        ui_panels.heading(b, "Make a PC copy")
        spec = ui_panels.PC_COPY[self.slug]
        label(b, "Read the ROM from your %s over USB: CalcSuite backs it up first, then runs a small dump "
              "program on it (%s). Leave the calculator and the cable alone meanwhile." % (self.title, spec["time"]))
        row = tk.Frame(b, bg=th.PANEL)
        row.pack(fill="x", pady=(4, 0))
        self.make_btn = th.button(row, "Make a PC copy...", self.make)
        self.make_btn.pack(side="left")
        self.make_note = tk.Label(row, text="", bg=th.PANEL, fg=th.DIM, anchor="w")
        self.make_note.pack(side="left", padx=(8, 0))
        ui_panels.heading(b, "Import a ROM file")
        label(b, "A ROM of the %s you dumped another way (a .rom or .bin file of 4 MB). CalcSuite checks it, "
              "then copies it into this folder." % self.title)
        row = tk.Frame(b, bg=th.PANEL)
        row.pack(fill="x", pady=(4, 0))
        self.import_btn = th.button(row, "Import a ROM file...", self.import_file)
        self.import_btn.pack(side="left")
        label(b, "ROMs stay on this PC, in CalcSuite files\\backups\\roms, and are never uploaded. They're TI's "
              "software: keep them for yourself.", fg=th.DIM, pady=(14, 4))
        ui_panels.bind_wheel(b, inner)
        ui_panels.auto_wrap(self.frame, inner)  # The text follows the tab's width
        self.show_found()
        self.check_make()
        self.look()
        self.drain()

    # ---- plumbing ----
    def alive(self):
        return not self.gone

    def ui(self, fn, *args):
        if self.alive():
            self.inbox.put((fn, args))

    def drain(self):
        if self.gone:
            return
        while True:
            try:
                fn, args = self.inbox.get_nowait()
            except queue.Empty:
                break
            try:
                fn(*args)
            except Exception:
                log_error("the PC copy's start page")
        try:
            self.frame.after(50, self.drain)
        except tk.TclError:
            pass

    def destroy(self):
        self.gone = True
        try:
            self.frame.destroy()
        except tk.TclError:
            pass

    # ---- Use a ROM found on this PC ----
    def look(self):
        """Looks for ROMs elsewhere (a worker: it reads the files)"""
        self.found = None
        self.show_found()
        slug, places = self.slug, self.places

        def run():
            try:
                res = find_other_roms(slug, places)
            except Exception:
                log_error("looking for ROMs on this PC")
                res = []
            self.ui(self.got_found, res)
        threading.Thread(target=run, daemon=True).start()

    def got_found(self, res):
        self.found = res
        self.show_found()

    def show_found(self):
        import paths
        b = self.found_box
        for c in b.winfo_children():
            c.destroy()
        if self.found is None:
            label(b, "Looking in Documents, Downloads, the Desktop and other CalcSuite folders...", fg=th.DIM)
            return
        if not self.found:
            label(b, "None found: no ROM of the %s in another CalcSuite folder (Documents\\CalcSuite, the ones "
                  "under Downloads and the Desktop, beside this one) or in %%LOCALAPPDATA%%\\CalcSuite."
                  % self.title, fg=th.DIM)
        for r in self.found:
            box = tk.Frame(b, bg=th.PANEL)
            box.pack(fill="x", pady=(2, 6))
            btn = th.button(box, "Use this one", lambda r=r: self.use(r))
            btn.pack(side="left", anchor="n")
            texts = tk.Frame(box, bg=th.PANEL)
            texts.pack(side="left", fill="x", expand=True, padx=(10, 0))
            tk.Label(texts, text=found_line(r), bg=th.PANEL, fg=th.FG, anchor="w").pack(fill="x")
            tk.Label(texts, text=paths.shown(r["path"]), bg=th.PANEL, fg=th.DIM, font=th.HINT, anchor="w",
                     justify="left", wraplength=560).pack(fill="x")
        link(b, "Look again", self.look)
        try:
            import ui_panels
            ui_panels.bind_wheel(b, self.inner)
        except tk.TclError:
            pass

    def use(self, r):
        """Use this one: checked again and copied (with its .json) into this folder, then opened"""
        if self.busy:
            return
        self.busy = True
        self.status.set("Checking and copying %s..." % os.path.basename(r["path"]))

        def run():
            try:
                path = adopt_rom(r)
            except (OSError, ValueError) as e:
                if isinstance(e, OSError):
                    log_error("copying a ROM found on this PC")
                self.ui(self.failed, "Not copied: %s" % e)
                return
            self.ui(self.done, path, "Copied into this folder as %s." % os.path.basename(path))
        threading.Thread(target=run, daemon=True).start()

    def failed(self, text):
        self.busy = False
        self.status.set(text)

    def done(self, path, text):
        self.busy = False
        self.status.set(text)
        self.on_rom(path)

    # ---- Make a PC copy ----
    def section(self):
        """The plugged-in calculator's PC copy section (made, not shown, when it isn't yet), or None"""
        import ui_panels
        sec = getattr(self.tab, "section", None)
        if sec is not None and getattr(sec.m, "session", None) is not None:
            return sec
        m = connected_mirror(self.app, self.slug)
        if m is None:
            return None
        tab = getattr(self.app, "tabs", {}).get(m.calc.pid)
        if tab is None:
            return None
        panel = tab.panel
        if "PC copy" not in panel.sections:
            panel.sections["PC copy"] = ui_panels._pc_copy_section(panel, panel.body)
        return panel.sections["PC copy"]

    def check_make(self):
        """Make a PC copy only with the calculator plugged in (looked at again every second)"""
        if self.gone:
            return
        ok = connected_mirror(self.app, self.slug) is not None or (
            getattr(self.tab, "section", None) is not None and getattr(self.tab.section.m, "session", None) is not None)
        try:
            self.make_btn.configure(state="normal" if ok else "disabled")
            self.make_note.configure(text="" if ok else "Plug in the %s and switch it on." % self.title)
            self.frame.after(1000, self.check_make)
        except tk.TclError:
            pass

    def make(self):
        from tkinter import messagebox
        sec = self.section()
        if sec is None:
            self.status.set("Plug in the %s and switch it on first." % self.title)
            return
        import ui_panels
        if not messagebox.askokcancel("Start the PC copy?", "Back up the %s, then run the ROM dump program on "
                                      "it (%s)?" % (self.title, ui_panels.PC_COPY[self.slug]["time"]),
                                      parent=self.frame):
            return
        self.on_make(sec)

    # ---- Import a ROM file ----
    def import_file(self):
        path = filedialog.askopenfilename(parent=self.frame.winfo_toplevel(), title="Import a ROM file",
                                          filetypes=[("ROM files", "*.rom *.bin"), ("All files", "*.*")])
        if not path:
            return
        try:
            res = import_rom(path, copy=False)
            if res["slug"] != self.slug:
                self.status.set("Not imported: that's a %s ROM, not a %s one (PC copies > Import a ROM file "
                                "takes it)." % (TITLES[res["slug"]], self.title))
                return
            res = import_rom(path)
        except (OSError, ValueError) as e:
            self.status.set("Not imported: %s" % e)
            return
        self.done(res["path"], "Imported as %s." % os.path.basename(res["path"]))

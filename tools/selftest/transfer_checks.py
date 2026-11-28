"""Sending to the calculators (2026-11-28 bench fixes), with every link faked:

- Get programs: the CE C libraries (a program's LibLoad table, the library AppVars' versions,
  what's missing or too old, the items that fix it), the pinned downloads' SHA-256, the run
  hints, and the panel itself: the completion banner, the orange checks, the libraries offered
  and sent first, errors with what to do
- the TI-89 Titanium only takes files on its Home screen: send_ti.home_89 takes it there in
  small steps (never a key that edits) or stops with what to do; the Mirror's send path uses it
- the TI-84 Plus CE's clock in 12-hour mode: tools/ti84_cli/clock_test.c, built and run where a
  gcc is found; calc_manager's reading of a 12-hour hour

    python -I tools/selftest/transfer_checks.py
"""

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
for _p in (TOOLS, HERE, os.path.join(TOOLS, "ti84_cli")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import calc_files as cf  # noqa: E402
import program_library as pl  # noqa: E402
import send_ti  # noqa: E402
from fake89 import draw_labels_89  # noqa: E402


def check(ok, what):
    print("%-4s transfer %s" % ("PASS" if ok else "FAIL", what))
    return 0 if ok else 1


# ---- The CE C libraries ----

def ce_program(name, body):
    """A .8xp holding an assembly program with this body (after the EF 7B start)"""
    data = b"\xEF\x7B" + body
    return cf.ti8x_bytes([(0x06, name, 0, False, len(data).to_bytes(2, "little") + data)])


def ce_lib(name, ver, magic=b"\xC0\xC1"):
    data = magic + bytes((ver,)) + b"\x00" * 20
    return cf.ti8x_bytes([(0x15, name, 0, True, len(data).to_bytes(2, "little") + data)])


def clibs_group(provides):
    """A fake clibs.8xg: every library as an archived AppVar of its version"""
    entries = []
    for name, ver in provides.items():
        data = (b"\xBF\xFE" if name == "LibLoad" else b"\xC0\xC1") + bytes((ver,)) + b"\x00" * 20
        entries.append((0x15, name.encode(), 0, True, len(data).to_bytes(2, "little") + data))
    return cf.ti8x_bytes(entries)


TABLE = (b"\x21\x00\x00Need LibLoad\x00tiny.cc/clibs\x00\xC0GRAPHX\x00\x07\xC3\x00\x00\x00"
         b"\xC3\x03\x00\x00\xC0FILEIOC\x00\x03\xC3\x00\x00\x00\xC0NOTALIB\x00\x09")
COMPRESSED = b"\x01\x10\x10\xff\xff... ed LibLo\x92//tiny.c ..."


def library_checks():
    f = 0
    items = pl.load()
    by = {i["id"]: i for i in items}
    prov = pl.lib_providers(items)
    clibs = by.get("ce-clibs", {})
    f += check(clibs.get("sha256") == "450bdefb41fe263f8d2d161b7cf431bbf99711f2ef78f02f796d530ed12dfbf0"
               and "/v15.0/clibs.8xg" in clibs.get("download_url", "") and prov.get("LibLoad", (0, 0))[1] == 41
               and prov.get("GRAPHX", (0, 0))[1] == 14,
               "the CE C libraries: v15.0 pinned by SHA-256 (LibLoad 4.1, GRAPHX 14)")
    f += check(by.get("ce-capnhook", {}).get("sha256") and prov.get("CAPNHOOK", (None,))[0] is by.get("ce-capnhook"),
               "capnhook: pinned, and it provides CAPNHOOK")
    ce = [i for i in items if i["calculator"] == "ti84" and i.get("action") == "download"]
    f += check(all(i.get("needs_libs") is not None or "needs_asm" in i and not i["needs_asm"] or i.get("provides")
                   for i in ce), "every CE assembly item in the list says which libraries it needs")
    f += check(all(set(i.get("needs_libs") or {}) <= set(prov) for i in items),
               "every library the list names is one CalcSuite can send")
    f += check(pl.libs_note(by["ce-oiram"], items) == "needs the CE C libraries — CalcSuite sends them" and
               pl.libs_note(by["ce-commas"], items) == "needs the CE C libraries and capnhook — CalcSuite sends them"
               and pl.libs_note(by["ce-pacman"], items) == "", "the list's notes: which need the libraries")
    # A program's table, read from its file
    prog = ce_program(b"CE2048", TABLE)
    item = {"calculator": "ti84", "needs_libs": {"LibLoad": 41, "GRAPHX": 0}}
    need = pl.libs_needed(item, [("CE2048.8xp", prog, None)], items)
    f += check(need == {"LibLoad": 0, "GRAPHX": 7, "FILEIOC": 3},
               "a readable LibLoad table: its libraries and oldest versions (not the list's guess) -> %r" % need)
    need = pl.libs_needed(item, [("OIRAM.8xp", ce_program(b"OIRAM", COMPRESSED), None)], items)
    f += check(need == {"LibLoad": 41, "GRAPHX": 0},
               "a compressed program: the list's libraries, LibLoad at least the one CalcSuite sends -> %r" % need)
    plain = cf.program_8xp("Disp 1", "ZZA")
    f += check(pl.libs_needed({"calculator": "ti84"}, [("ZZA.8xp", plain, None)], items) == {} and
               pl.libs_needed({"calculator": "ti84"}, [("P.8xp", ce_program(b"P", b"\x00\x01plain asm"), None)],
                              items) == {}, "TI-Basic and plain assembly: no libraries")
    f += check(pl.libs_needed(by["ce-clibs"], [], items) == {}, "a library item needs nothing itself")
    # The versions on the calculator
    lib = cf.read_ti8x(ce_lib(b"GRAPHX", 14))[0][4]
    ll = cf.read_ti8x(ce_lib(b"LibLoad", 31, b"\xBF\xFE"))[0][4]
    f += check(pl.lib_version(lib) == 14 and pl.lib_version(lib[2:]) == 14 and pl.lib_version(ll) == 31 and
               pl.lib_version(b"\x10\x00junk") is None, "a library AppVar's version (C0 C1 / BF FE, with or without its size)")
    probs = pl.lib_problems({"LibLoad": 41, "GRAPHX": 7, "FILEIOC": 3, "KEYPADC": 0},
                            {"LibLoad": 31, "GRAPHX": 7, "FILEIOC": None})
    f += check(probs == [("LibLoad", 31, 41), ("FILEIOC", None, 3), ("KEYPADC", None, 0)],
               "too old, unreadable when a version is needed, missing: each a problem -> %r" % probs)
    f += check(pl.lib_problems({"LibLoad": 0, "GRAPHX": 7}, {"LibLoad": None, "GRAPHX": 14}) == [],
               "new enough (or there, when any version does): no problem")
    fix = pl.lib_items_for([("LibLoad", 31, 41), ("GRAPHX", None, 0), ("CAPNHOOK", None, 1)], items)
    f += check([i["id"] for i in fix] == ["ce-clibs", "ce-capnhook"], "the items that fix them, each once")
    f += check(pl.version_text("LibLoad", 41) == "4.1" and pl.version_text("GRAPHX", 14) == "14",
               "versions in words (LibLoad 4.1)")
    # The list after the audit
    f += check(["*.89z", None] in by["89-rm"]["send"] and ["*.89z", None] in by["89-multiloop"]["send"]
               and ["*.89z", None] in by["89-statics"]["send"],
               "89: the assembly helpers the programs call (FLIB, copyto_h) are sent with them")
    f += check(by["89-ecuacion"]["action"] == "page", "89: Ecuacion (Voyage 200 files) opens its page")
    # Run hints
    f += check(pl.run_hint(by["ce-tetrica"], "ti84").startswith("PRGM, pick ATETRIS") and
               pl.run_hint({"needs_asm": True}, "ti84", ["OIRAM"]) ==
               "PRGM, pick OIRAM, ENTER, ENTER (on OS 5.5 or later: from arTIfiCE)" and
               pl.run_hint({}, "ti89", ["bd"]) == "on the Home screen type bd() and press ENTER" and
               "Refresh Libraries" in pl.run_hint({"send": [["*.tns", "/MyLib"]]}, "nspire") and
               "My Documents" in pl.run_hint({"send": [["*.tns", None]]}, "nspire") and
               pl.run_hint(by["ce-clibs"], "ti84").startswith("nothing to run"),
               "run hints: the list's own, the 84's PRGM, the 89's name(), the Nspire's documents and MyLib")
    f += check(all(i.get("run") is None or isinstance(i["run"], str) and i["run"] for i in items),
               "every run text in the list is a sentence")
    return f


def sha_checks():
    """A pinned download: the right file is kept; one that differs is thrown away (no network)"""
    import hashlib
    import urllib.request
    f = 0
    tmp = tempfile.mkdtemp(prefix="calcsuite_sha_")
    good, bad = b"the right file", b"something else"
    real = urllib.request.urlopen

    class Answer(io.BytesIO):
        headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    served = [bad]
    urllib.request.urlopen = lambda req, timeout=0: Answer(served[0])
    try:
        url = "https://github.com/x/y/releases/download/v1/lib.8xg"
        sha = hashlib.sha256(good).hexdigest()
        try:
            pl.download(url, cache=tmp, sha256=sha)
            refused = False
        except ValueError as e:
            refused = "SHA-256" in str(e)
        f += check(refused and not os.listdir(tmp) or refused and not any(
            n.endswith("lib.8xg") for n in os.listdir(tmp)), "a download with the wrong SHA-256 is refused, not kept")
        served[0] = good
        p = pl.download(url, cache=tmp, sha256=sha)
        f += check(open(p, "rb").read() == good, "the right one is kept")
        with open(p, "wb") as fh:
            fh.write(bad)  # The cache's copy changed: fetched again
        p = pl.download(url, cache=tmp, sha256=sha)
        f += check(open(p, "rb").read() == good, "a cached copy that isn't the pinned file is fetched again")
    finally:
        urllib.request.urlopen = real
        shutil.rmtree(tmp, ignore_errors=True)
    return f


# ---- The TI-89 Titanium's Home screen ----

class Fake89(object):
    """The link's cmd for home_89: a screen that moves with the keys as told"""

    def __init__(self, screen, moves=None, shot_ok=True):
        self.screen, self.moves, self.shot_ok, self.log = screen, moves or {}, shot_ok, []

    def frame(self):
        import data_bridge as db
        px = bytearray(b"\xff" * (160 * 100 * 3))

        def dot(x, y):
            i = (y * 160 + x) * 3
            px[i:i + 3] = b"\x00\x00\x00"
        cols = db.HOME_89_DIVIDERS if self.screen in ("home", "busy", "running") else (20, 21, 124, 125)
        for x in cols:
            for y in range(1, 15):
                dot(x, y)
        draw_labels_89(dot, greyed=self.screen == "running")
        if self.screen == "busy":
            for x in range(10, 60):
                dot(x, 86)
        return bytes(px)

    def __call__(self, line, progress=None):
        self.log.append(line)
        if line.startswith("shot "):
            if not self.shot_ok:
                return 4, ["ERR screenshot: no answer"]
            with open(line[5:], "wb") as fh:
                fh.write(b"P6\n160 100\n255\n" + self.frame())
            return 0, ["OK shot 160x100"]
        self.screen = self.moves.get((self.screen, line), self.screen)
        return 0, ["OK"]


def home89_checks():
    f = 0
    tmp = tempfile.mkdtemp(prefix="calcsuite_home89_")
    nap = lambda s: None
    link = Fake89("home")
    f += check(send_ti.home_89(link, tmp, sleep=nap) == (True, []) and link.log == [link.log[0]],
               "89 on its Home screen: one look, no key")
    link = Fake89("busy")
    f += check(send_ti.home_89(link, tmp, sleep=nap)[0] is True and len(link.log) == 1,
               "89 Home with text in the entry line: sent as it is (nothing cleared)")
    # Graph screen: the link's home lands on the Apps desktop, the HOME key on Home
    link = Fake89("graph", {("graph", "home"): "desktop", ("desktop", "keys 115"): "home"})
    ok, how = send_ti.home_89(link, tmp, sleep=nap)
    cmds = [l for l in link.log if not l.startswith("shot")]
    f += check(ok is True and how == ["the link's Home", "HOME"] and cmds == ["home", "keys 115"],
               "89 on the Graph screen: the link's Home, then HOME, a look after each -> %r" % cmds)
    link = Fake89("dialog", {("dialog", "keys 108 115"): "home"})
    ok, how = send_ti.home_89(link, tmp, sleep=nap)
    f += check(ok is True and how[-1] == "ESC, HOME", "89 in a dialog: ESC then HOME")
    link = Fake89("running")  # A program's dialog over Home: the toolbar is greyed (bench)
    ok, why = send_ti.home_89(link, tmp, sleep=nap)
    f += check(ok is False and "program is running" in why and
               not [l for l in link.log if not l.startswith("shot")],
               "89 running a program: no key pressed (ESC would go to the program), says why")
    link = Fake89("stuck")
    ok, why = send_ti.home_89(link, tmp, sleep=nap)
    cmds = [l for l in link.log if not l.startswith("shot")]
    f += check(ok is False and "open the 89's Home screen" in why and "send again" in why and
               cmds == ["home", "keys 115", "keys 108 115"],
               "89 that won't go Home: three steps at most, then what to do")
    f += check(all(c in ("home", "keys 115", "keys 108 115") for c in cmds),
               "89: only Home, HOME and ESC are pressed (nothing that clears or deletes)")
    link = Fake89("graph", shot_ok=False)
    f += check(send_ti.home_89(link, tmp, sleep=nap)[0] is None and link.log[1:] == [],
               "89 whose screen can't be read: no keys, the send goes as it is")
    # The Mirror's send path: home_89_first on its link thread
    import mirror
    said = []

    class M(object):
        frame_path = os.path.join(tmp, "frame.ppm")
        set_status = said.append
    m = M()
    m.session = type("S", (), {"cmd": Fake89("graph", {("graph", "home"): "desktop",
                                                       ("desktop", "keys 115"): "home"})})()
    f += check(mirror.Mirror.home_89_first(m) is True and said and "pressed the link's Home, then HOME" in said[-1],
               "Mirror: before a send the 89 is taken Home, and the status says what was pressed")
    m.session = type("S", (), {"cmd": Fake89("stuck")})()
    f += check(mirror.Mirror.home_89_first(m) is False, "Mirror: an 89 that won't go Home stops the send")
    shutil.rmtree(tmp, ignore_errors=True)
    return f


def mirror_send_checks():
    """The Mirror's link loop: a send to the 89 looks at its screen first; it fails with what to
    do when the 89 won't go Home; a send to the 84 never looks"""
    import mirror
    f = 0
    tmp = tempfile.mkdtemp(prefix="calcsuite_loop_")

    class Session(object):
        def __init__(self, link):
            self.cmd = link

        def alive(self):
            return True

    def loop(slug, link, lines):
        m = mirror.Mirror.__new__(mirror.Mirror)
        m.calc = type("C", (), {"slug": slug, "title": slug, "shot_holdoff": 0,
                                "keepalive_key": None})()
        m.session, m.frame_path, m.jobs_lock, m.jobs = Session(link), os.path.join(tmp, "f.ppm"), threading.Lock(), []
        m.running, m.released, m.present, m.quiet_until, m.last_key = True, False, True, 0, 0
        m.last_keepalive, m.fast_state, m.rec_lock, m.rec = 0, "off", threading.Lock(), None
        m.frames = m.frames_total = 0
        m.set_status = lambda t: None
        got = []

        def answered(line, code, out):  # The loop ends once every job has answered
            got.append((line, code, out))
            if len(got) == len(lines):
                m.running = False
        for line in lines:
            m.jobs.append((line, None, lambda code, out, line=line: answered(line, code, out), None))
        t = threading.Thread(target=m.link_loop, daemon=True)
        t.start()
        t.join(20)
        m.running = False
        return got
    link = Fake89("stuck")
    got = loop("ti89", link, ["send a.89p", "send b.89p"])
    f += check([c for _l, c, _o in got] == [send_ti.NOT_HOME_89] * 2 and
               "open the 89's Home screen" in got[0][2][0] and not any(l.startswith("send") for l in link.log),
               "Mirror loop: the 89 won't go Home, so neither send goes and both say what to do")
    link = Fake89("graph", {("graph", "home"): "desktop", ("desktop", "keys 115"): "home"})
    got = loop("ti89", link, ["send a.89p", "send b.89p"])
    sends = [l for l in link.log if l.startswith("send")]
    looks = link.log.index("send a.89p")
    f += check(sends == ["send a.89p", "send b.89p"] and link.log[looks + 1] == "send b.89p",
               "Mirror loop: taken Home once, then both sends go (one look a batch)")
    link = Fake89("graph")
    loop("ti84", link, ["send a.8xp"])
    f += check(link.log[0] == "send a.8xp", "Mirror loop: the 84 sends without a look")
    shutil.rmtree(tmp, ignore_errors=True)
    return f


# ---- The panel (Get programs), faked ----

class FakePanelMirror(object):
    """What ProgramsSection uses of a Mirror: an 84 whose link answers ls/get/send"""

    def __init__(self, root, vars_):
        from data_checks import FakeCalc
        self.calc = FakeCalc("ti84")
        self.root, self.info, self.vars, self.sent, self.status = root, {"os": "5.4.0"}, vars_, [], []

    def connected(self):
        return True

    def set_status(self, t):
        self.status.append(t)

    def one(self, line):
        word, _, rest = line.partition(" ")
        if word == "ls":
            return 0, ["ITEM type=%02x size=%d arch=1 locked=0 folder=- name=%s" % (t, len(d), n.hex())
                       for (t, n), d in self.vars.items()] + ["OK"]
        if word == "get":
            t, _fo, n, _s, path = rest.split(" ", 4)
            with open(path, "wb") as fh:
                fh.write(self.vars[(int(t, 16), bytes.fromhex(n))])
            return 0, ["OK got"]
        if word == "send":
            with open(rest, "rb") as fh:
                for t, n, _v, _a, d in cf.read_ti8x(fh.read()):
                    self.vars[(t, cf.detokenize_name_84(n, t).encode("utf-8"))] = d
            self.sent.append(os.path.basename(rest))
            return 0, ["OK sent"]
        return 4, ["ERR unknown"]

    def run_batch(self, cmds, timeout=900):
        return [self.one(line) for line, _p in cmds]

    def queue(self, line, note=None, done=None, progress=None):
        res = self.one(line)
        if done:
            threading.Thread(target=done, args=res, daemon=True).start()


def panel_checks():
    import tkinter as tk
    import ui_panels as up
    from data_checks import pump
    f = 0
    root = tk.Tk()
    root.withdraw()
    items = pl.load()
    by = {i["id"]: i for i in items}
    oldll = cf.read_ti8x(ce_lib(b"LibLoad", 31, b"\xBF\xFE"))[0][4]
    m = FakePanelMirror(root, {(0x15, b"LibLoad"): oldll})
    panel = type("P", (), {"m": m})()
    fetched = []
    files = {"ce-oiram": [("OIRAM.8xp", ce_program(b"OIRAM", COMPRESSED), None)],
             "ce-clibs": [("clibs.8xg", clibs_group(by["ce-clibs"]["provides"]), None)],
             "ce-pacman": [("PacMan.8xp", ce_program(b"PACMAN", b"\x00plain"), None)]}

    def fetch(i, progress=None, cache=None):
        fetched.append(i["id"])
        return files[i["id"]]
    asked = []
    real = (pl.fetch_files, up.messagebox.askyesno, up.messagebox.askyesnocancel)
    pl.fetch_files = fetch
    up.messagebox.askyesno = lambda *a, **k: asked.append(("yesno", a[0])) or True
    up.messagebox.askyesnocancel = lambda *a, **k: asked.append(("ync", a[0], a[1])) or True
    up.SENT_THIS_SESSION.clear()
    up.ON_CALC.clear()
    try:
        sec = up.ProgramsSection(panel, root)
        sec.frame.pack()

        def pick(item_id):
            iid = str(sec.items.index(by[item_id]))
            sec.tree.selection_set(iid)
            sec.picked()
        pick("ce-oiram")
        detail = sec.detail.get("1.0", "end")
        f += check("Needs the CE C libraries — CalcSuite sends them" in detail and
                   "needs CE C libraries" in sec.tree.item(str(sec.items.index(by["ce-oiram"])), "text"),
                   "Get programs: Oiram is marked as needing the CE C libraries")
        sec.act_on()
        pump(root, lambda: sec.banner.winfo_ismapped() and not sec.busy, 15)
        q = [a for a in asked if a[0] == "ync"]
        f += check(q and "LibLoad: version 3.1, needs 4.1 or newer" in q[0][2] and "GRAPHX: missing" in q[0][2],
                   "Oiram on a CE with an old LibLoad: the libraries are offered, saying what's wrong")
        f += check(fetched == ["ce-oiram", "ce-clibs"] and m.sent == ["clibs.8xg", "OIRAM.8xp"],
                   "Yes: the CE C libraries download and go first, then Oiram -> %r" % m.sent)
        f += check(not any(a[0] == "yesno" and a[1] == "Replace?" for a in asked),
                   "the old LibLoad is replaced without a second question")
        title, body = sec.banner_title.cget("text"), sec.banner_body.cget("text")
        f += check(title == "Sent Oiram to the TI-84 Plus CE ✓" and "How to run it: PRGM, pick OIRAM" in body
                   and "Sent first: CE C Libraries" in body,
                   "the completion banner: what was sent, the libraries first, how to run it -> %r" % body)
        img = str(sec.tree.item(str(sec.items.index(by["ce-oiram"])), "image")[0])
        f += check(img == str(sec.img_sent) and str(sec.tree.item(str(sec.items.index(by["ce-clibs"])), "image")[0])
                   == str(sec.img_sent) and str(sec.tree.item(str(sec.items.index(by["ce-pacman"])), "image")[0])
                   == str(sec.img_none), "the orange check: Oiram and the libraries, not Pac-Man")
        f += check(up.SENT_THIS_SESSION.get("ti84") >= {"ce-oiram", "ce-clibs"},
                   "the checks are kept for the session")
        pick("ce-oiram")
        f += check("✓ Sent to this TI-84 Plus CE in this session" in sec.detail.get("1.0", "end"),
                   "its description says it was sent")
        # Again: the libraries are there now, no question
        asked.clear()
        m.sent.clear()
        sec.act_on()
        pump(root, lambda: not sec.busy and m.sent, 15)
        f += check(not [a for a in asked if a[0] == "ync"] and m.sent == ["OIRAM.8xp"],
                   "with the libraries on the calculator: no question, only Oiram")
        # A failure: the banner says what to do
        sec.finished(by["ce-pacman"], [], False, "Sent 0, not sent: PacMan.8xp: send (no room, or a name "
                     "the calculator doesn't take?)", [])
        f += check(sec.banner_title.cget("text") == "Pac-Man CE wasn't sent to the TI-84 Plus CE" and
                   "free some room" in sec.banner_body.cget("text") and
                   sec.banner_title.cget("fg") == up.th.RED, "a failed send: a red banner with what to do")
        sec.hide_banner()
        f += check(not sec.banner.winfo_ismapped(), "the banner's × closes it")
        # On load: what the list shows on the calculator (cached downloads only)
        sec2_m = FakePanelMirror(root, {(0x06, b"PACMAN"): b"\x02\x00\xef\x7b"})
        cached = pl.cached_files
        pl.cached_files = lambda i, cache=None: files.get(i["id"]) if i["id"] == "ce-pacman" else None
        try:
            up.SENT_THIS_SESSION.clear()
            sec2 = up.ProgramsSection(type("P", (), {"m": sec2_m})(), root)
            sec2.shown()
            pump(root, lambda: "ce-pacman" in sec2.present, 10)
        finally:
            pl.cached_files = cached
        f += check(sec2.present == {"ce-pacman"} and str(sec2.tree.item(str(sec2.items.index(by["ce-pacman"])),
                                                                        "image")[0]) == str(sec2.img_sent),
                   "on load: a program already on the calculator gets its check")
    finally:
        pl.fetch_files, up.messagebox.askyesno, up.messagebox.askyesnocancel = real
        root.destroy()
    return f


# ---- The CE's clock in 12-hour mode ----

def clock_checks():
    import datetime
    import calc_manager as cm
    f = 0
    pc = datetime.datetime(2026, 11, 28, 13, 5, 0)
    t, twelve = cm.clock_hour12(datetime.datetime(2026, 11, 28, 1, 5, 3), pc, True)
    f += check(t.hour == 13 and twelve, "Info: a 12-hour CE's 1:05 at the PC's 13:05 is 13:05")
    t, _ = cm.clock_hour12(datetime.datetime(2026, 11, 28, 12, 0, 0), datetime.datetime(2026, 11, 28, 0, 10), True)
    f += check(t.hour == 0, "Info: a 12-hour 12:00 near midnight is 0:00")
    t, twelve = cm.clock_hour12(datetime.datetime(2026, 11, 28, 1, 5, 3), pc, False)
    f += check(t.hour == 1 and not twelve, "Info: a 24-hour clock's hour stays as read")
    # The C side: tools/ti84_cli/clock_test.c, where a gcc is found (MSYS2 UCRT64 or PATH)
    gcc_dir = None
    for d in (os.environ.get("CALCSUITE_MINGW"), r"C:\msys64\ucrt64\bin"):
        if d and os.path.isfile(os.path.join(d, "gcc.exe")):
            gcc_dir = d
            break
    gcc = os.path.join(gcc_dir, "gcc.exe") if gcc_dir else shutil.which("gcc")
    tp = os.path.join(os.path.dirname(TOOLS), "third_party")
    usb = sorted(d for d in (os.listdir(tp) if os.path.isdir(tp) else []) if d.startswith("libusb-"))
    if not gcc or not usb:
        print("SKIP transfer clock_test.c (no gcc or no third_party/libusb-*: tools/build_tools.py's needs)")
        return f
    usb = os.path.join(tp, usb[-1])
    out = tempfile.mkdtemp(prefix="calcsuite_clock_")
    exe = os.path.join(out, "clock_test.exe")
    env = dict(os.environ)
    if gcc_dir:
        env["PATH"] = gcc_dir + os.pathsep + env.get("PATH", "")
    p = subprocess.run([gcc, "-std=gnu11", "-Wall", "-Wextra", "-O2", "-I", os.path.join(TOOLS, "ti84_cli"),
                        "-I", os.path.join(usb, "include"), os.path.join(TOOLS, "ti84_cli", "clock_test.c"),
                        os.path.join(usb, "MinGW64", "static", "libusb-1.0.dll.a"), "-o", exe],
                       capture_output=True, text=True, env=env)
    f += check(p.returncode == 0, "clock_test.c builds" + ("" if p.returncode == 0 else ": " + p.stderr[-400:]))
    if p.returncode == 0:
        shutil.copy(os.path.join(usb, "MinGW64", "dll", "libusb-1.0.dll"), out)
        r = subprocess.run([exe], capture_output=True, text=True, env=env, cwd=out)
        for line in r.stdout.splitlines():
            if line.startswith(("PASS", "FAIL")):
                print("%s transfer clock (C) %s" % (line[:4], line[5:]))
        f += check(r.returncode == 0 and "ALL PASSED" in r.stdout, "the 12-hour clock's C checks pass")
    shutil.rmtree(out, ignore_errors=True)
    return f


def main():
    f = library_checks()
    f += sha_checks()
    f += home89_checks()
    f += mirror_send_checks()
    f += panel_checks()
    f += clock_checks()
    return f


if __name__ == "__main__":
    n = main()
    print("\n%s" % ("ALL PASSED" if not n else "%d FAILURE(S)" % n))
    sys.exit(1 if n else 0)

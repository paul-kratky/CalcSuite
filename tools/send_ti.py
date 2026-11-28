"""Send a program to a TI-84 Plus CE or a TI-89 Titanium: TI-Basic as text, or a TI file.

    python -I tools/send_ti.py --calc 84 hello.txt              text -> HELLO.8xp, sent
    python -I tools/send_ti.py --calc 89 hello.tib --name hi     text -> hi.89p, sent
    python -I tools/send_ti.py --calc 84 GAME.8xp                a TI file as it is
    python -I tools/send_ti.py --calc 84 hello.txt --out HELLO.8xp   only make the file

A text file (.txt, .tib, .bas) is TI-Basic as you would type it:
- TI-84 Plus CE: turned into the calculator's tokens here (calc_files.tokenize_84). The PC
  spellings work: -> for the store arrow, <= >= !=, sqrt(, pi, theta, ^2, ^-1, L1, Y1, E in a
  number for the EE key; or the calculator's own symbols (→ ≤ ≥ ≠ √ π θ ² ⁻¹). A leading ':'
  on a line is dropped. The program's name: --name, else the file's name (up to 8 capitals).
- TI-89 Titanium: sent as text, the way the 89's own Program Editor keeps a program; the
  calculator tokenizes it the first time it runs. The text may start with the program's own
  line (`zztest()` or `zztest(a,b)`) and Prgm ... EndPrgm (Func ... EndFunc makes a
  function); without them it is the body of a program with no arguments. -> <= >= != sqrt( pi
  theta and the symbols become the 89's characters. Run it with `name()`.

Nothing on the calculator is replaced unless you add --replace: a variable with the same name
stops the send. After sending, the calculator's list is read again to check it arrived.

Exit code 0 = sent, 1 = usage or a file the calculator can't take, 2 = no calculator,
3 = USB driver problem, 4 = link error, 5 = not found after sending, 6 = local file error,
7 = a variable with that name is already on the calculator, 8 = the TI-89 Titanium isn't on its
Home screen (it takes files only there) and couldn't be taken there.
"""

import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import calc_files as cf  # noqa: E402
import nspire_link  # noqa: E402

SOURCE_EXTS = (".txt", ".tib", ".bas")
TI_EXTS = {
    "ti84": ("*.8xp *.8xv *.8xl *.8xm *.8xn *.8xs *.8xy *.8xc *.8ci *.8ca *.8xd *.8xg *.8xw "
             "*.8xz *.8xt"),
    "ti89": "*.89p *.89f *.89e *.89l *.89m *.89c *.89t *.89s *.89d *.89a *.89i *.89x *.89y *.89z *.89g",
}
TITLE = {"ti84": "TI-84 Plus CE", "ti89": "TI-89 Titanium"}


class NeedName(ValueError):
    """A text file whose name can't be the program's: ask for one"""


def slug_of(calc):
    s = str(calc).lower().replace("-", "").replace(" ", "")
    if s in ("84", "ti84", "84ce", "ti84ce", "ti84plusce"):
        return "ti84"
    if s in ("89", "ti89", "89t", "ti89t", "ti89titanium"):
        return "ti89"
    raise ValueError("--calc is 84 or 89")


def read_text(path):
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def is_ti_file(path):
    with open(path, "rb") as f:
        return f.read(4) == b"**TI"


def variables(blob, slug):
    """The variables in a TI file for this calculator: [(folder, name, type)] as the link's
    listing shows them. Raises ValueError for a file the calculator can't take."""
    if blob[:8] == b"**TIFL**":
        raise ValueError("an app or OS file: those can't be sent here")
    if slug == "ti84":
        if blob[:8] in (b"**TI89**", b"**TI92P*"):
            raise ValueError("a TI-89 file: send it to the TI-89 Titanium")
        out = []
        for vtype, name, _v, _a, _d in cf.read_ti8x(blob):
            if vtype in (0x13, 0x23, 0x24, 0x25, 0x26, 0x27):
                raise ValueError("backups, apps and OS files can't be sent here")
            out.append((b"", cf.detokenize_name_84(name, vtype).encode("utf-8"), vtype))
        return out
    if blob[:8] == b"**TI83F*":
        raise ValueError("a TI-84 Plus file: send it to the TI-84 Plus CE")
    out = []
    for folder, name, vtype, _a, _d in cf.read_ti89(blob):
        if vtype in (0x18, 0x1D, 0x23, 0x24):
            raise ValueError("backups, apps and OS files can't be sent here")
        out.append((folder, name, vtype))
    return out


def prepare(path, slug, name=None, out_dir=None, warnings=None):
    """A text or TI file -> (the TI file to send, [(folder, name, type)]). A text file is
    turned into a .8xp / .89p in out_dir (a temporary folder by default). Raises NeedName when
    a text file has no usable name, ValueError (or OSError) for anything else. A list as
    `warnings` gets the 84 tokenizer's notes on words that look like misspelt commands."""
    stem, ext = os.path.splitext(os.path.basename(path))
    if is_ti_file(path):
        with open(path, "rb") as f:
            return path, variables(f.read(), slug)
    if ext.lower() not in SOURCE_EXTS:
        raise ValueError("not a TI file, and not TI-Basic text (%s)" % ", ".join(SOURCE_EXTS))
    text = read_text(path)
    out_dir = out_dir or os.path.join(tempfile.gettempdir(), "calcsuite_send")
    os.makedirs(out_dir, exist_ok=True)
    if slug == "ti84":
        name = (name or cf.name_84_from(stem) or "").upper()
        if not name:
            raise NeedName("%s: what should the program be called? (up to 8 capitals or "
                           "digits, a letter first)" % os.path.basename(path))
        blob = cf.program_8xp(text, name, warnings=warnings)
        out = os.path.join(out_dir, name.replace("θ", "theta") + ".8xp")
    else:
        try:
            name, vtype, blob = cf.program_89p(text, name, default=cf.name_89_from(stem))
        except ValueError as e:
            if "no program name" in str(e):
                raise NeedName("%s: what should the program be called? (up to 8 letters or "
                               "digits, a letter first)" % os.path.basename(path))
            raise
        out = os.path.join(out_dir, name + (".89p" if vtype == 0x12 else ".89f"))
    with open(out, "wb") as f:
        f.write(blob)
    return out, variables(blob, slug)


def clashes(wanted, listing, slug):
    """The names in `wanted` ([(folder, name, type)]) already on the calculator (its `ls`)"""
    have = set()
    for i in cf.parse_dusb_ls(listing):
        key = i["name"].lower() if slug == "ti89" else i["name"]
        have.add(((i["folder"] or b"main").lower() if slug == "ti89" else b"", key))
    out = []
    for folder, name, _t in wanted:
        key = ((folder or b"main").lower(), name.lower()) if slug == "ti89" else (b"", name)
        if key in have:
            out.append(cf.name_text(name))
    return out


def how_to_run(slug, wanted):
    progs = [cf.name_text(n) for _f, n, t in wanted if t in (0x05, 0x06, 0x12, 0x13)]
    if not progs:
        return ""
    if slug == "ti84":
        return "Run it: PRGM, pick %s, Enter Enter" % progs[0]
    return "Run it: type %s() and Enter" % progs[0]


# ---- From a window (mirror.py's "Send program...") ----

def send_from_window(mirror, kit):
    """Mirror's Send program for the 84 and the 89: pick a file, make the TI file, ask before
    replacing, send on the link thread with progress in the status line"""
    from tkinter import filedialog, messagebox, simpledialog
    slug, root = mirror.calc.slug, mirror.root
    progs = os.path.join(kit, "programs")
    path = filedialog.askopenfilename(
        parent=root, title="Send to the %s" % mirror.calc.title,
        initialdir=progs if os.path.isdir(progs) else kit,
        filetypes=[("TI-Basic text and TI files", "*.txt *.tib *.bas " + TI_EXTS[slug]),
                   ("All files", "*.*")])
    if not path:
        return
    send_path(mirror, path, kit)


def send_path(mirror, path, kit, done=None, name=None):
    """A TI-Basic text or TI file sent from the app: made into a TI file (asking for a name if
    needed), checked against what's on the calculator (asking before replacing), sent on the
    link thread. done(ok, message) is called on the window's thread at the end."""
    from tkinter import messagebox, simpledialog
    slug, root = mirror.calc.slug, mirror.root
    finish = (lambda ok, msg: (mirror.set_status(msg), done and done(ok, msg)))
    if name:
        try:
            warnings = []
            ti, wanted = prepare(path, slug, name, os.path.join(kit, "build"), warnings)
        except (OSError, ValueError) as e:
            finish(False, "Not sent: %s" % e)
            return
        if warnings and not messagebox.askyesno(
                "Check the program", "These look like mistakes:\n\n%s\n\nSend it anyway?"
                % "\n\n".join(warnings[:8]), icon="warning", parent=root):
            finish(False, "Not sent: %s" % warnings[0])
            return
    else:
        ti, wanted = prepare_asking(path, slug, root, os.path.join(kit, "build"), mirror.set_status,
                                    simpledialog)
    if not ti:
        if done:
            done(False, "Not sent")
        return
    send_prepared(mirror, [(ti, wanted)], finish)


def send_prepared(mirror, files, finish, replace_ok=()):
    """[(TI file, wanted)] sent one by one after one look at the calculator's list; asks once
    before replacing any name (except the names in replace_ok: libraries the user already
    agreed to update). finish(ok, message) on the window's thread."""
    from tkinter import messagebox
    slug, root = mirror.calc.slug, mirror.root
    mirror.set_status("Checking what's on the %s..." % mirror.calc.title)

    def listed(code, lines):  # On the link thread
        root.after(0, lambda: go(code, lines))

    def go(code, lines):
        if code:
            finish(False, "Not sent: couldn't read the calculator's list (%s)" % _last(lines))
            return
        same = []
        for _ti, wanted in files:
            same += [n for n in clashes(wanted, lines, slug) if n not in replace_ok]
        if same and not messagebox.askyesno(
                "Replace?", "%s %s already on the %s. Replace?" % (
                    ", ".join(same[:12]), "is" if len(same) == 1 else "are", mirror.calc.title),
                parent=root):
            finish(False, "Not sent")
            return
        state = {"left": len(files), "errors": [], "sent": []}

        def report():  # Defined first: a quick link can answer before the loop ends
            if state["errors"]:
                finish(not state["sent"] and False, "Sent %d, not sent: %s" % (
                    len(state["sent"]), "; ".join(state["errors"][:3])))
            elif len(state["sent"]) == 1:
                base, wanted = state["sent"][0]
                finish(True, "Sent %s. %s" % (base, how_to_run(slug, wanted)))
            else:
                finish(True, "Sent %d files" % len(state["sent"]))
        for ti, wanted in files:
            base = os.path.basename(ti)

            def progress(n, total, base=base):
                mirror.set_status("Sending %s: %d%%" % (base, 100 * n // total if total else 0))

            def sent(code, lines, base=base, wanted=wanted):
                ok = [l for l in lines if l.startswith(("OK", "ERR"))]
                if code == 0:
                    state["sent"].append((base, wanted))
                else:
                    state["errors"].append("%s: %s" % (base, ok[-1][4:] if ok else "exit %d" % code))
                state["left"] -= 1
                if state["left"] == 0:
                    root.after(0, report)
            mirror.queue("send " + os.path.abspath(ti), None, sent, progress)

    mirror.queue("ls", None, listed)


def _last(lines):
    l = [x for x in lines if x.startswith(("OK", "ERR"))]
    l = l[-1] if l else (lines[-1] if lines else "no answer")
    return l[4:] if l.startswith("ERR ") else l


# ---- The TI-89 Titanium takes files only on its Home screen ----
# On the Graph screen (and in the other apps) it doesn't answer a send (bench, OS 3.10,
# 2026-11-28). Before a send, CalcSuite looks at its screen (data_bridge.ti89_home_state: the
# Home screen's toolbar) and, when it isn't Home, takes it there in small steps, looking after
# each: the link's "home" (it leaves any app; with the Apps desktop on, the OS 3 default, it
# stops on the desktop), the HOME key (from the desktop or an app: the Home screen itself; on
# Home it does nothing), then ESC and HOME (a menu or a dialog open first). Nothing that edits,
# deletes or clears anything. If it still isn't Home, the send stops and says what to do.

NOT_HOME_89 = 8  # The exit code a send gets when the 89 couldn't be brought to its Home screen
KEY_HOME_89, KEY_ESC_89 = 277, 264
HOME_STEPS_89 = (("home", "the link's Home"), ("keys %x" % KEY_HOME_89, "HOME"),
                 ("keys %x %x" % (KEY_ESC_89, KEY_HOME_89), "ESC, HOME"))
NOT_HOME_TEXT = ("the TI-89 Titanium takes files only on its Home screen, and CalcSuite couldn't "
                 "get it there: open the 89's Home screen (the HOME key, or Home on its Apps "
                 "desktop), then send again")
RUNNING_TEXT = ("a program is running on the TI-89 Titanium, and it can't take files until it "
                "ends: finish it (or press ON to break it), then send again")


def read_ppm(path):
    """(width, height, RGB bytes) of a P6 picture (the link's shot)"""
    with open(path, "rb") as f:
        data = f.read()
    parts = data.split(maxsplit=4)
    w, h = int(parts[1]), int(parts[2])
    return w, h, parts[4][:w * h * 3]


def screen_89(cmd, tmp_dir):
    """The 89's Home state from a screenshot: "home", "busy" (Home, text in its entry line),
    "other", or None when the screen can't be read"""
    from data_bridge import ti89_home_state
    path = os.path.join(tmp_dir or tempfile.gettempdir(), "zzhome89_%d.ppm" % os.getpid())
    code, _lines = cmd("shot " + path)
    if code:
        return None
    try:
        state = ti89_home_state(read_ppm(path))
    except (OSError, ValueError, IndexError):
        return None
    try:
        os.remove(path)
    except OSError:
        pass
    return state


def home_89(cmd, tmp_dir=None, pause=0.8, sleep=None):
    """Brings the 89 to its Home screen before a send. cmd(line) -> (code, lines): the link
    (on the link thread). Returns (True, steps taken), (False, what to do) when it couldn't, or
    (None, why) when its screen can't be read (the send then goes as it is)."""
    import time
    sleep = sleep or time.sleep
    state = screen_89(cmd, tmp_dir)
    if state is None:
        return None, "the 89's screen couldn't be read"
    if state in ("home", "busy"):
        return True, []
    if state == "running":  # Keys would go to the program (ESC cancels its dialogs): none sent
        return False, RUNNING_TEXT
    taken = []
    for line, what in HOME_STEPS_89:
        code, _lines = cmd(line)
        taken.append(what)
        sleep(pause)  # The 89 redraws the screen after the key
        if code == 0 and screen_89(cmd, tmp_dir) in ("home", "busy"):
            return True, taken
    return False, NOT_HOME_TEXT


# ---- Libraries on the calculator (the CE C libraries) ----

def calc_libs(run, names, tmp_dir=None):
    """{library: version, or None when it's there but its version can't be read} for the
    AppVars in names that are on the TI-84 Plus CE. run(line) -> (code, lines), on a worker
    thread. Raises OSError when the calculator's list can't be read."""
    import program_library as plib
    code, lines = run("ls")
    if code:
        raise OSError("couldn't read the calculator's list: %s" % _last(lines))
    out = {}
    tmp = tmp_dir or tempfile.gettempdir()
    for i in cf.parse_dusb_ls(lines):
        name = i["name"].decode("latin-1")
        if i["type"] != 0x15 or name not in names:
            continue
        path = os.path.join(tmp, "zzlib_%d.bin" % os.getpid())
        code, _l = run("get %02x %s %s %d %s" % (i["type"], cf.to_hex(i["folder"]), cf.to_hex(i["name"]),
                                                 i["size"], path))
        ver = None
        if code == 0:
            try:
                with open(path, "rb") as f:
                    ver = plib.lib_version(f.read())
                os.remove(path)
            except OSError:
                pass
        out[name] = ver
    return out


def prepare_asking(path, slug, parent, out_dir, say, simpledialog):
    """prepare(), asking for a name when the file's own can't be one. (TI file, variables) or
    (None, None) with the reason given to say()"""
    name = None
    for _ in range(3):
        try:
            warnings = []
            ti, wanted = prepare(path, slug, name, out_dir, warnings)
            if warnings:
                from tkinter import messagebox
                more = "\n... and %d more" % (len(warnings) - 8) if len(warnings) > 8 else ""
                if not messagebox.askyesno(
                        "Check the program", "%s: these look like mistakes:\n\n%s%s\n\nSend it "
                        "anyway?" % (os.path.basename(path), "\n\n".join(warnings[:8]), more),
                        icon="warning", parent=parent):
                    say("Not sent: %s" % warnings[0])
                    return None, None
            return ti, wanted
        except NeedName as e:
            name = simpledialog.askstring("Program name", str(e), parent=parent)
            if not name:
                say("Not sent: no name")
                return None, None
            name = name.strip()
        except (OSError, ValueError) as e:
            say("Not sent: %s: %s" % (os.path.basename(path), e))
            return None, None
    say("Not sent: that name can't be used")
    return None, None


# ---- The command line ----

HELP = {
    2: "No %s found on USB: plugged in with a data cable, switched on?",
    3: "The calculator is on USB but can't be opened: no WinUSB driver (CalcSuite's Calculator "
       "info > Install the WinUSB driver..., or the user guide's Zadig steps), or another "
       "program (TI Connect, the mirror) has it.",
    4: "The calculator didn't answer: switch it on, go to the home screen, try again.",
}


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="Send a program to a TI-84 Plus CE or TI-89 Titanium")
    ap.add_argument("file")
    ap.add_argument("--calc", required=True, help="84 or 89")
    ap.add_argument("--name", help="the program's name (text files)")
    ap.add_argument("--replace", action="store_true", help="replace a variable of the same name")
    ap.add_argument("--out", help="only write the TI file here, send nothing")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        slug = slug_of(a.calc)
        if not os.path.isfile(a.file):
            print("ERROR: no such file: %s" % a.file)
            return 6
        warnings = []
        ti, wanted = prepare(a.file, slug, a.name, warnings=warnings)  # Made in a temp folder
        for w in warnings:
            print("WARNING: " + w)
    except (ValueError, OSError) as e:
        print("ERROR: %s" % e)
        return 1
    if a.out:
        if os.path.abspath(ti) != os.path.abspath(a.out):
            shutil.copyfile(ti, a.out)
        print("Wrote %s" % a.out)
        return 0
    try:
        s = nspire_link.Session(cli=nspire_link.CLI_84 if slug == "ti84" else nspire_link.CLI_89)
    except nspire_link.LinkError as e:
        for l in e.lines:
            print("  " + l)
        print("ERROR: " + HELP.get(e.code, "link error %d" % e.code).replace("%s", TITLE[slug]))
        return e.code
    with s:
        code, lines = s.cmd("ls")
        if code:
            print("ERROR: couldn't read the calculator's list: %s" % "; ".join(lines[-1:]))
            return code
        same = clashes(wanted, lines, slug)
        if same and not a.replace:
            print("ERROR: already on the %s: %s (add --replace to replace it)" % (TITLE[slug],
                                                                                 ", ".join(same)))
            return 7
        if slug == "ti89":
            ok, how = home_89(s.cmd)
            if ok is False:
                print("ERROR: " + how)
                return NOT_HOME_89
            if ok and how:
                print("The 89 wasn't on its Home screen: pressed %s" % ", then ".join(how))
        print("Sending %s to the %s..." % (os.path.basename(ti), TITLE[slug]))

        def progress(n, total):
            print("  %d%% (%d of %d bytes)" % (100 * n // total if total else 0, n, total))
        code, lines = s.cmd("send " + os.path.abspath(ti), progress)
        for l in lines:
            if l.startswith("ERR"):
                print("  " + l[4:])
        if code:
            print("ERROR: not sent")
            return code
        code, after = s.cmd("ls")
    missing = [cf.name_text(n) for f, n, t in wanted if not clashes([(f, n, t)], after, slug)]
    if missing:
        print("ERROR: sent, but not in the calculator's list: %s" % ", ".join(missing))
        return 5
    print("Sent and found on the calculator: %s. %s" % (
        ", ".join(cf.name_text(n) for _f, n, _t in wanted), how_to_run(slug, wanted)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# SPDX-License-Identifier: MIT
"""The PC copy (CEmu or TiEmu in its tab) as a "target" for the side panel's sections: what a
calculator's Mirror is to them, with the emulator in place of the USB link.

The sections (Symbols, Functions, Get programs, Macros) and the Program editor talk to a
calculator through its Mirror: key commands ("keys 9a 9b"), "send FILE", "ls", ... queued for
the link thread. EmuTarget takes the same commands and plays them into the emulator:

- keys: each calculator key code becomes the presses that type it on the keypad (emu_keys.py),
  pressed in the emulator's window through the PC keys its key map turns into calculator keys
  (keypad_draw's "emu", the Keypad section's path), one at a time on a worker thread;
- send: CEmu gets the files through its own command line (--id CalcSuite --send FILE
  --no-reset reaches the running one); TiEmu through its Quick send: tiemu.ini names one file
  (emulator_files.tiemu_quicksend_file) that CalcSuite fills with a TI-89 group of the files,
  then presses F10 in TiEmu's window (TiEmu's own "send the quick-send file" key);
- ls: answered with an empty list (neither emulator can be asked what it holds while it runs);
- setclock (TiEmu): the 89's clock at the PC's date and time, sent as TI's link software sets
  it (a "Clock" variable, type 0x18: libticalcs calc_9x.cc set_clock) through the Quick send.

The mouse on the emulator's screen (wheel, double click, right and middle click, a click on
the 89's toolbar or an 84 menu line) goes the way a real calculator tab's does (mirror.Mirror
on_click, on_double, on_button, on_wheel), through the same keys.

MIT, like the rest of CalcSuite. The emulators are separate programs (GPL): only their windows
and command lines are used.
"""

import os
import queue
import subprocess
import threading
import time
import tkinter as tk

import calc_models
import emu_host as eh
import emu_keys

HOLD_S = 0.07     # A key held this long (the emulated keypad is scanned every few ms)
GAP_S = 0.07      # And released this long before the next
MENU_WAIT_S = 0.35  # A menu drawing before its item is picked ("wait" in emu_keys)
HISTORY = 12


def model_for(slug):
    """The calculator's model class, titled as the PC copy ("TI-84 Plus CE (PC copy)")"""
    base = calc_models.BY_SLUG[slug]
    return type(base.__name__ + "Copy", (base,), {"title": base.title + " (PC copy)", "pc_copy": True})


def key_dicts(slug):
    import keypad_draw as kd
    return {k["id"]: k for k in kd.all_keys(slug)}


def press_list(slug, presses):
    """Presses (emu_keys) -> [(vk, shift) or "wait"]; None when one isn't on the keypad"""
    keys = key_dicts(slug)
    out = []
    for p in presses:
        if p == "wait":
            out.append("wait")
        elif p.startswith("vk:"):
            out.append((int(p[3:]), False))
        else:
            k = keys.get(p)
            if k is None or not k.get("emu"):
                return None
            out.append(tuple(k["emu"]))
    return out


def clock_data_89(t=None):
    """The TI-89 Titanium's clock as the link sets it (libticalcs calc_9x.cc set_clock: a
    variable "Clock" of type 0x18; its data the year, month, day, hours, minutes, seconds, the
    date format 1 = MM/DD/YY and the time format 12, then 0xFF), at the PC's local time t"""
    lt = time.localtime(time.time() if t is None else t)
    return bytes((0, 0, lt.tm_year >> 8, lt.tm_year & 0xFF, lt.tm_mon, lt.tm_mday, lt.tm_hour, lt.tm_min,
                  lt.tm_sec, 1, 12, 0xFF))


def clock_group_89(t=None):
    """A TI-89 group file holding just the clock: what TiEmu's Quick send sends to set it"""
    import calc_backup
    return calc_backup.ti89_group_bytes([(b"main", b"clock", 0x18, False, clock_data_89(t))],
                                        comment="CalcSuite: the PC's clock")


def parse_codes(line, fmt="%x"):
    """ "keys 9a 5" / "key 9a" -> [codes]"""
    return [int(x, 16) for x in line.split()[1:]]


class EmuTarget(object):
    """One PC copy tab's target (EmuTab.target)"""

    can_list = False   # No "ls": the marks and the libraries check don't apply
    is_emulator = True

    def __init__(self, tab):
        self.tab = tab
        self.app = tab.app
        self.slug = tab.slug
        self.calc = model_for(tab.slug)
        self.mark_key = "emu:" + tab.slug
        self.root = tab.frame
        self.frame_path = None   # No link pictures (the macros' "did the screen change" check skips)
        self.keys_on = tk.BooleanVar(master=tab.frame, value=True)
        self.info = {}
        self.listeners, self.key_taps = [], []
        self.armed, self.armed_listeners = None, []
        self.history = []
        self.manager = None
        self.click_acted = 0.0
        self.jobs = queue.Queue()
        self.busy = 0            # Jobs queued and not done (a spinning wheel queues no more)
        self.running = True
        threading.Thread(target=self._worker, daemon=True).start()
        self.load_info()

    def load_info(self):
        """The ROM's note (which OS it came from): the Programs section's "needs an older OS" """
        try:
            import json
            with open(os.path.splitext(self.tab.rom)[0] + ".json", encoding="utf-8") as fh:
                note = json.load(fh)
            os_ = note.get("os") or note.get("os_version")
            if os_:
                self.info = {"os": os_, "name": self.calc.title}
        except (OSError, ValueError, TypeError, AttributeError):
            self.info = {"name": self.calc.title}

    # ---- What a Mirror has ----
    @property
    def session(self):
        s = self.tab.session
        if s is None or s.state not in (eh.EMBEDDED, eh.OWN) or not s.hwnd or self.tab.gone:
            return None
        return s

    def connected(self):
        return self.session is not None

    def set_status(self, text):
        try:
            self.root.after(0, self.tab.status.set, text)
        except (tk.TclError, RuntimeError):
            pass

    def stop(self):
        self.running = False
        self.jobs.put(None)

    def queue(self, line, note=None, done=None, progress=None):
        """A command for the worker (as Mirror.queue). done(code, lines) on the worker."""
        if line.startswith(("key ", "keys ")):
            for tap in list(self.key_taps):  # A macro recording
                tap(line)
        self.busy += 1
        self.jobs.put((line, done, progress))

    def run_batch(self, cmds, timeout=900):
        """[(line, progress)] waited for: [(code, lines)] (a worker thread only)"""
        results = [None] * len(cmds)
        evs = []
        for k, (line, progress) in enumerate(cmds):
            ev = threading.Event()
            evs.append(ev)

            def done(code, lines, k=k, ev=ev):
                results[k] = (code, lines)
                ev.set()
            self.queue(line, None, done, progress)
        t0 = time.time()
        for ev in evs:
            ev.wait(max(0.1, timeout - (time.time() - t0)))
        return [r or (4, ["ERR no answer from the PC copy"]) for r in results]

    def pressed(self, keysym, char, names, text=None):
        label = text or self.calc.keys_label(names or [])
        self.history.append(label)
        del self.history[:-HISTORY]
        self.set_status("%s → %s" % (self.tab.name, label))
        for fn in list(self.listeners):
            try:
                fn(keysym)
            except tk.TclError:
                pass

    def _check(self):
        if self.session is None:
            self.set_status("%s isn't running: open it first." % self.tab.name)
            return False
        return True

    def send_codes(self, codes, what):
        if not self._check():
            return False
        _p, missing = emu_keys.presses(self.slug, codes)
        if missing:
            self.set_status("%s: no keys on the %s's keypad type that (%s)" % (
                what, self.calc.title, ", ".join("%x" % c for c in missing[:3])))
            return False
        self.queue("keys " + " ".join("%x" % c for c in codes))
        self.pressed(None, None, [], text=what)
        return True

    def send_names(self, names, what=None):
        codes = [self.calc.resolve(n) for n in names]
        if not names or any(c is None for c in codes):
            return False
        return self.send_codes(codes, what or self.calc.keys_label(names))

    def send_key(self, name):
        return self.send_names([name])

    def press(self, names, keysym=None, what=None):
        return self.send_names(list(names), what)

    def arm(self, mod):
        self.armed = None

    # ---- The mouse on the emulator's screen (a real tab's rules: calc_models) ----
    def on_click(self, x, y, frame=None):
        names = self.calc.click(x, y, frame)
        if names and self.send_names(names, "click → " + self.calc.keys_label(names)):
            self.click_acted = time.time()
            return True
        return False

    def on_double(self):
        if time.time() - self.click_acted < 0.6:
            return
        if self.calc.double_click:
            self.send_names([self.calc.double_click], "double click → " + self.calc.calc_label(self.calc.double_click))

    def on_button(self, which):
        name = {"right": self.calc.right_click, "middle": self.calc.middle_click}[which]
        if name:
            self.send_names([name], "%s click → %s" % (which, self.calc.calc_label(name)))

    def on_wheel(self, delta, shift):
        if self.busy > 6:
            return
        steps = max(1, min(5, abs(delta) // 120))
        up, down, left, right = self.calc.wheel
        name = (left if delta > 0 else right) if shift else (up if delta > 0 else down)
        self.send_names([name] * steps, "wheel → " + self.calc.calc_label(name))

    # ---- Sending files ----
    def send_files(self, paths, done):
        """The TI files into the running emulator; done(ok, message) on the worker"""
        self.queue("sendmany " + "|".join(os.path.abspath(p) for p in paths), None,
                   lambda code, lines: done(code == 0, (lines[-1] if lines else "")[4:].strip()
                                            if code else "Sent %d file(s) to the %s" % (len(paths), self.calc.title)))

    # ---- The worker ----
    def _worker(self):
        while self.running:
            job = self.jobs.get()
            if job is None:
                return
            line, done, progress = job
            try:
                code, lines = self._run(line, progress)
            except Exception as e:
                try:
                    import mirror
                    mirror.log_error("the %s's commands" % self.tab.name)
                except Exception:
                    pass
                code, lines = 4, ["ERR %s" % e]
            self.busy = max(0, self.busy - 1)
            if done is not None:
                try:
                    done(code, lines)
                except Exception:
                    pass

    def _run(self, line, progress):
        word = line.split(" ", 1)[0]
        if self.session is None:
            return 4, ["ERR %s isn't running" % self.tab.name]
        if word in ("key", "keys"):
            return self._keys(parse_codes(line))
        if word == "ls":
            return 0, []
        if word == "home":
            return self._keys([self.calc.code_for("home")]) if self.slug == "ti89" else (0, [])
        if word == "send":
            return self._send([line[5:].strip()])
        if word == "launch" and self.slug == "ti84":
            return self._ipc(["--launch", line[7:].strip()], "start the program")
        if word == "setclock" and self.slug == "ti89":
            return self._quicksend(clock_group_89(), 0)
        if word == "sendmany":
            return self._send([p for p in line[9:].split("|") if p])
        return 4, ["ERR the PC copy can't do %r" % word]

    def _keys(self, codes):
        presses, missing = emu_keys.presses(self.slug, codes)
        if missing:
            return 4, ["ERR no keypad keys for %s" % ", ".join("%x" % c for c in missing)]
        seq = press_list(self.slug, presses)
        if seq is None:
            return 4, ["ERR a key isn't on the keypad"]
        for p in seq:
            if p == "wait":
                time.sleep(MENU_WAIT_S)
                continue
            if not self._press(*p):
                return 4, ["ERR %s closed" % self.tab.name]
        return 0, ["OK"]

    def _on_tk(self, fn):
        """fn() on Tk's thread, waited for (at most a second)"""
        ev = threading.Event()
        box = []

        def run():
            try:
                box.append(fn())
            finally:
                ev.set()
        try:
            self.root.after(0, run)
        except (tk.TclError, RuntimeError):
            return None
        ev.wait(1.0)
        return box[0] if box else None

    def _press(self, vk, shift):
        s, w = self.session, self.tab.win
        if s is None or w is None or not w.alive(s.hwnd):
            return False
        if shift:
            # CEmu's vars, X,T,θ,n and (-) are shifted characters: typed for real (SendInput)
            # with the keyboard on CEmu, as the Keypad does
            self._on_tk(s.focus)
            w.send_key(vk, shift=True)
            time.sleep(HOLD_S)
            w.send_key(vk, shift=True, up=True)
        else:
            w.post_key(s.hwnd, vk)
            time.sleep(HOLD_S)
            w.post_key(s.hwnd, vk, up=True)
        time.sleep(GAP_S)
        return True

    def _send(self, paths):
        missing = [p for p in paths if not os.path.isfile(p)]
        if missing:
            return 6, ["ERR no such file: %s" % missing[0]]
        if self.slug == "ti84":
            return self._send_cemu(paths)
        return self._send_tiemu(paths)

    def _send_cemu(self, paths):
        args = []
        for p in paths:
            args += ["--send", os.path.normpath(p)]
        code, lines = self._ipc(args + ["--no-reset"], "take the files")
        if code:
            return code, lines
        # CEmu hands the files to its link a moment after the command returns (its guiDelay)
        size = sum(os.path.getsize(x) for x in paths)
        time.sleep(0.6 + size / 60000.0)
        return 0, ["OK sent"]

    def _ipc(self, args, what):
        """A command for the running tab CEmu (--id CalcSuite: CEmu hands it over and ends)"""
        import emu_tabs
        import pc_copy
        exe = pc_copy.cemu_path()
        if not exe:
            return 4, ["ERR CEmu isn't there"]
        p = eh.popen_detached(emu_tabs.cemu_ipc(exe, *args))
        try:
            p.wait(30)
        except subprocess.TimeoutExpired:
            return 4, ["ERR CEmu didn't %s" % what]
        return 0, ["OK"]

    def _send_tiemu(self, paths):
        import calc_backup
        import calc_files as cf
        entries = []
        for p in paths:
            with open(p, "rb") as fh:
                blob = fh.read()
            try:
                entries += cf.read_ti89(blob)
            except ValueError as e:
                return 4, ["ERR %s can't go to TiEmu: %s" % (os.path.basename(p), e)]
        return self._quicksend(calc_backup.ti89_group_bytes(entries, comment="CalcSuite to TiEmu"),
                               sum(len(e[4]) for e in entries))

    def _quicksend(self, blob, size):
        """blob (a TI-89 group file) into TiEmu: written to its Quick send file, then F10 in its
        window (TiEmu sends that file: popup.c, keyboard.c)"""
        import emulator_files
        qs = emulator_files.tiemu_quicksend_file()
        os.makedirs(os.path.dirname(qs), exist_ok=True)
        with open(qs + ".part", "wb") as fh:
            fh.write(blob)
        os.replace(qs + ".part", qs)
        s, w = self.session, self.tab.win
        if s is None or not w.alive(s.hwnd):
            return 4, ["ERR TiEmu closed"]
        w.post_key(s.hwnd, 0x79)
        time.sleep(HOLD_S)
        w.post_key(s.hwnd, 0x79, up=True)
        time.sleep(1.0 + size / 4000.0)  # TiEmu's emulated link: a few KB a second
        return 0, ["OK sent"]

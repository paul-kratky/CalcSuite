# SPDX-License-Identifier: MIT
"""The PC copy's emulator as a tab of the main window: "TI-84 Plus CE (PC copy)" runs CEmu
with the user's own CE ROM, "TI-89 Titanium (PC copy)" runs TiEmu with the 89's ROM.

The emulator is its own program (CEmu GPL-3.0, TiEmu GPL-2.0, never imported or linked):
CalcSuite starts it with its command line and hosts its window in the tab (emu_host.py). The
tab's side panel has the emulator's keys (emulator_keys.py, the same table as
docs/EMULATORS.md) and that guide.

CEmu in the tab has its own settings file (-g), separate from a CEmu the user starts by
itself: CalcSuite files\\cache\\emulators\\CEmu\\calcsuite\\cemu_config.ini (from the source:
%LOCALAPPDATA%\\CalcSuite\\emulators\\CEmu\\calcsuite), with its saved state beside it. CalcSuite
writes it itself (nothing from the user's own CEmu): just the calculator (Qt's saved window state
with the screen and keypad docks, every other dock hidden; the screen's scale chosen to fit the
tab), CEmu's online update check off (CalcSuite goes online only when asked), no remembered
transfers. "CEmu's panels" brings CEmu's own docks and menu bar back. --id CalcSuite names it,
so a CEmu the user runs by itself (id "Calculator") is never confused with it, and CalcSuite
sends it files and takes screenshots through CEmu's own command line (--id CalcSuite --send /
--screenshot reach the running one).

Make a PC copy runs here too: ui_panels.PcCopyDialog embedded in the tab (make_copy), then the
emulator starts in the same tab.
"""

import json
import os
import re
import struct
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox

import emu_host as eh
import emulator_keys as ek
import ui_theme as th

SPECS = {
    "ti84": {"key": "emu:ti84", "title": "TI-84 Plus CE (PC copy)", "emulator": "CEmu", "model": "84"},
    "ti89": {"key": "emu:ti89", "title": "TI-89 Titanium (PC copy)", "emulator": "TiEmu", "model": "89"},
}
TITLES = {"ti84": "TI-84 Plus CE", "ti89": "TI-89 Titanium"}
CEMU_ASPECT = 0.64  # CEmu with just the calculator (screen above keypad): width / height
CEMU_ID = "CalcSuite"
CEMU_TITLE = r"^CEmu \| CalcSuite$"
TIEMU_TITLE = r"^TiEmu \("  # "TiEmu (TI89t)"; its splash screen ("3.03") isn't it
TIEMU_SPLASH = r"^\d+\.\d+[a-z]?$"  # TiEmu's splash (its version, "3.03"): hidden while it starts
# CEmu 2.0's docks as their own windows (their titles): with just the calculator in the tab none
# of them may stay on the desktop (EmuSession closes them, as their own close button does)
CEMU_DOCK_TITLES = ("Variables", "Capture", "Settings", "Console", "State", "Control", "CPU Status",
                    "Disassembly", "Memory", "Timers", "OS Variables", "OS Stacks", "Miscellaneous",
                    "AutoTester", "TI-Basic Debug", "Key History", "Visualizer")
FOCUS_MS = 50  # How often the tab looks for a click into the emulator (it then gets the keyboard)
# TiEmu's TI-89 Titanium: its LCD (160 x 100). TiEmu rescales itself when its window is resized
# (calc.c on_drawingarea1_configure_event: the factor is the window's width / the LCD's width,
# drawn nearest-neighbour). The tab shows the screen alone; the keys are the side panel's Keypad
# (TiEmu's own picture of the calculator is never used: the 2026-11-28 request)
TIEMU_LCD = (160, 100)


def tiemu_zoom(w, h):
    """The biggest whole zoom of the 89's LCD that fits a w x h tab (1 at the least): crisp"""
    return max(1, min(int(w) // TIEMU_LCD[0], int(h) // TIEMU_LCD[1]))


GUIDE = ("docs", "EMULATORS.md")
TIEMU_CLOCK_MS = 8000  # After TiEmu shows its window: the 89 has finished starting by then
FIT_MARGIN = 3       # Pixels kept around the screen when it's sized to fit the tab (its bezel)
MAX_ZOOM = {"ti84": 4, "ti89": 8}  # CEmu 100-400 %, TiEmu 1x-8x: whole zooms (crisp)
RESCALE_MS = 1000    # CEmu restarts at the new size once the tab's size has been still this long


def zoom_file():
    import emulator_files
    return os.path.join(emulator_files.cache_root(), "calcsuite_zoom.json")


def load_zoom(slug):
    """The screen's size the user picked for this emulator: "fit" (the default) or a zoom"""
    try:
        with open(zoom_file(), encoding="utf-8") as fh:
            v = json.load(fh).get(slug, "fit")
        return v if v == "fit" or (isinstance(v, int) and 1 <= v <= MAX_ZOOM[slug]) else "fit"
    except (OSError, ValueError, AttributeError):
        return "fit"


def save_zoom(slug, value):
    try:
        try:
            with open(zoom_file(), encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError):
            d = {}
        d[slug] = value
        os.makedirs(os.path.dirname(zoom_file()), exist_ok=True)
        with open(zoom_file(), "w", encoding="utf-8") as fh:
            json.dump(d, fh)
    except OSError:
        log_error("saving the PC copy's screen size")


def fit_zoom(slug, w, h, margin=FIT_MARGIN):
    """The biggest whole zoom of the calculator's LCD that fits w x h (1 at the least)"""
    import keypad_draw
    lw, lh = keypad_draw.LCD[slug]
    return max(1, min((w - 2 * margin) // lw, (h - 2 * margin) // lh, MAX_ZOOM[slug]))


def pick_zoom(slug, pref, w, h):
    """The zoom to show: Fit's, or the one picked (never more than fits: the screen would be
    cut). CEmu's as its percentage (100, 200, ...), TiEmu's as its factor."""
    n = fit_zoom(slug, w, h)
    if pref != "fit":
        n = max(1, min(int(pref), n))
    return n * 100 if slug == "ti84" else n


def zoom_text(slug, zoom, pref):
    n = zoom // 100 if slug == "ti84" else zoom
    pct = "%d%%" % (n * 100) if slug == "ti84" else "%dx" % n
    return ("Fit %s" % pct) if pref == "fit" else pct


# ---- The PC copy's clock (CEmu): its time of day set to the PC's ----
# CEmu 2.0 saves the calculator's real-time clock as its rtc_state_t (core/realclock.h):
# control, interrupt, readSec, readMin, readHour, the alarm's, write's and hold's three bytes
# each, then readDay, writeDay, holdDay (16 bits) and revision (32 bits, 0x00010500 from
# rtc_reset()): 24 bytes, written as they are (rtc_save) into the saved state (emu_save). The
# clock then counts in emulated time and stands still while CEmu is closed, so CalcSuite writes
# the PC's time of day into it before CEmu carries on from its saved state.
# The date isn't: the TI-84 Plus CE's OS (5.4) keeps the date itself (tried 2026-11-28: the
# day counter set to three different values, MODE > SET CLOCK still said 01/01/15, while the
# time followed). Set the date once in the copy (MODE > SET CLOCK); CEmu keeps it in its state.
RTC_REVISION = b"\x00\x05\x01\x00"
RTC_SIZE = 24


def find_rtc(image):
    """The offset of CEmu's clock in its saved image, or None: the revision at +20, a time
    that can be one (seconds, minutes < 60, hours < 24) and the load bit off. Searched from
    the end (the clock comes after the flash and RAM images)."""
    pos = len(image)
    while True:
        pos = image.rfind(RTC_REVISION, 0, pos)
        if pos < 20:
            return None
        off = pos - 20
        sec, mn, hr = image[off + 2], image[off + 3], image[off + 4]
        if sec < 60 and mn < 60 and hr < 24 and not image[off] & 64:
            return off
        pos -= 1


def clock_fields(t=None):
    """(seconds, minutes, hours) of the PC's local time"""
    lt = time.localtime(time.time() if t is None else t)
    return lt.tm_sec, lt.tm_min, lt.tm_hour


def set_rtc(image, t=None):
    """The saved state (bytes) with its clock's time of day the PC's; ValueError when it has
    no clock CalcSuite can find"""
    off = find_rtc(image)
    if off is None:
        raise ValueError("no clock found in CEmu's saved state")
    b = bytearray(image)
    b[off + 2], b[off + 3], b[off + 4] = clock_fields(t)
    return bytes(b)


def set_cemu_clock(path, t=None):
    """CEmu's saved state (cemu_image.ce) with its clock at the PC's time of day; no file:
    nothing (False)"""
    if not os.path.isfile(path):
        return False
    with open(path, "rb") as fh:
        data = fh.read()
    new = set_rtc(data, t)
    with open(path + ".part", "wb") as fh:
        fh.write(new)
    os.replace(path + ".part", path)
    return True
GUIDE_PDF = "CalcSuite - PC copies (CEmu and TiEmu) guide.pdf"
POLL_MS = 250
STARTING_POLL_MS = 40
STAGE_BG = "#050506"


def key_of(slug):
    return SPECS[slug]["key"]


def is_emu_key(key):
    return isinstance(key, str) and key.startswith("emu:")


def log_error(where):
    try:
        import mirror
        mirror.log_error(where)
    except Exception:
        pass


# ---- CEmu's own settings for the tab (pure: the self-test runs these) ----
def _section_lines(text):
    """INI text -> [(section, [lines])] in order (section "" for lines before the first)"""
    out = [["", []]]
    for line in text.splitlines():
        m = re.match(r"^\s*\[([^\]]+)\]\s*$", line)
        if m:
            out.append([m.group(1), []])
        else:
            out[-1][1].append(line)
    return out


def ini_set(text, changes, drop=()):
    """INI text with keys set ({"Section/key": value}, added when missing; None removes the
    key) and whole sections dropped; Qt's own values (@ByteArray(...)) are kept as they are"""
    secs = _section_lines(text)
    want = {}
    for full, value in changes.items():
        sec, key = full.split("/", 1)
        want.setdefault(sec, {})[key] = value
    out = []
    for name, lines in secs:
        if name in drop:
            continue
        keep = []
        todo = dict(want.pop(name, {}))
        for line in lines:
            k = line.split("=", 1)[0].strip() if "=" in line else None
            if k is not None and k in todo:
                v = todo.pop(k)
                if v is not None:
                    keep.append("%s=%s" % (k, v))
            else:
                keep.append(line)
        while keep and not keep[-1].strip():
            keep.pop()
        keep += ["%s=%s" % (k, v) for k, v in todo.items() if v is not None]
        if name:
            out.append("[%s]" % name)
        if name or keep:
            out += keep + [""]
    for name, todo in want.items():
        items = ["%s=%s" % (k, v) for k, v in todo.items() if v is not None]
        if items:
            out += ["[%s]" % name] + items + [""]
    while out and not out[0].strip():
        out.pop(0)
    return "\n".join(out).rstrip("\n") + "\n"


# CEmu 2.0's docks (their Qt object names, as its saved window state lists them)
CEMU_DOCKS = ("screenDock", "keypadWidget_dock", "variablesWidget_dock", "captureWidget_dock",
              "settingsWidget_dock", "consoleWidget_dock", "stateWidget_dock",
              "tab_tibasic_debugger_dock", "debugControlWidget_dock", "debugCpuStatusWidget_dock",
              "debugDisassemblyWidget_dock", "debugMemoryWidget_dock", "debugTimerWidget_dock", "tab_dock",
              "tab_6_dock", "tab_7_dock", "debugOsWidget_dock", "debugOsStacksWidget_dock",
              "debugMiscWidget_dock", "debugAutoTesterWidget_dock")
QT_MAX = 0x00FFFFFF  # QWIDGETSIZE_MAX
SETTINGS_MARK = "2"  # [CalcSuite] settings=2 in the file: made by this version (CEmu keeps unknown keys)


def _qstring(s):
    b = s.encode("utf-16-be")
    return struct.pack(">I", len(b)) + b


def cemu_layout_state(screen=(440, 330), keypad=440):
    """Qt's saved window state (QMainWindow::saveState) for CEmu with just the calculator: the
    screen dock above the keypad dock, every other dock hidden. The format, as CEmu 2.0 (Qt 6)
    writes it: version marker, the dock areas (area, size, then a sequence of dock widgets:
    name, visible, position, size, minimum, maximum), the central widget's size, the corners and
    the (empty) tool bar list."""
    w, h_screen = screen
    items = [b"\xfb" + _qstring("screenDock") + b"\x01" + struct.pack(">iiii", 0, h_screen, 120, QT_MAX),
             b"\xfb" + _qstring("keypadWidget_dock") + b"\x01" +
             struct.pack(">iiii", h_screen + 4, keypad, 120, QT_MAX)]
    for name in CEMU_DOCKS[2:]:
        # Hidden *and floating*: hidden docks kept in the layout came back on screen in CEmu 2.0
        # (tried 2026-11-28); floating ones stay hidden, and Docks (right-click) shows one as its
        # own small window
        items.append(b"\xfb" + _qstring(name) + b"\x02" + struct.pack(">iiii", 120, 120, 480, 360))
    height = h_screen + 4 + keypad
    out = struct.pack(">ii", 0xFF, 0)                      # QMainWindow's version marker, version 0
    out += b"\xfd" + struct.pack(">i", 1)                  # The dock areas: one
    out += struct.pack(">iii", 0, w, height)               # The left area and its size
    out += b"\xfc\x02" + struct.pack(">i", len(items))     # A vertical sequence of the docks
    out += b"".join(items)
    out += struct.pack(">ii", 0, height)                   # The central widget (CEmu hides it)
    out += struct.pack(">iiii", 4, 4, 1, 2)                # The corners (Qt's defaults)
    out += b"\xfc" + struct.pack(">i", 0)                  # No tool bars
    return out


def cemu_geometry(x=100, y=100, w=520, h=780, screen_width=0):
    """Qt's saved window geometry (QWidget::saveGeometry, format 3.0). CEmu uses its saved dock
    layout only when this one restores too (else it shows every dock: mainwindow.cpp setup()),
    so the minimal layout needs it; where the window is doesn't matter (the tab places it).
    screen_width 0: Qt 6's restoreGeometry refuses a saved geometry whose screen width is more
    than 25 % off the screen's now (1920 here and a 3440-pixel screen: refused, and CEmu opened
    Variables, Capture, Settings, Console and State as windows of their own: the 1.0.3 bench
    report); with 0 Qt skips that check."""
    rect = struct.pack(">iiii", x, y, x + w - 1, y + h - 1)
    return (struct.pack(">IHH", 0x01D9D0CB, 3, 0) + rect + rect + struct.pack(">iBBi", 0, 0, 0, screen_width)
            + rect)


def qt_bytearray(b):
    """A QByteArray as Qt writes it in an INI file: "@ByteArray(\\x..)", every byte escaped"""
    return '"@ByteArray(%s)"' % "".join("\\x%x" % c for c in b)


def cemu_settings_text(folder, rom, version="v2.0", panels=False):
    """CEmu's settings for the tab, all in CalcSuite's own folder (nothing from the user's own
    CEmu): its saved state and debug file there, the ROM, CEmu's online update check off, no
    remembered transfers. panels=False: just the calculator (screen above keypad, every other
    dock hidden, docks locked, no menu bar or status bar: right-click the screen for CEmu's
    menus); True: CEmu's own first layout (every dock), its menu bar and dock editing on."""
    f = folder.replace("\\", "/")
    changes = {
        "General/version": version,
        "General/first_run": "true",
        "General/check_for_updates": "0",
        "General/rom_path": rom.replace("\\", "/"),
        "General/image_path": f + "/cemu_image.ce",
        "General/restore_on_open": "true",
        "General/save_on_close": "true",
        "General/always_on_top": "false",
        "General/pause_on_focus_change": "false",
        "Debugger/image_path": f + "/cemu_debug.ini",
        "Recent/save_paths": "false",
        "Keypad/map": "cemu",
        "Window/fullscreen": "0",
        "CalcSuite/settings": SETTINGS_MARK,
    }
    changes.update(cemu_layout_changes(panels))
    return ini_set("", changes)


def cemu_screen_state(w, h):
    """Qt's saved window state for CEmu's screen alone (the PC copy tab draws the keypad
    itself, keypad_draw.py): the screen dock w x h, every other dock (its own keypad too)
    hidden and floating"""
    items = [b"\xfb" + _qstring("screenDock") + b"\x01" + struct.pack(">iiii", 0, h, 120, QT_MAX)]
    for name in CEMU_DOCKS[1:]:
        items.append(b"\xfb" + _qstring(name) + b"\x02" + struct.pack(">iiii", 120, 120, 480, 360))
    out = struct.pack(">ii", 0xFF, 0) + b"\xfd" + struct.pack(">i", 1) + struct.pack(">iii", 0, w, h)
    out += b"\xfc\x02" + struct.pack(">i", len(items)) + b"".join(items)
    out += struct.pack(">ii", 0, h) + struct.pack(">iiii", 4, 4, 1, 2) + b"\xfc" + struct.pack(">i", 0)
    return out


def cemu_layout_changes(panels, scale=100):
    """The settings that make the layout (Window/menubar and Window/statusbar *hide* them when
    true; ui_edit_mode shows the docks' title bars). panels False: CEmu's screen alone, without
    its skin, at scale % (320 x 240 at 100), the window just that size."""
    if panels:
        return {"General/ui_edit_mode": "true", "Window/menubar": "false", "Window/statusbar": "false",
                "Window/state": None, "Window/geometry": None, "Window/position": None, "Screen/skin": "true"}
    w, h = cemu_lcd_size(scale)
    return {"General/ui_edit_mode": "false", "Window/menubar": "true", "Window/statusbar": "true",
            "Window/state": qt_bytearray(cemu_screen_state(w, h)),
            "Window/geometry": qt_bytearray(cemu_geometry(w=w, h=h)),
            "Window/position": "@Point(100 100)", "Screen/skin": "false", "Screen/scale": str(int(scale))}


def cemu_lcd_size(scale):
    """CEmu's screen at Screen/scale % (its LCD is 320 x 240)"""
    return 320 * int(scale) // 100, 240 * int(scale) // 100


def cemu_settings_folder():
    import pc_copy
    return os.path.join(pc_copy.emulators_folder(), "CEmu", "calcsuite")


def cemu_version():
    """The CEmu version CalcSuite downloaded (its stamp), for the settings' version key: a
    different one makes CEmu ask about its settings"""
    import pc_copy
    try:
        with open(os.path.join(pc_copy.emulators_folder(), "CEmu", "calcsuite.json"), encoding="utf-8") as fh:
            return json.load(fh).get("version") or "v2.0"
    except (OSError, ValueError):
        return "v2.0"


# The calculator's size in CEmu 2.0 (screen with its skin above the keypad) at a Screen/scale:
# 100 and 75 measured (2026-11-28: about 456 x 690 and 368 x 590), 125 and 50 estimated
# 125 is left out: CEmu's screen is crisp at 100 % (320 x 240 pixels as they are); 125 % is
# smoothed. Smaller tabs get 75 or 50 (smaller than the calculator's own pixels can't be crisp).
CEMU_SIZES = ((100, 460, 700), (75, 370, 600), (50, 290, 500))


def cemu_scale_for(w, h):
    """The biggest screen scale whose calculator fits a w x h tab (50 at the least): CEmu's
    screen doesn't shrink below its scale, so a smaller tab would cut it off"""
    for scale, cw, ch in CEMU_SIZES:
        if w >= cw and h >= ch:
            return scale
    return CEMU_SIZES[-1][0]


def prepare_cemu_settings(rom, folder=None, panels=None, scale=None):
    """The tab's CEmu settings file: made the first time; later CEmu keeps it itself (what the
    user changes in it stays), except that the ROM is this one, the transfers aren't remembered
    and, when panels is True/False, the layout is set again. Returns its path."""
    folder = folder or cemu_settings_folder()
    os.makedirs(folder, exist_ok=True)
    ini = os.path.join(folder, "cemu_config.ini")
    text = None
    if os.path.isfile(ini):
        with open(ini, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        if ini_get(text, "CalcSuite/settings") != SETTINGS_MARK:
            text = None  # Made by an older CalcSuite (from the user's own CEmu settings): made again
    if text is None:
        text = cemu_settings_text(folder, rom, cemu_version(), bool(panels))
        if not panels:
            text = ini_set(text, cemu_layout_changes(False, scale or 100))
    else:
        changes = {"General/rom_path": rom.replace("\\", "/"), "Recent/save_paths": "false",
                   "Recent/paths": None, "Recent/selected": None,
                   "General/image_path": folder.replace("\\", "/") + "/cemu_image.ce"}
        if panels is not None:
            changes.update(cemu_layout_changes(panels, scale or 100))
        text = ini_set(text, changes)
    if scale:  # The screen's size, so the calculator fits the tab (keypad_draw.layout's zoom)
        text = ini_set(text, {"Screen/scale": str(int(scale))})
    with open(ini + ".part", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(ini + ".part", ini)
    return ini


def ini_get(text, full):
    """The value of "Section/key" in INI text, or None"""
    sec, key = full.split("/", 1)
    for name, lines in _section_lines(text):
        if name == sec:
            for line in lines:
                if "=" in line and line.split("=", 1)[0].strip() == key:
                    return line.split("=", 1)[1].strip()
    return None


def state_file(folder=None):
    return os.path.join(folder or cemu_settings_folder(), "calcsuite_state.json")


def load_state(folder=None):
    """CalcSuite's note about the tab's CEmu ({rom, backup, panels, started}; {} when none)"""
    try:
        with open(state_file(folder), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_state(state, folder=None):
    try:
        os.makedirs(folder or cemu_settings_folder(), exist_ok=True)
        with open(state_file(folder), "w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=1)
    except OSError:
        log_error("saving the tab's CEmu note")


def start_fresh(state, rom, image_exists):
    """Boot the ROM afresh (with the backup's files) or carry on from CEmu's saved state: afresh
    the first time, after a new ROM, or when there is no saved state"""
    return not image_exists or not state or state.get("rom") != os.path.normcase(os.path.abspath(rom))


def cemu_env(dpi):
    """CEmu (Qt 6) is per-monitor DPI aware and CalcSuite's Tk window isn't: with Windows'
    scaling above 100 % the two would disagree about sizes inside the tab, so the tab's CEmu
    runs DPI-unaware too (Windows scales both alike). Nothing changes at 100 %."""
    return {"QT_QPA_PLATFORM": "windows:dpiawareness=0"} if dpi and dpi != 96 else {}


def cemu_ipc(exe, *args):
    """A command for the running tab CEmu (--id CalcSuite): CEmu hands it to the running one
    and exits (gui/qt/main.cpp, IPC)"""
    return [exe, "--id", CEMU_ID] + list(args)


# ---- The tab ----
class EmuTab(object):
    """One emulator tab: a bar, the emulator's window (or a message where it would be) and a
    side panel with its keys and the guide"""

    def __init__(self, app, slug, rom, backup=None):
        import ui_panels
        self.app, self.slug = app, slug
        self.spec = SPECS[slug]
        self.key = self.spec["key"]
        self.name = self.spec["emulator"]
        self.rom, self.backup = rom, backup
        self.gone = False
        self.restart_mode = None     # Once the running one has closed: start again (True: from the backup)
        self.popped = False          # (App's tab code looks at .popped)
        self.frame = tk.Frame(app.content, bg=th.BG)
        self.status = tk.StringVar(master=self.frame, value="")
        bar = tk.Frame(self.frame, bg=th.BG)
        bar.pack(fill="x", padx=14, pady=(10, 0))
        self.bar = bar
        self.btn_send = th.button(bar, "Send files...", self.send_files)
        self.btn_shot = th.button(bar, "Screenshot", self.screenshot)
        self.btn_fresh = th.button(bar, "Start again from the backup", self.start_again)
        self.btn_pop = th.button(bar, "Open in its own window", self.toggle_pop)
        self.btn_rom = th.button(bar, "Show the ROM", self.show_rom)
        self.btn_close = th.button(bar, "Close %s" % self.name, self.close_emulator)
        items = ([self.btn_send, self.btn_shot, self.btn_fresh] if slug == "ti84" else [self.btn_send]) + \
            [self.btn_pop, self.btn_rom, self.btn_close]
        for k, b in enumerate(items):
            b.pack(side="left", padx=(0 if k == 0 else 6, 0))
        for b in (self.btn_send, self.btn_shot, self.btn_pop, self.btn_close):
            b.configure(state="disabled")  # Until the emulator runs (changed() turns them on)
        self.copy_view = None    # The PC copy being made, shown in this tab (ui_panels.PcCopyDialog)
        self.start_page = None   # No ROM of this model here yet: where to get one (pc_copies.StartPage)
        self.section = None      # The calculator's Calculator info section it was made from
        self.layout_change = None  # CEmu's panels on/off: the layout to set when CEmu starts next
        self.panels_var = tk.BooleanVar(master=self.frame, value=bool(load_state().get("panels")))
        if slug == "ti84":
            th.check(bar, "CEmu's panels", self.panels_var, self.toggle_panels).pack(side="right")
        self.tiemu_zoom = None  # The zoom TiEmu started with
        # The screen's size: "−  Fit  +" (the biggest whole zoom that fits, or one picked;
        # remembered per emulator)
        self.zoom_pref = load_zoom(slug)
        zrow = tk.Frame(bar, bg=th.BG)
        zrow.pack(side="right", padx=(0, 12))
        self.zoom_minus = th.button(zrow, "−", lambda: self.step_zoom(-1), padx=8)
        self.zoom_minus.pack(side="left")
        self.zoom_label = tk.Label(zrow, text="Fit", bg=th.BG, fg=th.FG, width=10, cursor="hand2")
        self.zoom_label.pack(side="left", padx=4)
        self.zoom_label.bind("<Button-1>", lambda e: self.set_zoom_pref("fit"))
        th.Tooltip(self.zoom_label, "The screen's size (− and + change it). Click: Fit, the biggest "
                   "that fits the tab")
        self.zoom_plus = th.button(zrow, "+", lambda: self.step_zoom(1), padx=8)
        self.zoom_plus.pack(side="left")
        self.zoom_row = zrow
        self.status_label = tk.Label(self.frame, textvariable=self.status, bg=th.BG, fg=th.DIM, anchor="w",
                                     justify="left", wraplength=900)
        self.status_label.pack(fill="x", padx=14, pady=(6, 0))
        # The pinned macros (the Macros section's "Pin"), as on a calculator's tab
        self.pins = tk.Frame(self.frame, bg=th.BG)
        self.pins.pack(fill="x", padx=14)
        import emu_target
        import macros_ui
        self.target = emu_target.EmuTarget(self)   # The side panel's sections type and send through it
        self.macro_box = macros_ui.box_for(self.target)
        self.macro_box.listeners.append(self.refresh_pins)
        body = tk.Frame(self.frame, bg=th.BG)
        body.pack(fill="both", expand=True)
        self.panel = EmuPanel(body, self)
        self.panel.frame.pack(side="right", fill="y", pady=(10, 0))
        # The stage: the emulator's screen alone, big (a whole zoom: crisp) and centred in a thin
        # bezel; the keypad is the side panel's Keypad section. CEmu's panels:
        # the emulator's whole window, scaled to fit.
        self.stage = tk.Frame(body, bg=STAGE_BG, highlightthickness=0, bd=0)
        self.stage.pack(side="left", fill="both", expand=True, padx=(8, 4), pady=(6, 6))
        self.canvas = tk.Canvas(self.stage, bg=STAGE_BG, highlightthickness=0, bd=0)
        self.canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.lay = None   # (zoom, (x, y, w, h)) of the screen, when it's ours
        # The emulator's window goes into this frame (its own Windows window: winfo_id)
        self.host = tk.Frame(self.stage, bg=STAGE_BG, highlightthickness=0, bd=0)
        self.host.place(x=0, y=0, relwidth=1, relheight=1)
        self.stage.bind("<Configure>", self.host_resized)
        self.scale = None  # CEmu's screen scale this run (None: CEmu's panels, or not running)
        self.note = tk.Frame(self.stage, bg=STAGE_BG)  # What's here when the window isn't
        self.session = None
        try:
            self.win = eh.Win32()
        except (AttributeError, OSError):
            self.win = None
        self.host_size = None        # The tab's size the window was last fitted to
        self.fit_job = None
        self.emu_had_focus = False   # The emulator had the keyboard when CalcSuite was last in front
        self.was_front = False
        self.rescale_job = None      # CEmu restarting at another screen size, once the tab's size settles
        self.start_tries = 0
        self.mouse = None            # The mouse on the screen (emu_mouse.MouseHook) while it's wanted
        self.clicks = None
        # What the hook saw, done by focus_watch (never from inside the hook: no Tcl call there)
        import collections
        self.mouse_seen = collections.deque(maxlen=32)
        try:
            import emu_mouse
            self.clicks = emu_mouse.DoubleClicks()
            self.mouse = emu_mouse.MouseHook(self.mouse_rect, self.mouse_event, self.mouse_seen.append)
        except (AttributeError, OSError, ImportError):
            self.mouse = None
        self.refresh_pins()
        self.frame.after(POLL_MS, self.loop)
        self.frame.after(FOCUS_MS, self.focus_watch)
        self.frame.bind("<Destroy>", self.destroyed, add="+")

    # ---- plumbing ----
    def destroyed(self, ev):
        if ev.widget is self.frame:
            self.gone = True
            self.stop_extras()

    def stop_extras(self):
        """The tab is going: its mouse hook and its target's worker end"""
        try:
            if self.mouse is not None:
                self.mouse.want(False)
            self.target.stop()
        except Exception:
            pass

    def ui(self, fn, *args):
        """From a worker: fn(*args) on Tk's thread (mirror's after() queue)"""
        if not self.gone:
            self.app.root.after(0, fn, *args)

    def host_info(self):
        """(the frame's window handle, width, height), or None while it isn't laid out"""
        try:
            w, h = self.host.winfo_width(), self.host.winfo_height()
            if w <= 1:
                self.host.update_idletasks()
                w, h = self.host.winfo_width(), self.host.winfo_height()
            if w <= 1:
                return None
            hwnd = self.host.winfo_id()
            if self.win is not None:
                self.win.clip_children(hwnd)
            return hwnd, w, h
        except tk.TclError:
            return None

    def host_resized(self, ev):
        """The tab changed size: the window follows, centred (TiEmu rescales itself to it; it
        can't go to exactly 1x or 2x once it runs at another zoom, then the status says to open
        it again); CEmu's screen keeps the size it started with, so when another one would fit
        better the status says how to get it"""
        size = (ev.width, ev.height)
        if size == self.host_size:
            return  # Not a new size (Tk sends <Configure> for moves and mapping too)
        self.host_size = size
        if self.fit_job is not None:
            self.frame.after_cancel(self.fit_job)
        # Once, when the dragging stops (a window resized on every pixel flickers)
        self.fit_job = self.frame.after(120, lambda: self.resized(ev))

    def ours(self):
        """The screen alone in the tab (always for TiEmu; CEmu unless its panels are on)"""
        return not (self.slug == "ti84" and self.panels_var.get())

    def place_view(self):
        """The emulator's frame: the screen alone at the biggest whole zoom (keypad_draw.
        screen_fit), centred in a bezel; or the whole stage (CEmu's panels).
        CEmu's screen keeps the scale it started with (it doesn't rescale while it runs); TiEmu
        rescales itself, except to exactly 1x or 2x (its Normal / Large views)."""
        import keypad_draw
        try:
            w, h = self.stage.winfo_width(), self.stage.winfo_height()
        except tk.TclError:
            return
        if w <= 1:
            return
        c = self.canvas
        c.delete("all")
        if not self.ours():  # CEmu's panels: its whole window, no zoom of ours
            self.lay = None
            self.host.place_configure(x=0, y=0, width=0, height=0, relwidth=1, relheight=1)
            self.zoom_row.pack_forget()
            return
        if not self.zoom_row.winfo_manager():
            self.zoom_row.pack(side="right", padx=(0, 12))
        s = self.session
        running = s is not None and s.running()
        want = self.wanted_zoom(w, h)
        fixed = want
        if running and self.slug == "ti84" and self.scale:
            fixed = self.scale  # CEmu keeps the scale it started with (it restarts for another)
        elif running and self.slug == "ti89" and self.tiemu_zoom and want <= 2 and want != self.tiemu_zoom:
            fixed = self.tiemu_zoom  # TiEmu can't rescale to exactly 1x or 2x while it runs
        zoom, (x, y, lw, lh) = keypad_draw.screen_fit(self.slug, w, h, zoom=fixed, margin=FIT_MARGIN)
        self.lay = (zoom, (x, y, lw, lh))
        self.show_zoom(zoom)
        if running and self.slug == "ti84" and self.scale and want != self.scale and min(w, h) >= 200:
            self.rescale_later(want)
        elif fixed != want and running and self.slug == "ti89":
            self.status.set("TiEmu's screen is sized for another tab: Close TiEmu, then Open again, and it "
                            "fits this one.")
        elif self.slug == "ti89" and running:
            self.tiemu_zoom = zoom
        self.host.place_configure(x=x, y=y, width=lw, height=lh, relwidth=0, relheight=0)
        if running:
            # The bezel: thin, within the room around the screen
            b = max(2, min(max(6, lw // 40), x - 1, y - 1))
            keypad_draw.rounded(c, x - b, y - b, x + lw + b, y + lh + b, b + 4, "#1b1c1f", STAGE_BG, ("bezel",))

    def resized(self, ev):
        self.fit_job = None
        if self.gone:
            return
        self.place_view()
        s = self.session
        if s is None:
            return
        self.stage.update_idletasks()
        s.fit()

    def loop(self):
        if self.gone:
            return
        try:
            if self.session is not None:
                self.session.poll()
        except Exception:
            log_error("watching the %s window" % self.name)
        finally:
            if not self.gone:  # Quicker while it starts: its splash goes before it's seen
                starting = self.session is not None and self.session.state == eh.STARTING
                self.frame.after(STARTING_POLL_MS if starting else POLL_MS, self.loop)

    # ---- starting ----
    def start(self, fresh=None):
        """Starts the emulator (downloading CEmu first when it isn't there yet). fresh: boot
        the ROM with the backup's files (None: CalcSuite decides, start_fresh())."""
        if self.win is None:
            self.message("The emulator tab needs Windows.", [])
            return
        if self.session is not None and self.session.running():
            return
        if self.copy_view is not None:
            return  # A PC copy is being made here: the emulator starts when it's done
        if not self.rom:
            self.show_start_page()
            return
        self.drop_start_page()
        # The screen's zoom comes from the tab's size: never decide on Tk's first 1 x 1 (the
        # 1.0.4 report: CEmu at 100 % in a tab that fits 200 %)
        self.stage.update_idletasks()
        if self.stage.winfo_width() < 100 and self.start_tries < 40:
            self.start_tries += 1
            self.frame.after(50, lambda: self.start(fresh))
            return
        self.start_tries = 0
        import pc_copy
        if self.slug == "ti84":
            exe = pc_copy.cemu_path()
            if not exe:
                self.need_emulator()
                return
            self._start_cemu(exe, fresh)
        else:
            if not pc_copy.tiemu_path():
                self.need_emulator()
                return
            import emulator_files
            rom = self.rom
            self.stage.update_idletasks()
            self.place_view()
            zoom = self.lay[0] if self.lay else 1
            self.tiemu_zoom = zoom
            self.message("TiEmu is getting ready (the first time it turns your ROM into its own image)...", [])
            self.work(lambda: emulator_files.tiemu_prepare(rom, skin=False, zoom=zoom), self._start_tiemu)

    def _start_cemu(self, exe, fresh):
        import pc_copy
        folder = cemu_settings_folder()
        panels = bool(self.panels_var.get())
        self.stage.update_idletasks()  # Laid out first: the screen's scale comes from the tab's size
        self.place_view()
        scale = None if panels or not self.lay else self.lay[0]
        self.scale = scale
        # Just the calculator: its layout is written again every start (whatever CEmu saved last
        # time, or another screen's size, can't bring its docks back). CEmu's panels: set once
        # when turned on; then CEmu keeps the user's own arrangement.
        layout = False if not panels else self.layout_change
        try:
            ini = prepare_cemu_settings(self.rom, folder, panels=layout, scale=scale)
        except OSError as e:
            log_error("making the tab's CEmu settings")
            self.message("CEmu's settings couldn't be made: %s" % e, [("Try again", self.start)])
            return
        self.layout_change = None
        state = load_state(folder)
        if fresh is None:
            fresh = start_fresh(state, self.rom, os.path.isfile(os.path.join(folder, "cemu_image.ce")))
        files = []
        if fresh:
            b = self.backup or pc_copy.latest_backup("84")
            if b and os.path.isdir(b):
                try:
                    files = pc_copy.backup_files(b)
                except (OSError, ValueError, KeyError):
                    log_error("reading the backup %s for CEmu" % b)
        if not fresh:  # Its clock: the PC's time (CEmu's own clock stood still while it was closed)
            try:
                set_cemu_clock(os.path.join(folder, "cemu_image.ce"))
            except (OSError, ValueError):
                log_error("setting the PC copy's clock")
        cmd = pc_copy.emulator_command("84", self.rom, files, emulator=exe, fresh=fresh,
                                       extra=["--id", CEMU_ID, "-g", ini])
        save_state({"rom": os.path.normcase(os.path.abspath(self.rom)), "backup": self.backup,
                    "panels": panels, "started": time.strftime("%Y-%m-%d %H:%M:%S")}, folder)
        env = cemu_env(self.win.system_dpi())
        what = ("CEmu is starting: it boots your ROM and gets %d programs and variables from the backup "
                "(about 10 s)..." % len(files)) if fresh and files else \
            "CEmu is starting: it boots your ROM..." if fresh else \
            "CEmu is starting: it carries on where you left it..."
        self._launch(cmd, env, CEMU_TITLE, what, None, strays=() if panels else CEMU_DOCK_TITLES + ("Keypad",))

    def _start_tiemu(self, prepared):
        """TiEmu (its copy in the cache, the ROM's image made, tiemu.ini naming it): its screen
        fills the bezel's hole (whole zooms of 160 x 100; TiEmu rescales itself to it)"""
        cmd, env = prepared
        if self.gone or (self.session is not None and self.session.running()):
            return
        self.clock_set = False
        self._launch(cmd, env, TIEMU_TITLE, "TiEmu is starting with your ROM...", sizer=lambda w, h: (w, h),
                     stray_re=TIEMU_SPLASH, on_other=self.other_window)

    def other_window(self, title):
        """The emulator showed a window of its own that isn't its splash (a question, a message):
        it stays (it may need an answer); errors.log says which, so we learn about it"""
        try:
            raise RuntimeError("%s showed its own window %r beside the tab" % (self.name, title))
        except RuntimeError:
            log_error("the %s tab" % self.name)

    def _launch(self, cmd, env, title_re, what, aspect=None, strays=(), sizer=None, stray_re=None,
                on_other=None):
        self.session = eh.EmuSession(self.win, self.host_info, lambda: eh.popen_detached(cmd, env),
                                     title_re=title_re, on_change=self.changed, aspect=aspect,
                                     strays=strays, sizer=sizer, keep_frame=self.slug == "ti84",
                                     stray_re=stray_re, on_other=on_other)
        self.message(what, [])
        self.session.start()

    def work(self, fn, then):
        def run():
            try:
                res = fn()
            except Exception as e:
                log_error("getting %s ready" % self.name)
                self.ui(self.message, "%s couldn't be made ready: %s" % (self.name, e),
                        [("Try again", self.start)])
                return
            self.ui(then, res)
        threading.Thread(target=run, daemon=True).start()

    def dl_report(self, stage, text, done=None, total=None):
        if text:
            if total and done is not None and "%" not in text:
                text = "%s (%d%%)" % (text, 100 * min(done, total) // total)
            self.ui(self.status.set, text)

    def need_emulator(self):
        """The emulator isn't there (a run from the source: the release zip has both): say what
        would be downloaded, from where and to where, and download it only when asked"""
        import emulator_files
        import paths
        st = emulator_files.status(self.slug)
        if self.slug == "ti84":
            what = ("CEmu %s (GPL-3.0, from its makers on GitHub, about %d MB)" % (st["version"], st["download_mb"]))
        else:
            what = ("TiEmu %s (GPL-2.0, from its SourceForge project) and the GTK+ 2 runtime it needs "
                    "(from GNOME), about %d MB in all" % (st["version"], st["download_mb"]))
        self.message("%s isn't here yet.\n\n%s will be downloaded into CalcSuite's own folder (%s), "
                     "checked against the SHA-256 pinned in CalcSuite. Nothing is installed on Windows; "
                     "deleting the folder removes it." % (st["name"], what, paths.shown(st["where"])),
                     [("Download %s" % st["name"], self.download_emulator)])
        self.set_dot("absent")

    def download_emulator(self):
        import pc_copy
        model = self.spec["model"]
        self.message("Downloading %s into CalcSuite's folder..." % self.name, [])
        self.status.set("Downloading %s..." % self.name)
        self.work(lambda: pc_copy.get_emulator(model, self.dl_report), lambda emu: self.start())

    # ---- what the tab shows ----
    def message(self, text, buttons):
        if self.copy_view is not None:
            return  # The PC copy being made has the tab until it's done
        for c in self.note.winfo_children():
            c.destroy()
        tk.Label(self.note, text=text, bg=STAGE_BG, fg=th.FG, justify="left", anchor="w",
                 wraplength=560, font=(th.FONT, 11)).pack(anchor="w")
        row = tk.Frame(self.note, bg=STAGE_BG)
        row.pack(anchor="w", pady=(14, 0))
        for k, (label, cmd) in enumerate(buttons):
            th.button(row, label, cmd).pack(side="left", padx=(0 if k == 0 else 6, 0))
        self.note.place(relx=0.5, rely=0.45, anchor="center")
        self.note.lift()

    def changed(self, state, why):
        """The session's state changed (Tk's thread: poll() and the buttons call this)"""
        name = self.name
        self.popped = False
        self.btn_pop.configure(text="Open in its own window",
                               state="normal" if state in (eh.EMBEDDED, eh.OWN) else "disabled")
        running = state in (eh.STARTING, eh.EMBEDDED, eh.OWN)
        for b in (self.btn_send, self.btn_shot, self.btn_close):
            b.configure(state="normal" if running else "disabled")
        self.place_view()
        if state == eh.EMBEDDED:
            self.note.place_forget()
            # The message that was there goes: the frame around the window repaints
            self.frame.after(120, lambda: self.win is not None and self.win.redraw(self.host.winfo_id()))
            self.set_dot("connected")
            self.status.set("%s is running here: click into it to type on it (its keys are in the panel); "
                            "the rest of CalcSuite works as usual." % name)
            if self.app.current == self.key:
                self.frame.after(60, self.focus)
            if self.slug == "ti89" and not getattr(self, "clock_set", True):
                # Its clock: the PC's date and time, once the 89 has started (emu_target.py)
                self.clock_set = True
                self.frame.after(TIEMU_CLOCK_MS, lambda: self.target.queue(
                    "setclock", None, lambda code, lines: code and self.ui(
                        self.status.set, "TiEmu's clock couldn't be set (%s)" % (lines[-1][4:] if lines else code))))
        elif state == eh.STARTING:
            self.set_dot("connecting")
            if why:
                self.message("%s: %s..." % (name, why), [])
        elif state == eh.OWN:
            self.set_dot("connected")
            self.btn_pop.configure(text="Back into the tab")
            self.message("%s is in its own window%s." % (
                name, "" if why == "in its own window" else " (%s)" % why),
                [("Back into the tab", self.dock), ("Show it", self.raise_own)])
            self.status.set("%s is in its own window. Back into the tab puts it here again." % name)
        elif state == eh.CLOSED:
            self.set_dot("absent")
            self.btn_pop.configure(state="disabled")
            if self.restart_mode is not None:
                fresh, self.restart_mode = self.restart_mode, None
                self.start(fresh=fresh)
                return
            buttons = [("Open again", lambda: self.start(fresh=False if self.slug == "ti84" else None))]
            if self.slug == "ti84":
                buttons.append(("Start again from the backup", lambda: self.start(fresh=True)))
            self.message("%s was closed%s.\n\n%s" % (
                name, "" if why in ("it was closed", "closed by CalcSuite") else " (%s)" % why,
                "Open again carries on where it was (CEmu saved its state)." if self.slug == "ti84"
                else "Open again starts it with your ROM."), buttons)
            self.status.set("%s is closed." % name)
        elif state == eh.FAILED:
            self.set_dot("failed")
            self.message("%s didn't start: %s." % (name, why), [("Try again", self.start)])
            try:
                raise RuntimeError(why)
            except RuntimeError:
                log_error("starting %s in its tab" % name)

    def set_dot(self, state):
        """The tab's dot: "connected", "connecting", "absent" or "failed" (mirror.set_dot)"""
        w = self.app.tab_widgets.get(self.key)
        if w:
            try:
                th.set_dot(w["dot"], state)
                state = self.session.state if self.session else None
                w["fps"].configure(text={eh.OWN: "own window", eh.CLOSED: "closed", eh.STARTING: "starting",
                                         eh.FAILED: "didn't start"}.get(state, ""))
            except tk.TclError:
                pass

    # ---- focus ----
    def shown(self):
        """App.show_tab made this tab visible"""
        if self.session is not None:
            self.session.fit()
            self.frame.after(80, self.focus)

    def hidden(self):
        """Another tab is shown: the keyboard comes back to CalcSuite (the emulator's window is
        hidden with the tab, and a hidden window must not keep the keys)"""
        try:
            if self.win is not None:
                # Windows' own focus first (Tk may think it still has it and do nothing)
                self.win.focus(self.app.root.winfo_id())
            self.app.root.focus_force()
        except tk.TclError:
            pass

    def focus(self):
        if self.session is not None and self.app.current == self.key:
            self.session.focus()

    def press_key(self, vk, hold_ms=120):
        """The side panel's keypad: one PC key (a virtual-key code) pressed in the emulator's
        window, held hold_ms like a real press (an emulated keypad is scanned every few ms, so an
        instant press and release can be missed). False when it isn't running."""
        s, w = self.session, self.win
        if w is None or s is None or s.state not in (eh.EMBEDDED, eh.OWN) or not s.hwnd:
            self.status.set("%s isn't running: open it first." % self.name)
            return False
        w.post_key(s.hwnd, vk)
        self.frame.after(hold_ms, lambda: w.alive(s.hwnd) and w.post_key(s.hwnd, vk, up=True))
        return True

    def focus_watch(self):
        """Every FOCUS_MS: a click into the embedded emulator gives it the keyboard. Windows
        doesn't do that by itself for another program's window inside ours (the click activates
        CalcSuite's window, and Tk keeps the focus where it was; Qt and GTK don't take it back
        for a window that isn't top-level), so the keys went to CalcSuite (the 1.0.3 bench
        report). Coming back to CalcSuite (Alt+Tab, the taskbar) gives the keyboard back to the
        emulator when it had it."""
        if self.gone:
            return
        try:
            self._focus_watch()
        except Exception:
            log_error("giving %s the keyboard" % self.name)
        finally:
            if not self.gone:
                self.frame.after(FOCUS_MS, self.focus_watch)

    def _focus_watch(self):
        s, w = self.session, self.win
        while self.mouse_seen:
            self.mouse_seen.popleft()()
        if self.mouse is not None:
            self.mouse.want(self.mouse_wanted())
        if w is None or s is None or s.state != eh.EMBEDDED or not s.hwnd or self.app.current != self.key:
            self.was_front = False
            return
        try:
            ours = w.root_of(self.host.winfo_id())
        except tk.TclError:
            return
        front = bool(ours) and w.foreground_root() == ours
        down, x, y = w.mouse_down()
        focused = w.focused_in(s.hwnd)
        if front and not focused:
            x0, y0, x1, y1 = w.rect(s.hwnd)
            if down and x0 <= x < x1 and y0 <= y < y1:
                s.focus()
            elif not self.was_front and self.emu_had_focus:
                s.focus()
            focused = w.focused_in(s.hwnd)
        if front:
            self.emu_had_focus = focused
        self.was_front = front

    # ---- the bar ----
    def toggle_pop(self):
        s = self.session
        if s is None:
            return
        if s.state == eh.EMBEDDED:
            self.pop_out()
        elif s.state == eh.OWN:
            self.dock()

    def pop_out(self):
        s = self.session
        if s is None or s.state != eh.EMBEDDED:
            return False
        x, y = self.host.winfo_rootx(), self.host.winfo_rooty()
        ok = s.pop_out((x, y, self.host.winfo_width(), self.host.winfo_height()))
        self.hidden()
        if ok and s.hwnd:
            self.win.foreground(s.hwnd)
        return ok

    def dock(self):
        s = self.session
        if s is not None and s.dock():
            self.focus()

    def raise_own(self):
        s = self.session
        if s is not None and s.hwnd:
            self.win.show(s.hwnd, 9)  # SW_RESTORE
            self.win.foreground(s.hwnd)

    def close_emulator(self):
        if self.session is not None and self.session.running():
            self.status.set("Closing %s%s..." % (self.name, " (it saves its state first)" if self.slug == "ti84" else ""))
            self.session.close()

    def start_again(self):
        """Start again from the backup: the ROM booted afresh with the backup's programs and
        variables (CEmu's saved state of this copy is replaced)"""
        if not messagebox.askokcancel(
                "Start again from the backup",
                "Restart the PC copy from your ROM, with the programs and variables of the backup?\n\n"
                "What you did in the copy since is replaced (your real calculator isn't touched).",
                parent=self.app.root):
            return
        if self.session is not None and self.session.running():
            self.restart_mode = True
            self.close_emulator()
        else:
            self.start(fresh=True)

    def press_calc_key(self, k):
        """Our keypad: a click on a calculator key. The emulator gets the PC key its key map
        turns into that key (keypad_draw's "emu"), held like a real press, then the keyboard (so
        typing carries on in the emulator)."""
        s, w = self.session, self.win
        if not k.get("emu"):
            return
        if w is None or s is None or s.state not in (eh.EMBEDDED, eh.OWN) or not s.hwnd:
            self.status.set("%s isn't running yet." % self.name)
            return
        self.record_click(k)
        vk, shift = k["emu"]
        if shift:
            # CEmu's vars, X,T,θ,n and (-) are shifted characters (< _ ~): typed for real, with
            # the keyboard on CEmu (CalcSuite is in front: its keypad was just clicked)
            s.focus()
            w.send_key(vk, shift=True)
            self.frame.after(120, lambda: w.send_key(vk, shift=True, up=True))
        else:
            self.press_key(vk)
            s.focus()

    def record_click(self, k):
        """A macro being recorded (the Macros section) gets the Keypad's keys too: a 2nd /
        alpha / diamond / shift, then the key it changes, as the calculator's own key"""
        taps = self.target.key_taps
        if k.get("mod"):
            self.rec_mod = None if getattr(self, "rec_mod", None) == k["mod"] else k["mod"]
            return
        name, mod = k.get("name"), getattr(self, "rec_mod", None)
        self.rec_mod = None
        if not name or not taps:
            return
        calc = self.target.calc
        names = calc.modified_keys(mod, name) if mod else [name]
        for n in names or []:
            code = calc.code_for(n)
            if code is not None:
                for tap in list(taps):
                    tap("key %x" % code)

    def toggle_panels(self):
        """CEmu's panels: its docks (Variables, Capture, Settings, the debugger...) and menu bar, or
        just the calculator. CEmu takes the layout when it starts: a running one restarts (it
        carries on where it was)."""
        on = bool(self.panels_var.get())
        self.layout_change = on
        st = load_state()
        st["panels"] = on
        save_state(st)
        if self.session is not None and self.session.running():
            self.status.set("CEmu restarts with %s (it carries on where it was)..." % (
                "its panels" if on else "just the calculator"))
            self.restart_mode = False
            self.close_emulator()
        else:
            self.status.set("CEmu starts with %s next time." % ("its panels" if on else "just the calculator"))

    # ---- The screen's size ----
    def wanted_zoom(self, w, h):
        return pick_zoom(self.slug, self.zoom_pref, w, h)

    def show_zoom(self, zoom):
        try:
            self.zoom_label.configure(text=zoom_text(self.slug, zoom, self.zoom_pref))
            w, h = self.stage.winfo_width(), self.stage.winfo_height()
            top = fit_zoom(self.slug, w, h)
            n = zoom // 100 if self.slug == "ti84" else zoom
            self.zoom_minus.configure(state="normal" if n > 1 else "disabled")
            self.zoom_plus.configure(state="normal" if n < top else "disabled")
        except tk.TclError:
            pass

    def step_zoom(self, d):
        """− / +: one whole zoom smaller or bigger (no bigger than fits)"""
        w, h = self.stage.winfo_width(), self.stage.winfo_height()
        cur = self.lay[0] if self.lay else self.wanted_zoom(w, h)
        n = (cur // 100 if self.slug == "ti84" else cur) + d
        top = fit_zoom(self.slug, w, h)
        n = max(1, min(n, top))
        self.set_zoom_pref("fit" if n == top and d > 0 else n)

    def set_zoom_pref(self, value):
        self.zoom_pref = value
        save_zoom(self.slug, value)
        self.place_view()
        if self.session is not None:
            self.session.fit()

    def rescale_later(self, scale):
        """CEmu can't change its screen's scale while it runs (no command for it): once the tab's
        size has stayed RESCALE_MS, it restarts at the new one, carrying on where it was (it
        saves its state when it closes)"""
        if self.rescale_job is not None:
            self.frame.after_cancel(self.rescale_job)
        self.status.set("CEmu's screen fits better at %d%%: it restarts at that size in a moment "
                        "(it carries on where it was)..." % scale)
        self.rescale_job = self.frame.after(RESCALE_MS, lambda: self._rescale(scale))

    def _rescale(self, scale):
        self.rescale_job = None
        s = self.session
        if self.gone or s is None or s.state != eh.EMBEDDED or self.slug != "ti84" or self.scale == scale:
            return
        w, h = self.stage.winfo_width(), self.stage.winfo_height()
        if self.wanted_zoom(w, h) != scale:
            return  # The size changed again: its own rescale_later comes
        self.status.set("CEmu restarts at %d%% (it carries on where it was)..." % scale)
        self.restart_mode = False
        self.close_emulator()

    # ---- Pinned macros ----
    def refresh_pins(self):
        """The pinned macros as buttons under the bar (the Macros section's Pin)"""
        try:
            for c in self.pins.winfo_children():
                c.destroy()
            box = self.macro_box
            for m in box.pinned():
                label = m["name"] if len(m["name"]) <= 18 else m["name"][:17] + "…"
                b = th.button(self.pins, label, lambda m=m: box.play(m, self.frame))
                th.Tooltip(b, m["name"] + (" (Ctrl+%d)" % m["hotkey"] if m.get("hotkey") else ""))
                b.pack(side="left", padx=(0, 6), pady=(4, 0))
        except tk.TclError:
            pass

    # ---- The mouse on the screen (emu_mouse.py) ----
    def mouse_wanted(self):
        """The hook is wanted while this tab is shown, the emulator is in it with its screen
        alone and CalcSuite is in front"""
        s, w = self.session, self.win
        if w is None or s is None or s.state != eh.EMBEDDED or not s.hwnd or self.gone:
            return False
        if self.app.current != self.key or not self.ours() or self.lay is None:
            return False
        try:
            return w.foreground_root() == w.root_of(self.host.winfo_id())
        except tk.TclError:
            return False

    def mouse_rect(self):
        try:
            x, y = self.host.winfo_rootx(), self.host.winfo_rooty()
            return x, y, x + self.host.winfo_width(), y + self.host.winfo_height()
        except tk.TclError:
            return None

    def mouse_event(self, kind, x, y, data):
        """The hook saw the mouse on the screen (Tk's thread): the real tabs' controls"""
        if self.gone or self.lay is None:
            return
        t = self.target
        try:
            if kind == "wheel":
                shift = bool(self.win.u.GetAsyncKeyState(0x10) & 0x8000)
                t.on_wheel(data, shift)
            elif kind in ("right", "middle"):
                t.on_button(kind)
            elif kind == "left":
                if self.clicks is not None and self.clicks.press(x, y, data):
                    t.on_double()
                    return
                zoom = self.lay[0] // 100 if self.slug == "ti84" else self.lay[0]
                hx, hy = self.host.winfo_rootx(), self.host.winfo_rooty()
                cx, cy = (x - hx) // zoom, (y - hy) // zoom
                import emu_mouse
                s = self.session
                frame = emu_mouse.grab(s.hwnd, self.host.winfo_width(), self.host.winfo_height(), zoom) \
                    if s is not None and s.hwnd else None
                t.on_click(cx, cy, frame)
        except Exception:
            log_error("the mouse on the %s screen" % self.name)

    # ---- Making the PC copy, here in the tab ----
    # ---- No ROM here yet: the start page ----
    def show_start_page(self):
        """This folder has no ROM of the model: a ROM found elsewhere on this PC, Make a PC copy,
        Import a ROM file (pc_copies.StartPage), in the tab"""
        import pc_copies
        if self.start_page is not None and self.start_page.alive():
            self.start_page.frame.lift()
            return
        self.note.place_forget()
        self.start_page = pc_copies.StartPage(self.stage, self, self.start_page_rom, self.start_page_make)
        self.start_page.frame.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.start_page.frame.lift()
        self.status.set("No PC copy of the %s in this CalcSuite folder yet." % TITLES[self.slug])
        self.set_dot("absent")

    def drop_start_page(self):
        if self.start_page is not None:
            self.start_page.destroy()
            self.start_page = None

    def start_page_rom(self, path):
        """Use this one / Import a ROM file: the ROM is in this folder now; the emulator starts"""
        self.drop_start_page()
        self.rom, self.backup = path, None
        self.status.set("")
        self.start()

    def start_page_make(self, section):
        """Make a PC copy (already confirmed): the dump runs in this tab"""
        self.drop_start_page()
        self.make_copy(section, confirmed=True)

    def make_copy(self, section=None, mode="make", confirmed=False):
        """Make a PC copy (Calculator info): the steps, one overall bar, Cancel and the result in
        this tab (ui_panels.PcCopyDialog, embedded); once it's made the emulator starts here.
        confirmed: Start the PC copy? was answered already (the start page): it starts at once."""
        import ui_panels
        section = section or self.section
        if section is None:
            return
        self.section = section
        if self.copy_view is not None and self.copy_view.alive():
            return
        if self.session is not None and self.session.running():
            if not messagebox.askokcancel(
                    "Make a PC copy", "%s closes first (it saves where it was). Then make a new PC copy "
                    "of the %s?" % (self.name, TITLES[self.slug]), parent=self.app.root):
                return
            self.close_emulator()
        self.drop_start_page()
        self.note.place_forget()
        holder = tk.Frame(self.stage, bg=th.BG)
        holder.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.copy_holder = holder
        self.status.set("Making a PC copy of the %s." % TITLES[self.slug])
        self.set_dot("connecting")
        self.copy_view = ui_panels.PcCopyDialog(section, mode, parent=holder, on_made=self.copy_made,
                                                on_close=self.copy_closed)
        if confirmed and mode == "make":
            self.copy_view.start(confirmed=True)

    def _drop_copy_view(self):
        self.copy_view = None
        try:
            self.copy_holder.destroy()
        except (AttributeError, tk.TclError):
            pass

    def copy_made(self, rom, backup, auto):
        """The PC copy is made (or Open the PC copy here was pressed): the emulator starts here"""
        if self.copy_view is None:
            return
        self._drop_copy_view()
        self.rom, self.backup = rom, backup
        self.start(fresh=True)

    def copy_closed(self):
        """Close / Cancel in the PC copy view"""
        self._drop_copy_view()
        if self.rom:
            self.message("No new PC copy was made. Your PC copy from before is still here.",
                         [("Open it", lambda: self.start())])
            self.status.set("")
        else:
            self.show_start_page()
            self.status.set("No PC copy was made.")
        self.set_dot("absent")

    def show_rom(self):
        import ui_panels
        if self.rom:
            ui_panels.show_in_folder(self.rom)

    def cemu_exe(self):
        import pc_copy
        return pc_copy.cemu_path()

    def run_ipc(self, args, done, what):
        """A command to the running tab CEmu, on a worker (CEmu's second process hands it over)"""
        exe = self.cemu_exe()
        if not exe or self.session is None or not self.session.running():
            self.status.set("CEmu isn't running.")
            return
        cmd = cemu_ipc(exe, *args)

        def run():
            import subprocess
            try:
                p = eh.popen_detached(cmd)
                p.wait(30)
                self.ui(done, None)
            except (OSError, subprocess.SubprocessError) as e:
                log_error(what)
                self.ui(done, e)
        threading.Thread(target=run, daemon=True).start()

    def send_files(self):
        import pc_copy
        start = self.backup or pc_copy.latest_backup(self.spec["model"]) or os.path.expanduser("~")
        if self.slug == "ti84":
            types = [("TI-84 Plus CE files", "*.8xp *.8xv *.8xl *.8xm *.8xn *.8xs *.8xy *.8xg *.8xi *.8ca "
                      "*.8cg *.8ci *.8ek *.8xe *.8xz *.8xw *.8xc *.8xo *.8xd *.8xu *.8pu *.b84 *.b83")]
        else:  # Variables (TiEmu's Quick send takes them as one group; apps go by TiEmu's own menu)
            types = [("TI-89 files", "*.89p *.89f *.89e *.89s *.89l *.89m *.89t *.89c *.89d *.89i *.89a "
                      "*.89x *.89y *.89z *.89g")]
        files = filedialog.askopenfilenames(parent=self.app.root, title="Send to the PC copy (%s)" % self.name,
                                            initialdir=start, filetypes=types + [("All files", "*.*")])
        if not files:
            return
        self.status.set("Sending %d file(s) to %s (best from the home screen)..." % (len(files), self.name))
        self.target.send_files(list(files), lambda ok, msg: self.ui(self.status.set, msg if ok else
                                                                     "Couldn't send: %s" % msg))

    def screenshot(self):
        import mirror
        folder = os.path.join(mirror.KIT, "captures")
        os.makedirs(folder, exist_ok=True)
        out = os.path.join(folder, time.strftime("ti84-pc-copy-%Y%m%d-%H%M%S.png"))

        def done(err):
            for _ in range(20):
                if os.path.isfile(out):
                    break
                time.sleep(0.05)
            if err is None and os.path.isfile(out):
                self.status.set("Saved %s" % out)
            else:
                self.status.set("No screenshot came back%s." % (": %s" % err if err else ""))
        self.run_ipc(["--screenshot", out], done, "taking CEmu's screenshot")

    # ---- closing ----
    def close_tab(self):
        """The ✕ on the tab: closes the emulator (CEmu saves its state) and the tab"""
        if self.copy_view is not None and self.copy_view.running:
            if not messagebox.askokcancel("Close the tab", "A PC copy is being made: cancel it and close "
                                          "the tab?", parent=self.app.root):
                return
            self.copy_view.do_cancel()  # Its worker ends the step and gives the link back
        self.hidden()
        s = self.session
        if s is not None and s.running():
            s.close()
            proc = s.proc

            def reap():  # The tab is gone, so nothing polls: end it here if it doesn't close
                try:
                    proc.wait(eh.CLOSE_WAIT_S)
                except Exception:
                    try:
                        proc.terminate()
                    except OSError:
                        pass
            threading.Thread(target=reap, daemon=True).start()
        self.app.emulator_tab_closed(self)
        self.gone = True
        self.stop_extras()
        try:
            self.frame.destroy()
        except tk.TclError:
            pass

    def stop_for_quit(self):
        """CalcSuite is closing: ask the emulator to close (only the process this tab started)"""
        if self.session is not None and self.session.running():
            self.session.close()
            return self.session
        return None


# ---- The tab's side panel: Keys, Guide ----
class EmuPanel(object):
    """The PC copy tab's side panel: the calculator tab's own sections that work without the USB
    link (Symbols, Functions, Get programs, Macros: their target is the emulator, emu_target.py)
    and the emulator's keys and guide. Files, Data, Calculator info and the backups need the
    link: they aren't here."""
    SECTIONS = ("Keypad", "Keys", "Symbols", "Functions", "Get programs", "Macros", "Guide")

    def __init__(self, parent, tab):
        import ui_panels
        self.tab, self.app = tab, tab.app
        self.m = tab.target
        self.calc = self.m.calc
        self.guide = (GUIDE[0], GUIDE[1], GUIDE_PDF)
        # The same icon strip as a calculator's tab (ui_panels.panel_frame)
        self.frame, self.strip, self.head, self.body = ui_panels.panel_frame(
            parent, self.SECTIONS, self.show, ui_panels.LABELS,
            full={"Keys": "Keys: %s's own" % self.tab.name, "Keypad": "Keypad: click the calculator's keys",
                  "Guide": "Guide: PC copies", "Symbols": "Symbols: typed into %s" % self.tab.name,
                  "Functions": "Functions: typed into %s" % self.tab.name,
                  "Get programs": "Get programs: sent into %s" % self.tab.name,
                  "Macros": "Macros: played into %s" % self.tab.name})
        self.buttons = self.strip.items
        self.sections = {}
        self.current = None
        self.show("Keypad")

    def show(self, name):
        import ui_panels
        if self.current == name:
            return
        if self.current in self.sections:
            self.sections[self.current].frame.pack_forget()
        name = ui_panels.ALIASES.get(name, name)
        if name not in self.sections:
            import macros_ui
            cls = {"Keys": EmuKeys, "Keypad": ui_panels.KeypadSection, "Guide": ui_panels.GuideSection,
                   "Symbols": ui_panels.SymbolsSection, "Functions": ui_panels.FunctionsSection,
                   "Get programs": ui_panels.ProgramsSection, "Macros": macros_ui.MacrosSection}[name]
            self.sections[name] = cls(self, self.body)
        self.sections[name].frame.pack(fill="both", expand=True)
        self.current = name
        self.head.configure(text={"Keys": "%s's keys" % self.tab.name, "Keypad": "%s's keypad" % TITLES[self.tab.slug],
                                  "Guide": "PC copies guide"}.get(name, name))
        self.strip.select(name)
        if hasattr(self.sections[name], "shown"):
            self.sections[name].shown()


class EmuKeys(object):
    """The emulator's PC keys: emulator_keys.py (the same table as docs/EMULATORS.md)"""

    def __init__(self, panel, parent):
        import ui_panels
        import webbrowser
        self.frame = tk.Frame(parent, bg=th.PANEL)
        outer, inner = ui_panels.scrolled(self.frame)
        outer.pack(fill="both", expand=True)
        slug = panel.tab.slug

        def text(t, fg=th.DIM, pady=(0, 4)):
            tk.Label(inner, text=t, bg=th.PANEL, fg=fg, anchor="w", justify="left",
                     wraplength=400).pack(fill="x", pady=pady)

        def link(t, url):
            a = tk.Label(inner, text=t, bg=th.PANEL, fg=th.MINT, cursor="hand2", anchor="w",
                         font=(th.FONT, 9, "underline"))
            a.pack(fill="x", pady=(0, 6))
            a.bind("<Button-1>", lambda e: webbrowser.open(url))

        if slug == "ti84":
            ui_panels.heading(inner, "How to use it")
            text("Click into CEmu, then type: the keys below press the calculator's. Click a calculator "
                 "key with the mouse too. CEmu's menus: turn on CEmu's panels (its menu bar).", fg=th.FG)
            text("These are CEmu's own keys (its default \"CEmu\" preset; change it in CEmu's Settings "
                 "dock > General > Key bindings). CalcSuite's own key shortcuts don't apply in here.")
            link("CEmu's keybindings page", ek.CEMU_WIKI)
            ui_panels.heading(inner, "Calculator key: PC keys")
            for row in ek.CEMU_KEYS:
                r = tk.Frame(inner, bg=th.PANEL)
                r.pack(fill="x", pady=1)
                tk.Label(r, text=row[0], bg=th.PANEL, fg=th.FG, width=9, anchor="w",
                         font=(th.FONT, 10, "bold")).pack(side="left")
                for pc in row[1:]:
                    if pc:
                        th.keycap(r, pc).pack(side="left", padx=(0, 4))
            for n in ek.CEMU_SOURCE_NOTES:
                text(n, pady=(6, 4))
            ui_panels.heading(inner, "CEmu's shortcuts")
            for keys, what in ek.CEMU_SHORTCUTS:
                r = tk.Frame(inner, bg=th.PANEL)
                r.pack(fill="x", pady=1)
                th.keycap(r, keys).pack(side="left")
                tk.Label(r, text=what, bg=th.PANEL, fg=th.FG, anchor="w", justify="left",
                         wraplength=280).pack(side="left", padx=(8, 0), fill="x", expand=True)
        else:
            ui_panels.heading(inner, "How to use it")
            text("Click into TiEmu, then type: the keys below press the calculator's. TiEmu's own menu "
                 "(save the state, screenshots, its options): Open in its own window, then right-click "
                 "it.", fg=th.FG)
            text("From TiEmu's key map file (skins\\ti89.map, unchanged since 2007, the one TiEmu 3.03 has); "
                 "tried in CalcSuite's TiEmu (2026-11-28): digits, + × ENTER, HOME.")
            link("TiEmu's ti89.map", ek.TIEMU_SOURCE)
            ui_panels.heading(inner, "PC key: TI-89 key")
            for pc, calc in ek.TIEMU_KEYS:
                r = tk.Frame(inner, bg=th.PANEL)
                r.pack(fill="x", pady=1)
                th.keycap(r, pc).pack(side="left")
                tk.Label(r, text=calc, bg=th.PANEL, fg=th.FG, anchor="w", justify="left",
                         wraplength=240).pack(side="left", padx=(8, 0), fill="x", expand=True)
            ui_panels.heading(inner, "Letters (alpha + this key)")
            text("  ".join("%s %s" % (k, v) for k, v in sorted(ek.TIEMU_LETTERS.items())), fg=th.FG)
        ui_panels.heading(inner, "The mouse on the screen")
        calc = panel.tab.target.calc
        text("As on the calculator's tab, while CalcSuite is in front%s:" % (
            " (with CEmu's panels off)" if slug == "ti84" else ""), fg=th.FG)
        rows = [("Wheel", "↑ / ↓"), ("Shift + wheel", "← / →"),
                ("Double click", calc.calc_label(calc.double_click))]
        if calc.right_click:
            rows.append(("Right click", calc.calc_label(calc.right_click)))
        if calc.middle_click:
            rows.append(("Middle click", calc.calc_label(calc.middle_click)))
        rows += [(what, does) for what, does in calc.click_help]
        for what, does in rows:
            r = tk.Frame(inner, bg=th.PANEL)
            r.pack(fill="x", pady=1)
            th.keycap(r, what).pack(side="left")
            tk.Label(r, text=does, bg=th.PANEL, fg=th.FG, anchor="w", justify="left",
                     wraplength=260).pack(side="left", padx=(8, 0), fill="x", expand=True)
        text("A click also gives %s the keyboard. %s" % (
            panel.tab.name, "With CEmu's panels on, right-click for CEmu's menus." if slug == "ti84" else
            "In Open in its own window, right-click for TiEmu's menu."), pady=(6, 4))
        ui_panels.heading(inner, "The guide")
        text("The Guide tab here has everything about PC copies: making one, CEmu's keys and menus, "
             "sending files, screenshots, saving the state, TiEmu.")
        ui_panels.bind_wheel(inner, inner)

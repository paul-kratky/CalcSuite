"""The window's chrome: the live screen's size, the tab strip (short titles, "…", the order,
dragging a tab, which tabs fit), the side strip's smooth icons and the app icon's small sizes.

    python -I tools/selftest/chrome_checks.py
"""

import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(KIT, "tools"))

import window_chrome as wc  # noqa: E402


def check(ok, what):
    print("%-4s %s" % ("PASS" if ok else "FAIL", what))
    return 0 if ok else 1


def scale_checks():
    f = 0
    sc = wc.screen_scale
    # The 89 (160 x 100): x 4.91 would fit; x 4 is under 85% of it, so x 4.5
    f += check(sc(160, 100, 834, 780) == (9, 2), "screen: the 89 x 4.5 in 834 x 780")
    f += check(sc(160, 100, 1008, 780) == (6, 1), "screen: the 89 x 6 in 1008 x 780")
    f += check(sc(320, 240, 834, 780) == (2, 1), "screen: the CE x 2 in 834 x 780 (x 2.5 doesn't fit)")
    f += check(sc(320, 240, 1008, 900) == (3, 1), "screen: x 3 when it fits with the margin")
    # x 1.9 fits: x 1 would be half of it, so x 1.5 (zoom 3, every other pixel)
    f += check(sc(320, 240, 656, 600) == (3, 2), "screen: x 1.5 when x 1 would leave most of it black")
    f += check(sc(320, 240, 300, 250) == (3, 4) and sc(320, 240, 270, 230) == (2, 3),
               "screen: smaller than itself: 3/4, 2/3")
    f += check(sc(320, 240, 10, 10) == (1, 4) and sc(0, 0, 100, 100) == (1, 1), "screen: tiny or no picture")
    ok = True
    for nw, nh in ((160, 100), (320, 240), (96, 64)):
        for aw in range(60, 2400, 37):
            for ah in range(60, 1600, 53):
                z, s = sc(nw, nh, aw, ah)
                w, h = wc.shown_size(nw, nh, z, s)
                m = wc.SCREEN_MARGIN
                if z / float(s) >= 1 and (w > aw - 2 * m or h > ah - 2 * m):
                    ok = False
    f += check(ok, "screen: always inside its space with the margin all round")
    f += check(wc.screen_width_wanted(160, 100, 1108, 780) == 960 + 2 * wc.SCREEN_MARGIN,
               "screen: the 89 wants 960 px (x 6) when the panel can give it up")
    return f


def title_checks():
    f = 0
    st = wc.short_title
    f += check(st("Compare backups of the TI-84 Plus CE") == "Compare: TI-84 Plus CE",
               "tab title: Compare backups of the TI-84 Plus CE -> Compare: TI-84 Plus CE")
    f += check(st("Make a picture (TI-89 Titanium)") == "Picture: TI-89 Titanium" and
               st("Get all for the TI-Nspire") == "Get all: TI-Nspire" and
               st("Restore to the TI-89 Titanium") == "Restore: TI-89 Titanium",
               "tab title: (model), for the, to the")
    f += check(st("Solver builder") == "Solver builder" and st("ZZ renamed") == "ZZ renamed" and
               st("Test zzprog in the PC copy") == "Test zzprog in the PC copy",
               "tab title: short ones as they are")
    measure = lambda t: 7 * len(t)
    cut = wc.ellipsize("Compare: TI-84 Plus CE", 100, measure)
    f += check(cut.endswith("…") and measure(cut) <= 100 and "Compare: TI-84 Plus CE".startswith(cut[:-1]),
               "tab title: cut to the width with … (whole letters): %r" % cut)
    f += check(wc.ellipsize("Keys", 100, measure) == "Keys" and wc.ellipsize("Keys", 3, measure) == "…",
               "tab title: fits as it is; no room: only …")
    return f


def order_checks():
    f = 0
    order = ["all", 1, 2, 3, "editor"]
    f += check(wc.move(order, "editor", 1) == ["all", "editor", 1, 2, 3], "tab order: drag the editor to the front")
    f += check(wc.move(order, 1, 99) == ["all", 2, 3, "editor", 1], "tab order: drag to the end")
    f += check(wc.move(order, "editor", 0) == ["all", 1, 2, 3, "editor"][:1] + ["editor", 1, 2, 3],
               "tab order: never before All screens")
    f += check(wc.move(order, "all", 3) == order, "tab order: All screens doesn't move")
    edges = [(100, 200), (200, 260), (260, 400)]
    f += check([wc.drop_index(edges, x) for x in (90, 160, 240, 320, 999)] == [0, 1, 2, 2, 3],
               "tab drag: the gap nearest the pointer")
    # Dragging 3 to the gap before 1 while tab 2 is scrolled out of sight
    f += check(wc.target_index(order, 3, [1, "editor"], 0) == 1 and
               wc.target_index(order, 3, [1, "editor"], 2) == 4 and
               wc.target_index(order, 1, ["editor"], 0) == 3,
               "tab drag: the gap among the tabs shown -> the place in the whole order")
    saved = ["all", "ti89", "editor", "nspire", "ti84"]
    f += check(wc.insert_at(["all", "nspire"], "ti89", saved) == 1 and
               wc.insert_at(["all", "ti89", "nspire"], "editor", saved) == 2 and
               wc.insert_at(["all", "nspire"], "ti84", saved) == 2 and
               wc.insert_at(["all"], "tool:x", saved) == 1,
               "tab order: a new tab goes where it was dragged to last time, else last")
    f += check(wc.merge_saved(saved, ["all", "editor", "ti89"]) == ["all", "editor", "ti89", "nspire", "ti84"],
               "tab order: saved with the closed tabs kept")
    tmp = tempfile.mkdtemp(prefix="calcsuite_selftest_")
    old = wc.STORE
    try:
        wc.STORE = os.path.join(tmp, "settings", "tab_order.json")
        f += check(wc.load_order() == [], "tab order: none saved yet")
        f += check(wc.save_order(saved) and wc.load_order() == saved, "tab order: saved and read back")
        with open(wc.STORE, "w") as fh:
            fh.write("{not json")
        f += check(wc.load_order() == [], "tab order: a broken file is ignored")
    finally:
        wc.STORE = old
        shutil.rmtree(tmp, ignore_errors=True)
    ws = [100, 150, 150, 150, 150]
    f += check(wc.visible_window(ws, 4, 1000) == (0, 5), "tab strip: all shown when they fit")
    s, e = wc.visible_window(ws, 4, 400, 1)
    f += check(s <= 4 < e and 100 + sum(ws[s:e]) <= 400, "tab strip: the current tab in sight (%d..%d)" % (s, e))
    s, e = wc.visible_window(ws, 1, 400, 3)
    f += check(s <= 1 < e, "tab strip: scrolled back to the current one (%d..%d)" % (s, e))
    s, e = wc.visible_window(ws, None, 400, 2)
    f += check((s, e) == (2, 4), "tab strip: scrolled by hand (%d..%d)" % (s, e))
    return f


def strip_icon_checks():
    f = 0
    try:
        import ui_panels as up
    except Exception as e:  # No Tk: say so
        print("SKIP the strip icons (%s)" % e)
        return 0
    for scale in (1.0, 1.5, 2.0):
        n = up.icon_size(scale)
        ok = True
        for name in up.ICONS:
            m = up.icon_mask(name, scale)
            if m is None:
                ok = ok and all(p[0] == "text" for p in up.ICONS[name])
                continue
            ok = ok and len(m) == n * n and all(0 <= v <= 1 for v in m) and max(m) == 1
            # Smooth: some pixels part covered; crisp: straight lines fill whole pixels
            ok = ok and any(0 < v < 1 for v in m)
        f += check(ok, "strip icons: smooth images at %d%% (%d px)" % (scale * 100, n))
    m = up.icon_mask("Data", 1.0)
    full = sum(1 for v in m if v == 1)
    part = sum(1 for v in m if 0 < v < 1)
    f += check(full > part, "strip icons: straight lines on whole pixels at 100%% (%d full, %d part)" % (full, part))
    return f


def app_icon_checks():
    """assets/app.ico's small drawings (icon v2, the owner's pick 2026-11-28: no tile): drawn on
    whole pixels, only the shapes' own corners blended; the calculator and the screen both there"""
    f = 0
    try:
        from PIL import Image
    except ImportError:
        print("SKIP the app icon (no Pillow)")
        return 0
    ico = Image.open(os.path.join(KIT, "assets", "app.ico"))
    sizes = sorted(s[0] for s in ico.info.get("sizes", ()))
    f += check(sizes[:4] == [16, 20, 24, 32], "app icon: 16, 20, 24 and 32 px drawn (%s)" % sizes)
    for size in (16, 20, 24, 32):
        im = ico.ico.getimage((size, size)).convert("RGBA")
        px = im.load()
        part = sum(1 for x in range(size) for y in range(size) if 0 < px[x, y][3] < 255)
        orange = sum(1 for x in range(size) for y in range(size)
                     if px[x, y][3] == 255 and px[x, y][0] > 200 and 90 < px[x, y][1] < 150)
        grey = sum(1 for x in range(size) for y in range(size)
                   if px[x, y][3] == 255 and abs(px[x, y][0] - px[x, y][2]) < 30 and px[x, y][0] > 100)
        f += check(part <= 8 and orange > size * size // 6 and grey >= size,
                   "app icon %d px: on whole pixels (%d blended, the corners), calculator and screen drawn"
                   % (size, part))
    return f


class Mouse(object):
    """Real Tk mouse events on a tab's parts (event_generate: the window's own event queue,
    the user's pointer untouched), with the app's clock faked: press, moves, release go to
    the widget pressed, as Windows' implicit grab sends them"""

    def __init__(self, app):
        self.app, self.t = app, [100.0]
        app.clock = lambda: self.t[0]
        self.w = None

    def at(self, w, dx=0, dy=0):
        x, y = w.winfo_width() // 2 + dx, w.winfo_height() // 2 + dy
        return dict(x=x, y=y, rootx=w.winfo_rootx() + x, rooty=w.winfo_rooty() + y)

    def press(self, w, dx=0):
        self.w, self.dx = w, dx
        w.event_generate("<ButtonPress-1>", **self.at(w, dx))

    def move(self, dx, dt, dy=0):
        self.t[0] += dt
        self.w.event_generate("<Motion>", state=0x100, **self.at(self.w, dx, dy))

    def to_x(self, root_x, dt):
        self.t[0] += dt
        w = self.w
        x = root_x - w.winfo_rootx()
        y = w.winfo_height() // 2
        w.event_generate("<Motion>", state=0x100, x=x, y=y, rootx=root_x, rooty=w.winfo_rooty() + y)

    def release(self, dx=0, dt=0.05, dy=0):
        self.t[0] += dt
        self.w.event_generate("<ButtonRelease-1>", state=0x100, **self.at(self.w, dx, dy))
        self.w.update()


def strip_checks(app, mirror):
    """Clicks, drags, the ✕ and moving the window, with real events"""
    f = 0
    root = app.root
    m = Mouse(app)
    keys0 = app.tab_keys()
    b = app.tab_widgets["tool:zzb"]
    # A click with a shaky hand: a few pixels this way and that, held a while: still a click
    m.press(b["name"])
    for dx, dt in ((2, 0.05), (-3, 0.1), (5, 0.1), (-6, 0.2), (4, 0.2)):
        m.move(dx, dt, dy=dx)
    m.release(3)
    f += check(app.current == "tool:zzb" and app.tab_keys() == keys0 and not app.drop_mark.winfo_manager(),
               "tab strip: a click with the hand shaking (up to 6 px, 0.6 s) selects, moves nothing")
    # A quick flick sideways right after the press (under DRAG_HOLD) is a click too
    m.press(app.tab_widgets["tool:zzc"]["name"])
    m.move(30, 0.04)
    m.release(30, 0.04)
    f += check(app.current == "tool:zzc" and app.tab_keys() == keys0,
               "tab strip: a quick flick right after the press is still a click")
    # Every part of a tab selects it: the frame, its padding, the dot, the status, the line
    ok = True
    for part in ("frame", "inner", "dot", "fps", "line"):
        for k in ("tool:zza", "tool:zzb"):
            w = app.tab_widgets[k][part]
            if not w.winfo_ismapped():
                continue
            m.press(w)
            m.release()
            ok = ok and app.current == k
    f += check(ok and app.tab_keys() == keys0, "tab strip: a press on any part of a tab selects it")
    # A real drag: past the threshold, held long enough; the marker while dragging
    a = app.tab_widgets["tool:zza"]
    c = app.tab_widgets["tool:zzc"]["frame"]
    m.press(a["name"])
    m.move(4, 0.05)
    m.move(14, 0.15)
    marked = bool(app.drop_mark.winfo_manager())
    end = c.winfo_rootx() + c.winfo_width() - 3
    m.to_x(end, 0.2)
    m.t[0] += 0.05
    a["name"].event_generate("<ButtonRelease-1>", state=0x100, x=end - a["name"].winfo_rootx(), y=5,
                             rootx=end, rooty=a["name"].winfo_rooty() + 5)
    root.update()
    f += check(marked and app.tab_keys() == ["all", "tool:zzb", "tool:zzc", "tool:zza"] and
               not app.drop_mark.winfo_manager() and app.current == "tool:zza" and
               str(root.cget("cursor")) == "",
               "tab strip: dragged to the end (real events), the marker while dragging, gone after")
    f += check(wc.load_order()[:4] == ["all", "tool:zzb", "tool:zzc", "tool:zza"],
               "tab strip: the order saved for next time")
    # A drag back where it started: the tab stays selected, the order as it was
    keys1 = app.tab_keys()
    m.press(a["name"])
    m.move(-30, 0.3)
    m.move(0, 0.1)
    m.release(0)
    f += check(app.tab_keys() == keys1 and app.current == "tool:zza",
               "tab strip: dragged and brought back: same place, still selected")
    # Nothing in the strip moves while a tab is held: a fit waits for the release
    n0 = app.fit_count
    m.press(app.tab_widgets["tool:zzb"]["name"])  # Selecting it asks for a fit
    m.t[0] += 0.2
    for _ in range(6):
        root.after(30)
        root.update()
    held = app.fit_count == n0
    m.release()
    root.update()
    f += check(held and app.fit_count == n0 + 1 and app.current == "tool:zzb",
               "tab strip: no re-fit under the mouse while a tab is held; once at the release")
    # The ✕: let go of off it, nothing; let go of on it, the tab closes (without selecting it)
    shut = app.tab_widgets["tool:zzc"]["shut"]
    m.press(shut)
    m.release(dx=shut.winfo_width() + 15)
    f += check("tool:zzc" in app.tab_widgets and app.current == "tool:zzb" and str(shut.cget("fg")) == mirror.th.DIM,
               "tab strip: ✕ pressed and slid off: nothing closes")
    m.press(shut)
    m.release()
    root.update()
    f += check("tool:zzc" not in app.tab_widgets and app.current == "tool:zzb",
               "tab strip: ✕ clicked: that tab closes, the shown one stays")
    # Its worked-out widths are what Tk gives the tabs (the fit never draws a trial)
    app.fit_tabs()
    root.update_idletasks()
    ok = True
    for k in app.tab_keys():
        w = app.tab_widgets[k]
        compact = str(w["inner"].pack_info().get("padx")) == "8"
        ok = ok and app.tab_button_width(k, compact, w["name"].cget("text")) == w["frame"].winfo_reqwidth()
    f += check(ok, "tab strip: the widths fit_tabs works out are the tabs' own")
    # Fitting again with nothing changed: nothing unmapped, nothing re-titled
    unmaps = []
    for k in app.tab_keys():
        app.tab_widgets[k]["frame"].bind("<Unmap>", lambda e: unmaps.append(e.widget), add="+")
    slaves = app.strip.pack_slaves()
    for _ in range(5):
        app.fit_tabs()
        root.update()
    f += check(not unmaps and app.strip.pack_slaves() == slaves, "tab strip: a fit that changes nothing touches nothing")
    # Moving the window: no fit, nothing unmapped; a new width: one fit after it settles
    n0 = app.fit_count
    gx, gy = root.winfo_x(), root.winfo_y()
    for i in range(30):
        root.geometry("+%d+%d" % (gx + 3 * (i % 10), gy + (i % 4)))
        root.update()
    root.geometry("+%d+%d" % (gx, gy))
    root.after(120)
    root.update()
    f += check(app.fit_count == n0 and not unmaps and app.strip.pack_slaves() == slaves,
               "tab strip: moving the window 30 times: no re-fit, no tab unmapped (%d fits)" % (app.fit_count - n0))
    wd = root.winfo_width()
    for dw in (10, 20, 30, 40):
        root.geometry("%dx%d" % (wd - dw, root.winfo_height()))
        root.update()
    root.after(150)
    root.update()
    f += check(app.fit_count == n0 + 1, "tab strip: resizing it: one fit once the width settles (%d)" % (app.fit_count - n0))
    root.geometry("%dx%d" % (wd, root.winfo_height()))
    root.update()
    root.after(150)
    root.update()
    app.clock = mirror.App.clock
    return f


def app_checks():
    """The real window with no USB scan: drag a tab (the order and its file), a click selects,
    long tool titles shortened with the full one in the tooltip, many tabs scroll"""
    try:
        import mirror
    except Exception as e:
        print("SKIP the tab strip (%s)" % e)
        return 0
    f = 0
    tmp = tempfile.mkdtemp(prefix="calcsuite_selftest_")
    old_store, wc.STORE = wc.STORE, os.path.join(tmp, "tab_order.json")
    saved_scan, saved_driver = mirror.App.scan_loop, mirror.Mirror.check_driver
    mirror.App.scan_loop = lambda self: None
    mirror.Mirror.check_driver = lambda self: None
    try:
        try:
            app = mirror.App()
        except Exception as e:
            print("SKIP the tab strip (no window: %s)" % e)
            return 0
        root = app.root
        root.geometry("1400x800+0+0")
        root.update()
        for k in ("a", "b", "c"):
            fr = app.new_tool_frame("zz" + k, "Compare backups of the TI-84 Plus CE")
        root.update()
        w = app.tab_widgets["tool:zza"]
        shown, short = w["name"].cget("text"), "Compare: TI-84 Plus CE"
        # On a small screen (CI's virtual one) the strip shrinks it further, cut with "…"
        fits = shown == short or (shown.endswith("…") and short.startswith(shown[:-1].rstrip()))
        f += check(fits and w["tip"].text == "Compare backups of the TI-84 Plus CE",
                   "tab strip: a long tool title shortened, the full one in its tooltip (%r)" % shown)
        fr.title("A very long title for a tool tab that would never fit in any tab of the strip")
        root.update()
        name = app.tab_widgets["tool:zzc"]["name"].cget("text")
        f += check(name.endswith("…") and len(name) < 50, "tab strip: a long title cut with … (%r)" % name)

        keys = app.tab_keys()
        f += check(keys[0] == "all" and keys[1:] == ["tool:zza", "tool:zzb", "tool:zzc"], "tab strip: the order made")
        f += strip_checks(app, mirror)
        m = Mouse(app)
        m.press(app.tab_widgets["all"]["name"])
        m.move(300, 0.5)
        m.release(300)
        app.clock = mirror.App.clock
        f += check(app.tab_keys()[0] == "all", "tab strip: All screens stays first")
        for k in range(8):
            app.new_tool_frame("zzmore%d" % k, "Make a picture (TI-89 Titanium)")
        root.geometry("900x700")
        root.update()
        app.fit_tabs()
        root.update()
        shown = [k for k in app.tab_keys() if app.tab_widgets[k]["frame"].winfo_manager()]
        right = max(app.tab_widgets[k]["frame"].winfo_rootx() + app.tab_widgets[k]["frame"].winfo_width()
                    for k in shown)
        f += check(len(shown) < len(app.tab_keys()) and app.current in shown and
                   app.tab_right.winfo_manager() and right < app.write_btn.winfo_rootx(),
                   "tab strip: too many tabs scroll (whole tabs, the shown one in sight, the buttons kept)")
        start = app.tab_window[0]
        app.scroll_tabs(-1)
        f += check(app.tab_window[0] == max(1, start - 1), "tab strip: ‹ scrolls")
        root.destroy()
    finally:
        mirror.App.scan_loop, mirror.Mirror.check_driver = saved_scan, saved_driver
        wc.STORE = old_store
        shutil.rmtree(tmp, ignore_errors=True)
    return f


class FakeSession(object):
    """nspire_link.Session for calc_tab_checks: no USB, no helper; every command is logged
    (a picture never comes: `shot` fails, so the link thread asks again every 0.5 s)"""
    log = []      # (cli, line) of every command, all sessions
    opened = []   # Every session made

    def __init__(self, cli=None, **kw):
        self.cli, self.closed, self.dead = cli, False, None
        FakeSession.opened.append(self)

    def cmd(self, line, on_progress=None):
        FakeSession.log.append((self.cli, line))
        if line.startswith(("shot ", "snap ")):
            return 1, ["ERR no picture (fake)"]
        return 0, ["OK"]

    def alive(self):
        return not self.closed

    def close(self, timeout=5):
        self.closed = True


def calc_tab_checks():
    """A calculator's ✕ (connected or not, on its tab or its tile in All screens), the + menu,
    replugging: the real window, the USB scan and the link faked (FakeSession), real events"""
    try:
        import mirror
        import nspire_link
        import paths
    except Exception as e:
        print("SKIP the calculator tabs (%s)" % e)
        return 0
    f = 0
    tmp = tempfile.mkdtemp(prefix="calcsuite_selftest_")
    old_store, wc.STORE = wc.STORE, os.path.join(tmp, "tab_order.json")
    saved = (mirror.App.scan_loop, mirror.Mirror.check_driver, nspire_link.Session, paths.files_dir)
    mirror.App.scan_loop = lambda self: None
    mirror.Mirror.check_driver = lambda self: None
    nspire_link.Session = FakeSession
    paths.files_dir = lambda: tmp  # The macros etc. in the test's own folder
    app = None
    try:
        try:
            app = mirror.App()
        except Exception as e:
            print("SKIP the calculator tabs (no window: %s)" % e)
            return 0
        root = app.root
        root.geometry("1400x800+0+0")
        root.update()
        calcs = list(mirror.CALCS)
        nsp, ti84, ti89 = [c.pid for c in calcs]

        def pump(seconds):
            t = mirror.time.time()
            while mirror.time.time() - t < seconds:
                root.update()
                mirror.time.sleep(0.02)

        def until(cond, seconds=5):
            t = mirror.time.time()
            while not cond() and mirror.time.time() - t < seconds:
                pump(0.05)
            return cond()

        def plug(*pids):
            app.found = set(pids)
            app.scanned = True
            app.sync()
            root.update()

        def shown_tile(pid):
            return bool(app.all.tiles[pid]["frame"].winfo_manager())

        plug(nsp, ti84, ti89)
        ms = app.mirrors
        f += check(until(lambda: all(ms[p].session is not None for p in ms)),
                   "calculator tabs: three calculators found and connected (faked)")
        f += check(all(app.tab_widgets[p]["shut"] is not None for p in ms),
                   "calculator tabs: every calculator's tab has a ✕, plugged in or not")
        mouse = Mouse(app)
        app.show_tab(ti84)
        root.update()
        keys0 = app.tab_keys()
        order_file = wc.load_order()
        # ✕ pressed and slid off: nothing closes
        shut = app.tab_widgets[nsp]["shut"]
        mouse.press(shut)
        mouse.release(dx=shut.winfo_width() + 15)
        f += check(nsp in app.tab_widgets and not app.closed and not ms[nsp].released and app.current == ti84,
                   "calculator tabs: ✕ pressed and slid off: nothing closes, the link stays")
        # A connected calculator's ✕ (the one shown): its tab and tile go, its link is let go of
        app.show_tab(nsp)
        root.update()
        box = app.tabs[nsp].macro_box
        mouse.press(app.tab_widgets[nsp]["shut"])
        mouse.release()
        root.update()
        sess = [s for s in FakeSession.opened if s.cli == ms[nsp].calc.cli]
        f += check(nsp not in app.tab_widgets and app.closed.get(nsp) is True and not shown_tile(nsp) and
                   shown_tile(ti84) and app.current == keys0[keys0.index(nsp) + 1],
                   "calculator tabs: a connected one's ✕: tab and tile gone, the tab right of it shown")
        f += check(until(lambda: ms[nsp].session is None and sess and sess[-1].closed and
                         ms[nsp].let_go.is_set()),
                   "calculator tabs: its link let go of (session closed, free for other software)")
        n = sum(1 for c, _ in FakeSession.log if c == ms[nsp].calc.cli)
        pump(1.3)
        n2 = sum(1 for c, _ in FakeSession.log if c == ms[nsp].calc.cli)
        live = sum(1 for c, l in FakeSession.log if c == ms[ti84].calc.cli and l.startswith("shot"))
        f += check(n2 == n and live > 0, "calculator tabs: closed, nothing more is asked of it (%d -> %d; "
                   "the others still polled)" % (n, n2))
        answers = []
        ms[nsp].queue("info", None, lambda code, lines: answers.append(code))
        f += check(until(lambda: answers == [4]), "calculator tabs: a command for a closed one is answered "
                   "with an error at once (nobody waits)")
        f += check(app.reopen_btn.winfo_manager() and app.closed_entries() == [
            (nsp, "TI-Nspire  (plugged in)")], "calculator tabs: + shows, listing it (plugged in)")
        # Unplugged and plugged in again: closed while connected, it stays closed
        plug(ti84, ti89)
        plug(nsp, ti84, ti89)
        pump(0.3)
        f += check(nsp not in app.tab_widgets and app.closed.get(nsp) is True,
                   "calculator tabs: one closed while plugged in stays closed when replugged")
        # Opened again from + (its menu's entry, as a click on it runs): its place, connected again
        app.closed_menu().invoke(1)
        root.update()
        f += check(app.tab_keys() == keys0 and app.current == nsp and not app.closed and
                   not app.reopen_btn.winfo_manager() and shown_tile(nsp),
                   "calculator tabs: + opens it again in its place, shown, its tile back")
        f += check(until(lambda: ms[nsp].session is not None and not ms[nsp].released),
                   "calculator tabs: opened again, it connects again")
        k = len(FakeSession.log)
        f += check(until(lambda: any(c == ms[nsp].calc.cli and l.startswith("shot")
                                     for c, l in FakeSession.log[k:])),
                   "calculator tabs: ...and its pictures are asked for again")
        f += check(app.tabs[nsp].macro_box is box and wc.load_order() == order_file,
                   "calculator tabs: its macros kept, the saved tab order untouched")
        # Unplugged: closed from its tile in All screens; back by itself when plugged in again
        plug(nsp, ti84)
        root.update()
        app.show_tab("all")
        root.update()
        app.tick()
        f += check(app.tab_widgets[ti89]["fps"].cget("text") == "not plugged in" or
                   app.tab_widgets[ti89]["fps"].winfo_manager() == "",
                   "calculator tabs: the 89 unplugged")
        tshut = app.all.tiles[ti89]["shut"]
        mouse.press(tshut)
        mouse.release()
        root.update()
        f += check(ti89 not in app.tab_widgets and app.closed.get(ti89) is False and not shown_tile(ti89) and
                   app.current == "all", "calculator tabs: an unplugged one's ✕ on its All screens tile: gone")
        f += check(app.closed_entries() == [(ti89, "TI-89 Titanium  (not plugged in)")],
                   "calculator tabs: + lists it (not plugged in)")
        plug(nsp, ti84, ti89)
        root.update()
        f += check(app.tab_keys() == keys0 and ti89 not in app.closed and shown_tile(ti89) and
                   app.current == "all" and not app.reopen_btn.winfo_manager(),
                   "calculator tabs: closed while unplugged, back by itself when plugged in (its place, "
                   "not shown over the current tab)")
        f += check(until(lambda: ms[ti89].session is not None), "calculator tabs: ...and connected again")
        # Every one closed: All screens says plug one in
        for p in (nsp, ti84, ti89):
            app.close_calc_tab(p)
        root.update()
        f += check(app.tab_keys() == ["all"] and app.current == "all" and
                   bool(app.all.empty.winfo_manager()) and len(app.closed_entries()) == 3,
                   "calculator tabs: all closed: only All screens, its empty page, + lists three")
    finally:
        if app is not None:
            for mm in list(app.mirrors.values()):
                mm.stop(tk_side=False)
            try:
                app.root.destroy()
            except Exception:
                pass
        (mirror.App.scan_loop, mirror.Mirror.check_driver, nspire_link.Session, paths.files_dir) = saved
        wc.STORE = old_store
        shutil.rmtree(tmp, ignore_errors=True)
    return f


def main():
    f = 0
    for fn in (scale_checks, title_checks, order_checks, strip_icon_checks, app_icon_checks, app_checks,
               calc_tab_checks):
        f += fn()
    return f


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    failures = main()
    print("\n%s" % ("ALL PASSED" if not failures else "%d FAILURE(S)" % failures))
    sys.exit(1 if failures else 0)

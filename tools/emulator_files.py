# SPDX-License-Identifier: MIT
"""The PC copy's emulators as files: which ones, from where, checked how, and laid out where.

    python -I tools/emulator_files.py fetch build/emulators     the release build (release.yml)
    python -I tools/emulator_files.py status                    what this run would use

The release zip ships them (_internal\\emulators\\, next to the link tools), so nothing is
downloaded or installed when a PC copy is opened:

    emulators\\CEmu\\CEmu.exe          CEmu 2.0 (GPL-3.0), its official Windows build
    emulators\\TiEmu\\                 TiEmu 3.03 (GPL-2.0-or-later): tiemu.exe and its files, out
                                     of its official installer (setup.exe, unpacked with
                                     innoextract at build time: nothing is installed), with the
                                     TiLP libraries it uses (libticables2, libticalcs2, ...) and
                                     libusb0.dll beside it
    emulators\\gtk2\\                  the GTK+ 2.16 runtime TiEmu needs (LGPL; GNOME's own win32
                                     bundle) with GNOME's libglade 2.6.4 and libxml2 2.7.7
    emulators\\emulators.json          what is there, its versions, checksums and sources

Every download is pinned by its exact URL, size and SHA-256 (PINS): the build is reproducible
and nothing else is taken. Run from the source tree (not the packaged app), the same files
are fetched into CalcSuite's cache when the user asks (ensure()), with the same checks.

These are separate programs and DLLs used only by the emulator processes CalcSuite starts:
nothing here imports or links them (CalcSuite's code stays MIT; LICENSING.md, the release's
Licences folder). What the emulators write (CEmu's settings and saved state, TiEmu's
configuration, ROM image and state) goes into CalcSuite files\\cache\\emulators\\, never into
the app's folder, Documents, AppData or the registry: TiEmu keeps its files beside its own exe,
so it runs from a copy in the cache (tiemu_program()), with HOME and USERPROFILE pointing into
the cache for its process only (tiemu_env()).
"""

import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

UA = "CalcSuite (https://github.com/paul-kratky/CalcSuite)"

# ---- What is taken, from where (each checked against its size and SHA-256) ----
PINS = {
    "cemu": {
        "url": "https://github.com/CE-Programming/CEmu/releases/download/v2.0/CEmu-v2.0_win64_Qt6.exe",
        "name": "CEmu-v2.0_win64_Qt6.exe", "size": 19392512,
        "sha256": "5260f4460c4f0e08d2d8197ecd206d5156bb8f1fa62941eda35ef1034326cfc3",
        "version": "2.0", "licence": "GPL-3.0",
        "source": "https://github.com/CE-Programming/CEmu/archive/refs/tags/v2.0.tar.gz",
        "home": "https://github.com/CE-Programming/CEmu"},
    "tiemu": {
        "url": ("https://downloads.sourceforge.net/project/gtktiemu/tiemu-win32/"
                "TIEmu%203.03%20%28Win32%20binaries%29/tiemu-3.03-win32-nogdb.zip"),
        "name": "tiemu-3.03-win32-nogdb.zip", "size": 3205979,
        "md5": "114861c784367a710824ac02d86493f5",
        "sha256": "4ad01be796a33c51a932d798721d5c28258df190a81f15b1bd290368ad11cc79",
        "version": "3.03", "licence": "GPL-2.0-or-later",
        "source": "https://sourceforge.net/projects/gtktiemu/files/tiemu-linux/TIEmu%203.03/tiemu-3.03-nogdb.tar.gz/download",
        "home": "https://sourceforge.net/projects/gtktiemu/"},
    # Only to unpack TiEmu's setup.exe (Inno Setup) without running it: never shipped
    "innoextract": {
        "url": "https://github.com/dscharrer/innoextract/releases/download/1.9/innoextract-1.9-windows.zip",
        "name": "innoextract-1.9-windows.zip", "size": 520705,
        "sha256": "6989342c9b026a00a72a38f23b62a8e6a22cc5de69805cf47d68ac2fec993065",
        "version": "1.9", "licence": "Zlib", "home": "https://constexpr.org/innoextract/"},
    "gtk": {
        "url": "https://download.gnome.org/binaries/win32/gtk+/2.16/gtk+-bundle_2.16.6-20100912_win32.zip",
        "name": "gtk+-bundle_2.16.6-20100912_win32.zip", "size": 22084715,
        "sha256": "8742eeb383641aa8028d1af7fcfc16b164d8a17d4c8489f4e83ab881453eb847",
        "version": "2.16.6", "licence": "LGPL-2.0-or-later (GTK+, GLib, Pango, ATK; the others: share/doc)",
        "source": "https://download.gnome.org/sources/gtk+/2.16/ (and glib/2.24, pango/1.28, atk/1.30, "
                  "cairo 1.10.0: the versions in share/doc)",
        "home": "https://download.gnome.org/binaries/win32/gtk+/2.16/"},
    # GNOME's libglade and libxml2 builds that go with that GTK (TiLP's own old libxml2.dll
    # crashes inside libglade with it: tried 2026-11-28)
    "libglade": {
        "url": "https://download.gnome.org/binaries/win32/libglade/2.6/libglade_2.6.4-1_win32.zip",
        "name": "libglade_2.6.4-1_win32.zip", "size": 54415,
        "sha256": "d5db801eb68c8ce863b406f73780a90b871b0f38275d5afbc3d1e00de5b99339",
        "version": "2.6.4", "licence": "LGPL-2.0-or-later",
        "source": "https://download.gnome.org/sources/libglade/2.6/libglade-2.6.4.tar.gz",
        "home": "https://download.gnome.org/binaries/win32/libglade/2.6/"},
    "libxml2": {
        "url": "https://download.gnome.org/binaries/win32/dependencies/libxml2_2.7.7-1_win32.zip",
        "name": "libxml2_2.7.7-1_win32.zip", "size": 535652,
        "sha256": "1daa56416ec71dfab8e58522c586740c3bd255c0caed58e74ba415d7614c979f",
        "version": "2.7.7", "licence": "MIT",
        "source": "https://download.gnome.org/sources/libxml2/2.7/libxml2-2.7.7.tar.gz",
        "home": "http://xmlsoft.org/"},
}
CEMU_MB, TIEMU_MB = 19, 25  # What a source run downloads (TiEmu: its zip, the GTK runtime, innoextract)

# The DLLs tiemu.exe needs (its import table and its libraries' import tables, read from the
# 3.03 files): each must be in TiEmu's folder, the GTK runtime's bin or Windows itself
TIEMU_IMPORTS = {
    "tiemu.exe": ["libglib-2.0-0.dll", "libgdk-win32-2.0-0.dll", "libgtk-win32-2.0-0.dll",
                  "libgobject-2.0-0.dll", "libgdk_pixbuf-2.0-0.dll", "libpango-1.0-0.dll",
                  "libglade-2.0-0.dll", "intl.dll", "zlib1.dll", "SDL.dll", "libticables2-2.dll",
                  "libticalcs2-7.dll", "libticonv-3.dll", "libtifiles2-5.dll"],
    "libglade-2.0-0.dll": ["libatk-1.0-0.dll", "libgmodule-2.0-0.dll", "libxml2-2.dll"],
    "libxml2-2.dll": ["zlib1.dll"],
    "libticables2-2.dll": ["libusb0.dll"],
}
# TiLP's libraries the installer puts in Common Files\LPG Shared\libs: beside tiemu.exe here
# (its libglade-2.0-0.dll and libxml2.dll are left out: GNOME's builds in gtk2\bin replace them)
TILP_LIBS = ("libticables2-2.dll", "libticalcs2-7.dll", "libticonv-3.dll", "libtifiles2-5.dll")
# TiEmu's own folder ({app} in its installer): what is kept of it
TIEMU_DIRS = ("glade", "help", "pixmaps", "skins", "misc", "pedrom", "locale")
TIEMU_FILES = ("tiemu.exe", "SDL.dll", "License.txt", "Licenses.txt", "Authors.txt", "ReadMe.txt",
               "Release.txt", "ChangeLog.txt", "ManPage.txt")
GTKRC = ('# CalcSuite: the native Windows look for TiEmu (GTK+ 2\'s MS-Windows theme)\n'
         'gtk-theme-name = "MS-Windows"\n')


class EmulatorFilesError(Exception):
    pass


def log(*a):
    print(*a, flush=True)


# ---- Where they are ----
def bundled_root():
    """_internal\\emulators of the packaged app when it has them, else None"""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
        path = os.path.join(base, "emulators")
        if os.path.isfile(os.path.join(path, "emulators.json")):
            return path
    return None


def cache_root():
    """CalcSuite files\\cache\\emulators (made when missing)"""
    import paths
    return paths.cache_dir("emulators")


def manifest(root):
    try:
        with open(os.path.join(root, "emulators.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def cemu_exe():
    """CEmu.exe: the bundled one, else the one a source run downloaded (None: neither)"""
    for root in (bundled_root(), cache_root()):
        if root:
            p = os.path.join(root, "CEmu", "CEmu.exe")
            if os.path.isfile(p):
                return p
    return None


def tiemu_source():
    """(TiEmu's folder, the GTK runtime's folder) to run from: bundled, else fetched into the
    cache by a source run; None when TiEmu isn't there"""
    for root in (bundled_root(), cache_root()):
        if not root:
            continue
        t, g = os.path.join(root, "TiEmu"), os.path.join(root, "gtk2")
        if os.path.isfile(os.path.join(t, "tiemu.exe")) and os.path.isfile(os.path.join(g, "bin", "libgtk-win32-2.0-0.dll")):
            return t, g
    return None


def _tree_stamp(folder):
    """A short fingerprint of a folder's files (names, sizes): a newer bundle gets copied again"""
    h = hashlib.sha256()
    for dp, _dn, fn in sorted(os.walk(folder)):
        for f in sorted(fn):
            p = os.path.join(dp, f)
            h.update(("%s|%d\n" % (os.path.relpath(p, folder), os.path.getsize(p))).encode("utf-8"))
    return h.hexdigest()[:16]


def tiemu_program(src=None, run_root=None):
    """tiemu.exe to start: TiEmu writes its configuration, ROM images and screenshots beside its
    own exe (paths.c: its home is its exe's folder on Windows), so it runs from a copy in the
    cache (emulators\\TiEmu-run\\program), made from the bundled (or fetched) folder the first time
    and again when that changes; what TiEmu made there (images, its .ini) is kept. None when
    TiEmu isn't there."""
    found = tiemu_source() if src is None else src
    if not found:
        return None
    tdir = found[0]
    run_root = run_root or os.path.join(cache_root(), "TiEmu-run")
    prog = os.path.join(run_root, "program")
    stamp_file = os.path.join(run_root, "copied-from.json")
    stamp = _tree_stamp(tdir)
    try:
        with open(stamp_file, encoding="utf-8") as fh:
            have = json.load(fh)
    except (OSError, ValueError):
        have = {}
    exe = os.path.join(prog, "tiemu.exe")
    if have.get("stamp") != stamp or not os.path.isfile(exe):
        os.makedirs(prog, exist_ok=True)
        for dp, _dn, fn in os.walk(tdir):
            rel = os.path.relpath(dp, tdir)
            os.makedirs(os.path.join(prog, rel), exist_ok=True)
            for f in fn:
                shutil.copy2(os.path.join(dp, f), os.path.join(prog, rel, f))
        with open(stamp_file, "w", encoding="utf-8") as fh:
            json.dump({"stamp": stamp, "from": tdir, "copied": time.strftime("%Y-%m-%d %H:%M:%S")}, fh)
    return exe


def tiemu_env(gtk_dir, exe, home=None):
    """The environment of TiEmu's process (only that process): Windows finds the GTK runtime's
    DLLs on PATH (TiEmu's own folder comes first anyway), GTK finds its etc\\ and lib\\ from its
    DLLs' folder; HOME and USERPROFILE point into the cache so nothing GTK or TiEmu remembers
    lands in the user's own folders"""
    home = home or os.path.join(os.path.dirname(os.path.dirname(exe)), "home")
    os.makedirs(home, exist_ok=True)
    sysroot = os.environ.get("SystemRoot", r"C:\Windows")
    path = os.pathsep.join([os.path.dirname(exe), os.path.join(gtk_dir, "bin"),
                            os.path.join(sysroot, "System32"), sysroot])
    return {"PATH": path, "HOME": home, "USERPROFILE": home,
            "GTK2_RC_FILES": os.path.join(gtk_dir, "etc", "gtk-2.0", "gtkrc"),
            "GTK_PATH": os.path.join(gtk_dir, "lib", "gtk-2.0"),
            "GTK_EXE_PREFIX": gtk_dir, "GTK_DATA_PREFIX": gtk_dir}


def tiemu_quicksend_file(run_root=None):
    """The one file TiEmu's Quick send sends (F10 in its window, tiemu.ini qs_file=): CalcSuite
    writes what it sends to TiEmu there (a TI-89 group file, emu_target.py), then presses F10"""
    return os.path.join(run_root or os.path.join(cache_root(), "TiEmu-run"), "send", "calcsuite-send.89g")


def set_tiemu_ini(path, img, skin=None, zoom=None, quicksend=None):
    """TiEmu's configuration (tiemu.ini beside its exe, its own format: key=value lines) with
    img_file= this image, and (when given) skin= on/off and view_mode=custom (zoom): the LCD's
    scale (rcfile.c); TiEmu's other settings (its Save config) are kept. The zoom is written
    as a whole number: TiEmu reads it with the C locale's sscanf, where "1,5" and "1.5" differ.
    quicksend: Quick send on with that file (qs_enabled, qs_file: rcfile.c), so F10 in TiEmu's
    window sends it without TiEmu's file dialog."""
    try:
        with open(path, encoding="latin-1") as fh:
            lines = fh.read().splitlines()
    except OSError:
        lines = ["version=%s" % PINS["tiemu"]["version"]]
    drop = ("img_file=", "rom_file=", "tib_file=") + (("skin=",) if skin is not None else ()) + \
        (("view_mode=",) if zoom is not None else ()) + (("qs_enabled=", "qs_file=") if quicksend else ())
    lines = [l for l in lines if not l.startswith(drop)]
    lines.append("img_file=%s" % img)
    if skin is not None:
        lines.append("skin=%d" % (1 if skin else 0))
    if zoom is not None:
        lines.append("view_mode=custom (%d.00)" % max(1, int(zoom)))
    if quicksend:
        lines += ["qs_enabled=1", "qs_file=%s" % quicksend]
    with open(path, "w", encoding="latin-1", newline="\r\n") as fh:
        fh.write("\n".join(lines) + "\n")


def tiemu_image(exe, rom):
    """The image TiEmu makes of a ROM (images\\<the ROM's name>.img beside its exe)"""
    return os.path.join(os.path.dirname(exe), "images", os.path.splitext(os.path.basename(rom))[0] + ".img")


def tiemu_prepare(rom, run=subprocess.run, src=None, run_root=None, skin=None, zoom=None):
    """TiEmu ready for a ROM: its copy in the cache (tiemu_program), the ROM turned into its
    image once (tiemu --import -rom=ROM: TiEmu converts it and ends) and tiemu.ini naming that
    image, so TiEmu starts straight into it (skin: with the calculator's picture around the
    screen or the screen alone; zoom: the LCD's scale). Returns (command, environment)."""
    src = src or tiemu_source()
    if not src:
        raise EmulatorFilesError("TiEmu isn't there")
    exe = tiemu_program(src, run_root)
    env = tiemu_env(src[1], exe)
    img = tiemu_image(exe, rom)
    if not os.path.isfile(img) or os.path.getmtime(img) < os.path.getmtime(rom):
        full = dict(os.environ)
        full.update(env)
        r = run([exe, "--import", "-rom=" + rom], cwd=os.path.dirname(exe), env=full, timeout=120,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if not os.path.isfile(img):
            raise EmulatorFilesError("TiEmu didn't turn the ROM into its image (it ended with %s)"
                                     % getattr(r, "returncode", "?"))
    set_tiemu_ini(os.path.join(os.path.dirname(exe), "tiemu.ini"), img, skin, zoom,
                  quicksend=tiemu_quicksend_file(run_root))
    return [exe], env


def status(slug):
    """What the PC copy section shows about the emulator: {name, ready, bundled, version,
    where, licence, home, download_mb}"""
    if slug == "ti84":
        exe = cemu_exe()
        root = bundled_root()
        bundled = bool(exe and root and exe.startswith(root))
        p = PINS["cemu"]
        ver = p["version"]
        if exe and not bundled:
            try:
                with open(os.path.join(os.path.dirname(exe), "calcsuite.json"), encoding="utf-8") as fh:
                    ver = json.load(fh).get("version", ver).lstrip("v")
            except (OSError, ValueError):
                pass
        return {"name": "CEmu", "ready": bool(exe), "bundled": bundled, "version": ver,
                "where": exe or os.path.join(cache_root(), "CEmu"), "licence": p["licence"],
                "home": p["home"], "download_mb": CEMU_MB}
    found = tiemu_source()
    root = bundled_root()
    bundled = bool(found and root and found[0].startswith(root))
    p = PINS["tiemu"]
    return {"name": "TiEmu", "ready": bool(found), "bundled": bundled, "version": p["version"],
            "where": found[0] if found else os.path.join(cache_root(), "TiEmu"), "licence": p["licence"],
            "home": p["home"], "download_mb": TIEMU_MB, "gtk": found[1] if found else None}


# ---- Fetching (the release build, and a source run when asked) ----
def _download(pin, folder, report=None, what=""):
    """Downloads a pinned file into folder (kept when it's there and right). Its path."""
    dest = os.path.join(folder, pin["name"])
    if os.path.isfile(dest) and os.path.getsize(dest) == pin["size"] and _sha256(dest) == pin["sha256"]:
        return dest
    os.makedirs(folder, exist_ok=True)
    req = urllib.request.Request(pin["url"], headers={"User-Agent": UA})
    tmp = dest + ".part"
    h, m, done, t = hashlib.sha256(), hashlib.md5(), 0, 0.0
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            m.update(chunk)
            done += len(chunk)
            if report and time.time() - t > 0.25:
                t = time.time()
                report("download", "Downloading %s: %.1f of %.1f MB" % (what or pin["name"], done / 1e6,
                                                                       pin["size"] / 1e6), done, pin["size"])
    if done != pin["size"] or h.hexdigest() != pin["sha256"] or (pin.get("md5") and m.hexdigest() != pin["md5"]):
        os.remove(tmp)
        raise EmulatorFilesError("%s doesn't match its pinned size and SHA-256 (got %d bytes, %s): not used"
                                 % (pin["name"], done, h.hexdigest()))
    os.replace(tmp, dest)
    return dest


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_cemu(dest, downloads, report=None):
    """CEmu.exe into dest\\CEmu"""
    src = _download(PINS["cemu"], downloads, report, "CEmu %s" % PINS["cemu"]["version"])
    out = os.path.join(dest, "CEmu")
    os.makedirs(out, exist_ok=True)
    shutil.copyfile(src, os.path.join(out, "CEmu.exe"))
    with open(os.path.join(out, "calcsuite.json"), "w", encoding="utf-8") as fh:
        json.dump({"name": "CEmu", "version": "v" + PINS["cemu"]["version"], "file": PINS["cemu"]["name"],
                   "size": PINS["cemu"]["size"], "sha256": PINS["cemu"]["sha256"],
                   "verified_by": "the SHA-256 pinned in CalcSuite", "source": PINS["cemu"]["url"],
                   "licence": "GPL-3.0", "signed": False,
                   "downloaded": datetime.datetime.now().isoformat(timespec="seconds")}, fh, indent=1)
    return os.path.join(out, "CEmu.exe")


def arrange_gtk(bundle_zip, glade_zip, xml_zip, out):
    """The GTK+ 2 runtime TiEmu needs, out of GNOME's bundle: its DLLs (bin), etc\\ (fonts,
    pixbuf loaders, pango modules, our gtkrc), the theme engines, the MS-Windows theme and the
    licences (share\\doc); GNOME's libglade-2.0-0.dll and libxml2-2.dll (with their manifests)"""
    if os.path.isdir(out):
        shutil.rmtree(out)
    keep = lambda n: (
        (n.startswith("bin/") and n.lower().endswith(".dll")) or n.startswith("etc/") or
        (n.startswith("lib/gtk-2.0/2.10.0/engines/") and n.endswith(".dll")) or
        n.startswith("share/themes/MS-Windows/") or n.startswith("manifest/") or
        (n.startswith("share/doc/") and ("COPYING" in n.upper() or "LICENSE" in n.upper())))
    with zipfile.ZipFile(bundle_zip) as z:
        for i in z.infolist():
            n = i.filename
            if n.endswith("/") or ".." in n.split("/") or not keep(n):
                continue
            _extract(z, i, os.path.join(out, *n.split("/")))
    for zpath, name in ((glade_zip, "libglade-2.0-0.dll"), (xml_zip, "libxml2-2.dll")):
        with zipfile.ZipFile(zpath) as z:
            _extract(z, z.getinfo("bin/" + name), os.path.join(out, "bin", name))
            for i in z.infolist():
                if i.filename.startswith("manifest/"):
                    _extract(z, i, os.path.join(out, *i.filename.split("/")))
    os.makedirs(os.path.join(out, "etc", "gtk-2.0"), exist_ok=True)
    with open(os.path.join(out, "etc", "gtk-2.0", "gtkrc"), "w", newline="\n") as fh:
        fh.write(GTKRC)
    return out


def _extract(z, info, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with z.open(info) as src, open(dest, "wb") as dst:
        shutil.copyfileobj(src, dst)


def arrange_tiemu(app_dir, libs_dir, libusb_dll, out):
    """TiEmu's folder: its installer's {app} files (TIEMU_FILES, TIEMU_DIRS), TiLP's libraries
    from {cf}\\LPG Shared\\libs and the 32-bit libusb0.dll, all beside tiemu.exe (Windows looks
    there first). Nothing of the installer's drivers, wget, OLE registration or registry keys."""
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    for f in TIEMU_FILES:
        p = os.path.join(app_dir, f)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(out, f))
    for d in TIEMU_DIRS:
        if os.path.isdir(os.path.join(app_dir, d)):
            shutil.copytree(os.path.join(app_dir, d), os.path.join(out, d))
    for f in TILP_LIBS:
        shutil.copy2(os.path.join(libs_dir, f), os.path.join(out, f))
    shutil.copy2(libusb_dll, os.path.join(out, "libusb0.dll"))
    if not os.path.isfile(os.path.join(out, "tiemu.exe")):
        raise EmulatorFilesError("tiemu.exe isn't in TiEmu's installer")
    return out


def _find(root, name, want_dir_with=None):
    """The first file called name under root (case-insensitive)"""
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            if f.lower() == name.lower() and (want_dir_with is None or os.path.isfile(os.path.join(dp, want_dir_with))):
                return os.path.join(dp, f)
    return None


def pe_arch(path):
    """"x86" / "x64" (a PE file's machine), or None"""
    import struct
    with open(path, "rb") as fh:
        d = fh.read(4096)
    if d[:2] != b"MZ":
        return None
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    m = struct.unpack_from("<H", d, pe + 4)[0]
    return {0x14C: "x86", 0x8664: "x64"}.get(m)


def pe_imports(path):
    """The DLL names a PE file imports (its import directory)"""
    import struct
    with open(path, "rb") as fh:
        d = fh.read()
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    nsec = struct.unpack_from("<H", d, pe + 6)[0]
    optsz = struct.unpack_from("<H", d, pe + 20)[0]
    opt = pe + 24
    dd = opt + (112 if struct.unpack_from("<H", d, opt)[0] == 0x20B else 96)
    imp = struct.unpack_from("<I", d, dd + 8)[0]
    secs = []
    for i in range(nsec):
        s = opt + optsz + 40 * i
        vsz, va, rsz, raw = struct.unpack_from("<IIII", d, s + 8)
        secs.append((va, max(vsz, rsz), raw))

    def off(rva):
        for va, sz, raw in secs:
            if va <= rva < va + sz:
                return rva - va + raw
        raise ValueError("RVA %x" % rva)
    out, p = [], off(imp) if imp else None
    while p is not None:
        name = struct.unpack_from("<I", d, p + 12)[0]
        if not name:
            break
        o = off(name)
        out.append(d[o:d.index(b"\0", o)].decode("ascii"))
        p += 20
    return out


def missing_dlls(tiemu_dir, gtk_dir):
    """Every DLL that tiemu.exe and the DLLs beside it import, followed through, that is
    neither in TiEmu's folder, the GTK runtime's bin nor Windows' System32/SysWOW64: [(who, dll)]"""
    sysdirs = [os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), d) for d in ("SysWOW64", "System32")]
    here = [tiemu_dir, os.path.join(gtk_dir, "bin")]
    seen, todo, missing = set(), [os.path.join(tiemu_dir, "tiemu.exe")], []
    while todo:
        p = todo.pop()
        if p.lower() in seen:
            continue
        seen.add(p.lower())
        for dll in pe_imports(p):
            if dll.lower().startswith(("api-ms-", "ext-ms-")):
                continue
            found = next((os.path.join(d, dll) for d in here if os.path.isfile(os.path.join(d, dll))), None)
            if found:
                todo.append(found)
            elif not any(os.path.isfile(os.path.join(d, dll)) for d in sysdirs):
                missing.append((os.path.basename(p), dll))
    return missing


def fetch_tiemu(dest, downloads, report=None, work=None):
    """TiEmu's folder and the GTK runtime into dest\\TiEmu and dest\\gtk2: its zip (setup.exe
    inside) unpacked with innoextract (nothing is installed or run but innoextract), GNOME's GTK
    bundle, libglade and libxml2. Checks that every DLL tiemu.exe needs is there."""
    tz = _download(PINS["tiemu"], downloads, report, "TiEmu %s" % PINS["tiemu"]["version"])
    iz = _download(PINS["innoextract"], downloads, report, "innoextract (to unpack TiEmu's installer)")
    gz = _download(PINS["gtk"], downloads, report, "the GTK+ 2 runtime")
    lz = _download(PINS["libglade"], downloads, report, "libglade")
    xz = _download(PINS["libxml2"], downloads, report, "libxml2")
    work = work or tempfile.mkdtemp(prefix="calcsuite_tiemu_")
    try:
        if report:
            report("unpack", "Unpacking TiEmu (its installer isn't run)...", None, None)
        with zipfile.ZipFile(tz) as z:
            _extract(z, z.getinfo("setup.exe"), os.path.join(work, "setup.exe"))
        with zipfile.ZipFile(iz) as z:
            _extract(z, z.getinfo("innoextract.exe"), os.path.join(work, "innoextract", "innoextract.exe"))
        unpacked = os.path.join(work, "unpacked")
        r = subprocess.run([os.path.join(work, "innoextract", "innoextract.exe"), "--silent", "--extract",
                            "--output-dir", unpacked, os.path.join(work, "setup.exe")],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode:
            raise EmulatorFilesError("innoextract couldn't unpack TiEmu's installer: %s"
                                     % r.stdout.decode("utf-8", "replace")[-400:])
        exe = _find(unpacked, "tiemu.exe")
        libs = _find(unpacked, "libticables2-2.dll")
        usb = next((p for p in _walk_named(unpacked, "libusb0.dll") if pe_arch(p) == "x86"), None)
        if not (exe and libs and usb):
            raise EmulatorFilesError("TiEmu's installer didn't have tiemu.exe, TiLP's libraries and libusb0.dll")
        tdir = arrange_tiemu(os.path.dirname(exe), os.path.dirname(libs), usb, os.path.join(dest, "TiEmu"))
        gdir = arrange_gtk(gz, lz, xz, os.path.join(dest, "gtk2"))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    gone = missing_dlls(tdir, gdir)
    if gone:
        raise EmulatorFilesError("TiEmu would miss %s" % ", ".join("%s (for %s)" % (d, w) for w, d in gone))
    return tdir, gdir


def _walk_named(root, name):
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            if f.lower() == name.lower():
                yield os.path.join(dp, f)


def write_manifest(dest, parts):
    info = {"made": datetime.datetime.now().isoformat(timespec="seconds"), "parts": {}}
    for k in parts:
        p = dict(PINS[k])
        info["parts"][k] = {x: p[x] for x in ("name", "version", "licence", "sha256", "url", "source", "home")
                            if x in p}
    with open(os.path.join(dest, "emulators.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, indent=1)


def fetch_all(dest, downloads=None, report=None):
    """The release build: CEmu, TiEmu and the GTK runtime into dest (build\\emulators)"""
    downloads = downloads or os.path.join(os.path.dirname(os.path.abspath(dest)), "emulator-downloads")
    fetch_cemu(dest, downloads, report)
    fetch_tiemu(dest, downloads, report)
    write_manifest(dest, ("cemu", "tiemu", "gtk", "libglade", "libxml2"))
    return dest


def ensure(slug, report=None):
    """A source run (or a release without them): the emulator fetched into the cache when the
    user asks for it. Returns status(slug)."""
    st = status(slug)
    if st["ready"]:
        return st
    root = cache_root()
    downloads = os.path.join(root, "downloads")
    if slug == "ti84":
        fetch_cemu(root, downloads, report)
    else:
        fetch_tiemu(root, downloads, report)
    st = status(slug)
    if not st["ready"]:
        raise EmulatorFilesError("%s isn't ready after the download" % st["name"])
    return st


def main(argv):
    if len(argv) >= 2 and argv[0] == "fetch":
        dest = os.path.abspath(argv[1])
        fetch_all(dest, report=lambda s, t, d=None, n=None: None)
        total = sum(os.path.getsize(os.path.join(dp, f)) for dp, _d, fn in os.walk(dest) for f in fn)
        log("emulators in %s: %.1f MB" % (dest, total / 1e6))
        for w, d in missing_dlls(os.path.join(dest, "TiEmu"), os.path.join(dest, "gtk2")):
            log("MISSING %s for %s" % (d, w))
        return 0
    if argv and argv[0] == "status":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        for slug in ("ti84", "ti89"):
            log(json.dumps(status(slug)))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main(sys.argv[1:]))

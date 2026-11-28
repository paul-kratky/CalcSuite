# CalcSuite - PC copies (CEmu and TiEmu) guide

A PC copy is your own calculator running on your PC: its own operating system, from its own
ROM, with your programs and variables, in an emulator inside CalcSuite's window. Try things
there before you send them to the real calculator, test a program, take screenshots, or just
use it when the calculator is in your bag.

- **TI-84 Plus CE** (OS 5.4 or older): the copy runs in **CEmu**.
- **TI-89 Titanium**: the copy runs in **TiEmu**.

Both come with CalcSuite: nothing to download or install. CEmu and TiEmu are separate programs
by other people, free software under the GPL; CalcSuite starts them and shows their screen in its
tab, nothing more (see [Credits and licences](#credits-and-licences)). Run from the source tree,
CalcSuite downloads them into its folder the first time, when you press **Download** (it says
what, from where and how big first).

## Opening a PC copy (no calculator needed)

**PC copies**, in the tab strip beside **Write a program** (and on All screens when nothing is
plugged in), lists every ROM you have: **Open** starts that PC copy in its tab; the calculator
doesn't need to be there. It also has **Make a PC copy** for a calculator that's plugged in,
**Import a ROM file...** (a ROM you dumped another way: CalcSuite checks it's a TI-84 Plus CE or
TI-89 Titanium ROM and copies it into `CalcSuite files\backups\roms`) and **Show ROMs folder**.

Each calculator's tab has a **PC copy** section on its side strip: your latest ROM (date, OS,
size, its check), **Make a PC copy...**, **Open my PC copy**, **Test in PC copy...** (TI-84 Plus
CE), the emulator's version and where it is, and this guide. The Nspire's says why there's none.

## Making a PC copy

Plug the calculator in, switch it on and wait until its tab shows the screen. Then, in its side
panel: **PC copy > Make a PC copy...**. The calculator's **(PC copy)** tab
opens ("TI-84 Plus CE (PC copy)" or "TI-89 Titanium (PC copy)") and explains what will happen;
**Start the PC copy** begins.

1. **A full backup** of the calculator, as Files > Back up makes it.
2. **TI-84 Plus CE:** a Garbage Collect (it tidies the archive; nothing is deleted), then a
   small program, `ZZDUMP` (CEmu's own ROM dumper), is sent and started. The calculator shows
   "Dumping Segment A..." and so on for about a minute.
   **TI-89 Titanium:** a small program, `main\romdump` (TiLP's ROM dumper), is sent and
   started, and the ROM comes over USB (about a minute).
3. CalcSuite reads the ROM, removes what it put on the calculator, and checks that what was in
   RAM before is still there (if not, **Restore...** puts it back from the backup).

The tab shows the step it's on, **one bar for the whole job** (it only moves forward) and
**Cancel**. When it's done the bar is full and green, it says **Done: 100%** and **Your PC
copy is made**, and a moment later the emulator starts in the same tab. Leave the calculator
and the cable alone until then.

| | TI-84 Plus CE | TI-89 Titanium |
| --- | --- | --- |
| Calculator | OS 5.4 or older (5.5 and later don't run the dumper) | any AMS 3.x |
| Free memory | 66 KB of RAM, about 1.1 MB of archive | nothing special |
| Time | about 2 minutes | about 70 seconds |

The ROM is saved as `CalcSuite files\backups\roms\ti84ce-<date>.rom` (or `ti89t-...`), with a
`.json` beside it saying which calculator, OS and backup it came from. More about the dump:
[docs/PC_COPY.md](PC_COPY.md).

## The PC copy's tab

**Open my PC copy** (the PC copy section, or **PC copies**) opens the newest copy in its tab;
**Make a PC copy...** makes a new one there. The tab shows the calculator's **screen alone**,
big and sharp: the biggest whole zoom of its LCD that fits (CEmu 100, 200 or 300 %; TiEmu 2x to
8x), in the middle of the tab. Its keys are in the side panel's **Keypad** (below). The tab has,
along the top:

| Button | What it does |
| --- | --- |
| **Send files...** | Sends programs and variables (`.8xp`, `.8xv`, `.8xl`, ...) to the running copy (best from its home screen). |
| **Screenshot** | Saves the copy's screen as a PNG in `CalcSuite files\captures`. |
| **Start again from the backup** | Boots your ROM afresh with the programs and variables of the backup made with it. What you did in the copy since is replaced; your real calculator isn't touched. |
| **Open in its own window** | Gives CEmu (or TiEmu) its own normal window again; **Back into the tab** puts it back. The tab strip's **Open in its own window** does the same. |
| **Show the ROM** | Shows the ROM file in Explorer. |
| **Close CEmu** | Closes the emulator (CEmu saves where it was first). **Open again** carries on from there. |
| **CEmu's panels** | Off (the default): CEmu's screen alone. On: CEmu's whole window, its own skin and docks (Variables, Capture, Settings, State, the debugger) and its menu bar. CEmu restarts to change it and carries on where it was. |
| **Show the calculator skin** (TI-89) | Off (the default): TiEmu's screen alone. On: TiEmu's own picture of the calculator around it (a photo from 2007, scaled to fit). TiEmu restarts to change it. |

The side panel has **Keypad**, **Keys** (the emulator's PC keys, the same tables as below) and
**Guide** (this guide).

### The Keypad

CalcSuite's own drawing of the calculator's keys, in its layout and colours, with the 2nd, alpha
(and the 89's ◆) labels above them. Click a key and the emulator presses it; 2nd, alpha (◆,
⇧) stay lit until the next key, as on the calculator. Under each key, small, is the PC key that
does the same once you've clicked into the emulator (from the tables below), so the keypad
teaches the keyboard as you go. The real calculators' tabs have the same **Keypad** (the
TI-Nspire CX II's too): a click presses the key on the calculator, and the small text is
CalcSuite's own PC key for it.

- **Typing:** click into the calculator's screen, then type: the keys go to the emulator, and
  CalcSuite's own key shortcuts don't take them. A click on the Keypad gives the emulator the
  keyboard too. Switching to another tab hands the keyboard back to CalcSuite; coming back to
  CalcSuite (Alt+Tab) gives it back to the emulator if it had it.
- **Resizing:** TiEmu's screen follows the tab at once. CEmu's keeps the zoom it started with:
  the status line says when another one would fit; Close CEmu, then Open again.
- **The ✕ on the tab** closes the emulator and the tab. Closing CalcSuite closes the emulators
  it started (CEmu saves its state); emulators you started yourself are never touched.
- **CEmu's menus:** right-click the calculator's screen (File, Calculator, Capture, Docks,
  Extras). With **CEmu's panels** on, the menu bar is there too.

## CEmu

CEmu is the TI-84 Plus CE emulator by the CE-Programming team: <https://github.com/CE-Programming/CEmu>,
its guide: <https://github.com/CE-Programming/CEmu/wiki>. CalcSuite comes with version 2.0, CEmu's
own Windows build from its GitHub release, checked against a SHA-256 when the release is made.

### CEmu's keys

These are CEmu's **Keybindings** page as it is
(<https://github.com/CE-Programming/CEmu/wiki/Keybindings>): every calculator key and the PC
keys that press it. It is CEmu's **CEmu** key preset, the default (in CEmu 2.0's source the
setting `Keypad/map` defaults to `cemu`). To use another preset (Natural, TilEm, Wabbitemu,
jsTIfied, SmartPad, or your own): turn on **CEmu's panels**, then **Settings** dock > **General**
> **Key bindings**.

| Calculator | Computer 1 | Computer 2 | Computer 3 |
| --- | --- | --- | --- |
| enter | `Enter` |   |   |
| 2nd | `;` | `Tab` |   |
| alpha | `'` |   |   |
| sto→ | `>` | `X` |   |
| clear | `Esc` |   |   |
| del | `Delete` | `Insert` |   |
| math | `=` | `A` |   |
| apps | `Page Up` | `B` |   |
| prgm | `Page Down` | `C` |   |
| vars | `<` | `\|` |   |
| stat | `End` |   |   |
| mode | `Home` | `Backspace` |   |
| x,ᴛ,θ,n | `_` |   |   |
| (-) | `~` | `?` |   |
| + | `+` | `"` |   |
| – | `-` | `W` | `[` |
| × | `*` | `R` | `]` |
| ÷ | `/` | `M` |   |
| ^ | `^` | `H` |   |
| x² | `@` | `I` |   |
| x⁻¹ | `\` | `D` |   |
| ln | `` ` `` | `S` |   |
| log | `!` | `N` |   |
| sin | `$` | `E` |   |
| cos | `%` | `F` |   |
| tan | `&` | `G` |   |
| down | `Down` |   |   |
| left | `Left` |   |   |
| right | `Right` |   |   |
| up | `Up` |   |   |
| 0 | `0` | `Space` |   |
| 1 | `1` | `Y` |   |
| 2 | `2` | `Z` |   |
| 3 | `3` | `#` |   |
| 4 | `4` | `T` |   |
| 5 | `5` | `U` |   |
| 6 | `6` | `V` |   |
| 7 | `7` | `O` |   |
| 8 | `8` | `P` |   |
| 9 | `9` | `Q` |   |
| . | `.` | `:` |   |
| , | `,` | `J` |   |
| ( | `(` | `K` | `{` |
| ) | `)` | `L` | `}` |
| y= | `F1` |   |   |
| window | `F2` |   |   |
| zoom | `F3` |   |   |
| trace | `F4` |   |   |
| graph | `F5` |   |   |
| on | `F12` |   |   |

One difference from CEmu 2.0's own source (`gui/qt/keypad/keymap.cpp`): there `[` is × and `]`
is –, the other way round from the page. If one doesn't do what you expect, try the other.

The letters: as on the calculator, **alpha** then the key (the green letter above it), or the
PC keys of the second column (`A` is math, `B` apps, ... as the table shows).

### CEmu's shortcuts

From CEmu 2.0's source (`gui/qt/mainwindow.ui`, `mainwindow.cpp`):

| Keys | What it does |
| --- | --- |
| `Ctrl+Shift+O` | File > Open... (send files to the calculator) |
| `Ctrl+X` | Resend the files checked in the Variables dock |
| `Ctrl+Shift+X` | Start / stop recording an animated PNG |
| `Ctrl+Shift+C` | Copy the calculator's screen to the clipboard |
| `F11` | Full screen (application, then the screen only, then back) |
| `F10` | Debugger on / off |
| `Ctrl+Shift+Q` | Exit CEmu |

For full screen (**F11**), use **Open in its own window** first: full screen inside the tab isn't
something CalcSuite was made for.

### Sending files

CalcSuite: **Send files...** in the tab's bar, or **Start again from the backup** for the
whole backup. CEmu itself (from its **Sending Files** page,
<https://github.com/CE-Programming/CEmu/wiki/Sending-Files>):

- drag and drop a file anywhere on CEmu's window,
- drag and drop a file on the screen to send it to RAM or to the archive,
- **File > Open** (right-click the screen),
- the **Variables** dock (turn on **CEmu's panels**): send a file or resend a recent one;
  `Ctrl+X` resends every checked recent file.

### Getting files back

From the same page: in the **Variables** dock, **View Calculator Variables** lists what's on
the copy (right-click one to launch a program). Select one or several, then **Save selected**
(one file each) or **Save group** (one group file). CEmu's note: a group over 64 KB may give
errors in other programs; save them one by one if unsure. Then send them to the real
calculator with CalcSuite (Files, or the calculator tab's **Send program...**).

### Screenshots and recordings

- **Screenshot** in the tab's bar: a PNG in `CalcSuite files\captures`.
- CEmu (its **Screen Captures** page, <https://github.com/CE-Programming/CEmu/wiki/Screen-Captures>):
  **Capture > Take PNG screenshot**, **Capture > Copy screen to clipboard** (`Ctrl+Shift+C`),
  and animated PNG recordings: `Shift+Ctrl+X`, the **Capture** dock, or **File > Record
  Animated PNG** (CEmu 2.0 has it under **Capture**). The Capture dock's **Optimize** (on by
  default) shrinks a finished recording; **Frame skip** skips emulated frames to keep it small.

### Speed

CEmu runs at the real calculator's speed (100%). The **Settings** dock > **Emulation** >
**Display / Emulation Speed** sets another speed or turns **Throttle** off (as fast as the PC
can). CalcSuite doesn't change it.

### Its saved state

When CEmu closes (Close CEmu, the tab's ✕, closing CalcSuite) it saves the copy's whole state,
and **Open my PC copy** carries on from it. The first time, after a new ROM, or with **Start
again from the backup**, the ROM is booted afresh and the backup's programs and variables are
sent in. CEmu's own **Calculator > Save state / Restore state** and the **State** dock keep
more states. The tab's CEmu has its own settings and state, separate from a CEmu you start by
itself.

### The command line CalcSuite uses

From CEmu's **Command Line Arguments** page
(<https://github.com/CE-Programming/CEmu/wiki/Command-Line-Arguments>), checked against CEmu
2.0's `gui/qt/main.cpp`:

| Option | What CalcSuite uses it for |
| --- | --- |
| `--id CalcSuite` | Names the tab's CEmu ("CEmu \| CalcSuite"), so a CEmu you run yourself (id `Calculator`) is never mixed up with it, and commands reach the right one. |
| `-g <file>` | Its own settings file (and, beside it, its saved state) in CalcSuite's folder. |
| `--rom <file>` | Your ROM. |
| `--reload-rom` | Boot the ROM afresh (not the saved state). |
| `--send <file>` | A file from the backup (one `--send` per file). |
| `--id CalcSuite --send <file> --no-reset` | Send files... to the running copy without resetting it. |
| `--id CalcSuite --screenshot <png>` | Screenshot: the running copy saves its screen. |
| `-t <json> --no-test-dialog` | Test in PC copy (below): CEmu's autotester. |

The page lists more (`--lua-script`, `--ipc-only`, `--keys`, `--usb`) that came after CEmu
2.0: the CEmu CalcSuite downloads doesn't have them.

## Testing a program in the PC copy

In the **Program editor**, with a TI-84 Plus CE program: **Test in PC copy**. CalcSuite builds
the program, then a second CEmu, with your own ROM and throwaway settings (your PC copy's state
isn't touched), resets, gets the program, runs it, presses your keys and checks the screen. Its
window stays off the screen while it runs; it closes by itself.

- **Keys:** what to press after the program starts, separated by commas: `enter`, `2nd`,
  `alpha`, `clear`, `0`-`9`, `+ - * /`, `(`, `)`, `up`, `down`, `left`, `right`, `prgm`,
  `math`, `sto`, `(-)`, `.`, `,` ... and waits: `wait 500` (milliseconds). For a program that
  asks `N?`: `2, 1, enter, wait 500`.
- **Wait before the keys:** how long the program has to start (1500 ms by default).
- **Expected screen (CRC):** leave it empty the first time: the run shows the screen it ended
  on and its CRC. If it's right, **Expect this screen**: from then on the test passes when the
  screen ends exactly like that and fails when it doesn't.

The keys and the expected screen are kept beside the built program
(`CalcSuite files\programs\ti84\<name>.pctest.json`). It's CEmu's own autotester
(`tests/autotester` in CEmu's source: a JSON file names the program, the steps and the memory
to check); the key names are its own. From the command line:
`python -I tools/pc_test.py PROGRAM.8xp --keys "2, 1, enter" [--expect CRC]`.

## TiEmu

TiEmu is the TI-89 / TI-92 / Voyage 200 emulator by the TiLP team (GPL-2.0), last released in
2010 (3.03): <https://sourceforge.net/projects/gtktiemu/>. Its Windows release is an installer
only.

### What comes with CalcSuite

TiEmu's last Windows release (3.03, `tiemu-3.03-win32-nogdb.zip` from SourceForge) is only an
installer, and it wants a GTK+ 2 runtime installed for all programs (without one TiEmu doesn't
start: Windows' error 0xC0000135, "a DLL was not found"). CalcSuite ships what TiEmu needs as files
instead, used by TiEmu's process only, nothing installed:

- TiEmu's own files, taken out of that installer when the release is made (with innoextract;
  the installer is never run): `tiemu.exe`, its skins, key maps and glade files, TiLP's
  libraries (libticables2, libticalcs2, libtifiles2, libticonv), SDL and libusb0.
- GNOME's GTK+ 2.16 runtime for Windows, with GNOME's libglade 2.6.4 and libxml2 2.7.7 (TiLP's
  older libxml2 crashed inside libglade with it).

Each download is pinned (its exact URL, size and SHA-256 in `tools/emulator_files.py`). TiEmu
keeps its settings and ROM images beside its own exe, so CalcSuite runs it from a copy in
`CalcSuite files\cache\emulators\TiEmu-run\program`, with HOME pointing into the cache for TiEmu
only. A TiEmu installed on the PC isn't used.

### Opening the ROM

The first time, CalcSuite has TiEmu turn the ROM into its own image (`tiemu --import
-rom=<your ROM>`, a second), then writes TiEmu's `tiemu.ini` with that image, the view (screen
alone or skin) and the zoom, and starts it. Your programs aren't sent for you: TiEmu takes one
file at a time (right-click its screen, **Send file to TiEmu...**); the backup is in `CalcSuite
files\backups`. TiEmu's own **Save state** (right-click) keeps where you were.

### TiEmu's keys

From TiEmu's key map file `skins\ti89.map` (unchanged since 2007, the one 3.03 has:
<https://github.com/debrouxl/tiemu/blob/master/tiemu/trunk/skins/ti89.map>). The file names
Windows keys (`PCKEY_OEM_3`, ...); here they are the keys of a US keyboard. Tried in CalcSuite's
TiEmu (2026-11-28): the digits, + × ENTER and HOME.

| PC key | TI-89 key |
| --- | --- |
| A ... Z | the letter (alpha + its key; T, X, Y, Z are their own keys) |
| 0 ... 9 (and the number pad) | 0 ... 9 |
| + (number pad) | + |
| * (number pad) | × |
| / (number pad) | ÷ |
| - (number pad) | - |
| Up, Down, Left, Right | the arrows |
| F1 ... F5 | F1 ... F5 |
| F6 | CATALOG |
| Shift (left or right) | ↑ (shift) |
| Ctrl (left or right) | ◆ (diamond) |
| Alt | 2nd |
| Caps Lock | alpha |
| Enter | ENTER |
| Esc | ESC |
| Backspace | ← (backspace) |
| - (the minus key) | (-) (negate) |
| = | = |
| [ | ( |
| ] | ) |
| , | , |
| . (and the number pad's .) | . |
| / | ÷ |
| Space | space (alpha + (-)) |
| Backtick, left of 1 | MODE |
| \ | \| (with) |
| F9 | APPS |
| Tab | STO▸ |
| Delete | CLEAR |
| Scroll Lock | ON |
| Insert | EE |
| Page Up | ^ (power) |
| Home | HOME |

### TiEmu's menu

Right-click TiEmu's window (from TiEmu's source, `glade/popup-2.glade`; not checked on 3.03
itself): **Send file to TiEmu...**, **Link**, **Configuration** (save / load), **Calculator
state** (revert, load, save state images, **Exit and save state**), **Enter debugger**,
**Reset calc**, **Set ROM**, **Emulator options** (actual speed, LCD update), the view (normal,
large, full screen), **Skin**, **Screenshot** (now, options, copy to clipboard), key press
recording, its manual and **Exit without saving state**. Its config file's `keys_file=` setting
names the key map (TiEmu's manual page).

## Where everything is kept

Everything stays in CalcSuite's own folder (`CalcSuite files` beside CalcSuite.exe; run from
the source: `Documents\CalcSuite` and `%LOCALAPPDATA%\CalcSuite`):

| What | Where |
| --- | --- |
| Your ROMs | `CalcSuite files\backups\roms\` |
| The backups sent into the copy | `CalcSuite files\backups\` |
| CEmu, TiEmu and TiEmu's GTK runtime (as they come) | `_internal\emulators\` beside CalcSuite.exe (from the source: `%LOCALAPPDATA%\CalcSuite\emulators\` once downloaded) |
| The tab's CEmu settings and saved state | `CalcSuite files\cache\emulators\CEmu\calcsuite\` |
| Test in PC copy's files (the last run) | `CalcSuite files\cache\emulators\CEmu\calcsuite-test\run\` |
| TiEmu's copy it runs from, its settings, ROM images and states | `CalcSuite files\cache\emulators\TiEmu-run\` |
| Screenshots | `CalcSuite files\captures\` |

Two things outside it, by the emulators themselves: CEmu keeps a tiny id file per running copy
in `%LOCALAPPDATA%\cemu-dev\CEmu\id\` (how `--id` commands find it; Qt picks that folder and
CEmu 2.0 has no option to move it).

## Common problems

- **The tab says CEmu didn't start, or stays on "starting":** see
  `CalcSuite files\logs\errors.log`; **Try again**. A CEmu you started yourself doesn't get in
  the way (it has another id).
- **Keys do nothing:** click into the calculator's screen first (the keyboard goes to whatever
  you clicked last), or use the Keypad. CEmu's keys are the table above, not CalcSuite's keys for
  the real calculator.
- **CEmu's own windows (Variables, Settings, ...) on the desktop:** CalcSuite hides them (they
  came back when Qt refused CEmu's saved window geometry on a screen of another width: fixed).
  With **CEmu's panels** on they're CEmu's own docks again.
- **The copy says "RAM Cleared" and has no programs:** that's a fresh boot without a backup's
  files; **Start again from the backup** sends them.
- **Make a PC copy stops with "OS 5.5":** the TI-84 Plus CE's OS 5.5 and newer don't run the
  dumper.
- **A test never finishes:** the program waits for a key: add it to the keys (`enter`), or a
  longer wait. The run stops after about a minute and says so.
- **Windows' scaling above 100%:** the tab's CEmu runs in Windows' compatibility scaling then,
  so its size matches CalcSuite's window (it may look a little soft).

## Credits and licences

- **CEmu** (GPL-3.0, CE-Programming): <https://github.com/CE-Programming/CEmu>. A separate
  program: CalcSuite ships its official release, starts it with its command line and shows its
  window; none of its code is in CalcSuite. CalcSuite also sends CEmu's ROM dumper to your
  calculator (`tools/rom_dumpers/`, with its licence and source).
- **TiEmu** (GPL-2.0-or-later, the TiLP project): <https://sourceforge.net/projects/gtktiemu/>,
  with TiLP's libraries (GPL-2.0-or-later), SDL 1.2 and libusb-win32 (LGPL), from TiEmu's own
  Windows release, and GNOME's GTK+ 2.16 runtime (LGPL and others) that it uses. Separate
  programs and DLLs CalcSuite starts; their licences are in the release's `Licences` folder and
  `_internal\emulators`, and where their source is in [LICENSING.md](../LICENSING.md). The TI-89
  ROM dumper is TiLP's (`tools/rom_dumpers/`).
- **The Keypad** is CalcSuite's own drawing (MIT): no logo, wordmark or artwork of TI's.
- The key tables quote CEmu's wiki and TiEmu's key map file; the links are with them.
- The ROM is Texas Instruments' software from your own calculator: it stays on your PC and is
  never uploaded or shared by CalcSuite.

# Licensing

CalcSuite is MIT-licensed ([LICENSE](LICENSE)): everything in this repository, except the parts
below, which keep their own licences.

| Part | Licence | Why |
| --- | --- | --- |
| `tools/nspire_cli/` and `nspire-cli.exe` | GPL-3.0-or-later | It links libnspire ([tools/nspire_cli/COPYING](tools/nspire_cli/COPYING)) |
| `tools/ti84_cli/` and `ti84-cli.exe` / `ti89-cli.exe` | GPL-3.0-or-later | It follows TILP's link protocol code |
| `tools/driver_helper/` and `calcsuite-driver.exe` | LGPL-3.0-or-later | It links libwdi statically |
| `tools/tns_writer.py` | MPL-1.1 | A port of Luna's .tns writer |
| `tools/third_party_py/tivars` | MIT | TI-Toolkit's tivars |
| `tools/rom_dumpers/` | GPL (see its README) | CEmu's and TILP's ROM dumpers, sent to the calculator as files |
| `third_party/` | each project's own ([third_party/README.md](third_party/README.md)) | Luna MPL-1.1, libnspire GPL-3.0-or-later, libwdi LGPL-3.0-or-later, libusb LGPL-2.1-or-later |
| The release's `_internal\emulators\CEmu` | GPL-3.0 | CEmu 2.0, the official Windows build: a separate program CalcSuite starts |
| The release's `_internal\emulators\TiEmu` | GPL-2.0-or-later (TiEmu, TiLP's libraries), LGPL (SDL 1.2, libusb-win32) | TiEmu 3.03 from its official Windows release, a separate program |
| The release's `_internal\emulators\gtk2` | LGPL-2.0-or-later and others (`gtk2\share\doc`) | The GTK+ 2.16 runtime TiEmu uses: GNOME's own Windows builds |

The link tools and the driver helper run as their own programs; CalcSuite's MIT code talks to
them over their command line. Every part's source is in this repository; the release zip's
`Licences` folder carries the texts.

The PC copies' emulators come with the release as their makers' own unchanged builds, fetched by
the release workflow and pinned by SHA-256 (`tools/emulator_files.py`, which lists each file's
URL). They are separate programs: CalcSuite starts them and shows their window, nothing of them is
imported into or linked with CalcSuite's code. Their source, the exact versions shipped:

- CEmu 2.0: <https://github.com/CE-Programming/CEmu/archive/refs/tags/v2.0.tar.gz>
- TiEmu 3.03: <https://sourceforge.net/projects/gtktiemu/files/tiemu-linux/TIEmu%203.03/tiemu-3.03-nogdb.tar.gz/download>;
  TiLP's libraries of 2009 (libticables2 1.3.0, libticalcs2 1.1.4, libtifiles2 1.1.1, libticonv):
  <https://sourceforge.net/projects/tilp/files/> and <https://github.com/debrouxl/tilibs>
- GTK+ 2.16.6 and its libraries, libglade 2.6.4, libxml2 2.7.7: <https://download.gnome.org/sources/>
  (GNOME's Windows builds: <https://download.gnome.org/binaries/win32/>)

The release's `Licences\README.txt` says the same.

Programs from **Get programs** keep their authors' licences: CalcSuite links to them and
downloads them only when you ask.

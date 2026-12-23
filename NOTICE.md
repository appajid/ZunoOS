# Copyright and licences

ZunoOS
Copyright (C) 2026 The ZunoOS authors (project owner: [appajid](https://github.com/appajid))

ZunoOS's own source code, scripts, configuration and documentation in this
repository are free software: you can redistribute them and/or modify them
under the terms of the GNU General Public License as published by the Free
Software Foundation, either version 3 of the License, or (at your option) any
later version. The full text is in [LICENSE](LICENSE).

This program is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
PARTICULAR PURPOSE. See the GNU General Public License for more details.

SPDX-License-Identifier: GPL-3.0-or-later

## Not covered by the GPL

- **The ZunoOS name and logo** (`assets/branding/`). The licence lets anyone use
  and change the code; it does not let a changed or unofficial version call
  itself ZunoOS or use the logo in a way that suggests it comes from or is
  endorsed by the ZunoOS project. Please rename your version.
- **Wallpapers** (`assets/wallpapers/`): the three ZunoOS wallpapers supplied by
  the project owner, and the night wallpapers drawn by
  `assets/wallpapers/make_night.py`; see `assets/wallpapers/library-sources.json`. They are not
  under the GPL and may be used only with ZunoOS.
- **Fonts** (`assets/fonts/`): the Noto fonts are under the SIL Open Font
  License 1.1; see `assets/fonts/indic-v1/COPYRIGHT`.

## Software inside ZunoOS images

A ZunoOS image is built from Debian 13 packages (the Linux kernel, systemd,
labwc, Qt, Wine/Hangover, Waydroid, CUPS and others), each under its own
licence. An image lists every package and version in `packages.tsv`, and each
package's terms are installed in `/usr/share/doc/<package>/copyright`. Apps
installed later from Flathub, F-Droid or winget come with their own licences.

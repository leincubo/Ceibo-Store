# Ceibo Store

A graphical app store for Linux that brings together your distro's repositories, Flatpak, and other sources in a single search.

It doesn't have its own repositories. Instead, it runs the package managers already available on your system and displays their progress.

## Try and Install

```sh
./ceibo-store     # Launch without installing (the portable version includes everything; otherwise, PySide6 and pyte are required)
./install.sh      # Install for your user, without root privileges
./uninstall.sh    # Remove it from the application menu; tells you which folder to delete
```

Requires Python 3.10 or later. If Qt is missing, `install.sh` downloads it.

`tools/package.py` builds standalone versions for other PCs in `dist/`, including Python and Qt: a folder with its corresponding `.tar.gz` archive and an AppImage. Previous versions are preserved.

The AppImage can be launched by double-clicking it after granting execution permission. If your system doesn't have FUSE:

```sh
./CeiboStore-VERSION-x86_64.AppImage --appimage-extract-and-run
```

## Appearance

Two styles (Classic and Compact) and four modes: Light, Dark, OLED (pure black), and Catppuccin. Selecting Catppuccin displays its variants (Latte, Frappé, Macchiato, Mocha) and their 14 colors.

Colors are defined in `qml/Theme.qml` and `qml/Palettes.js`.

## Language

Available languages: Spanish, English, Portuguese, French, German, Italian, Polish, Swedish, Norwegian, Finnish, Russian, Japanese, Simplified Chinese, Korean, Hindi, and Arabic (right-to-left).

Language codes: `es en pt fr de it pl sv nb fi ru ja zh ko hi ar` (also accepts formats such as `es_AR.UTF-8`).

Settings defaults to "System Language", which is determined as follows:

1. **Distribution:** The `CEIBO_LANG` environment variable or, if not set, the `/etc/ceibo-store/language` file.
2. **Desktop environment:** KDE Plasma or GNOME.
3. **If neither is detected:** The user is asked to select a language from a list on first launch.

If the user manually selects a language, that choice takes priority and system language changes are ignored.

### For Distribution Maintainers

```sh
echo es | sudo tee /etc/ceibo-store/language     # Recommended: takes effect in about 3 seconds while the app is running
CEIBO_LANG=es                                    # In /etc/environment: takes effect after the next login
```

Use only one of these methods. If both are configured, the environment variable takes priority.

To return to KDE/GNOME detection, remove the language file.

### Adding a Language

Create `ceibo/i18n/CODE.json` with the same keys as the other language files, add it to `LANGUAGES` in `ceibo/core/i18n.py`, and add its flag in `tools/flags.py`.

`tests/test_i18n.py` checks whether any translations are missing.

## Sources

| Type | Package Managers / Sources | Default Status |
|---|---|---|
| Your distribution | pacman, apt, dnf, zypper, xbps, eopkg, emerge, apk | Your distro's manager is enabled |
| Universal | Flatpak | Enabled |
| Universal | Snap | Disabled |
| Community | AUR, Copr, RPM Fusion | Disabled, with a brief notice |
| Other distributions | Bedrock Linux strata | Disabled, with a notice |

If a package manager or tool is missing, it is installed only when the user selects something that requires it, never beforehand.

## Ceibo Store Updates

Available through Settings.

The app checks GitHub releases once a day. The user decides when to update.

The new version is downloaded separately, its SHA-256 checksum is verified, and it is tested before activation. If anything goes wrong, the current version remains in use.

- The version installed through `install.sh` updates automatically. The AppImage and standalone folders only notify the user about available updates.
- Settings allows users to roll back to the previous version. If a version fails to launch, run `ceibo-store --previous`.
- When installed under `/usr` or `/opt` (as a distribution package), the updater is disabled.
- Before version 1.0, the highest-numbered pre-release is offered. Once version 1.0 is released, all updates switch to stable releases.

### Publishing a Release

1. Update the version number in `ceibo/__init__.py` and run `.venv/bin/python tools/package.py`.
2. Create a GitHub release and upload the three files from `dist/` **without renaming them**. The version number is extracted from their filenames.

   - `CeiboStore-VERSION-x86_64.tar.gz`: Full package.
   - `CeiboStore-VERSION-update-ID.tar.gz`: Smaller update package for users who already have the same Python and Qt versions.
   - `CeiboStore-VERSION-x86_64.AppImage`

To test the update process without publishing anything:

```sh
.venv/bin/python tools/update_demo.py
```

## Installation Locations

- **Ceibo Store:** `~/.local/share/ceibo-store/versions/VERSION`, with Python and Qt included in `runtime/`.
- **AppImage:** `~/Applications`
- **Compressed and compiled applications:** `~/.local/opt/ceibo/NAME`, with symlinks in `~/.local/bin`.
- **Application launchers:** `~/.local/share/applications/ceibo-*.desktop`
- **Uninstallation registry:** `~/.local/share/ceibo-store/registry.json`

## Code Structure

- `ceibo/backends/`: One class per package manager; each one only returns commands.
- `ceibo/installers/`: AppImages, files, source code, and web-based installers.
- `ceibo/core/`: Catalog, terminal-based job queue, and settings.
- `qml/`: User interface. `Theme.qml` defines the two styles.

To add a package manager, create a class in `backends/native.py` and register it in `NATIVE`.

## Logo

`data/ceibo-store.png` is a temporary placeholder: an image found on the Internet, used until version 1.0.

## Tests

None of these tests modify the host system. They use a fake HOME directory and isolated distributions inside `.sandbox/`.

```sh
.venv/bin/python tests/test_jobs.py          # Also: test_installers.py, test_catalog.py, test_filters.py, test_i18n.py, test_ceibos.py, and test_update.py
.venv/bin/python tests/e2e.py local           # Also: flatpak, origins, ui, language, filters, categories, looks, system, sizes, huge, and stress
python3 tools/sandbox.py get debian
python3 tools/sandbox.py run debian -- python3 /ceibo/tools/check_backend.py
```

## License

Ceibo Store is free software licensed under the GNU General Public License v3 (GPL-3.0), available in `LICENSE`.

The license does not cover the temporary placeholder logo or third-party components, which remain under their respective licenses (`tools/licencias/LEEME.txt`).

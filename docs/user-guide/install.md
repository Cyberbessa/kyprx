# Installing, updating and removing KyprX

KyprX is built on four programs, and needs every one of them: Klassy (the window decoration),
Better Blur DX (the blur), Geometry Change (the window animation) and Smart Video Wallpaper Reborn
(video wallpapers). The packages install them with KyprX; the installer checks for them. The
tiling is KyprX's own. KyprX runs on KDE Plasma 6 in a Wayland session; everything it needs is
under [Requirements](#requirements).

Installing a package changes nothing on your desktop. KyprX switches itself on the first time you
open it, from the application menu, or while `./install.sh` runs. That first start puts on KyprX's
settings -- its tiling, focus following the mouse, the blur and the window animation, and Klassy's
window frames in your own colours, with the outline round the active window in your accent
colour. Your global theme, colours, panel and accent colour stay as they are.

The first time the settings window opens, it asks whether to put KyprX's look on as well, and
lists exactly what that would change. **Keep my look** is the default, and closing the question
counts as that. **Put KyprX's look on** keeps a copy of the desk first. Either way, the Colours
box on the [Appearance](appearance.md#kyprxs-look-the-first-time) tab changes it later. An update
never asks.

## Fedora

1. Enable KyprX's repository in COPR, Fedora's service for community packages. Answer yes when it
   offers to enable the two repositories KyprX depends on, for Klassy and Better Blur DX:

   ```sh
   sudo dnf copr enable cyberbessa/kyprx
   ```

2. Install KyprX:

   ```sh
   sudo dnf install kyprx
   ```

3. Open **KyprX** from the application menu.

KyprX installs on Fedora 44 and 45. Fedora 43 is past its end of life, and Better Blur DX's
repository does not build for it, so a new install there stops for want of it.

## Fedora systems that update as a whole

Kinoite and the systems built on it layer a package onto the system, which takes effect after a
restart:

```sh
sudo curl -Lo /etc/yum.repos.d/kyprx.repo \
  https://copr.fedorainfracloud.org/coprs/cyberbessa/kyprx/repo/fedora-$(rpm -E %fedora)/cyberbessa-kyprx-fedora-$(rpm -E %fedora).repo
rpm-ostree install kyprx
systemctl reboot
```

The repository file carries the two repositories KyprX depends on as well. If `rpm-ostree` still
says that `klassy` or `kwin-effects-better-blur-dx` cannot be found, add their repositories the
same way; the [packaging notes](../../packaging/README.md#the-repositories-kyprx-depends-on) list
them.

`rpm-ostree` stops the whole system update when a repository in that file has nothing for the
Fedora release the system is moving to. When the error names one of KyprX's three, save the file
again, as
[The system update stops at a repository that answers 404](../troubleshooting.md#the-system-update-stops-at-a-repository-that-answers-404)
says.

## Arch, and systems built on it

The four programs are in the AUR, and KyprX is on its way there. Until it is, each release on
GitHub carries KyprX's PKGBUILD, and `paru` builds it and installs the four with it. This one
line builds the package in a temporary folder and deletes that folder at the end; paru keeps its
own copies of what it builds in `~/.cache/paru/clone/`, as it does for every AUR package:

```sh
bash -c 'build=$(mktemp -d) && cd "$build" && curl -fL -o PKGBUILD https://github.com/cyberbessa/kyprx/releases/latest/download/PKGBUILD && paru -Ui; rm -rf "${build:?}"'
```

Paste it as it is into fish, the shell CachyOS starts with, or into bash or zsh: the three read it
alike, and it runs in bash whichever one it is pasted into.

With another AUR helper, such as `yay`: install the four with it first -- `klassy`,
`kwin-effects-better-blur-dx`, `kwin-effects-geometry-change` and
`plasma6-wallpapers-smart-video-wallpaper-reborn` -- then run the same line with `makepkg -si` in
place of `paru -Ui`. Klassy and Better Blur DX are built on your computer, which takes a few
minutes.

## Any other system

1. Install the four programs first; each one's page says how.
2. Install the rest of what KyprX needs, listed under [Requirements](#requirements) with each
   package's name on Fedora and Arch.
3. Download a release and unpack it where it will stay.
4. Inside your Plasma session, run:

   ```sh
   ./install.sh --dry-run    # check the requirements and show every step, changing nothing
   ./install.sh              # install, for your user only
   ```

Keep the folder where it is: the installed files point into it. The installer puts `kyprx` and
`kyprd` in `~/.local/bin`, which a terminal needs on its `PATH` to start them by name.

## Requirements

`install.sh` never installs anything you are missing. It checks for what KyprX needs, and if
something is missing it stops and names it, with the command that installs it on your system.

| What | How the installer looks for it | What needs it | Where it comes from |
|---|---|---|---|
| PySide6, dbus-python and PyGObject for Python 3 | `python3` imports all three | the settings window, the overlays and the background service | your distribution: `python3-pyside6`, `python3-dbus` and `python3-gobject` on Fedora; `pyside6`, `python-dbus` and `python-gobject` on Arch |
| `kwriteconfig6` | the command exists | switching KyprX's compositor script on, and the colour settings | KDE Frameworks (`kf6-kconfig` on Fedora, `kconfig` on Arch) |
| `kreadconfig6` | the command exists | the installer: which Plasma style the desktop is using before it removes the one called `kyprx-panel` | KDE Frameworks, the same package as `kwriteconfig6` |
| `plasma-apply-colorscheme` | the command exists | the colour presets on the Appearance tab | Plasma's `plasma-workspace` |
| `plasma-apply-lookandfeel` | the command exists | the light and dark global themes | Plasma's `plasma-workspace` |
| `plasma-apply-desktoptheme` | the command exists | the panel's style | Plasma's `plasma-workspace` |
| Klassy, 6.7.4 or later | its decoration plugin's file, in a folder Qt looks for plugins in; its age by the settings it installs | the window decoration: hidden title bars, outlines, the frame | [paulmcauley/klassy](https://github.com/paulmcauley/klassy) |
| Better Blur DX | the compositor lists it among the effects it can load | blur behind windows | [xarblu/kwin-effects-better-blur-dx](https://github.com/xarblu/kwin-effects-better-blur-dx) |
| Geometry Change | its `metadata.json`, in a data folder | the animation when a window moves or resizes | [peterfajdiga/kwin4_effect_geometry_change](https://github.com/peterfajdiga/kwin4_effect_geometry_change) |
| Smart Video Wallpaper Reborn, 2.15.0 or later | its `metadata.json`, in a data folder | video wallpapers | [luisbocanegra/plasma-smart-video-wallpaper-reborn](https://github.com/luisbocanegra/plasma-smart-video-wallpaper-reborn) |

Klassy, Better Blur DX, Geometry Change and Smart Video Wallpaper Reborn are checked by
`daemon/requirements.py`, which is also what **About KyprX…**, on the Settings tab, shows while
KyprX runs, and what the tab's [What KyprX needs](settings.md#what-kyprx-needs) says when one of
them is not right. It finds each program by its own files, so it works on any distribution, and it
asks the running compositor too: a compiled plugin the compositor lists and is not running -- the
state after a Plasma update, until the plugin is built again for it and the session started again
-- fails the check as well, and for Better Blur DX it says which KWin the plugin was built for.
The tiling needs no program of its own: it is KyprX's, in the compositor script the installer puts
in place.

**Not checked by the installer.** KyprX needs these as well, but the installer does not look for
them.

| What | What needs it | Where it comes from | Tested with |
|---|---|---|---|
| KDE Plasma 6, in a Wayland session, with systemd's user service manager | all of KyprX. The background service runs as a systemd user service | [kde.org/plasma-desktop](https://kde.org/plasma-desktop/) | |
| `busctl` | the installer, to make the compositor load KyprX's script and its keys | systemd | |
| ffmpeg (optional) | thumbnails of video wallpapers in the picker, and taking a colour from a video wallpaper. Without it, both are missing and everything else works | your distribution | ffmpeg 9.0.3 |

The Python libraries were tested with PySide6 6.12.1, python-dbus 1.5.1 and PyGObject 3.58.1,
read from the installed packages with `rpm -q`.

## Updating

Updating never starts by removing anything: the new version goes in over the old one. To find out
whether there is one, press **Look for a new version** on the
[Settings](settings.md#look-for-a-new-version) tab: KyprX never looks by itself.

How a new version arrives:

- **Fedora**: `sudo dnf upgrade --refresh kyprx`. If it finds nothing, try again later: the
  package is built a few minutes after the release.
- **A Fedora system that updates as a whole**: `rpm-ostree upgrade`, then restart the computer.
- **Arch**: the same [line as the install](#arch-and-systems-built-on-it), which builds the new
  release's package over the installed one; `makepkg -si` in place of `paru -Ui` if that is how
  KyprX was installed.
- **`install.sh`**: `./install.sh --update`, or **Update now** in the dialog that
  [Look for a new version](settings.md#look-for-a-new-version) opens. On a clone of the
  repository it brings in what the branch it follows has; on a folder unpacked from a release it
  unpacks the newest release beside the old folder, which stays until you delete it. `--dry-run`
  on either shows what would be done.

KyprX needs Klassy 6.7.4 or later. Fedora's package brings it. On Arch, and with `install.sh`, update
Klassy first and KyprX after it. Log out and back in once Klassy is updated: the window manager loads
it as the session starts.

Your setup is kept, your look included: an update never asks about KyprX's look, and changes none
of it. When a new version keeps its own files in a new shape, it first copies the files it will
rewrite into `~/.config/kyprx/snapshots/`, and the log says where.

The new version takes over as each part of KyprX starts again. Updated while KyprX is running,
the window shows a band with a button that restarts the background service
([KyprX was updated while it ran](README.md#kyprx-was-updated-while-it-ran)); logging out and back
in does the same. If the Tiling tab then says KyprX's part of the compositor is from before the
update, log out and back in: the compositor keeps the part it has loaded for the rest of the
session.

**After a Plasma update.** Klassy and Better Blur DX are compiled for one version of KDE's window
manager. Until each is built again for the new one, the title bars or the blur stop working, and
KyprX says so on the Settings tab under [What KyprX needs](settings.md#what-kyprx-needs). On
Fedora their repositories publish the new build: update again. On Arch build it again with
`paru -S --rebuild aur/` and the package's name (`yay -S --rebuild aur/` with yay): a plain
`paru -S` or `yay -S` installs the helper's earlier build again rather than making a new one. For
the blur, KyprX's package also says so at the end of the update that brings the new KWin. Either
way, log out and back in afterwards, because the window manager loads them as the session starts
([The blur or the title bars stopped after an
update](../troubleshooting.md#the-blur-or-the-title-bars-stopped-after-an-update)).

## Removing

Removing KyprX starts in KyprX: **Remove KyprX from this computer…**, at the bottom of the
[Settings](settings.md#remove-kyprx-from-this-computer) tab. A package manager removes the files a
package installed and never touches your settings, so KyprX does that part first. It asks two
questions, and chooses neither answer for you:

- whether KDE goes back as KDE has it, or your desktop stays looking as it does now;
- whether your KyprX folder, `~/.config/kyprx/`, with your setup and the copies of the desk, is
  kept. A folder that is a git repository is never removed by KyprX.

It then takes back what only KyprX used and gives you the command that removes its files:

| Installed with | The command |
|---|---|
| Fedora | `sudo dnf remove kyprx` |
| A Fedora system that updates as a whole | `rpm-ostree uninstall kyprx`, then restart |
| Arch | `sudo pacman -Rs kyprx` |
| `install.sh` | `./install.sh --uninstall`, from the folder you installed from |

Run before the button, `./install.sh --uninstall` removes nothing: it says the button comes first.
`./install.sh --uninstall --dry-run` shows what it would remove.
`--force` removes the files anyway, and leaves everything the button would have taken back.

Three things stay, whatever you answer:

- the desktops KyprX made for windows, as ordinary desktops;
- the keys KyprX took from other actions -- Meta+R from Spectacle's **Start/Stop Region
  Recording**, Meta+T from KWin's **Toggle Tiles Editor** -- which are left without one. System
  Settings, under **Shortcuts**, gives each its key back;
- with your desktop left as it is, the look and the window behaviour KyprX gave it, focus that
  follows the mouse among it. KyprX's panel style and colour presets go with its files, and
  nothing is put in their place.

The four programs are not removed by KyprX: they are programs of their own. The package manager
removes the ones it installed only for KyprX, and asks first; the ones you installed yourself
stay.

### Arch, installed from the release's PKGBUILD

pacman leaves a program installed by a command of your own, and KyprX's own command names only
KyprX. Installed with `paru`, the four came in as KyprX's own needs, and `sudo pacman -Rs kyprx`
takes the ones nothing else needs. Installed with `yay` and `makepkg -si`, all four came in by a
command of yours, so name them:

```sh
sudo pacman -Rs kyprx klassy kwin-effects-better-blur-dx \
  kwin-effects-geometry-change plasma6-wallpapers-smart-video-wallpaper-reborn
```

pacman lists everything it will remove and asks before removing any of it: read the list. It
takes what you named and whatever was installed only for it, and never a package something else
still needs, so Plasma itself stays.

Two things are left to you:

- the copies of what the AUR helper built, in `~/.cache/paru/clone/` or `~/.cache/yay/` --
  `paru -Sc` or `yay -Sc` offers to clear them;
- tools installed only to build the four, such as `extra-cmake-modules`. `pacman -Qdt` lists every
  package nothing needs, the whole system's and not only KyprX's -- read it before removing any
  of them.

A PKGBUILD built some other way leaves its build files in the folder it was built in: the
PKGBUILD, the downloaded code (`kyprx-<version>.tar.gz`), the built package
(`kyprx-<version>-1-any.pkg.tar.zst`) and the files the build tools add there, such as
a hidden `.SRCINFO` or the `src` and `pkg` folders. KyprX needs none of them once installed:
delete them, or the whole folder if it was made for them alone.

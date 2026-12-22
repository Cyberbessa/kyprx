**[kyprx](../README.md) › Packaging**

# Packaging

How KyprX is packaged for Fedora (COPR) and for Arch (the AUR), what has to be set up once on each
service, and what a release is.

| | |
|---|---|
| **Layout both recipes install** | `packaging/stage.sh`; where each file lands: MAP |
| **Fedora** | the COPR project `cyberbessa/kyprx`; KyprX's own RPM is `packaging/fedora/kyprx.spec`, made into a source package by `.copr/Makefile` |
| **Built in KyprX's COPR too** | `packaging/fedora/kwin-effects-geometry-change.spec`: Geometry Change, which no Fedora repository carries; `packaging/fedora/plasma-smart-video-wallpaper-reborn.spec`: the video plugin at the `Version` [its spec](fedora/plasma-smart-video-wallpaper-reborn.spec) names, newer than Fedora's own package, under Fedora's name so a newer one supersedes it |
| **Arch** | KyprX's AUR package, `packaging/arch/PKGBUILD`, with the pacman hook it installs and the script the hook runs, `packaging/arch/kyprx-blur.hook` and `packaging/arch/kyprx-blur-check`: after KWin or Better Blur DX is installed or updated, it says when the blur is built for another KWin, with the command that builds it again |
| **Public repository's front page** | `packaging/public/README.md`, with the badges and the Ko-fi button; `packaging/public/.github/FUNDING.yml`, the *Sponsor* button |
| **Screenshots** | `packaging/public/screenshots/`, referenced from the public README as `screenshots/<name>`: the settings window's tabs as PNGs (`tab-<tab>.png`), and screen recordings as animated AVIF -- the wallpaper picker, a wallpaper's colour taken by the desktop, transparency and the cheatsheet |

Klassy, Better Blur DX, Geometry Change and the video plugin, the projects KyprX is built on, are
required by both packages. KyprX tiles the windows itself, so no tiling script is among them.
Klassy has to be 6.7.4 or newer, which gave new names to settings KyprX writes. The Fedora package
says so; the Arch one names Klassy without a number, because the AUR's `klassy-git` and
`klassy-bin` provide `klassy` with no version, which satisfies no numbered dependency, and there
KyprX's **What KyprX needs** box says when the one installed is too old.
Klassy and Better Blur DX are compiled against one version of KWin, and KyprX never builds them.
On Fedora the repositories that carry them rebuild them for each Plasma release, which is work
that has to follow Plasma's calendar. On Arch the AUR helper on each computer builds them, and
nothing tells it to build them again after a Plasma update: KyprX's **What KyprX needs** box says
when that is due, with the command
([troubleshooting](../docs/troubleshooting.md#the-blur-or-the-title-bars-stopped-after-an-update)),
and for the blur the AUR package's pacman hook says so as the update that brings the new KWin ends.

## The repositories KyprX depends on

On Fedora, KyprX's COPR names these as its runtime dependencies, so `dnf copr enable` offers to
enable them too. On a system that updates as a whole, whose repositories are added by hand, the
same ones are added the same way.

| Project | Repository | Where it comes from |
|---|---|---|
| Klassy | `copr://errornointernet/klassy` | a COPR that builds each Klassy release from its author's code, for Fedora 43, 44, 45 and Rawhide, on `x86_64` and `aarch64`, named in place of its author's own repository on the openSUSE build service (KNOWN-ISSUES) |
| Better Blur DX | `copr://infinality/kwin-effects-better-blur-dx` | a COPR that rebuilds it for each Plasma release |
| Geometry Change, the video plugin | KyprX's own COPR | their specs here |

## Once: the COPR project

The project is `cyberbessa/kyprx`, and it is set up like this; `copr-cli`, with the API token from
copr.fedorainfracloud.org/api saved as `~/.config/copr`, does every step from a terminal.

1. A Fedora account, and in COPR a project named `kyprx`, with the chroots of the Fedora releases
   where both Klassy and Better Blur DX are built, each for `x86_64` and `aarch64`: a chroot where
   either is missing offers a KyprX nobody can install. The project builds for `fedora-44` and
   `fedora-45`; its `fedora-43` chroot, past that release's end of life, is left for COPR to
   retire ([A Fedora release past its end of life](#a-fedora-release-past-its-end-of-life)).
   Measured when Fedora 45 was added, Fedora 44 and 45 have both: Better Blur
   DX's COPR builds for Fedora 44 and 45 and not for 43, and Klassy's for 43, 44, 45 and
   Rawhide (KNOWN-ISSUES). *AppStream metadata* is on, so
   software centres find KyprX. *Follow Fedora branching* is ticked and added nothing for Fedora
   45: COPR makes a new release's chroots out of a project's Rawhide ones, and this project has
   none, because Better Blur DX's COPR has none. Each release is added by hand
   ([A new Fedora release](#a-new-fedora-release)).
2. In the project's settings, *Runtime dependencies*: the Klassy and Better Blur DX lines of the
   table above. Measured: the repository file COPR serves carries both as sections of their own,
   enabled, and `dnf copr enable` enables them together with KyprX's.
3. One package per spec, each with the source type *SCM*: the clone URL
   `https://github.com/Cyberbessa/kyprx` -- spelled the way GitHub spells the account, capital C
   included -- the spec file `packaging/fedora/<package>.spec`, and the SRPM build method *make
   srpm*, which runs `.copr/Makefile`.
4. For `kyprx`, *Auto-rebuild* on, with the GitHub webhook COPR's *Integrations* page gives,
   registered on the public repository for its *push* and *create* events. What COPR does with them
   was read in its code (`webhooks_general.py`, `packages_logic.py`) and then seen: it rebuilds a
   package when a push brings a commit, and only when the package's clone URL is the one in the
   push **letter for letter** -- with `cyberbessa` in lower case the push was accepted and nothing
   was built. A tag alone rebuilds nothing, because COPR takes a tag as `kyprx-0.1.0`, not `v0.1.0`;
   each release reaches the public repository as a commit, so the push is what builds it.
   `copr-cli new-webhook-secret kyprx` makes a new secret -- it asks for a yes first, and prints
   `Generated new token:` -- and the webhook on GitHub has to be given it. The other packages are
   rebuilt by hand, when their spec changes.

## A new Fedora release

A new Fedora release is added to KyprX's COPR by hand, once Klassy's and Better Blur DX's
repositories both build for it, and before the systems that update as a whole move to it:
`rpm-ostree` stops their whole update at a repository that answers 404 for the release
(KNOWN-ISSUES). Below, `N` is the release.

1. Both repositories answer for it on both architectures, every line starting with `200`:

   ```sh
   for r in infinality/kwin-effects-better-blur-dx errornointernet/klassy; do
     for a in x86_64 aarch64; do
       curl -sL -o /dev/null -w "%{http_code} $r $a\n" \
         "https://download.copr.fedorainfracloud.org/results/$r/fedora-N-$a/repodata/repomd.xml"
     done
   done
   ```

2. Every spec here builds in a `fedora:N` container the way COPR builds them: `make srpm` with
   `.copr/Makefile`, then `dnf builddep` and `rpmbuild --rebuild` of the source package. A spec
   that stops there is fixed here, with its `Release` raised, and reaches COPR only with a release
   of KyprX, since COPR builds from the public repository. Measured when Fedora 45 was added: its
   Plasma asks for KConfig at build time, which the video plugin's spec had not named.
3. In the project's settings, `fedora-N-x86_64` and `fedora-N-aarch64` ticked beside the chroots
   already there. With `copr-cli modify`, every chroot the project keeps is named, not only the
   two new ones.
4. Every package built in the two new chroots alone -- *Rebuild* on each package's page, or:

   ```sh
   for p in kwin-effects-geometry-change plasma-smart-video-wallpaper-reborn kyprx; do
     copr-cli build-package cyberbessa/kyprx --name "$p" -r fedora-N-x86_64 -r fedora-N-aarch64
   done
   ```

   When a spec was fixed, the release that carries it goes out between steps 3 and 4: its push
   builds `kyprx` in every chroot, the new ones included, and step 4 is left with the other packages.
5. The check of step 1 for `cyberbessa/kyprx` starts with `200` on both lines, and the
   repository file for the release answers too:
   `https://copr.fedorainfracloud.org/coprs/cyberbessa/kyprx/repo/fedora-N/cyberbessa-kyprx-fedora-N.repo`.

## A Fedora release past its end of life

Nothing is done by hand, and no new build is made for it. COPR keeps the chroots of a release past
Fedora's end of life for a few weeks, then deactivates them across every project: no build runs
there after that, and the repositories stay, so an install on that release keeps the packages it
has. The release's end-of-life date is Bodhi's:
`curl -s https://bodhi.fedoraproject.org/releases/F<N>` answers it as `eol`. Fedora 43 is past it,
and its chroot here is left to that.

## Once: the AUR package

An AUR account with an SSH key, then a clone that commits under the maintainer's public name and
address -- the AUR's history is public, and a commit takes the machine's own git identity
otherwise:

```sh
git clone ssh://aur@aur.archlinux.org/kyprx.git
git -C kyprx config user.name cyberbessa
git -C kyprx config user.email grdz441yj@mozmail.com
```

Every AUR dependency of KyprX's -- `klassy`, `kwin-effects-better-blur-dx`,
`kwin-effects-geometry-change`, `plasma6-wallpapers-smart-video-wallpaper-reborn` -- is somebody
else's package, kept by them.

## A release

1. On the private repository, the version is raised everywhere it is written: `VERSION`, the
   spec's `Version` and a `%changelog` entry, the PKGBUILD's `pkgver`, and a `<release>` in
   `share/org.cyberbessa.KyprX.metainfo.xml`. The maintainer's release script does it and tags
   the commit; the dry run checks that they agree.
2. The release is exported to the public repository as one commit with the same tag, both made
   in the maintainer's public name and address (an annotated tag, not a GPG signature), and
   pushed. The tag is what COPR builds from.
3. In the AUR clone: the new `PKGBUILD`, its checksum filled in (`updpkgsums`), and a new
   `.SRCINFO` (`makepkg --printsrcinfo > .SRCINFO`), committed and pushed. Both commands need an
   Arch system; a container is enough.
4. On the GitHub release, that `PKGBUILD`, checksum filled in. Until KyprX is in the AUR it is
   how Arch installs it -- the install guide's one line downloads it into a temporary folder,
   `paru -Ui` builds KyprX there and brings its dependencies from the AUR, and the folder is deleted
   afterwards -- and the line points at `releases/latest/download/PKGBUILD`, so a release without
   it breaks that line. The line is `bash -c` with the rest in single quotes, which fish, bash and
   zsh read alike (`ARCH_LINE`, in `daemon/update.py`, says why). Measured in a clean Arch
   container with the published 0.2.0 release, the line run from fish, every question answered
   with Enter and paru's review of the recipes switched off in its own settings: it built KyprX
   and its dependencies from the AUR, installed those as dependencies, and left nothing in the home
   folder but paru's own `~/.cache/paru/`, and no folder in `/tmp`; `sudo pacman -Rs kyprx` then
   removed KyprX and all of them. Run from bash and from zsh, with a stand-in for paru that only said where it
   was run, the line downloaded the PKGBUILD into a temporary folder and removed that folder.
   `makepkg -si` with the dependencies already present was measured on a clean Arch while the
   recipe named one AUR package more than it does, and not with today's list. No built package goes beside
   it: it would carry KyprX's files and none of its dependencies -- Klassy and Better Blur DX are built
   against one KWin and cannot travel prebuilt -- so it would install only where they already
   are. The release's notes carry the install guide's Arch line as it is, for installing and for
   updating alike, never a folder of the reader's own to build in.
5. The GitHub release is also how an install made with `install.sh` from a release folder finds
   the new version: `daemon/update.py` asks GitHub for the latest release -- by GitHub's
   documentation, the newest that is neither a draft nor a pre-release -- and downloads the
   tarball of its tag. So the tag is `v<version>` and the release is published, or no installed
   KyprX sees it (installer).

A new version of a project built here is a new `Version` in its spec, a
`%changelog` entry, and a rebuild of that package in COPR.

## The screenshots

The tabs are PNGs as Spectacle saved them, window and shadow on a transparent background. The
recordings are animated AVIF, made from Spectacle's WebM whole and unedited, at 2560 pixels wide
and 60 frames a second: 2.2 to 4.4 MB each.

**An image, because a page on GitHub does not play a video file kept in the repository**, and it
does show an image: GitHub serves `.avif` as `image/avif`, as it serves `.png` and `.webp`
(measured, from `raw.githubusercontent.com`). **AVIF and not animated WebP**, because an animated
WebP stores each frame on its own, and with a video wallpaper moving behind the windows every frame
is new: to stay near 2 MB a clip, the WebPs had to be 1280 pixels wide at 15 frames a second and
quality 55, and the text in them came out visibly smeared. AVIF is AV1, which codes a frame from the
ones around it; at 2560 pixels and 60 frames a second its frames are, side by side, the recording's
own. Current Firefox, Chrome and Safari play it; a browser that cannot shows the first frame. A new
recording goes the same way:

```sh
ffmpeg -i recording.webm -vf "fps=60,scale=2560:-2:flags=lanczos" \
  -c:v libsvtav1 -preset 6 -crf 28 -pix_fmt yuv420p -f avif packaging/public/screenshots/<name>.avif
```

## Building locally

Both recipes can be built from a tarball of the tree, in throwaway containers, without touching
the machine they run on. The tarball carries the version in `VERSION` in its name and its folder,
as the spec's `Source0` and `%autosetup` expect:

```sh
V=$(cat VERSION)
git archive --prefix=kyprx-$V/ -o kyprx-$V.tar.gz HEAD
podman run --rm -e V="$V" -v "$PWD":/src:ro,z registry.fedoraproject.org/fedora:44 bash -c '
  dnf -y install rpm-build rpmdevtools python3-devel systemd-rpm-macros desktop-file-utils appstream
  mkdir -p ~/rpmbuild/SOURCES && cp /src/kyprx-$V.tar.gz ~/rpmbuild/SOURCES/
  rpmbuild -ba /src/packaging/fedora/kyprx.spec'
```

On Arch the same with `makepkg -d` in a copy of `packaging/arch/` whose `source` points at the
tarball: `-d` because the AUR dependencies are not in Arch's own repositories.

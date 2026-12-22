"""The desk as the KyprX folder describes it, and a folder's description put back on the desk.

`describe` turns everything KyprX controls into the folder's parts -- one file each for settings,
profiles, windows, the decoration, the compositor, the tiling, shortcuts, colours and the
wallpaper -- and `apply_areas` makes the desk what a set of those parts says: the compositor's
files in one transaction, this app's own settings and profiles next, then the keys, the colours
and the wallpaper, each through its own door. `folder_problems` reads a folder that changed from
outside before any of it is applied: one problem, and nothing is. When a pass runs, what it
compares and what is merged three ways is `daemon/folder.py` and `daemon/kyprd_folder.py`.

The daemon's state it reads or writes, all of it created in `Daemon.__init__`: `config`, `profiles`,
`state`.
"""

from __future__ import annotations

import os
from dataclasses import asdict

import dbus

import effects
import folder
import klassy
import logs
import policy
import profiles
import rules
import shortcuts
import snapshot
import state
import theme
import tiling
import wallpaper
import writer
from declared import COLOUR_CACHED_GROUPS
from kwin_config import DECORATION_GROUP, WINDOWS_GROUP
from kyprd_names import OVERLAY_CLASSES, OVERLAY_PATTERNS
from state import (Config, Defaults, all_screens, kde_wallpapers, own_strength, strip_text,
                   wallpaper_layout)


def tiling_key_carried(key: str) -> bool:
    """Can `tiling.json` carry a key of this name? Asked of `tiling.part_problems`, so that the
    rule the folder is checked by on the way in is the one it is described by on the way out."""
    return not tiling.part_problems({key: ""})


#: The switches a window keeps as set by hand (`Config.kept`), as `windows.json` names them: by the
#: folder's own words for the columns, the title bar's the way round its column reads.
KEPT_WORDS = {"titlebar": "hide_title_bar", "transparency": "transparency", "blur": "blur"}


class DeskPart:
    """The desk described as the folder's parts, and applied from them."""

    # ------------------------------------------------------------ the KyprX folder

    def managed_classes(self) -> set[str]:
        """Every window class this app speaks for: met or open, and not one it leaves alone."""
        return {c for c in (set(self.by_class()) | self.state.seen)
                if c and c not in OVERLAY_CLASSES and not policy.auto_skip(c)}

    def _new_window_row(self, new_windows=None) -> dict:
        """What a window the folder does not list stands at: what a new window gets, floating
        nowhere, animated, and with no number of its own."""
        d = new_windows if new_windows is not None else {
            "hide_title_bar": not self.config.defaults.titlebar,
            "outline": self.config.defaults.outline,
            "transparency": self.config.defaults.transparency,
            "blur": self.config.defaults.blur}
        return {**d, "float": False, "animate": True}

    def describe(self) -> dict:
        """The desk, part by part, as the KyprX folder writes it. A part that cannot be read right
        now -- the shortcut registry or the shell not up yet -- is `None`, and a part that is
        `None` is never written: an unreadable part is not an empty one."""
        tx = writer.Transaction()
        c = self.config
        out: dict = {}
        out["settings"] = {
            "notify": bool(c.notify),
            "colour_from_wallpaper": bool(c.auto_colour),
            "opacity": int(c.transparency),
            "new_windows": {"hide_title_bar": not c.defaults.titlebar,
                            "outline": bool(c.defaults.outline),
                            "transparency": bool(c.defaults.transparency),
                            "blur": bool(c.defaults.blur)},
            "cheatsheet_shows": {k: shortcuts.words(v)
                                 for k, v in sorted(c.cheatsheet_keys.items()) if v},
        }
        out["profiles"] = {"version": profiles.VERSION,
                           "profiles": [{"name": e["name"], "look": e["look"]}
                                        for e in self.profiles.entries]}
        managed = self.managed_classes()
        out["windows"] = {"windows": self._window_rows(tx, managed)}
        out["decoration"] = self._decoration_part(tx, managed)
        out["kwin"] = self._kwin_part(tx, managed)
        out["tiling"] = self._tiling_part(tx, managed)
        try:
            out["shortcuts"] = {"keys": {key: [shortcuts.words(k) for k in held]
                                         for key, held in self._keys_now().items()}}
        except dbus.DBusException:
            out["shortcuts"] = None
        now = theme.current()
        out["colours"] = {"mode": now["mode"], "preset": now["preset"],
                          "own_colour": now["accent"] or "", "tint": now["tint"]}
        out["wallpaper"] = self._wallpaper_part()
        return out

    #: The keys of a decoration override that are this app's columns -- which window it is, and
    #: whether its bar is hidden and its outline drawn -- and the values the rest ship at. Anything
    #: beyond those, on a window's own entry, travels in its row as `decoration`. Both of the title
    #: bar's keys are a column's: a row that carried the second (`klassy.HIDE_ON`) could say the bar
    #: is hidden and, beside it, that it is not.
    OVERRIDE_COLUMNS = frozenset({
        "ExceptionWindowPropertyPattern", "ExceptionWindowPropertyType",
        "ExceptionProgramNamePattern", klassy.HIDE, klassy.HIDE_ON, "ExceptionBorder", "BorderSize",
        "ExceptionPreset", "Enabled"})
    OVERRIDE_SHIPPED = {"OpaqueTitleBar": "false", "ExceptionMatchTitleBarToApplicationColor": "false",
                        "PreventApplyOpacityToHeader": "false"}

    @staticmethod
    def _own_entry_class(entries: dict, managed: set) -> str:
        """The class a decoration override is this app's per-window entry for, or "" when it is
        somebody else's kind of entry -- a pattern for several windows, or for a window this app has
        never met."""
        pattern = str(entries.get("ExceptionWindowPropertyPattern", ""))
        named = policy.pattern_class(pattern)
        return named if named and named in managed and pattern == klassy.pattern_for(named) else ""

    def _window_rows(self, tx, managed: set) -> dict:
        """Every window that differs from what a new window gets, with the seven columns of the
        Windows tab -- and, where its title bar is hidden, whether its application draws its own
        bar, which is the fact that decides whether a rule is needed for it on another machine."""
        open_now = self.by_class()
        floating = set(effects.tiling_list(tx.kwin, effects.TILING_FLOAT_LIST))
        excluded = set(effects.geometry_excluded(tx.kwin))
        per_window_blur = effects.blur_is_per_window(tx.kwin)
        default = self._new_window_row()
        extras = {}
        for entries in klassy.read_groups(tx.klassy):
            named = self._own_entry_class(entries, managed)
            if named:
                more = {k: snapshot._plain({k: v})[k] for k, v in entries.items()
                        if k not in self.OVERRIDE_COLUMNS
                        and str(v) != self.OVERRIDE_SHIPPED.get(k)}
                if more:
                    extras[named] = more
        rows = {}
        for window_class in sorted(managed):
            w = open_now.get(window_class)
            switches, _ = self.switches_of(tx, window_class, w.resource_name if w else "")
            row = {"hide_title_bar": not switches.titlebar, "outline": bool(switches.outline),
                   "transparency": bool(switches.transparency),
                   "blur": bool(switches.blur) if per_window_blur else default["blur"],
                   "float": window_class in floating, "animate": window_class not in excluded}
            own = self.config.own_transparency.get(window_class)
            kept = [KEPT_WORDS[n] for n in self.kept_of(window_class)]
            if row == default and own is None and window_class not in extras and not kept:
                continue
            if own is not None:
                row["opacity"] = int(own)
            if kept:
                row["kept"] = kept
            if row["hide_title_bar"]:
                row["draws_own_title_bar"] = (w.needs_rule() if w else rules.find_managed(
                    tx.rules, window_class) is not None)
            if window_class in extras:
                row["decoration"] = extras[window_class]
            rows[window_class] = row
        return rows

    def _decoration_part(self, tx, managed: set) -> dict:
        """The decoration's settings: every group of its file but its bookkeeping and the override
        list, the overrides that are not a window's own entry (those are rows), and the presets any
        override points at -- never the ones it bundles, which are this machine's.

        In the words Klassy reads today, but for one: when an override hides the title bar is the
        number every KyprX reads (`klassy.carried`). And in the file's own until Klassy has been
        through it (`klassy.converted`): its numbers are the ones from before, which the words beside
        them are there to say (`klassy.brought_in`), and a folder shared with a computer from before
        an update reads there as it always did."""
        groups, presets = ((cfg.groups if klassy.converted(tx.klassy) else cfg.stored())
                           for cfg in (tx.klassy, tx.presets))
        listed = [g for g in klassy.read_groups(tx.klassy)
                  if g.get("ExceptionWindowPropertyPattern") not in OVERLAY_PATTERNS]
        named = {str(g.get("ExceptionPreset") or "") for g in listed} - {"",
                                                                          klassy.OUTLINE_OFF_PRESET}
        return {
            "settings": {g: snapshot._plain(e) for g, e in groups.items()
                         if g not in self.KLASSY_NOT_CARRIED and "Windeco Exception" not in g},
            "overrides": [snapshot._plain(klassy.carried(g)) for g in listed
                          if not self._own_entry_class(g, managed)],
            "presets": {klassy.PRESET_PREFIX + n: snapshot._plain(presets[klassy.PRESET_PREFIX + n])
                        for n in sorted(named) if klassy.PRESET_PREFIX + n in presets},
        }

    #: The compositor's groups `kwin.json` carries, by the name its file gives them, and the one
    #: per-window list inside each that the rows stand for; and the plugins it says are on.
    #:
    #: The tiling is not one of them. Its group is KyprX's own engine's, and it is a file of its
    #: own, `tiling.json` (`_tiling_part`, `_apply_tiling`). A `kwin.json` written before KyprX
    #: tiled the windows itself still carries a `tiling` part and a `tiling` switch, another
    #: program's settings, and both are passed over on the way in.
    KWIN_PARTS = (("decoration", DECORATION_GROUP, None), ("window_behaviour", WINDOWS_GROUP, None),
                  ("blur", effects.BLUR_GROUP, effects.BLUR_LIST),
                  ("animation", effects.GEOMETRY_GROUP, effects.GEOMETRY_LIST))
    KWIN_PLUGINS = (("blur", effects.BLUR_PLUGIN), ("animation", effects.GEOMETRY_PLUGIN))

    @staticmethod
    def _split_list(raw, key: str) -> tuple[list[str], str]:
        sep = "\n" if key == effects.BLUR_LIST else ","
        return [x.strip() for x in str(raw or "").split(sep) if x.strip()], sep

    def _kwin_part(self, tx, managed: set) -> dict:
        """The compositor's four groups `kwin.json` carries, whole, with the windows this app
        speaks for taken out of the two per-window lists among them -- their rows say it -- and
        which of the two plugins are on."""
        out = {}
        for name, group, list_key in self.KWIN_PARTS:
            entries = snapshot._plain(tx.kwin.groups.get(group, {}))
            if list_key and entries.get(list_key) is not None:
                values, sep = self._split_list(entries[list_key], list_key)
                entries[list_key] = sep.join(v for v in values if v not in managed)
            out[name] = entries
        out["plugins"] = {name: effects.plugin_enabled(tx.kwin, plugin)
                          for name, plugin in self.KWIN_PLUGINS}
        return out

    @staticmethod
    def _tiling_part(tx, managed: set) -> dict:
        """KyprX's tiling, `[Script-kyprx]`, as `tiling.json` carries it (`tiling.describe_part`):
        every key the group has, as its text, and nothing for a key it does not have -- so a
        setting at the engine's own default travels as the absence it is, and an empty object is a
        desk that set none -- the zone layouts and arrangements written out as an object, in the
        version the desk holds them, and the floating list without the windows this app speaks
        for, whose rows in `windows.json` say it.

        A key whose name the folder refuses (`tiling_key_carried`) -- one somebody wrote by hand
        with a space or a bracket in it -- is left out, and stays on the desk as it is when the
        folder is applied: carried, it would make the folder the desk has just described one that
        cannot be applied at all."""
        part = tiling.describe_part(tx.kwin.groups.get(effects.TILING_GROUP, {}), managed)
        return {k: v for k, v in part.items() if tiling_key_carried(k)}

    def _wallpaper_part(self) -> dict | None:
        """The wallpaper of every activity, by the activity's name and by the path of each
        screen's file, with the screen it is on, when a video pauses, and the picker's choices.
        `None` when the shell cannot be asked.

        Every activity and not the one in use: an activity switch would otherwise rewrite this
        file, and on a second machine sharing the folder it would put one activity's wallpaper on
        another. By name, because an activity's id is this machine's. Each screen by its number --
        the shell's, 0 being the primary -- and in that order, because the shell lists its desktops
        in the order it made them, and a screen can keep a wallpaper of its own: applying the
        folder puts each one back on its own screen (`_restore_wallpaper`)."""
        try:
            found = wallpaper.snapshot_all()
        except wallpaper.WallpaperError:
            return None
        import explain
        activities: dict = {}
        for activity in found:
            screens = []
            rows = activity.get("desktops") or []
            # Screens without a number last, and in the shell's order among themselves.
            for desktop in sorted(rows, key=lambda d: (wallpaper.screen_number(d) < 0,
                                                       max(wallpaper.screen_number(d), 0))):
                plugin = str(desktop.get("plugin") or "")
                kind = {wallpaper.IMAGE_PLUGIN: "image",
                        wallpaper.VIDEO_PLUGIN: "video"}.get(plugin, plugin)
                target = str(desktop.get("image") if kind == "image" else desktop.get("last")
                             if kind == "video" else "") or ""
                screen = {"kind": kind,
                          "file": explain.home(wallpaper.to_path(target)) if target else ""}
                if wallpaper.screen_number(desktop) >= 0:
                    screen["screen"] = wallpaper.screen_number(desktop)
                if kind == "video" and str(desktop.get("pause") or "") in wallpaper.PAUSE_MODES:
                    screen["pause"] = str(desktop.get("pause"))
                screens.append(screen)
            name = str(activity.get("name") or activity.get("activity") or "")
            key, n = name, 2
            while key in activities:
                key, n = f"{name} #{n}", n + 1
            activities[key] = {"on_screen": screens}
        video_dir = str(self.config.wallpaper.get("video_dir") or "")
        image_dir = str(self.config.wallpaper.get("image_dir") or "")
        return {"activities": activities,
                "picker": {"layout": wallpaper_layout(self.config.wallpaper.get("layout")),
                           "strip_text": strip_text(self.config.wallpaper),
                           "all_screens": all_screens(self.config.wallpaper),
                           "video_folder": explain.home(video_dir) if video_dir else "",
                           "image_folder": explain.home(image_dir) if image_dir else "",
                           "kde_wallpapers": kde_wallpapers(self.config.wallpaper)}}

    # -- what is wrong with a folder, before anything is applied

    def folder_problems(self, areas: dict) -> list[str]:
        """Everything in these parts that could not be applied, one sentence each. Checked before
        anything is written, and one problem means nothing is: half a setup is exactly what the
        folder must never leave on a desk. A preset or a wallpaper file this machine does not have
        is not a problem here -- that part is skipped and said, the rest goes in."""
        out = []

        def need(ok, where, what):
            if not ok:
                out.append(f"{where}: {what}")

        s = areas.get("settings")
        if s is not None:
            where = folder.FILES["settings"]
            for key in ("notify", "colour_from_wallpaper"):
                need(key not in s or isinstance(s[key], bool), where, f"{key} has to be true or false")
            need("opacity" not in s or (isinstance(s["opacity"], int) and 1 <= s["opacity"] <= 100),
                 where, "opacity has to be a whole number from 1 to 100")
            nw = s.get("new_windows", {})
            need(isinstance(nw, dict) and all(isinstance(v, bool) for v in nw.values()), where,
                 "new_windows has to hold true or false for each switch")
            for action, keys in (s.get("cheatsheet_shows") or {}).items():
                try:
                    shortcuts.from_words(keys)
                except ValueError as e:
                    out.append(f"{where}: the key shown for {action}: {e}")
        p = areas.get("profiles")
        if p is not None:
            listed = p.get("profiles")
            need(isinstance(listed, list), folder.FILES["profiles"], "profiles has to be a list")
            for entry in listed if isinstance(listed, list) else []:
                try:
                    profiles.normalise((entry or {}).get("look"))
                except (ValueError, AttributeError) as e:
                    out.append(f"{folder.FILES['profiles']}: profile "
                               f"{(entry or {}).get('name')!r}: {e}")
        w = areas.get("windows")
        if w is not None:
            rows = w.get("windows")
            need(isinstance(rows, dict), folder.FILES["windows"], "windows has to be an object")
            for cls, row in (rows if isinstance(rows, dict) else {}).items():
                if not isinstance(row, dict):
                    out.append(f"{folder.FILES['windows']}: {cls} is not an object")
                    continue
                for key in ("hide_title_bar", "outline", "transparency", "blur", "float",
                            "animate", "draws_own_title_bar"):
                    need(key not in row or isinstance(row[key], bool), folder.FILES["windows"],
                         f"{cls}: {key} has to be true or false")
                need("opacity" not in row or own_strength(row["opacity"]) is not None,
                     folder.FILES["windows"], f"{cls}: opacity has to be a whole number from 1 to 99")
                need("kept" not in row or (isinstance(row["kept"], list) and all(
                    n in KEPT_WORDS.values() for n in row["kept"])), folder.FILES["windows"],
                     f"{cls}: kept has to be a list of "
                     f"{', '.join(KEPT_WORDS.values())}")
        d = areas.get("decoration")
        if d is not None:
            need(isinstance(d.get("settings", {}), dict) and isinstance(d.get("overrides", []), list)
                 and isinstance(d.get("presets", {}), dict), folder.FILES["decoration"],
                 "settings and presets have to be objects, overrides a list")
        k = areas.get("kwin")
        if k is not None:
            need(all(isinstance(k.get(n, {}), dict) for n, _, _ in self.KWIN_PARTS)
                 and isinstance(k.get("plugins", {}), dict), folder.FILES["kwin"],
                 "every group has to be an object")
        t = areas.get("tiling")
        if t is not None:
            # The zone layouts and arrangements against every rule of their version, because only a
            # value that keeps them can be written back as its one text; the rest only has to be
            # text, which the engine reads the way it reads the same text in `kwinrc`
            # (`tiling.part_problems`).
            out.extend(f"{folder.FILES['tiling']}: {problem}"
                       for problem in tiling.part_problems(t))
        sc = areas.get("shortcuts")
        if sc is not None:
            for action, keys in (sc.get("keys") or {}).items():
                for sequence in keys if isinstance(keys, list) else [keys]:
                    try:
                        shortcuts.from_words(sequence)
                    except ValueError as e:
                        out.append(f"{folder.FILES['shortcuts']}: {action}: {e}")
        col = areas.get("colours")
        if col is not None:
            # No mode and no preset is a desk that wore no global theme of Klassy's and no preset
            # of KyprX's -- what `describe` writes for somebody who kept their own look -- and it
            # is applied as leaving the colours alone (`apply_areas`). Refused, it made the whole
            # folder of such a desk one that could not be applied, here or anywhere else.
            need(col.get("mode") in theme.MODES or not (col.get("mode") or col.get("preset")),
                 folder.FILES["colours"], f"mode has to be one of {', '.join(theme.MODES)}")
            need(not col.get("own_colour") or theme.is_colour(str(col["own_colour"])),
                 folder.FILES["colours"], "own_colour is not a colour")
        w = areas.get("wallpaper")
        if w is not None:
            listed = (w or {}).get("activities")
            for name, entry in listed.items() if isinstance(listed, dict) else []:
                screens = entry.get("on_screen") if isinstance(entry, dict) else None
                numbers = [one["screen"] for one in screens or [] if isinstance(one, dict)
                           and "screen" in one] if isinstance(screens, list) else []
                # `type` and not `isinstance`, because JSON's true is an int to Python.
                need(all(type(n) is int and n >= 0 for n in numbers), folder.FILES["wallpaper"],
                     f"{name}: screen has to be a whole number from 0")
                need(len(numbers) == len(set(map(str, numbers))), folder.FILES["wallpaper"],
                     f"{name}: two wallpapers name the same screen")
            picker = (w or {}).get("picker") or {}
            for key in ("strip_text", "all_screens", "kde_wallpapers"):
                need(key not in picker or isinstance(picker.get(key), bool),
                     folder.FILES["wallpaper"], f"{key} has to be true or false")
        return out

    # -- applying

    @staticmethod
    def _restrike_after_rows(restrike: list, rows: dict, default_row: dict, own: dict) -> list:
        """The strength's restrike, minus the windows the folder's own rows have just decided
        otherwise about.

        The restrike is read from the desk as it stands, before the rows go in; the rows are
        applied first, in the same transaction. A row may untick a window the restrike was about
        to tick, or give it a number of its own -- and the folder is the setup, so its word wins
        over the strength arriving beside it: without this filter, applying a folder and then
        applying it again would not be the same as applying it once, and a number the folder gave
        would be overwritten the moment it landed.
        """
        out = []
        for w in restrike:
            cls = w.window_class
            if cls in own or "opacity" in (rows.get(cls) or {}):
                continue
            if not {**default_row, **(rows.get(cls) or {})}["transparency"]:
                continue
            out.append(w)
        return out

    def apply_areas(self, target: dict, preview: bool = False) -> tuple[str, list[str]]:
        """Apply parts of the folder to the desk, each exactly as it says. Returns ("ok" or
        "error: …", what did not go in) -- or, with `preview`, the plain words and nothing else.

        The compositor's files first, in one transaction: the decoration, the compositor's groups,
        the tiling and every window, so the screen stops once -- and for a change to the tiling
        alone, not at all: the engine is told to read its settings again, and the compositor is
        asked for nothing (`daemon/tiling.py`). This app's own settings and profiles next.
        Then the keys, the colours and the wallpaper, each through its own door. Every window this
        app speaks for is brought to its row, or to what a new window gets when the folder does
        not list it -- that is what "the folder is the setup" means for a window. The strength,
        when it moves, is struck on the windows it reaches, the folder's own rows winning where
        they speak about a window (`_restrike_after_rows`); at 100 % the ticks those writes leave
        behind cannot be read back off the rules, so they are held (`Config.ticked_at_100`) in the
        same breath as the settings below.
        """
        c = self.config
        s = target.get("settings")
        rows_part = target.get("windows")
        windows_touched = any(k in target for k in ("settings", "windows", "decoration", "kwin"))
        #: The tiling's part is not one that moves a window to its row: what it carries of the
        #: windows this app speaks for -- their Float -- is kept as the desk has it
        #: (`_apply_tiling`), so a gap changed in `tiling.json` costs no pass over every window.
        files_touched = windows_touched or "tiling" in target
        rows = (rows_part or {}).get("windows") if rows_part is not None else None
        if rows is None:
            rows = self.describe_windows_only()
        new_windows = (s or {}).get("new_windows") if s is not None else None
        #: The row an unlisted window is brought to. The folder's own new-window switches only when
        #: its window rows come with them: the rows were written against those switches, so the two
        #: are one fact. A new-window switch arriving on its own is what *new* windows get, and moves
        #: no window that is already here -- the same as changing it on the Settings tab.
        default_row = self._new_window_row(
            {**self._new_window_row(), **new_windows} if new_windows and rows_part is not None
            else None)
        #: What new windows get from here on: the folder's own switches whenever they arrive, on
        #: their own too -- the half the row above keeps away from the windows already here. Taken
        #: from the row above instead, a `settings.json` edited by hand or pulled alone went in as
        #: nothing, and the next pass wrote the desk's switches back over it.
        new_row = (self._new_window_row({**self._new_window_row(), **new_windows})
                   if new_windows else default_row)
        strength = int((s or {}).get("opacity", c.transparency)) if s is not None else int(
            c.transparency)
        previous = int(c.transparency)
        restrike = self.transparency_targets(previous) if strength != previous else []
        reading = writer.Transaction()
        managed = self.managed_classes() | set(rows)
        open_now = self.by_class()
        draws_own = {cls: (bool(rows[cls].get("draws_own_title_bar"))
                           if cls in rows and "draws_own_title_bar" in rows[cls]
                           else open_now[cls].needs_rule() if cls in open_now
                           else rules.find_managed(reading.rules, cls) is not None)
                     for cls in managed}
        own = {cls: int(r["opacity"]) for cls, r in rows.items() if "opacity" in r}
        if restrike:
            restrike = self._restrike_after_rows(restrike, rows, default_row, own)
        #: At 100 % a tick reads exactly like no tick, so what the rows and the restrike leave
        #: each window at is what the held ticks (`Config.ticked_at_100`) have to remember --
        #: including, at 100 to 100, the classes the folder's own rows speak about and only those:
        #: a folder that names nothing leaves the list exactly as it was, which is what keeps
        #: applying the folder the desk has just described free of changes. Below 100 every tick
        #: is deducible again and the list reads empty.
        touched: dict = {}
        if self.at_full(strength):
            if rows_part is not None:
                for cls, row in rows.items():
                    touched[cls] = (bool({**default_row, **row}["transparency"]),
                                    open_now[cls].resource_name if cls in open_now else "")
            for w in restrike:
                touched.setdefault(w.window_class, (True, w.resource_name))
        held = None

        def build(tx):
            before = {n: {g: dict(e) for g, e in getattr(tx, n).groups.items()}
                      for n in ("klassy", "presets", "kwin", "rules")}
            if "decoration" in target:
                self._apply_decoration(tx, target["decoration"], managed)
            if "kwin" in target:
                self._apply_kwin(tx, target["kwin"], managed)
            if "tiling" in target:
                self._apply_tiling(tx, target["tiling"], managed)
            if windows_touched:
                self._apply_windows(tx, rows, default_row, managed, open_now, draws_own, own,
                                    strength)
                if restrike:
                    self.strike_transparency(tx, restrike, strength, previous)
            nonlocal held
            held = (self.ticks_at_100(tx, touched, self.config.ticked_at_100, own)
                    if self.at_full(strength) else [])
            moved = {n: {g for g in set(before[n]) | set(getattr(tx, n).groups)
                         if before[n].get(g) != getattr(tx, n).groups.get(g)}
                     for n in before}
            if moved["klassy"] or moved["presets"] or moved["rules"]:
                tx.reload_kwin = True
            if moved["klassy"] & COLOUR_CACHED_GROUPS:
                tx.reload_colours = True
            # Every group of the compositor's file but the tiling's is read again by a reconfigure;
            # the tiling's is read by KyprX's engine, which is told to (`reload_tiling`), and the
            # switches in `[Plugins]` are no longer any tiler's.
            if moved["kwin"] - {effects.TILING_GROUP}:
                tx.reload_kwin = True
            if effects.BLUR_GROUP in moved["kwin"] or effects.PLUGINS_GROUP in moved["kwin"]:
                tx.reload_blur = True
            if effects.TILING_GROUP in moved["kwin"]:
                tx.reload_tiling = True

        wanted_config = Config.from_dict(asdict(c))
        if s is not None:
            wanted_config.notify = bool(s.get("notify", c.notify))
            wanted_config.auto_colour = bool(s.get("colour_from_wallpaper", c.auto_colour))
            wanted_config.transparency = strength
            if new_windows:
                wanted_config.defaults = Defaults(
                    titlebar=not new_row["hide_title_bar"], outline=new_row["outline"],
                    transparency=new_row["transparency"], blur=new_row["blur"])
            # Each under the one name its action is spelt by (`state.chosen_keys`).
            wanted_config.cheatsheet_keys = state.chosen_keys(
                {str(k): shortcuts.from_words(v)
                 for k, v in (s.get("cheatsheet_shows") or {}).items()})
        if rows_part is not None:
            wanted_config.own_transparency = {k: v for k, v in own.items() if self.own_allowed(k)}
            # The switches each window keeps as set by hand travel with its row: the rows were
            # written against them, and a column's box on this desk has to leave the same ones.
            words = {w: n for n, w in KEPT_WORDS.items()}
            wanted_config.kept = state.kept_switches(
                {cls: [words[w] for w in row.get("kept", []) if w in words]
                 for cls, row in rows.items() if self.own_allowed(cls)})
        paper = target.get("wallpaper")
        if paper is not None and isinstance(paper.get("picker"), dict):
            picker = paper["picker"]
            folder_path = str(picker.get("video_folder") or "")
            # A block with no picture folder at all was written by a KyprX from before the key,
            # and leaves the folder held now, as a block without one of the switches below leaves
            # that switch; an empty one says there is none. Read as empty, an older KyprX sharing
            # the folder cleared the folder chosen here every time it wrote the block.
            if "image_folder" in picker:
                image_folder_path = str(picker.get("image_folder") or "")
                image_dir = os.path.expanduser(image_folder_path) if image_folder_path else ""
            else:
                image_dir = str(self.config.wallpaper.get("image_dir") or "")
            wanted_config.wallpaper = {
                "layout": wallpaper_layout(picker.get("layout")),
                "video_dir": os.path.expanduser(folder_path) if folder_path else "",
                "image_dir": image_dir,
                # A picker block without a switch is one written before it existed: the value
                # held now stands, which is also what keeps the round trip of a folder that has
                # just been described free of changes.
                "strip_text": strip_text(picker, self.config.wallpaper.get("strip_text")),
                "all_screens": all_screens(picker, self.config.wallpaper.get("all_screens")),
                "kde_wallpapers": kde_wallpapers(picker, self.config.wallpaper.get(
                    "kde_wallpapers")),
            }

        if preview:
            import explain
            tx = writer.Transaction()
            if files_touched or "decoration" in target or "kwin" in target:
                build(tx)
            if held is not None:
                # Said in the preview, exactly as it would be saved: the list emptying as the
                # strength comes off 100 is one of the changes the question is being asked about.
                wanted_config.ticked_at_100 = held
            lines = [explain.preview(tx), explain.own_preview(state.CONFIG_PATH, asdict(c),
                                                                asdict(wanted_config))]
            if target.get("profiles") is not None:
                lines.append(explain.own_preview(
                    profiles.PATH, {"profiles": [{"name": e["name"], "look": e["look"]}
                                                 for e in self.profiles.entries]},
                    {"profiles": target["profiles"].get("profiles") or []}))
            if target.get("shortcuts") is not None:
                lines.extend(self._restore_shortcuts(self._keys_of(target["shortcuts"]),
                                                     preview=True))
            if target.get("colours") is not None and self._colours_of(target["colours"])["preset"]:
                lines.append(self.set_theme(self._colours_of(target["colours"]),
                                            from_wallpaper=None, preview=True))
            if paper is not None:
                lines.extend(self._restore_wallpaper(self._paper_of(paper), preview=True))
            return "\n".join(x for x in lines if x and not x.startswith("error")), []

        trouble: list[str] = []
        if files_touched or "decoration" in target or "kwin" in target:
            try:
                diff = writer.run(build)
            except Exception as e:  # noqa: BLE001 — nothing was written; the caller says so
                self.log(f"could not apply the KyprX folder: {logs.what(e)}", trouble=True)
                return f"error: {e}", []
            if writer.dry_run() and diff:
                self.log("would have written:\n" + diff)
            for cls in rows:
                self.state.mark_seen(cls)
            self.state.save()
        if held is not None:
            # The held ticks as the writes left them -- set on the settings that are about to be
            # kept, so that the one save below carries them, and that a list which did not move
            # costs no save at all.
            wanted_config.ticked_at_100 = held
        if wanted_config != c:
            self.config = wanted_config
            self.config.save()
        if target.get("profiles") is not None:
            refused = self.profiles.replace(target["profiles"].get("profiles") or [])
            if refused:
                trouble.append(f"the profiles did not go in: {refused}")
        if target.get("shortcuts") is not None:
            trouble.extend(self._restore_shortcuts(self._keys_of(target["shortcuts"])))
        if target.get("colours") is not None:
            colours = self._colours_of(target["colours"])
            if not colours["preset"]:
                # A desk that wore no preset of KyprX's describes its colours with an empty one,
                # and they are left as they are, without a word: the same desk's own description
                # applied back must change nothing. `set_theme` reads an empty preset as the mode's
                # default -- Longive, for dark -- which is how a KyprX folder kept through a
                # removal and found again by the next install put KyprX's look on by itself.
                pass
            elif theme.preset(colours["preset"]) is None:
                trouble.append(f"the colours were left as they are: this machine has no preset "
                               f"called {colours['preset']}")
            else:
                # The folder puts a look on, chosen on the desk it came from, so the question the
                # settings window would have asked is answered by it -- or a *Keep my look* given
                # here before is (`State.look_went_on`), once the colours have gone on.
                answer = self.set_theme(colours, from_wallpaper=None, answers=state.LOOK_FOLDER)
                if answer.startswith("error"):
                    trouble.append(f"the colours did not go in: {answer[len('error: '):]}")
        if paper is not None:
            trouble.extend(self._restore_wallpaper(self._paper_of(paper)))
        self._look_again_soon()
        return "ok", trouble

    def describe_windows_only(self) -> dict:
        tx = writer.Transaction()
        return self._window_rows(tx, self.managed_classes())

    @staticmethod
    def _keys_of(part: dict) -> dict:
        return {k: [shortcuts.from_words(seq) for seq in (v if isinstance(v, list) else [v])]
                for k, v in (part.get("keys") or {}).items()}

    @staticmethod
    def _colours_of(part: dict) -> dict:
        return {"mode": str(part.get("mode") or ""), "preset": str(part.get("preset") or ""),
                "accent": str(part.get("own_colour") or ""), "tint": part.get("tint") or 0}

    @staticmethod
    def _paper_of(part: dict) -> dict | None:
        """The folder's wallpaper part in the shape `_restore_wallpaper` reads -- the shell's own,
        activity by activity, by name, each screen with its number when the folder gives one. A
        screen drawn by a plugin this app does not set -- a slideshow, a plain colour -- is left
        to the desktop: that screen alone when the folder numbers its screens, and its whole
        activity when it does not, because then there is no telling which screen it was."""
        wanted = part.get("activities")
        if not isinstance(wanted, dict):
            return None
        activities = []
        for name, entry in sorted(wanted.items()):
            screens = (entry or {}).get("on_screen") if isinstance(entry, dict) else None
            if not isinstance(screens, list) or not screens:
                continue
            desktops = []
            for screen in screens:
                kind = str((screen or {}).get("kind") or "")
                number = wallpaper.screen_number(screen)
                if kind not in wallpaper.PLUGINS and number >= 0:
                    continue
                if kind not in wallpaper.PLUGINS:
                    desktops = []
                    break
                path = os.path.expanduser(str((screen or {}).get("file") or ""))
                url = "file://" + path if path else ""
                row = {"plugin": wallpaper.PLUGINS[kind],
                       "image": url if kind == "image" else "",
                       "last": url if kind == "video" else "",
                       "pause": str((screen or {}).get("pause") or "")}
                if number >= 0:
                    row["screen"] = number
                desktops.append(row)
            if desktops:
                activities.append({"name": str(name).split(" #")[0], "desktops": desktops})
        return {"activities": activities} if activities else None

    #: The decoration's groups the folder neither carries nor touches: its record of which global
    #: theme its settings came from, which is this machine's, and the leftover `[Exceptions]` group
    #: its own settings code writes, which hides every title bar it can reach (`klassy.
    #: STRAY_EXCEPTIONS`) -- carried, it would do that on every machine the folder went to.
    KLASSY_NOT_CARRIED = frozenset({"Global", klassy.STRAY_EXCEPTIONS})

    def _apply_decoration(self, tx, part: dict, managed: set) -> None:
        """Make the decoration's files what the part says, in whichever version's words it says it
        (`snapshot.decoration_groups`, `klassy.modern`, `klassy.spelt`). Compared with the desk once
        both are in today's, so a part that says what the desk does writes nothing: the one just
        described, and one an earlier KyprX described the same settings in."""
        cfg = tx.klassy
        wanted = snapshot.decoration_groups(tx, part.get("settings") or {})
        for group in [g for g in cfg.groups if g not in self.KLASSY_NOT_CARRIED
                      and "Windeco Exception" not in g and g not in wanted]:
            cfg.delete_group(group)
        for group, entries in wanted.items():
            if group not in self.KLASSY_NOT_CARRIED and "Windeco Exception" not in group:
                snapshot._set_group(cfg, group, entries)
        for group, entries in klassy.modern(part.get("presets") or {}).items():
            if str(group).startswith(klassy.PRESET_PREFIX):
                snapshot._set_group(tx.presets, group, entries)
        current = [snapshot._plain(g) for g in klassy.read_groups(cfg)]
        theirs = [g for g in current if not self._own_entry_class(g, managed)
                  and g.get("ExceptionWindowPropertyPattern") not in OVERLAY_PATTERNS]
        wanted_list = [snapshot._plain(klassy.spelt(snapshot._raw(g)))
                       for g in part.get("overrides") or [] if isinstance(g, dict)
                       and g.get("ExceptionWindowPropertyPattern") not in OVERLAY_PATTERNS]
        if theirs != wanted_list:
            own = [g for g in current if self._own_entry_class(g, managed)]
            klassy.write_groups(cfg, [snapshot._raw(g) for g in wanted_list + own])

    def _apply_kwin(self, tx, part: dict, managed: set) -> None:
        cfg = tx.kwin
        for name, group, list_key in self.KWIN_PARTS:
            if name not in part:
                continue
            wanted = dict(part[name] or {})
            kept_raw = cfg.groups.get(group, {}).get(list_key) if list_key else None
            if list_key:
                current, sep = self._split_list(kept_raw, list_key)
                theirs, _ = self._split_list(wanted.get(list_key), list_key)
                edited = [v for v in current if v in managed or v in theirs]
                edited += [v for v in theirs if v not in edited and v not in managed]
                if edited == current:
                    if kept_raw is None:
                        wanted.pop(list_key, None)
                    else:
                        wanted[list_key] = kept_raw
                elif edited:
                    wanted[list_key] = sep.join(edited)
                else:
                    wanted.pop(list_key, None)
            if wanted:
                snapshot._set_group(cfg, group, wanted)
            elif group in cfg.groups:
                cfg.delete_group(group)
        for name, plugin in self.KWIN_PLUGINS:
            on = (part.get("plugins") or {}).get(name)
            if isinstance(on, bool) and effects.plugin_enabled(cfg, plugin) != on:
                effects.set_plugin_enabled(cfg, plugin, on)

    def _apply_tiling(self, tx, part: dict, managed: set) -> None:
        """Make `[Script-kyprx]` what a `tiling.json` part says (`tiling.group_from_part`): every
        key it names, as its text, and no other -- a key the part does not name is the engine's
        default, which is how a setting gets back to it -- with three things kept from the desk.

        - **The windows this app speaks for keep their Float**, merged into the floating list the
          way `_apply_kwin` merges the compositor's per-window lists: the part leaves them out,
          their rows in `windows.json` say it, and `_apply_windows` puts each row's Float in.
        - **A list, or zone layouts and arrangements, the desk already holds in other words** stay
          in those words (`_tiling_value_alike`). The part normalises both -- a list's entries
          trimmed, the arrangements written out as an object -- so without this, applying the
          folder the desk has just described would rewrite a list typed with spaces after its
          commas, or arrangements somebody spelt by hand, and change nothing else. And a part that
          has them in the other version and means the same -- a machine that has edited and one
          that has not, sharing a folder -- leaves this desk's version as it is; one in the same
          version goes in unless it is the same text once canonical.
        - **A key with no value**, `[$d]`, which the part leaves out because it reads as absent,
          which is what the part says; and a key whose name the folder cannot carry
          (`tiling_key_carried`), which the part leaves out because it has no way to say it.

        And an empty group is left as it is rather than deleted: it reads as no group at all.
        """
        cfg = tx.kwin
        group = effects.TILING_GROUP
        now = snapshot._plain(cfg.groups.get(group, {}))
        wanted: dict = dict(tiling.group_from_part(part))
        floats = effects.TILING_FLOAT_LIST
        current, theirs = tiling.entries(now.get(floats)), tiling.entries(wanted.get(floats))
        edited = [v for v in current if v in managed or v in theirs]
        edited += [v for v in theirs if v not in edited and v not in managed]
        if edited == current:
            if floats in now:
                wanted[floats] = now[floats]
            else:
                wanted.pop(floats, None)
        elif edited:
            wanted[floats] = ",".join(edited)
        else:
            wanted.pop(floats, None)
        for key, value in now.items():
            if key not in wanted and (value is None or not tiling_key_carried(key)):
                wanted[key] = value
            elif (isinstance(value, str) and isinstance(wanted.get(key), str)
                  and self._tiling_value_alike(key, value, wanted[key])):
                wanted[key] = value
        if wanted:
            snapshot._set_group(cfg, group, wanted)
        elif cfg.groups.get(group):
            cfg.delete_group(group)

    @staticmethod
    def _tiling_value_alike(key: str, now: str, wanted: str) -> bool:
        """Do two texts of one `[Script-kyprx]` key say the same thing? The same entries, for a
        list, read the way the engine reads one (`tiling.entries`); for the zone layouts and
        arrangements, what `tiling.alike` says of the two values the texts hold -- one canonical
        text within one version, one upgrade to version 2 across two -- so that one spelt by hand
        and one in the other version are alike; and otherwise only the same text. Two values that
        cannot both be read are alike only when they are the same text: an unreadable text is
        somebody's work, never rewritten on a guess.

        The upgrade across two versions is what keeps a desk in version 1 until somebody edits:
        the window hands back what it read in version 2, and so does a folder from a machine that
        has edited, and none of that is a change to this desk. Within one
        version the text decides, because the upgrade forgets a choice an earlier KyprX sharing
        the folder still makes (`tiling.alike` has the case, and what it cost).
        """
        if now == wanted:
            return True
        kind = tiling.KEYS.get(key)
        if kind == "list":
            return tiling.entries(now) == tiling.entries(wanted)
        if kind == "json":
            try:
                return tiling.alike(tiling.parse(now), tiling.parse(wanted))
            except tiling.ArrangementsError:
                return False
        if kind == "desktops":
            # Two objects with the same desktops on the same arrangements, however spelt.
            try:
                return tiling.canonical_desktops(now) == tiling.canonical_desktops(wanted)
            except tiling.DesktopsError:
                return False
        return False

    def _apply_windows(self, tx, rows: dict, default_row: dict, managed: set, open_now: dict,
                       draws_own: dict, own: dict, strength: int) -> None:
        """Bring every window this app speaks for to its row, or to the new-window row."""
        floating = effects.tiling_list(tx.kwin, effects.TILING_FLOAT_LIST)
        excluded = effects.geometry_excluded(tx.kwin)
        float_after, excluded_after = list(floating), list(excluded)
        for cls in sorted(managed):
            row = {**default_row, **rows.get(cls, {})}
            window = open_now.get(cls) or policy.Window(window_class=cls,
                                                        decorated=not draws_own.get(cls, False))
            switches = policy.Switches(titlebar=not row["hide_title_bar"], outline=row["outline"],
                                       transparency=row["transparency"], blur=row["blur"])
            policy.apply(tx, window, switches, own.get(cls, strength))
            if row["transparency"] and cls in own and self.own_allowed(cls):
                policy.set_transparency(tx, window, True, own[cls], claim=True)
            if row["hide_title_bar"]:
                # The window's own entry carries exactly the row's other decoration settings: the
                # ones it lists, and the ones this app writes at the values the decoration ships.
                # Never a column's key, whatever the row says: a KyprX that did not know
                # `klassy.HIDE_ON` took it for one of those settings, so its rows can carry the "off"
                # an Apply in Klassy's own dialog wrote beside a title bar that is hidden.
                more = row.get("decoration") if isinstance(row.get("decoration"), dict) else {}
                more = {k: v for k, v in more.items() if k not in self.OVERRIDE_COLUMNS}
                overrides = klassy.read_groups(tx.klassy)
                for i, entries in enumerate(overrides):
                    if entries.get("ExceptionWindowPropertyPattern") == klassy.pattern_for(cls):
                        merged = {k: v for k, v in entries.items()
                                  if k in self.OVERRIDE_COLUMNS
                                  or self.OVERRIDE_SHIPPED.get(k) == str(v)}
                        merged.update({k: str(v) for k, v in more.items()})
                        if merged != dict(entries):
                            overrides[i] = merged
                            klassy.write_groups(tx.klassy, overrides)
                        break
            if row["float"] and cls not in float_after:
                float_after.append(cls)
            elif not row["float"] and cls in float_after:
                float_after.remove(cls)
            if not row["animate"] and cls not in excluded_after:
                excluded_after.append(cls)
            elif row["animate"] and cls in excluded_after:
                excluded_after.remove(cls)
        if float_after != floating:
            effects.set_tiling_list(tx.kwin, effects.TILING_FLOAT_LIST, float_after)
        if excluded_after != excluded:
            effects.set_geometry_excluded(tx.kwin, excluded_after)

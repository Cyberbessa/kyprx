"""Klassy's window-specific overrides, in `klassy/klassyrc`.

What was measured, and governs this module:

1. **Indices must be contiguous from 0.** Klassy's read loop is
   `for (int i = 0; config->hasGroup(exceptionGroupName(i)); ++i)` — it stops at the first hole,
   and everything past it disappears with no error at all. That is why `write()` rewrites the
   whole list.

2. **Matching is a partial regex against `resourceName + " " + resourceClass`.** A `^class$`
   pattern never matches when the resource name is not empty. The right anchor is at the end —
   see `pattern_for()`.

3. **An override inherits the global settings and layers twelve fields on top.** The window
   outline is not one of them, which is why per-window outline goes through a preset instead —
   see `OUTLINE_OFF_PRESET`.

And a consequence of 2: Klassy returns the **first** override that matches, so list order is
meaningful and `write()` preserves it.

4. **Every group in the list costs every window, on every reload.** Klassy re-reads the whole list
   once per window it decorates, so the screen stands still for windows times groups. The file
   therefore keeps neighbours that are set alike in one group, and this module reads that group
   back as the entries it was made from -- see `MERGED`. The rest of the app never sees the
   difference.

5. **Klassy 6.7.4 says several of its settings in other words, and reads the old ones as nothing it
   knows** -- in silence, each at its default: an entry hides a title bar only with a second key
   beside the first, eight settings renamed their values, one moved to another group. This module is
   the only one that knows both ways. Everything else reads and writes today's words, through
   `Config`, which is how either file is opened -- see `HIDE_MODES`, `RENAMED` and `MOVED`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import about
import kconfig

#: Klassy's window decoration as the compositor names it -- the `library` key of `kwinrc
#: [org.kde.kdecoration2]` and the decoration the compositor reports drawing with -- and its plugin
#: file, under the folder Qt looks for plugins in. How KyprX tells whether Klassy is there and
#: running: `daemon/requirements.py`.
DECORATION = "org.kde.klassy"
DECORATION_PLUGIN_FILE = "org.kde.kdecoration3/org.kde.klassy.so"

GROUP_RE = re.compile(r"^Windeco Exception (\d+)$")
PRESET_PREFIX = "Windeco Preset "

#: `ExceptionWindowPropertyType`
BY_CLASS = 0
BY_TITLE = 1

#: The two keys of an entry that decide its title bar: when it is hidden and, from Klassy 6.7.4 on,
#: whether it is at all. The second ships off, so there an entry with the first alone hides nothing.
HIDE = "HideTitleBar"
HIDE_ON = "HideTitleBarChecked"

#: When an entry hides the title bar, by the names Klassy gives the choices. The position is this
#: app's own number for each (`Override.hide_titlebar`, `TITLEBAR_*`), and it is the number Klassy
#: stored up to 6.7.3. 6.7.4 took `Never` off the front, `HIDE_ON` being what says it, so **the same
#: number means the next choice along there**: `1` was Always and is Maximized. That is why nothing
#: here writes a number -- see `title_bar_words`.
HIDE_MODES = ("Never", "Always", "Maximized", "AnyMaximization", "KeptBehind",
              "AnyMaximizationOrKeptBehind")
TITLEBAR_NEVER = 0
TITLEBAR_ALWAYS = 1

#: `BorderSize` — enum: None, NoSides, Tiny, Normal, Large, VeryLarge, Huge, VeryHuge, Oversized
BORDER_NONE = 0
BORDER_SIZES = ["None", "No sides", "Tiny", "Normal", "Large",
                "Very large", "Huge", "Very huge", "Oversized"]

#: The preset a window points at when its outline is turned off.
#:
#: Two keys, and only two. Measured: a preset holding just the outline style makes the outline
#: disappear and changes nothing else — 12048 outline pixels gone, 12101 pixels different in
#: total, all of them the ring and its antialiasing. So this preset is not a snapshot of the
#: global settings, never goes stale when those change, and never needs regenerating.
OUTLINE_OFF_PRESET = "KyprX No Outline"
OUTLINE_OFF_KEYS = {
    "WindowOutlineStyleActive": "None",
    "WindowOutlineStyleInactive": "None",
}


# ---------------------------------------------------------------- what the decoration defaults to

#: The decoration's own schema, installed with it. It is the authority on what every setting is
#: when the file says nothing, and reading it is the difference between a checkbox that tells the
#: truth and one that does not. The parsing itself lives in `kconfig`, next to the file format.
SCHEMA_FILE = "config.kcfg/klassy-decoration.kcfg"
SCHEMA = about.data_path(SCHEMA_FILE) or f"/usr/share/{SCHEMA_FILE}"

#: The oldest Klassy that reads what this app writes. The number is for saying it: whether the one
#: installed is, its schema tells (`reads_todays_words`).
MINIMUM = "6.7.4"

#: The decoration's groups this app reads and writes. One place reads this list: `Manager.Groups`
#: in `daemon/kyprd_api.py`, which sends each group to the interface. `explain.KLASSY_GROUPS` names
#: the same seven again, each with its label for a dry run's lines.
KLASSY_GROUPS = ("Windeco", "TitleBarOpacity", "TitleBarSpacing", "WindowOutlineStyle",
                 "ButtonSizing", "ButtonBehaviour", "ButtonColors")


def defaults() -> dict[str, dict[str, str]]:
    """What the decoration's schema ships for every setting, in today's words like everything
    `Config` reads: a schema from before 6.7.4 names its defaults the old way."""
    return modern(kconfig.schema_defaults(SCHEMA))


def reads_todays_words(schema: str = SCHEMA) -> bool | None:
    """Is the Klassy installed one that reads what this app writes (`MINIMUM`)? Asked of its schema,
    by the key that came with the rest (`HIDE_ON`), and not of a version number: a build from its
    repository answers the same way as a package. None when there is no schema to ask."""
    known = kconfig.schema_keys(schema)
    return None if known is None else HIDE_ON in known.get(STRAY_EXCEPTIONS, ())


# ---------------------------------------------------------------- the words Klassy reads today

def _dropping(prefix: str, *names: str) -> dict[str, str]:
    return {prefix + name: name for name in names}


_OUTLINES = _dropping("WindowOutline", "None", "ShadowColor", "Contrast", "AccentColor",
                      "AccentWithContrast", "CustomColor", "CustomWithContrast")
_SHADOWS = _dropping("Shadow", "None", "Small", "Medium", "Large", "VeryLarge")

#: The values Klassy 6.7.4 renamed, by setting: the old name, and the one it reads now. The table is
#: its own (`SettingsProvider::migratePre674`), checked against both versions' schemas. That
#: function converts a file once, inside the compositor, when the presets it last imported are
#: 6.7.3's or older; an old name written after that -- by a KyprX from before this table, by an old
#: copy of the desk put back -- stays, and reads as the setting's default. No key is in two groups,
#: so the key alone finds its row, in `klassyrc` and in a preset alike.
RENAMED: dict[str, dict[str, str]] = {
    "ButtonIconStyle": {
        **_dropping("Style", "SystemIconTheme", "Oxygen", "Ark"),
        **dict.fromkeys(("StyleMaterialDynamic", "StyleKiteDynamic", "StyleTraditionalDynamic",
                         "StyleKisweetDynamic"), "CairnDynamic"),
        **dict.fromkeys(("StyleMaterialCentered", "StyleMetro", "StyleFluent"), "CairnCentered"),
        **dict.fromkeys(("StyleMaterial", "StyleKite", "StyleTraditional", "StyleKisweet"),
                        "Cairn"),
    },
    "IconSize": _dropping("Icon", "Tiny", "VerySmall", "Small", "SmallMedium", "Medium",
                          "LargeMedium", "Large", "VeryLarge", "Giant", "Humongous"),
    "BoldButtonIcons": {"BoldIconsBold": "Bold", "BoldIconsFine": "Fine",
                        "BoldIconsHiDpiOnly": "BoldHiDpiOnly", "BoldIconsActive": "BoldActive",
                        "BoldIconsActiveHiDpi": "BoldActiveHiDpi"},
    "ButtonShape": _dropping("Shape", "FullHeightRectangle", "FullHeightRoundedRectangle",
                             "IntegratedRoundedRectangle", "IntegratedRoundedRectangleGrouped",
                             "SmallCircle", "SmallSquare", "SmallRoundedSquare"),
    "WindowOutlineStyleActive": _OUTLINES,
    "WindowOutlineStyleInactive": _OUTLINES,
    "ShadowSizeActive": _SHADOWS,
    "ShadowSizeInactive": _SHADOWS,
}

#: The one setting 6.7.4 reads in another group: where it was, and the group it is in now. Klassy's
#: own conversion leaves it behind, so a file that says no there reads as yes.
MOVED = {("Windeco", "ColorizeWindowOutlineWithButton"): "WindowOutlineStyle"}

#: The two margins 6.7.4 measures another way, and the group they are in. The key is the same and
#: so is the look, so only the number can be from before; see `numbers_are_todays`.
RESCALED = ("ButtonSizing", ("FullHeightButtonWidthMarginLeft", "FullHeightButtonWidthMarginRight"))

#: Where Klassy 6.7.4 notes that it has been through this file. It writes it the first time it reads
#: its settings, whether or not it converted anything, so without it the file is still the old
#: Klassy's.
CONVERTED = ("Global", "MigratedPre674")


#: Which Klassy last copied its bundled presets into `windecopresetsrc`, which it does as its own
#: settings are opened. What its conversion of `klassyrc` goes by.
IMPORTED = ("Global", "BundledWindecoPresetsImportedVersion")


def converted(cfg) -> bool:
    """Has Klassy 6.7.4 been through this `klassyrc` (`CONVERTED`)?"""
    return cfg.get_bool(*CONVERTED)


def conversion_due(cfg, presets) -> bool:
    """Is Klassy's own conversion of this `klassyrc` still to come? Not once it has been through the
    file; and not where no version from before imported the presets (`IMPORTED`) -- a desk where
    nobody opened Klassy's settings, a new one -- because there it leaves its note and converts
    nothing. The version is judged as `SettingsProvider::migratePre674` judges it, number by
    number."""
    version = re.search(r"(\d)\.(\d)\.(\d)", str(presets.get(*IMPORTED)))
    return (not converted(cfg) and version is not None
            and int(version[1]) <= 6 and int(version[2]) <= 7 and int(version[3]) < 4)


def modern_value(key: str, value):
    """This setting's value in the word Klassy reads today; as it is when it has no other."""
    return RENAMED.get(key, {}).get(value, value) if isinstance(value, str) else value


def _rewordings(groups: dict):
    """What these groups say in words Klassy no longer reads, one pair each: (group, key, value) as
    it stands, and as it reads today -- None when that place is taken, where Klassy reads the new
    one and nobody the old. The per-window entries are apart: `spelt`."""
    for group, entries in groups.items():
        for key, value in entries.items():
            place = MOVED.get((group, key))
            if place is not None:
                taken = key in groups.get(place, {})
                yield (group, key, value), None if taken else (place, key, value)
            elif modern_value(key, value) != value:
                yield (group, key, value), (group, key, modern_value(key, value))


def modern(groups: dict) -> dict:
    """These groups, of `klassyrc` or of the presets, saying the same in today's words. A new
    mapping: what was handed in is left as it is."""
    out = {g: spelt(e) if GROUP_RE.match(g) else dict(e) for g, e in groups.items()}
    for (group, key, _), today in _rewordings(groups):
        del out[group][key]
        if today is not None:
            out.setdefault(today[0], {})[key] = today[2]
        if not out[group]:
            del out[group]
    return out


def from_before(groups: dict) -> bool:
    """Is there anything in these groups that Klassy 6.7.4 reads otherwise than it was meant, because
    it is in the words of the versions before?"""
    return (next(_rewordings(groups), None) is not None
            or any(GROUP_RE.match(g) and _as_klassy_reads(e) != hide_mode(e)
                   for g, e in groups.items()))


def numbers_are_todays(groups: dict) -> bool | None:
    """Are the numbers in these groups the ones Klassy reads today (`RESCALED`)? A number cannot say
    it, and the words beside it can: an old name and no new one is a tree from before 6.7.4, a new one
    and no old one is not. None where there are both, or neither, and nothing tells."""
    words = [(key, value) for entries in groups.values() for key, value in entries.items()
             if key in RENAMED and isinstance(value, str)]
    old = any(value in RENAMED[key] for key, value in words)
    new = any(value in RENAMED[key].values() for key, value in words)
    return None if old == new else new


def brought_in(groups: dict, cfg, due: bool, todays: bool | None = None) -> dict:
    """`klassyrc`'s groups from somewhere else -- a copy of the desk, the KyprX folder -- as this
    desk's file, `cfg`, is to hold them: in today's words (`modern`), with what 6.7.4 changed in the
    numbers done to theirs.

    Klassy's own conversion halves the two margins of a full-height button and adds one, once, in the
    file it finds. So numbers from before are converted here, unless that conversion is still to come
    (`due`, `conversion_due`); and there, today's go in as the ones it will make them of: put in as
    they are they would be halved again. `todays` says which they are, where whoever kept the groups
    noted it (`snapshot.capture_files`), and otherwise their words do. Where nothing tells they are
    left alone: a margin a little wide is the smaller mistake beside one halved twice.

    And the outline got a thickness of its own for while a button colours it, where the one there was
    served for both (`second_thickness`): settings from before get it from the first, and so does a
    tree that says nothing of when it is from, with the first changed. A copy that notes its numbers
    are today's was taken by a KyprX that writes both, and what it leaves out stays out."""
    out = modern(groups)
    numbers = numbers_are_todays(groups) if todays is None else todays
    halve, widen = numbers is False and not due, numbers is True and due
    if halve or widen:
        group, keys = RESCALED
        for key in keys:
            try:
                number = float(out[group][key])
            except (KeyError, TypeError, ValueError):
                continue  # not there, or not a number: nothing to convert
            out[group][key] = str(int(number / 2 + 0.5) + 1 if halve
                                  else max(0, int(number) - 1) * 2)
    before = numbers is False or from_before(groups)
    if before or todays is None:
        second_thickness(out, {} if before else cfg.groups)
    return out


def second_thickness(groups: dict, own: dict) -> bool:
    """Give the outline in these groups its second thickness where they name the first alone: the
    same, as it was while both were one setting (`THICKNESS_KEYS`). `own` is what the file they go
    into says already: while the first stays as it is there, so does the second. True if it was
    given."""
    outline, there = groups.get(OUTLINE_GROUP, {}), own.get(OUTLINE_GROUP, {})
    drawn, coloured = THICKNESS_KEYS
    if not isinstance(outline.get(drawn), str) or coloured in outline:
        return False
    second = there.get(coloured) if there.get(drawn) == outline[drawn] else outline[drawn]
    if second is None:
        return False
    outline[coloured] = second
    return True


# -- a per-window entry's title bar

def _choice(word, names) -> int | None:
    """Which of these choices a stored value is, the way KConfig reads one: by its name, in any
    case, or by its number. None for anything else, no value included."""
    text = str(word).strip().lower() if isinstance(word, (str, int)) else ""
    lowered = [name.lower() for name in names]
    if text in lowered:
        return lowered.index(text)
    return int(text) if text.isdecimal() and int(text) < len(names) else None


def _as_klassy_reads(entries: dict) -> int:
    """When Klassy 6.7.4 hides the title bar of what this entry matches, as a place in `HIDE_MODES`:
    never without `HIDE_ON`, and with it always, unless `HIDE` names another choice."""
    on = entries.get(HIDE_ON)
    if not isinstance(on, str) or on.strip().lower() in ("false", "no", "off", "0"):
        return TITLEBAR_NEVER
    found = _choice(entries.get(HIDE), HIDE_MODES[1:])
    return TITLEBAR_ALWAYS if found is None else found + 1


def hide_mode(entries: dict) -> int:
    """When this entry was meant to hide the title bar, as a place in `HIDE_MODES`, whichever
    version's words it is in.

    With `HIDE_ON` it is Klassy 6.7.4's, and means what that reads. Without it, it was written for
    the versions before, and `HIDE` alone says it, by their numbers.

    **One entry with `HIDE_ON` off is not what it says**: no border at all and a `HIDE` of `1`, which
    is how this app wrote "always" before. Klassy's own dialog reads the missing key as off and the
    number as Maximized, and an Apply there -- about any other window -- writes both down for every
    entry in the list. Choosing Maximized in that dialog for a window with no border and then
    unticking the box beside it writes the same thing, and is the one case this reads wrongly."""
    if not isinstance(entries.get(HIDE_ON), str):
        return _choice(entries.get(HIDE), HIDE_MODES) or TITLEBAR_NEVER
    if (_as_klassy_reads(entries) == TITLEBAR_NEVER and str(entries.get(HIDE)) == "1"
            and str(entries.get("ExceptionBorder", "")).lower() == "true"
            and str(entries.get("BorderSize", "0")) == str(BORDER_NONE)):
        return TITLEBAR_ALWAYS
    return _as_klassy_reads(entries)


def title_bar_words(mode: int) -> dict[str, str]:
    """The two keys of an entry that hides the title bar at `mode`, a place in `HIDE_MODES`.

    By name, because that is the one spelling Klassy 6.7.3 and 6.7.4 read alike, and both have to:
    after an update the compositor keeps the version it loaded until the next login. 6.7.3 does not
    know `HIDE_ON` and reads the name; 6.7.4 reads both. `Never` is no choice of 6.7.4's, and is not
    read there, with `HIDE_ON` off beside it."""
    return {HIDE_ON: "false" if mode == TITLEBAR_NEVER else "true", HIDE: HIDE_MODES[mode]}


def _speaks_of_the_bar(entries: dict) -> bool:
    """Does this entry say, in a word of Klassy's, when the title bar is hidden? Not when it has
    neither key, nor when the word is none of theirs: that is somebody's typing, left as it is
    rather than put right on a guess."""
    said = entries.get(HIDE)
    return (HIDE in entries or HIDE_ON in entries) and (
        not isinstance(said, str) or _choice(said, HIDE_MODES) is not None)


def spelt(entries: dict) -> dict:
    """The entry with its title bar in the words of `title_bar_words`, whichever it came in."""
    if not _speaks_of_the_bar(entries):
        return dict(entries)
    return {**entries, **title_bar_words(hide_mode(entries))}


def carried(entries: dict) -> dict:
    """The entry as the KyprX folder keeps it: the title bar as the one number Klassy up to 6.7.3
    stored, and no `HIDE_ON`. The folder is shared with other machines, and a KyprX that knows only
    that number, on one of them, fails on a name. `spelt` is the way back."""
    if not _speaks_of_the_bar(entries):
        return dict(entries)
    return {**{k: v for k, v in entries.items() if k != HIDE_ON}, HIDE: str(hide_mode(entries))}


class Config(kconfig.KConfig):
    """`klassyrc` or `windecopresetsrc`, read in today's words whichever words it is in.

    `groups` is what the file says with every old word put in today's (`modern`). So nothing that
    reads it -- the settings tabs, a profile, the KyprX folder, the outline taking a colour -- has to
    know there were others, and two files that say the same thing compare equal.

    **Reading is not writing.** What was found in other words is remembered, and goes back into the
    file as it was for as long as nobody changes it: a transaction that changes nothing leaves the
    file as it stands, byte for byte, and one that changes a key changes that key. Two things rest on
    it. A session that has just been updated still runs the Klassy it started with, which reads
    today's names as nothing it knows, so a write about something else must not bring them in. And
    writing back every setting exactly as it was read has to be no change, on any file.

    A per-window entry is the exception, whole: one that changes is written in the words both
    versions read (`title_bar_words`).

    `respell` gives the old words up.
    """

    def load(self) -> None:
        super().load()
        raw = self.groups
        self.groups = modern(raw)
        self._in_file = set(raw)
        #: What the file says in other words, as `_rewordings` pairs it.
        self._reworded = list(_rewordings(raw))
        #: The per-window entries it does, by group: as read here, and as they stand there.
        self._entries = {g: (dict(self.groups[g]), dict(e)) for g, e in raw.items()
                         if GROUP_RE.match(g) and self.groups[g] != e}

    def stored(self) -> dict[str, dict[str, str]]:
        out = {g: dict(e) for g, e in self.groups.items()}
        for (place, key, word), today in self._reworded:
            if today is None:
                # The old place, beside the new one that is read. It stays while that one is there:
                # left on its own, it would be the setting again.
                if key in out.get(MOVED[(place, key)], {}):
                    out.setdefault(place, {}).setdefault(key, word)
                continue
            group, _, value = today
            if out.get(group, {}).get(key) != value:
                continue  # changed or taken away since, and that is what is written
            del out[group][key]
            if not out[group] and group not in self._in_file:
                del out[group]
            out.setdefault(place, {})[key] = word
        for group, (read, raw) in self._entries.items():
            if out.get(group) == read:
                out[group] = dict(raw)
        return out

    def respell(self, names: bool, only: set[str] | None = None) -> set[str]:
        """Give up the old words Klassy misreads, so that the next save writes today's in their place.
        The groups it concerns; empty when there is nothing to put right.

        Always the per-window entries, whose new words the Klassy from before reads as well; and
        with `names` everything `RENAMED` and `MOVED` cover, which it does not -- so that is asked
        for once Klassy 6.7.4 has been through the file itself (`converted`). An entry Klassy reads
        as it was meant stays as it is, whatever words it is in. `only` keeps it to these groups:
        the presets are Klassy's and other people's, and one of them is this app's.

        A file with anything to put right, or left for Klassy to, is one from before, so its outline
        is given its second thickness too (`second_thickness`): under either version, since the one
        from before does not know the key. That is once, because it goes with the old words. The key
        not being there says nothing by itself: Klassy's own settings leave out a value that is the
        default."""
        def mine(group: str) -> bool:
            return only is None or group in only

        moved = {g for g, (_, raw) in self._entries.items()
                 if mine(g) and _as_klassy_reads(raw) != hide_mode(raw)}
        for group in moved:
            del self._entries[group]
        given_up = [pair for pair in self._reworded if mine(pair[0][0])]
        from_before = bool(moved or given_up)
        if names:
            self._reworded = [pair for pair in self._reworded if not mine(pair[0][0])]
            for was, today in given_up:
                moved |= {was[0]} | ({today[0]} if today is not None else set())
        if from_before and second_thickness(self.groups, {}):
            moved.add(OUTLINE_GROUP)
        return moved


def pattern_for(window_class: str) -> str:
    """A pattern matching exactly this window class, and nothing else.

    Anchored at the end because the class is the last token of `resourceName + " " + resourceClass`,
    and that `$` is what keeps `steam` from also catching `steam_app_3609080`. Open at the start
    only as far as a space or the start of the string, so that a class that merely ends in the name
    -- `notsteam` -- is not caught either.
    """
    return r"(^|\s)" + re.escape(window_class) + "$"


@dataclass
class Override:
    """One window-specific override.

    The fields are the twelve Klassy writes, its two about the title bar in one here
    (`hide_titlebar`, a place in `HIDE_MODES`). `extra` keeps any key a future version adds, so a
    round trip through here does not drop it.
    """

    pattern: str
    property_type: int = BY_CLASS
    program_pattern: str = ""
    hide_titlebar: int = TITLEBAR_ALWAYS
    border_override: bool = True
    border_size: int = BORDER_NONE
    preset: str = ""
    enabled: bool = True
    opaque_titlebar: bool = False
    match_titlebar_to_app_color: bool = False
    prevent_apply_opacity_to_header: bool = False
    extra: dict[str, str] = field(default_factory=dict)

    _KEYS = {
        "ExceptionWindowPropertyPattern": "pattern",
        "ExceptionWindowPropertyType": "property_type",
        "ExceptionProgramNamePattern": "program_pattern",
        "HideTitleBar": "hide_titlebar",
        "ExceptionBorder": "border_override",
        "BorderSize": "border_size",
        "ExceptionPreset": "preset",
        "Enabled": "enabled",
        "OpaqueTitleBar": "opaque_titlebar",
        "ExceptionMatchTitleBarToApplicationColor": "match_titlebar_to_app_color",
        "PreventApplyOpacityToHeader": "prevent_apply_opacity_to_header",
    }

    @classmethod
    def from_group(cls, entries: dict[str, str]) -> "Override":
        def b(v):
            return str(v).lower() == "true"

        known = {*cls._KEYS, HIDE_ON}
        return cls(
            pattern=entries.get("ExceptionWindowPropertyPattern", ""),
            property_type=int(entries.get("ExceptionWindowPropertyType", 0) or 0),
            program_pattern=entries.get("ExceptionProgramNamePattern", ""),
            hide_titlebar=hide_mode(entries),
            border_override=b(entries.get("ExceptionBorder", "false")),
            border_size=int(entries.get("BorderSize", 0) or 0),
            preset=entries.get("ExceptionPreset", ""),
            enabled=b(entries.get("Enabled", "true")),
            opaque_titlebar=b(entries.get("OpaqueTitleBar", "false")),
            match_titlebar_to_app_color=b(
                entries.get("ExceptionMatchTitleBarToApplicationColor", "false")),
            prevent_apply_opacity_to_header=b(
                entries.get("PreventApplyOpacityToHeader", "false")),
            extra={k: v for k, v in entries.items() if k not in known},
        )

    def to_group(self) -> dict[str, str]:
        def s(v):
            return "true" if v is True else "false" if v is False else str(v)

        out = {k: s(getattr(self, attr)) for k, attr in self._KEYS.items()}
        out.update(title_bar_words(self.hide_titlebar))
        out.update(self.extra)
        return out

    def hides_titlebar(self) -> bool:
        return self.hide_titlebar == TITLEBAR_ALWAYS

    def borderless(self) -> bool:
        return self.border_override and self.border_size == BORDER_NONE

    def outline(self) -> bool:
        """Does this window still draw the theme's window outline?"""
        return self.preset != OUTLINE_OFF_PRESET


def read(cfg) -> list[Override]:
    """Read the list the way Klassy reads it: contiguous from 0, stopping at the first hole -- one
    entry per window pattern, whether or not the file keeps several of them in one group (see
    `MERGED`)."""
    return [Override.from_group(group) for group in read_groups(cfg)]


def _numbered(cfg) -> list[tuple[int, str]]:
    """Every `Windeco Exception N` group, by index. Includes the ones past a hole."""
    return sorted((int(m.group(1)), g) for g in cfg.groups if (m := GROUP_RE.match(g)))


def write(cfg, overrides: list[Override]) -> None:
    """Rewrite the whole list, contiguous from 0, in the order given.

    **Anything stranded past a hole is carried over, not dropped.** This used to delete every
    `Windeco Exception N` group and write back only what it was handed — and since `read()`
    deliberately stops at the first hole, exactly the way Klassy does, a single missing index
    meant every entry after it was read by nobody and then deleted by this. Renumbering them onto
    the end repairs the hole as a side effect, which is the outcome Klassy's own settings produce
    too, and it does it without losing a line.

    Leaves `Bundled Windeco Exception N` alone, and `Default Windeco Exception N`, their name before
    6.7.4: those ship with the package.
    """
    _write_groups(cfg, [o.to_group() for o in overrides])


def read_groups(cfg) -> list[dict]:
    """The list as the raw groups it is in the file, read the way Klassy reads it.

    For the KyprX folder, and raw on purpose: **every key**, spelled as it is written. `read`
    above answers with `Override`s, which is the right shape for this app's own writing -- eleven
    named fields and `extra` for whatever a future version adds -- and the wrong shape for what
    is **carried**, because a round trip through it re-spells what it read: `Enabled` goes out through
    `bool` and comes back `true`, `BorderSize` through `int`. Those happen to be the same strings
    the decoration writes today, and that is a promise nobody made for tomorrow. The title bar's two
    keys are the ones `Config` has already put in today's words (`spelt`).

    One entry per window pattern: a group that holds several (`MERGED`) comes back as the entries
    it was written from, so the KyprX folder, taking KyprX off the desk and every rule in
    `daemon/policy.py` see the same list whichever way the file keeps it.
    """
    return listed(cfg.groups)


def listed(groups: dict) -> list[dict]:
    """`read_groups` on the groups of a file rather than on the file: the list, contiguous from 0,
    one entry per window pattern. For `daemon/explain.py`, which is handed groups and no file."""
    out, i = [], 0
    while (group := groups.get(f"Windeco Exception {i}")) is not None:
        parts = split_pattern(group.get(PATTERN))
        if parts is None:
            out.append(dict(group))
        else:
            out.extend({**group, PATTERN: part} for part in parts)
        i += 1
    return out


def write_groups(cfg, groups: list[dict], together: bool = True) -> None:
    """Rewrite the whole list from raw groups, contiguous from 0, in the order given.

    The other half of `read_groups`, and everything the list demands is `write`'s and shared rather
    than copied: contiguous from zero because the decoration stops reading at the first hole, the
    order kept because the first match wins, and anything stranded past a hole carried onto the end
    rather than dropped. Neighbours set alike go into the file as one group -- see `MERGED` --
    unless `together` is False, which writes one group per entry, the way the decoration's own
    settings do (`spread`). Whatever words an entry comes in, its title bar goes into the file in
    the ones every version reads (`spelt`).
    """
    _write_groups(cfg, [spelt(g) for g in groups], together)


def _write_groups(cfg, groups: list[dict], together: bool = True) -> None:
    existing = _numbered(cfg)
    visible = 0
    for position, (index, _) in enumerate(existing):
        if index != position:
            break
        visible = position + 1
    stranded = [dict(cfg.groups[group]) for _, group in existing[visible:]]
    if together:
        groups = merged(groups)

    for _, group in existing:
        cfg.delete_group(group)
    for i, entries in enumerate(groups):
        for key, value in entries.items():
            cfg.set(f"Windeco Exception {i}", key, value)
    for j, entries in enumerate(stranded):
        for key, value in entries.items():
            cfg.set(f"Windeco Exception {len(groups) + j}", key, value)


# ---------------------------------------------------------------- windows set alike, as one group

#: The key a group's window pattern is in.
PATTERN = "ExceptionWindowPropertyPattern"

#: What opens each window's pattern inside a group that holds several: a regex comment naming this
#: app, then a group of the pattern's own. A group whose windows are set alike is written with one
#: of these per window, joined with `|`, and read back as the entries it was made from.
#:
#: **Why the file keeps the list this way: the decoration pays for every group, on every window,
#: every time it reloads.** Klassy 6.7.3 re-reads its whole list of overrides from the file once
#: for each window it decorates -- `Decoration::reconfigureMain` calls `SettingsProvider::
#: reconfigure()`, which builds and loads a full set of settings per group -- and it does that
#: when the compositor reconfigures, when the colour-cache signal arrives and when the colour
#: scheme changes, which is all three of the reloads a wallpaper that hands its colour over sets
#: off. So the time the screen stands still grows with windows open times groups in the list --
#: and the list only ever grows, one group for each application this app has met. Measured in a
#: compositor of its own (`kwin_wayland --virtual` on a bus of its own, the decoration and
#: this desk's config copied in, 21 plain windows), in processor time spent by the compositor's
#: main thread, the file written by `write_groups` exactly as it is here:
#:
#:     groups in the list        53, as the desk had them    3, neighbours set alike merged
#:     colour scheme applied     2.6 s                       0.25 s
#:     reconfigure               1.90 s                      0.15 s
#:     colour-cache signal       1.96 s                      0.14 s
#:
#: On the desk itself, with those 53 groups and 20 decorated windows open, a reconfigure alone
#: froze the screen for 1.65 s (`scripts/stall.py`), where `reload.invalidate_colour_cache` had
#: recorded about 630 ms with fewer windows open; the daemon's stopwatch for a wallpaper change
#: had gone from 1.3 to 2 s to between 2.5 and 4.3 s.
#:
#: What a window gets does not change, and that was measured too, in the same compositor: the
#: height of every window's title bar, the same in both runs, with a window no group names as the
#: control -- its bar was there in both, so the probe was reading something. It follows from how
#: the list is read: the first group that matches wins, so neighbours with the same settings
#: behave as one group whose pattern matches whatever any of theirs did.
MERGED = "(?#KyprX)(?:"
_JOIN = ")|" + MERGED

#: What a pattern must not do to be joined to another: refer to a group by number or name
#: (joining renumbers the groups, and two patterns naming the same group do not compile together),
#: or carry the marker itself.
_REFERS = re.compile(r"\\[1-9gk]|\(\?(?:P|&|R|\(|\||'|<(?![=!])|[+-]?\d)|\(\?#KyprX\)")


def mergeable(pattern) -> bool:
    """Can this pattern be joined to a neighbour's without changing what either matches?

    Checked with Python's regex engine where the decoration uses PCRE2, which is why the test is
    narrow: a pattern Python cannot compile is left on its own, and one the two engines might
    read differently -- a reference to a group, an empty pattern (which the decoration skips, and
    which joined would match every window) -- is never joined."""
    if not isinstance(pattern, str) or not pattern or _REFERS.search(pattern):
        return False
    try:
        re.compile(pattern)
        re.compile(f"(?:{pattern})|(?:x)")
    except re.error:
        return False
    return True


def split_pattern(pattern) -> list[str] | None:
    """The window patterns a merged group was written from, or None when it is not one."""
    if not isinstance(pattern, str) or not pattern.startswith(MERGED) or not pattern.endswith(")"):
        return None
    parts = pattern[len(MERGED):-1].split(_JOIN)
    if len(parts) < 2 or not all(mergeable(p) for p in parts):
        return None
    return parts


def merged(groups: list[dict]) -> list[dict]:
    """The list as it goes into the file: each run of neighbours whose every key but the pattern
    is the same, as one group. Only neighbours, never across another group: that is what keeps
    which group wins for every window exactly what it was."""
    out: list[dict] = []
    run: list[str] = []
    for group in groups:
        pattern = group.get(PATTERN)
        alike = (out and run and mergeable(pattern)
                 and {k: v for k, v in out[-1].items() if k != PATTERN}
                 == {k: v for k, v in group.items() if k != PATTERN})
        if alike:
            run.append(pattern)
            out[-1][PATTERN] = MERGED + _JOIN.join(run) + ")"
        else:
            out.append(dict(group))
            run = [pattern] if mergeable(pattern) else []
    return out


def compact(cfg) -> bool:
    """Put the list in the file the way `write_groups` would write it, when it is not. True if
    that changed the file's groups.

    For a list this app did not write last: an old copy of the desk put back, or rows added in the
    decoration's own settings. Nothing any window gets changes, so nothing needs reloading."""
    now = [dict(cfg.groups[g]) for g in _visible(cfg)]
    if merged(read_groups(cfg)) == now:
        return False
    write_groups(cfg, read_groups(cfg))
    return True


def spread(cfg) -> bool:
    """Write the list one group per entry again, when it is not. True if that changed the file's
    groups.

    For KyprX leaving the desk: the way of writing the list is KyprX's, and a decoration's file
    left with KyprX's markers in it would be something of KyprX's left behind. Nothing any window
    gets changes."""
    entries = read_groups(cfg)
    if [dict(cfg.groups[g]) for g in _visible(cfg)] == entries:
        return False
    write_groups(cfg, entries, together=False)
    return True


def _visible(cfg) -> list[str]:
    """The groups the decoration reads: contiguous from 0, up to the first hole."""
    out = []
    while f"Windeco Exception {len(out)}" in cfg.groups:
        out.append(f"Windeco Exception {len(out)}")
    return out


def find(overrides: list[Override], window_class: str) -> int | None:
    """Index of the override whose pattern is exactly what this app would write for the class."""
    target = pattern_for(window_class)
    for i, override in enumerate(overrides):
        if override.pattern == target:
            return i
    return None


def effective(overrides: list[Override], window_class: str, resource_name: str = "") -> int | None:
    """Index of the override Klassy would apply to this window, emulating its matching.

    Reproduces three measured things: the target is `resourceName + " " + resourceClass`, the
    pattern is a **partial** regex, and the **first** match wins. Without this, an override typed
    by hand in Klassy's settings — which writes a bare literal — would look like it did not exist.
    """
    target = f"{resource_name} {window_class}"
    for i, override in enumerate(overrides):
        if not override.enabled or override.property_type != BY_CLASS:
            continue
        try:
            if re.search(override.pattern, target):
                return i
        except re.error:
            continue  # an invalid pattern in the file would not match for Klassy either
    return None


# ---------------------------------------------------------------- around a global theme

#: Where the decoration notes which global theme its settings came from. When the global theme in
#: force stops matching it, the decoration loads a bundled preset over the whole of its config the
#: next time it reads it -- measured: the compositor's log said `Preset, "Klassy" loaded...` the
#: moment KDE's Breeze theme was swapped back for Klassy's, and every key this app had put back a
#: second earlier was gone again, the per-window list renumbered, and the `[Exceptions]` group below
#: rewritten. (That preset is called `Cairn` from 6.7.4 on.) The line is Klassy's own
#: `klassy-settings -w`, which the decoration runs, and it ran only with one of Klassy's global
#: themes in force: under any other, the decoration noted that theme and loaded nothing (measured in
#: the sandbox; `migrate._bootstrap_pass` has it).
LOOK_AND_FEEL = ("Global", "LookAndFeelSet")

#: A group the decoration's own settings code leaves behind -- the last per-window override it
#: wrote, under the name of the schema group that describes one -- and then reads back as if it
#: were the global setting, because the schema puts that group in the same skeleton as every other.
#: So `HideTitleBar=Always` there hides the title bar of **every** window that has no override of
#: its own, including the ones this app says keep theirs: the Windows tab shows a title bar by
#: leaving the window with no override of this app's (`policy.set_titlebar`), so with the group
#: there that switch did nothing. Measured with a window of a class nobody had an override for: no
#: title bar with the group in the file, a bar 41 px high without it. From 6.7.4 on it takes
#: `HideTitleBarChecked=true` beside it. It is nobody's setting -- the schema has `HideTitleBar`
#: only for a per-window override -- so this app never carries it anywhere, and removes it wherever
#: it finds it (`Daemon.clear_stray_exceptions`).
STRAY_EXCEPTIONS = "Exceptions"


def settle_look_and_feel(cfg, package: str) -> bool:
    """Note, before a global theme is applied, that the decoration's settings already belong to it.
    True if it wrote. Nothing is loaded over them then -- see `LOOK_AND_FEEL`."""
    group, key = LOOK_AND_FEEL
    if not package or cfg.get(group, key) == package:
        return False
    cfg.set(group, key, package)
    return True


# ---------------------------------------------------------------- presets

def ensure_outline_off_preset(presets_cfg) -> bool:
    """Make sure the no-outline preset exists. Returns True if it had to be written.

    Cheap enough to check every time: two keys. Klassy re-imports its bundled presets on upgrade,
    keyed off `[Global] BundledWindecoPresetsImportedVersion`, so a group under our own name
    should survive — and if it ever does not, this puts it back.
    """
    group = PRESET_PREFIX + OUTLINE_OFF_PRESET
    if all(presets_cfg.get(group, k) == v for k, v in OUTLINE_OFF_KEYS.items()):
        return False
    for key, value in OUTLINE_OFF_KEYS.items():
        presets_cfg.set(group, key, value)
    return True


def preset_names(presets_cfg) -> list[str]:
    return sorted(g[len(PRESET_PREFIX):] for g in presets_cfg.groups
                  if g.startswith(PRESET_PREFIX))


# ---------------------------------------------------------------- the window outline

OUTLINE_GROUP = "WindowOutlineStyle"

#: The outline's thickness, and the one it has while a button under the pointer lends it its colour
#: (`ColorizeWindowOutlineWithButton`). One setting until Klassy 6.7.4 made the second, which ships at
#: 2 whatever the first is: left there, the ring changes thickness as the pointer reaches a button. So
#: whoever writes the first writes the second with it (`set_key`).
THICKNESS_KEYS = ("WindowOutlineThickness", "WindowOutlineThicknessColorized")


def set_key(cfg, group: str, key: str, value, beside) -> None:
    """Write one setting of `klassyrc`'s. The outline's thickness takes its second with it, when it
    moves and `beside`, the keys written with it, does not name that one."""
    drawn, coloured = THICKNESS_KEYS
    if ((group, key) == (OUTLINE_GROUP, drawn) and coloured not in beside
            and cfg.get(group, key) != str(value)):
        cfg.set(group, coloured, value)
    cfg.set(group, key, value)


#: The two outline styles that read a colour of ours. Of the seven the decoration offers, the rest
#: read the palette -- `AccentColor` takes its Highlight, `Contrast` its WindowText -- or draw
#: nothing at all. Writing a colour for one of those would be writing a value that nothing ever
#: reads, and then saying it had been applied.
OUTLINE_CUSTOM_STYLES = ("CustomColor", "CustomWithContrast")

#: The style a preset's own colour is put on, by `take_outline_colour`. `CustomColor` and not the
#: other of the pair: `CustomWithContrast` mixes the colour with the window's text colour, so the
#: ring would not be the colour the preset's card showed -- which is the whole of what a preset
#: putting its colour there promises. `daemon/defaults.py` declares this same string for the active
#: state, and the two have to agree; each says so.
OUTLINE_CHOSEN_STYLE = "CustomColor"

#: What the decoration draws when the file says nothing, from its own schema. It matters here: this
#: desktop has no `WindowOutlineStyleInactive` in the file at all, so an inactive window is already
#: on Contrast and takes no colour of ours -- and the two states have to be asked about separately
#: for that reason.
OUTLINE_DEFAULT_STYLE = "Contrast"

OUTLINE_STYLE_KEYS = {True: "WindowOutlineStyleActive", False: "WindowOutlineStyleInactive"}
OUTLINE_COLOUR_KEYS = {True: "WindowOutlineCustomColorActive",
                       False: "WindowOutlineCustomColorInactive"}


def outline_takes_colour(cfg, active: bool = True) -> bool:
    """Does the outline in this state read a colour of ours, or one of the palette's?"""
    style = cfg.get(OUTLINE_GROUP, OUTLINE_STYLE_KEYS[active], OUTLINE_DEFAULT_STYLE)
    return str(style) in OUTLINE_CUSTOM_STYLES


def outline_takes_colour_anywhere(cfg) -> bool:
    """Does either state read a colour of ours?

    The question `outline_colour` answers with a colour, asked as a yes or no -- and it has to be
    this one rather than the active state alone. Asked only of the active state it disagreed with
    the colour beside it: a desktop that keeps a custom colour on the *inactive* outline alone was
    told the outline takes no colour of ours, next to the colour it takes.
    """
    return any(outline_takes_colour(cfg, active) for active in (True, False))


def outline_colour(cfg) -> str:
    """The colour the outline is actually drawn in, or "" when its style reads none.

    The active state answers first: it is the one somebody looks at, and the one the Appearance
    tab shows. Only if that state draws from the palette is the inactive one asked, so a desktop
    that keeps a custom colour on the inactive state alone still reports it rather than nothing.
    Non-empty exactly when `outline_takes_colour_anywhere` is true.
    """
    for active, key in ((True, OUTLINE_COLOUR_KEYS[True]), (False, OUTLINE_COLOUR_KEYS[False])):
        if outline_takes_colour(cfg, active):
            return str(cfg.get(OUTLINE_GROUP, key, "") or "")
    return ""


def set_outline_colour(cfg, colour: str) -> bool:
    """Put this colour on whichever of the two states actually reads one.

    True only when a value **moved**, which is not the same as "a state reads a colour" and the
    difference is expensive. The caller turns both reloads on from this answer, and those two are
    the pair that stops the screen for well over a second -- 1.34 s when it was first measured,
    1.71 s with twelve windows open. Answering yes for a state already holding this very colour
    buys all of that for nothing. A dry run cannot catch it either: the file is unchanged, so the
    diff is empty and the reload it would still ask for is invisible.
    """
    wrote = False
    for active, key in OUTLINE_COLOUR_KEYS.items():
        if outline_takes_colour(cfg, active) and str(cfg.get(OUTLINE_GROUP, key, "")) != colour:
            cfg.set(OUTLINE_GROUP, key, colour)
            wrote = True
    return wrote


def take_outline_colour(cfg, colour: str) -> bool:
    """Put this colour on the active window's outline, and its style on one that reads a colour.

    `set_outline_colour` above will not do, and the difference is the whole reason there are two.
    That one writes only where a style **already** reads a colour, which is right for a wallpaper
    handing its colour over: a desktop left on Contrast asked for nothing and gets nothing. This is
    the other case -- a preset was chosen, and choosing one is asking for its colours, the ring
    round the window included. Of the seven styles only two read a colour of ours, so on the other
    five the colour on its own would be a value nothing ever reads, written next to a claim that it
    had been applied.

    **From any of the seven, `None` included**, and that was the decision rather than
    the easy reading of it: a ring switched off is a ring that comes back wearing the new theme's
    colour. The style it lands on is `OUTLINE_CHOSEN_STYLE` even when the one it leaves also reads
    a colour, so what ends up round the window is the preset's colour and not a mixture of it.

    **The active state only.** The inactive one ships on Contrast, which is a state somebody may
    have chosen, and an unfocused window wearing the theme's colour as loudly as the focused one is
    not what the ring is for. Its colour key is left where it is too.

    True only when a value **moved**, for the reason `set_outline_colour` gives at length: the
    caller turns the colour cache's reload on from this answer, and that pair is the well over a
    second of frozen screen. A dry run cannot catch a yes that should have been a no -- the file is
    unchanged either way, and the reload it would still ask for leaves no diff at all.
    """
    wrote = False
    style_key, colour_key = OUTLINE_STYLE_KEYS[True], OUTLINE_COLOUR_KEYS[True]
    if str(cfg.get(OUTLINE_GROUP, style_key, OUTLINE_DEFAULT_STYLE)) != OUTLINE_CHOSEN_STYLE:
        cfg.set(OUTLINE_GROUP, style_key, OUTLINE_CHOSEN_STYLE)
        wrote = True
    if str(cfg.get(OUTLINE_GROUP, colour_key, "") or "") != colour:
        cfg.set(OUTLINE_GROUP, colour_key, colour)
        wrote = True
    return wrote


# ---------------------------------------------------------------- button colours

BUTTON_COLOURS_GROUP = "ButtonColors"

#: The buttons that accept a colour override. The three at the front are the ones this app has an
#: opinion about (`daemon/defaults.py`); the rest exist so a value written by the decoration's own
#: settings is read back and carried through an export rather than dropped.
BUTTONS = ["Close", "Maximize", "Minimize", "Menu", "ApplicationMenu", "ContextHelp",
           "Shade", "KeepAbove", "KeepBelow", "OnAllDesktops", "ExcludeFromCapture"]

#: `<Element><State>` is the key inside the JSON. Nine combinations exist; this app speaks for
#: three of them -- the icon and the outline at rest, the background under the pointer -- and only
#: to say there should be no override there.
ELEMENTS = ["Icon", "Background", "Outline"]
STATES = ["Normal", "Hover", "Press"]


def _colour_key(button: str, active: bool = True) -> str:
    return f"ButtonOverrideColors{'Active' if active else 'Inactive'}{button}"


def button_colours(cfg, button: str, active: bool = True) -> dict:
    """The override for one button, as `{'<Element><State>': <colour spec>}`.

    An absent or empty value means no override: the decoration decides, and that is the state to
    return to rather than a colour of our own.
    """
    import json as _json

    raw = cfg.get(BUTTON_COLOURS_GROUP, _colour_key(button, active), "") or ""
    if not raw.strip():
        return {}
    try:
        return _json.loads(raw)
    except _json.JSONDecodeError:
        return {}


def set_button_colours(cfg, button: str, slots: dict, active: bool = True) -> None:
    """Write the override for one button. An empty mapping removes the key entirely.

    Removing rather than writing `{}` matters: the decoration treats a non-empty string as "there
    is an override here", so an empty object would still count as one.
    """
    import json as _json

    key = _colour_key(button, active)
    if slots:
        cfg.set(BUTTON_COLOURS_GROUP, key,
                _json.dumps(slots, separators=(",", ":"), sort_keys=True))
        return
    cfg.delete_key(BUTTON_COLOURS_GROUP, key)
    # Clearing the last override should leave the file as it was, not as it was plus an empty
    # section. A group with nothing in it is still a diff.
    if not cfg.groups.get(BUTTON_COLOURS_GROUP):
        cfg.delete_group(BUTTON_COLOURS_GROUP)


def colour_to_rgba(spec) -> tuple[int, int, int, int] | None:
    """A colour spec from the file, as (r, g, b, opacity%), when it is an explicit colour.

    Returns None for the named forms — `["White"]`, `["NegativeFullySaturated", 60]` — which name
    a role in the decoration's own vocabulary rather than a colour. Those are shown as they are
    and left alone: guessing at the full list of role names would be inventing a vocabulary.
    """
    if not isinstance(spec, list) or not spec:
        return None
    if isinstance(spec[0], str):
        return None
    if len(spec) == 3:
        r, g, b = (int(x) for x in spec)
        return r, g, b, 100
    if len(spec) == 4:
        a, r, g, b = (int(x) for x in spec)
        return r, g, b, a
    return None


def rgba_to_colour(r: int, g: int, b: int, opacity: int = 100) -> list[int]:
    """The form the decoration writes: three numbers when opaque, alpha first when not."""
    return [r, g, b] if opacity >= 100 else [opacity, r, g, b]


def colour_label(spec) -> str:
    """How to describe a spec that this app will not edit."""
    if isinstance(spec, list) and spec and isinstance(spec[0], str):
        return spec[0] + (f" at {spec[1]}%" if len(spec) > 1 else "")
    return ""

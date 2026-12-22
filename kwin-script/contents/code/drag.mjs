// What a window being dragged or resized with the mouse does to the tiling: the zones and the
// selector of zone layouts shown while it moves, where it lands when it is let go -- in a zone,
// maximized at the top edge, or where it was let go -- and the dividers an edge takes with it; and
// the zones manual tiling's layout keys show for a moment.
//
// **A window moves freely until the zones are asked for.** A free drag -- every drag with manual
// tiling, and the drag of a floating window with automatic tiling, KyprX's settings window among
// them -- shows the selector across the top of the screen under the cursor as the place to go, and
// no zones: let go, the window stays where it was let go. The zones show, and a window let go over
// one is put there, once the drag is armed (`arm`): once the cursor has come into the selector's
// band (`G.band`) from under it, or after one of manual tiling's layout keys was pressed during
// the drag (`preview`); armed, it stays armed until the drop. Shift held shows them too, without
// arming: they go when Shift is let go. A drag that starts with the cursor in the band, above it
// or beside it -- a maximized window taken anywhere on its title bar -- arms only once the cursor
// has gone below the band and come back up into it, or its first motion down would arm it. A
// tiled window with automatic tiling shows nothing without Shift -- let go on its own screen, it
// swaps with the tiled window under the cursor or goes back to its place, and on another screen it
// joins the layout there -- and the zones and the selector at once with it; automatic tiling
// switched off during its drag makes that drag a free one (`tiledNow`).
//
// No compositor script can read a modifier key, so Shift is read from what the compositor does
// with it: holding Shift during a drag makes KWin draw its own outline of a tile, a window that
// arrives in `windowAdded` with `outline` true, and a drop with Shift held leaves the window in one
// of KWin's own tiles (`w.tile`). Hence the latch: on when the outline arrives during a drag; off
// only when the outline goes while the window is still moving (`move` true) -- Shift let go
// mid-drag -- because the outline also goes at the drop; and at the drop, Shift counts when the
// latch is on or the window has a KWin tile, after which the latch is cleared. The outline itself
// is made invisible, since KyprX's zones are what the drag is about. Measured in the sandbox
// (scripts/sandbox.sh, which drives drags through the compositor's fake input): with Shift held,
// the outline arrived in `windowAdded` with `outline` true, pid -1 and no caption, its opacity went
// to 0 and the zones showed; let go over a zone, the window was never put in one of KWin's own
// tiles -- its `tile` did not change -- so the latch is what counts there. If KWin stops drawing
// that outline, Shift stops showing the zones and nothing else changes; with KWin's own tile layout
// empty there is no outline to see (read in its source, not measured). With Meta and the left
// button, the compositor's way to move a window by any point of it, the move starts only when Meta
// is held alone as the button goes down -- the start compares the modifiers exactly -- while the
// move tests Shift by its bit alone, so Shift pressed once the window moves draws the outline as it
// does in any drag (read in KWin 6.8's source, `globalWindowAction` and
// `updateInteractiveMoveResize`). Measured in the sandbox on KWin 6.7.5: with Meta and Shift held
// before the button no move started at all, and Shift pressed during a Meta move brought the
// outline and the zones.
//
// **A zone layout picked on the way stays only with a drop in a zone.** The thumbnail under the
// cursor of an armed drag becomes its screen's zone layout at once (`pickZone`), whose zones are
// the ones shown; a drag that ends anywhere but in a zone -- on the band, at the top edge, where it
// is let go, or back where it began -- puts each screen it picked on back on the zone layout it had
// (`unpick`), unless something else has moved that screen on since. Otherwise a window dragged up
// across the row to the top edge took the screen to the thumbnail on its way, for every drag after.
//
// **The top edge maximizes.** A window let go with the cursor at most TOP_EDGE pixels below the
// top of the usable area of the screen under it -- on a panel along the top too, which is above
// that area -- is maximized, and while the cursor is there the whole area is shown as where it goes
// (`topAt`). That is the compositor's own rule for its own screen-edge maximize, which the engine
// switches off while it tiles (point 4 at the top of engine.mjs), and it holds only when the
// person's own setting for that is on (`core.maximizeAtTop`). It wins over the selector and the
// zones, and holds for every window that can be maximized: a tiled one too, which keeps its place
// in the layout while maximized and takes it again when restored, and a window the tiling never
// takes, whose move is followed for that alone (`never`) -- except while Shift holds it, which is
// the compositor's own tiling, left to it. The screen edges at the sides stay off.
//
// **Every drag that ends, ends the same way** (`finished`): first the window is taken out of any
// KWin tile -- Shift with Esc, and a Shift drop outside KyprX's zones, both leave it in one -- then
// it is held against the snapshot taken when the drag began. A window the tiling never takes is
// the exception, left to the compositor with its outline and its tile: those are KWin's own
// tiling, which such a window may well be meant for; at the top edge it is maximized, and nothing
// more. Back where it started means Esc, and the drag does nothing more -- the engine looks again
// at a tiled window its application had moved out of its zone before it was taken
// (`droppedInPlace`). At the top edge, it is maximized. Over a zone, it is put there and floats.
// Anywhere else, one that asks to tile joins the layout of the screen it is let go on, or, on its
// own, swaps with the tiled window under the cursor or goes back to its place, and any other window
// is counted where it is let go (`engine.mjs`, `dropped`).
//
// **A window is let go where the cursor is, or, dragged by a finger, where its middle is.** A drag
// by touch leaves the cursor where it was before it (measured in a nested KWin 6.8.4), which can be
// on the other screen or at a top edge, and no script is told where the finger is. So a drag the
// cursor takes no part in (`pointed`) ends at the middle of the window (`middle`), which is what
// the compositor goes by, and is neither offered the top edge nor maximized there (`topAt`).
//
// **A resize moves dividers.** Each edge the window's frame moved takes the divider on that side
// of its zone with it, held by MIN_SHARE and by what the neighbours need; the neighbours follow
// every 33 ms while the edge moves when `live` is on. At the end the compositor's last word on
// the window's size may not have arrived yet: on Wayland a size a script writes lands 2 to 7 ms
// later, when the application has drawn it, and the size Esc puts back lands the same way -- Esc
// ended a resize at once, at the size pulled to, and the size put back arrived 6 to 7 ms after
// (both measured; a moved window was already back where it started when its drag ended). So the
// decision waits for the window's next `frameGeometryChanged`, up to 300 ms: back to the snapshot
// is Esc, and the dividers and the neighbours go back too; anything else is kept, and the window
// takes its zone again, on the screen it was resized on (`engine.mjs`, `resized`). A drag that took
// a window out of maximization waits the same way before it is judged: at
// `interactiveMoveResizeStarted` its `maximizeMode` still says maximized (measured: 3). Esc counts
// only on its own -- with Meta still held from a Meta and right-button resize the key is Meta+Esc,
// and the compositor carried the resize on to the release (measured).
//
// While an edge moves, the layout is worked out again from the snapshot each time, never from the
// last step, so a long drag does not drift; the window itself is left to the compositor until it
// is let go.
//
// **The selector** is a row of thumbnails across the top of the screen under the cursor: the whole
// screen, then the zone layouts a drag offers, in the pool's order -- the first twelve, and the
// screen's own after them when it is not among those (`bar` in engine.mjs) -- with the name of the
// one under the cursor, or else of the one shown, under the row. Each screen's row stays as the
// drag first drew it: a thumbnail that took the screen off a zone layout past the first twelve
// would otherwise take that one's thumbnail out from under the cursor, and the row would close up
// and move.
//
// **Manual tiling's layout keys** show the zones of the zone layout they move a screen to, on that
// screen alone, for a moment (`preview`, and main.qml's preview timer), with no selector: the name
// card says the name. A move or a resize that starts takes the zone windows back at once, and the
// timer hides nothing while one is under way -- the zone windows are the drag's then, and a key
// pressed meanwhile arms that drag. A key does reach the script mid-move: Meta+\ pressed for real
// during a Meta and left-button move armed it (measured in the sandbox, on KWin 6.7.5).
//
// `cursorPosChanged` is listened to only while a window moves: the selector's thumbnails, the
// zones and the top edge are hit-tested in JavaScript against the cursor, since the overlays let
// every click and every hover through to the windows below them. That it came at all is how a drag
// with the cursor is told from one by a finger.

import * as G from "./geometry.mjs";

// The gaps of a thumbnail's own small zones, in pixels.
export const THUMB_GAPS = Object.freeze({top: 3, bottom: 3, left: 3, right: 3, between: 3});

// How far below the top of a screen's usable area the cursor may be for a window let go there to
// be maximized: KWin's own rule for its screen-edge maximize, `yroot <= area.y() + 5` against the
// MaximizeArea of the screen under the cursor (read in KWin 6.7's and 6.8's source, `Window::
// checkQuickTilingMaximizationZones`). With KyprX's default gaps the strip lies above every zone
// and above the selector's band, which starts 11 px down.
export const TOP_EDGE = 5;

// What the name under the selector says while the cursor is at the top edge.
export const MAXIMIZE_LABEL = "Maximize";

// Take a window out of whichever of KWin's own tiles holds it. True when one did. Measured in the
// sandbox, in a declarative script: a window has `tile`, a tile has `manage` and `unmanage`, and a
// window put in a tile with `manage` is out of it again, `tile` null, after `unmanage`.
export function untile(w) {
    const tile = w.tile;
    if (!tile) {
        return false;
    }
    if (typeof tile.unmanage === "function") {
        tile.unmanage(w);
    }
    return true;
}

export function create(env, core) {
    const W = env.Workspace;
    const s = {
        disposed: false,
        move: null,
        resize: null,
        commit: null,
        outline: false,
        listening: false,
        drawn: new Map(),
        // The zone window manual tiling's layout keys drew on, until the preview timer runs out.
        preview: null,
    };

    function timer(name) {
        return env.timers && env.timers[name] ? env.timers[name] : null;
    }

    function busy(rec) {
        return (!!s.move && s.move.rec === rec) || (!!s.resize && s.resize.rec === rec)
            || (!!s.commit && s.commit.rec === rec);
    }

    // Whether the compositor has a window being moved or resized, whichever window it is: its
    // `move` or `resize`, which are true from before its `interactiveMoveResizeStarted` to before
    // its `interactiveMoveResizeFinished` (read in KWin 6.7.5's source, `Window`). That they are
    // true as a drag starts is also what `started` rests on, which the sandbox's drags measure.
    function held() {
        const list = W.windows;
        for (let i = 0; !!list && i < list.length; i++) {
            if (list[i].move === true || list[i].resize === true) {
                return true;
            }
        }
        return false;
    }

    function onCursor() {
        if (!s.disposed && s.move) {
            s.move.pointed = true;
            refresh();
        }
    }

    function listen(on) {
        const signal = W.cursorPosChanged;
        if (!signal) {
            return;
        }
        if (on && !s.listening) {
            signal.connect(env.owner, onCursor);
            s.listening = true;
        } else if (!on && s.listening) {
            signal.disconnect(env.owner, onCursor);
            s.listening = false;
        }
    }

    // ------------------------------------------------------------------- what a move shows

    // Whether a move is a tiled window's with automatic tiling: tiled when it began (`started`),
    // and automatic tiling still on, asked each time. Switched off during the drag -- by an answer,
    // which comes whenever the daemon sends one, after Toggle Automatic Tiling as after the Tiling
    // tab's box -- the drag is a free one from then on, as every drag is with automatic tiling
    // off. Switched on during a free drag, the drag stays free, and its drop is judged as the
    // engine judges every drop, by what is on then (`dropped`).
    function tiledNow(m) {
        return m.tiled && core.auto();
    }

    // Whether a move shows the zones, and a drop over one is put there: Shift held, or a free drag
    // armed. And whether it shows the selector: a free drag always, a tiled one with Shift.
    function zonesOn(m) {
        return !m.never && (m.latch || (!tiledNow(m) && m.armed));
    }

    function selectorOn(m) {
        return !m.never && (!tiledNow(m) || m.latch);
    }

    // The selector on a surface's screen: the move's own list for it -- each screen's row as the
    // drag first drew it -- and its thumbnails.
    function rowOf(surface, area, output, m) {
        const list = m.bars.get(surface.key) || core.bar(surface);
        m.bars.set(surface.key, list);
        const screen = G.rectOf(output.geometry);
        return {list: list, thumbs: G.thumbnails(area, list.length,
                                                 screen.height > 0 ? screen.width / screen.height
                                                     : 0)};
    }

    // The surface of a screen the tiling lays out, with its usable area, or null: a screen kept
    // out of the tiling offers no zones and no selector.
    function tiledArea(output) {
        const surface = output ? core.surfaceOfOutput(output) : null;
        if (!surface || core.ignored(surface)) {
            return null;
        }
        const area = core.areaOf(surface.output, surface.desktop);
        return area ? {surface: surface, area: area} : null;
    }

    // The usable area a window let go at the cursor would be maximized to, or null: within
    // TOP_EDGE of the top of the usable area of the screen under the cursor, while the person's
    // own setting for the top edge is on, for a window that can be maximized -- and not for a
    // window the tiling never takes while Shift holds it, which is KWin's own tiling. On a screen
    // kept out of the tiling too: the compositor's own top edge is off there as well. And only once
    // the cursor has moved with the window (`pointed`): resting at a top edge while a finger drags
    // it, it says nothing of where the window goes.
    function topAt(cursor, m) {
        if (!m.pointed || (m.never && m.latch) || !core.maximizeAtTop()
                || m.rec.w.maximizable === false) {
            return null;
        }
        const output = core.outputAt(cursor);
        const surface = output ? core.surfaceOfOutput(output) : null;
        const area = surface ? core.areaOf(surface.output, surface.desktop) : null;
        return area && cursor.y <= area.y + TOP_EDGE ? area : null;
    }

    // A free drag armed by the cursor coming into the selector's band on the screen under it once
    // it has been under the band: below the band's foot on a screen with a selector, or anywhere
    // on one with none. The rest of a screen above that foot -- the band, and the strip above it
    // and beside it -- neither arms a drag that has not been under it nor counts as under, so a
    // drag that starts there arms only once the cursor has gone below the band and come back up
    // into it. Counting only the band itself as not under is not enough: the band starts 11 px
    // below the top of the usable area (`THUMB.margin` less `G.band`'s pad), so a maximized
    // window taken by the top pixels of its title bar and pulled straight down crosses the band
    // and arms -- measured in the sandbox on KWin 6.7.5: two zone windows on the way down, and the
    // window let go took a zone -- and one taken beside the row and pulled down at a slant across
    // the band's corner does too, the row being narrower than the title bar (the engine
    // harness's `freeDrag`).
    function arm(m, cursor, at) {
        const here = tiledArea(at);
        const band = here ? G.band(rowOf(here.surface, here.area, at, m).thumbs) : null;
        if (!band || cursor.y >= band.y + band.height) {
            m.outside = true;
        } else if (m.outside && G.contains(band, cursor)) {
            m.armed = true;
        }
    }

    // A thumbnail's zone layout made its screen's, with the one the screen had before the move's
    // first pick there kept, and the one picked: `unpick` goes back to the first only while the
    // screen is still on the second.
    function pickZone(m, surface, id) {
        const was = m.picked.get(surface.key);
        m.picked.set(surface.key, {surface: surface, before: was ? was.before : surface.zone,
                                   after: id});
        surface.zone = id;
    }

    function unpick(picked) {
        if (!picked) {
            return;
        }
        picked.forEach(function (p) {
            if (p.surface.zone === p.after) {
                p.surface.zone = p.before;
            }
        });
        picked.clear();
    }

    // ------------------------------------------------------------------- the overlays

    function overlays() {
        return env.overlays ? env.overlays() : [];
    }

    // What one screen shows during a move: on the screen under the cursor (`here`), the selector
    // when the move shows it, from the move's own rows (`rowOf`), and the name of the zone layout
    // shown, which is the one under the cursor when the cursor is on a thumbnail of an armed drag;
    // the zones of its surface's zone layout, when the move shows them; and at the top edge
    // (`top`, the cursor's screen's only), the area the window would be maximized to, in their
    // place.
    function viewOf(output, cursor, here, m, top) {
        const none = {zones: [], cells: [], thumbs: [], trees: [], hovered: -1,
                      hoveredThumb: -1, current: -1, label: ""};
        const tiling = tiledArea(output);
        const zones = zonesOn(m);
        let list = [];
        let thumbs = [];
        let hoveredThumb = -1;
        if (tiling && here && selectorOn(m)) {
            const row = rowOf(tiling.surface, tiling.area, output, m);
            list = row.list;
            thumbs = row.thumbs;
            if (zones && !top) {
                hoveredThumb = G.hit(thumbs, cursor);
                if (hoveredThumb >= 0) {
                    pickZone(m, tiling.surface, list[hoveredThumb].id);
                }
            }
        }
        const trees = list.map(function (z) { return z.tree; });
        const zone = tiling ? core.zoneOf(tiling.surface) : null;
        const current = zone ? list.findIndex(function (z) { return z.id === zone.id; }) : -1;
        if (top) {
            return {zones: [top], cells: [top], thumbs: thumbs, trees: trees, hovered: 0,
                    hoveredThumb: -1, current: current, label: MAXIMIZE_LABEL};
        }
        if (!tiling) {
            return none;
        }
        const cells = zones ? G.cells(zone.tree, tiling.area, core.gaps()) : [];
        const onSelector = thumbs.length > 0 && G.contains(G.band(thumbs), cursor);
        return {zones: zones ? G.zoneRects(zone.tree, tiling.area, core.gaps()) : [], cells: cells,
                thumbs: thumbs, trees: trees,
                hovered: here && !onSelector ? G.hit(cells, cursor) : -1,
                hoveredThumb: hoveredThumb, current: current,
                label: here ? String(zone.name) : ""};
    }

    function assign(overlay, name, value) {
        let drawn = s.drawn.get(overlay);
        if (!drawn) {
            drawn = {};
            s.drawn.set(overlay, drawn);
        }
        const text = JSON.stringify(value);
        if (drawn[name] !== text) {
            drawn[name] = text;
            overlay[name] = value;
        }
    }

    function draw(overlay, view, origin) {
        assign(overlay, "zones", view.zones.map(function (r) { return G.relative(r, origin); }));
        assign(overlay, "hovered", view.hovered);
        assign(overlay, "thumbs", view.thumbs.map(function (t, i) {
            return {x: t.x - origin.x, y: t.y - origin.y, width: t.width, height: t.height,
                    zones: G.zoneRects(view.trees[i], {x: 0, y: 0, width: t.width,
                                                       height: t.height}, THUMB_GAPS)};
        }));
        assign(overlay, "hoveredThumb", view.hoveredThumb);
        assign(overlay, "currentThumb", view.current);
        assign(overlay, "label", view.label);
        assign(overlay, "shown", view.zones.length > 0 || view.thumbs.length > 0);
    }

    function hide(overlay) {
        assign(overlay, "shown", false);
        assign(overlay, "hovered", -1);
        assign(overlay, "hoveredThumb", -1);
    }

    function hideAll() {
        overlays().forEach(hide);
    }

    // The zone under the cursor as it is now, on the screen it is on: the rectangle a window let
    // go there is given, or null.
    function zoneAt(cursor, m) {
        const output = core.outputAt(cursor);
        if (!output) {
            return null;
        }
        const view = viewOf(output, cursor, true, m, null);
        return view.hovered >= 0 ? view.zones[view.hovered] : null;
    }

    function refresh() {
        const m = s.move;
        if (!m) {
            return;
        }
        const cursor = core.cursor();
        const at = core.outputAt(cursor);
        if (!m.never && !tiledNow(m)) {
            arm(m, cursor, at);
        }
        const top = topAt(cursor, m);
        if (!top && !zonesOn(m) && !selectorOn(m)) {
            if (m.active) {
                hideAll();
            }
            m.active = false;
            return;
        }
        m.active = true;
        overlays().forEach(function (overlay) {
            const output = overlay.output;
            if (!output) {
                return;
            }
            const here = !!at && String(output.name) === String(at.name);
            draw(overlay, viewOf(output, cursor, here, m, here ? top : null),
                 G.rectOf(output.geometry));
        });
    }

    // ------------------------------------------------------------------- manual tiling's keys

    // The zones of the zone layout a screen offers now, on that screen alone, with no selector and
    // no name, until the preview timer runs out. Not while a move is under way -- that one's zone
    // windows show the screen's zone layout as it is, so they are drawn again, and a free drag is
    // armed by the key: its zones are what the key changed, and the zone layout it moved the
    // screen to is the person's choice, which no drop puts back -- nor while a resize is, which can
    // only be one that began before automatic tiling was switched off; and not without the timer
    // that takes them away. So the zone windows are never the preview's while a window is held,
    // and the timer has nothing of a drag's to hide. One at a time: the keys pressed on another
    // screen take them from the first.
    function preview(surface) {
        if (s.move) {
            if (!s.move.never && !tiledNow(s.move)) {
                s.move.armed = true;
            }
            s.move.picked.delete(surface.key);
            refresh();
            return;
        }
        const t = timer("preview");
        if (!t || s.resize) {
            return;
        }
        const overlay = overlays().find(function (o) {
            return !!o.output && String(o.output.name) === surface.output;
        }) || null;
        const area = overlay ? core.areaOf(surface.output, surface.desktop) : null;
        if (!area) {
            return;
        }
        if (s.preview && s.preview !== overlay) {
            hide(s.preview);
        }
        const origin = G.rectOf(overlay.output.geometry);
        assign(overlay, "zones", G.zoneRects(core.zoneOf(surface).tree, area, core.gaps())
            .map(function (r) { return G.relative(r, origin); }));
        assign(overlay, "hovered", -1);
        assign(overlay, "thumbs", []);
        assign(overlay, "hoveredThumb", -1);
        assign(overlay, "currentThumb", -1);
        assign(overlay, "label", "");
        assign(overlay, "shown", true);
        s.preview = overlay;
        t.restart();
    }

    function endPreview() {
        const t = timer("preview");
        if (t) {
            t.stop();
        }
        if (s.preview) {
            hide(s.preview);
            s.preview = null;
        }
    }

    // ------------------------------------------------------------------- the end of a drag

    function decide() {
        const c = s.commit;
        if (!c) {
            return;
        }
        s.commit = null;
        const t = timer("commit");
        if (t) {
            t.stop();
        }
        if (!core.on()) {
            unpick(c.picked);
            return;
        }
        const now = G.rectOf(c.rec.w.frameGeometry);
        const back = G.near(now, c.start);
        if (back || !c.drop || !c.drop.zone) {
            unpick(c.picked);
        }
        if (c.kind === "resize") {
            core.adjust(c.key, c.slot, back ? c.had
                : G.resized(c.tree, c.area, c.gaps, c.path, c.start, now, c.minOf));
            core.resized(c.rec, c.key);
        } else if (!back) {
            core.dropped(c.rec, c.drop);
        }
    }

    function wait(commit) {
        s.commit = commit;
        const t = timer("commit");
        if (t) {
            t.restart();
        } else {
            decide();
        }
    }

    function clear() {
        if (s.move) {
            unpick(s.move.picked);
        }
        if (s.commit) {
            unpick(s.commit.picked);
        }
        s.move = null;
        s.resize = null;
        s.commit = null;
        s.preview = null;
        listen(false);
        hideAll();
        ["live", "commit", "preview"].forEach(function (name) {
            const t = timer(name);
            if (t) {
                t.stop();
            }
        });
    }

    // Where a window let go by a finger is let go: its middle, on the screen the compositor has it
    // on, which is the nearest one for a middle off every screen.
    function middle(w) {
        return G.heldIn(G.rectOf(w.output.geometry), G.middleOf(G.rectOf(w.frameGeometry)));
    }

    // A moved window let go: held against where it started, at once, or once the compositor has
    // said its last word on a window the drag took out of maximization (`wait`).
    function letGo(rec, m, drop) {
        if (m.maximized) {
            wait({kind: "move", rec: rec, start: m.start, drop: drop, picked: m.picked});
        } else if (!G.near(G.rectOf(rec.w.frameGeometry), m.start)) {
            if (!drop.zone) {
                unpick(m.picked);
            }
            core.dropped(rec, drop);
        } else {
            unpick(m.picked);
            core.droppedInPlace(rec);
        }
    }

    return {
        busy: busy,

        // Whether any window is held: a move or a resize under way, of any window at all, or one
        // of the tiling's still being judged after it ended. The engine sends no window to another
        // desktop meanwhile -- a switch of desktop under the person's hand would take the screen
        // from what they are dragging, and the compositor takes the window being moved or resized
        // along to the desktop switched to (read in KWin 6.7.5's source,
        // `Workspace::updateWindowVisibilityOnDesktopChange`; not measured). The compositor is
        // asked (`held`) because this module holds only what the tiling takes part in: a move of
        // a window the tiling never takes while the top edge does not maximize, a resize of a
        // floating window -- KyprX's settings window among them -- and a resize on a screen kept
        // out of the tiling leave nothing here.
        busyAny: function () {
            return !!s.commit || held();
        },

        started: function (rec) {
            if (s.disposed) {
                return;
            }
            // Whatever is dragged, the zones a layout key showed go.
            endPreview();
            if (!core.on()) {
                return;
            }
            const w = rec.w;
            // A window the tiling never takes is followed only as it moves, and only while a drop
            // at the top edge maximizes: that is all KyprX does with it.
            const never = core.kindOf(rec) === "never";
            if (never && (w.move !== true || !core.maximizeAtTop())) {
                return;
            }
            // A drag that starts while the last one is still being judged settles that one first.
            if (s.commit) {
                decide();
            }
            const start = G.rectOf(w.frameGeometry);
            if (w.move === true) {
                s.move = {rec: rec, start: start, maximized: core.keepsSlot(rec), never: never,
                          tiled: !never && core.auto() && core.kindOf(rec) === "tile",
                          latch: s.outline, armed: false, outside: false, picked: new Map(),
                          active: false, bars: new Map(), pointed: false};
                listen(true);
                refresh();
            } else if (w.resize === true) {
                const snap = core.snapshot(rec);
                if (snap) {
                    s.resize = Object.assign(snap, {rec: rec, start: start, pending: null});
                }
            }
        },

        stepped: function (rec, geometry) {
            const r = s.resize;
            if (s.disposed || !r || r.rec !== rec) {
                return;
            }
            const now = G.rectOf(geometry || rec.w.frameGeometry);
            r.pending = G.resized(r.tree, r.area, r.gaps, r.path, r.start, now, r.minOf);
            const t = timer("live");
            if (core.live() && t && !t.running) {
                t.start();
            }
        },

        finished: function (rec) {
            if (s.disposed) {
                return;
            }
            if (!core.on()) {
                clear();
                return;
            }
            const m = !!s.move && s.move.rec === rec ? s.move : null;
            // A window the tiling never takes is left to the compositor, KWin's own tiles and all:
            // at the top edge it is maximized, and that is all. One in a KWin tile at the drop was
            // let go with Shift, which is that tiling's.
            if (m && m.never) {
                s.move = null;
                listen(false);
                hideAll();
                if (rec.w.tile) {
                    m.latch = true;
                }
                const cursor = core.cursor();
                if (topAt(cursor, m)) {
                    letGo(rec, m, {cursor: cursor, maximize: true, zone: null});
                }
                return;
            }
            if (!busy(rec) && core.kindOf(rec) === "never") {
                return;
            }
            const kwinTile = untile(rec.w);
            if (m) {
                s.move = null;
                listen(false);
                hideAll();
                if (kwinTile) {
                    m.latch = true;
                }
                s.outline = false;
                const cursor = m.pointed ? core.cursor() : middle(rec.w);
                const top = topAt(cursor, m);
                letGo(rec, m, {cursor: cursor, maximize: !!top,
                               zone: !top && zonesOn(m) ? zoneAt(cursor, m) : null});
            } else if (s.resize && s.resize.rec === rec) {
                const r = s.resize;
                s.resize = null;
                const t = timer("live");
                if (t) {
                    t.stop();
                }
                wait(Object.assign(r, {kind: "resize"}));
            }
        },

        // Every `frameGeometryChanged` of a window the engine knows passes here first. True when
        // the drag has it: the window is the person's while they hold it.
        geometryChanged: function (rec) {
            if (s.disposed) {
                return false;
            }
            if (s.commit && s.commit.rec === rec) {
                decide();
                return true;
            }
            return busy(rec);
        },

        // KWin's outline, for Shift. Made invisible during a move KyprX shows its zones for, and
        // left to the compositor for a window the tiling never takes.
        outlineAdded: function (w) {
            if (s.disposed || !core.on()) {
                return;
            }
            s.outline = true;
            if (s.move) {
                if (!s.move.never) {
                    w.opacity = 0;
                }
                s.move.latch = true;
                refresh();
            }
        },

        outlineRemoved: function () {
            if (s.disposed) {
                return;
            }
            s.outline = false;
            if (s.move && s.move.rec.w.move === true) {
                s.move.latch = false;
                refresh();
            }
        },

        liveTick: function () {
            const r = s.resize;
            if (s.disposed || !r || !r.pending || !core.on()) {
                return;
            }
            core.adjust(r.key, r.slot, r.pending);
            core.schedule(r.key);
        },

        commitTick: function () {
            if (!s.disposed) {
                decide();
            }
        },

        preview: function (surface) {
            if (!s.disposed) {
                preview(surface);
            }
        },

        // The preview timer ran out. A move or a resize that started since has taken the preview
        // away already (`started`), and then nothing is left here to hide.
        previewTick: function () {
            if (s.disposed || !s.preview) {
                return;
            }
            hide(s.preview);
            s.preview = null;
        },

        forget: function (rec) {
            if (busy(rec)) {
                clear();
            }
        },

        cancel: clear,

        dispose: function () {
            clear();
            s.disposed = true;
        },

        peek: function () {
            return {move: s.move ? {id: s.move.rec.id, latch: s.move.latch, active: s.move.active,
                                    armed: s.move.armed, never: s.move.never}
                    : null,
                    resize: s.resize ? s.resize.rec.id : "", commit: s.commit ? s.commit.kind : "",
                    listening: s.listening, outline: s.outline,
                    preview: s.preview && s.preview.output ? String(s.preview.output.name) : ""};
        },
    };
}

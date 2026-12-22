**[kyprx](../README.md) › Docs › Modules › Compositor script › kwin-script**

# kwin-script

KyprX's compositor script: a KWin declarative script that tiles the windows, draws the zones a drag
offers and the names shown on screen, registers KyprX's keys, and tells KyprX's background service
about the windows; the service resolves its settings and answers them over the bus.

| | |
|---|---|
| **Package id** | `kyprx` (`KPlugin.Id` in [`metadata.json`](metadata.json)); KWin's switch for it is `kyprxEnabled` in `kwinrc [Plugins]` |
| **Kind** | a `KWin/Script` package in QML (`X-Plasma-API`: `declarativescript`) |
| **Entry file** | [`main.qml`](contents/ui/main.qml), which KWin loads |
| **Engine** | [`engine.mjs`](contents/code/engine.mjs), with [`drag.mjs`](contents/code/drag.mjs), [`geometry.mjs`](contents/code/geometry.mjs) and [`rules.mjs`](contents/code/rules.mjs) |
| **How it is installed** | as a link to this folder by KyprX's installer, as a copy by its packages (where); KWin loads it at login |
| **Contract with the service** | `compositor-script-contract` |
| **Documentation** | Compositor script |
| **Publishing it alone** | Making Kypr from it |
| **Tests** | `tests/test_script_qml.py` (with `tests/qml/`), `tests/test_engine_logic.py` (with `tests/engine_harness.mjs`), `tests/test_script_contract.py`, `tests/test_window_report.py` |
| **Licence** | GPL-3.0-or-later, as `metadata.json` says and KyprX's `REUSE.toml` declares |

## What travels and what is KyprX's

The tiling itself talks to nothing but KWin and the object `main.qml` hands it (`env`), and reads
its settings from the text it is handed (`answer`). What ties the package to KyprX is the glue
around it.

| File | Portable | KyprX's in it |
|---|---|---|
| [`engine.mjs`](contents/code/engine.mjs) | yes: the tiling, the keys' steps, the desktops made for a window that finds no room | the action ids in `ACTIONS` (`KyprX*`); Toggle Automatic Tiling asks `env.toggleAutomaticTiling()`, which `main.qml` answers |
| [`drag.mjs`](contents/code/drag.mjs) | yes: a window dragged into a zone, the selector, the top edge | nothing |
| [`geometry.mjs`](contents/code/geometry.mjs) | yes: rectangles from a layout, dividers, room | nothing |
| [`rules.mjs`](contents/code/rules.mjs) | yes: which windows are tiled, float or are left alone | nothing: the lists arrive in the answer |
| [`ZoneOverlay.qml`](contents/ui/ZoneOverlay.qml) | yes: the zones and the selector, one window per screen | its title, `KyprX zones` |
| [`NameWindow.qml`](contents/ui/NameWindow.qml) | yes: the name card, one window per screen | its title, `KyprX name` |
| [`DrawnWindow.qml`](contents/ui/DrawnWindow.qml) | yes: a window nobody sees kept drawn for a moment, so that it takes the size it is given | nothing |
| [`main.qml`](contents/ui/main.qml) | its connections to `Workspace` and `Options`, its timers, the windows per screen and `env` | every `DBusCall` (the service's `Report`, `Tiling`, `ShowCheatsheet`, `ShowWallpaper`, `ShowSettings`, `ToggleAutomaticTiling`), the handlers' `KyprX*` names, texts and keys, `scriptVersion` |
| [`watcher.mjs`](contents/code/watcher.mjs) | no | all of it: the window reports the service reads |
| [`metadata.json`](metadata.json) | no | the id, name, icon and version |

## How it runs

KWin loads `main.qml` at login and keeps what it compiled of it, and of every module, for the
whole session. `main.qml` builds `env`, starts the engine and the watcher, reports every open window
and asks the service for its settings (`Tiling`). Until the first answer the engine places nothing
and its keys do nothing; each answer after it is acted on when its text differs from the last one.
The calls, the actions and the answer's fields are on
The contract with the daemon.

## Gotchas

- **An edit reaches the compositor at the next login.** KWin keeps the compiled script for the
  session; reloading it does not read the files again
  (How a change reaches the compositor).
- **The folder, the id and the action names stay as they are**: why, and what a standalone copy
  changes instead, is on
  Making Kypr from it.
- **Without the service the script tiles nothing**, and its keys stay grabbed: its settings come
  only from the service's answer, and it reads no config of its own.
- **Every `connect` names `env.owner`, and no module keeps state at its top**: KWin keeps one QML
  engine for the session, so either outlives the script
  (KWin scripting).

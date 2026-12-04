# ModMux.log, the game's log, console (REPORT)
Everything ModMux found is also written as plain text to `modSettings/FS25_ModMux/ModMux.log` and summed up in the game's
log. Console commands let a dedicated server's admin read and set the same things. A notification a few seconds into
play points at what needs a look. Other mods reach ModMux through the global `g_modMux`.

## ModMux.log
- **REPORT-001** ModMux.log is written on ModMux's first update after the mission loaded, whenever a verdict changes
  (see EVID-003), when the map is left, and by `modMuxReport`.
- **REPORT-002** It starts with `ModMux <version> report, <date>` and `Mods: <n> active, ModMux loaded as number <p>`,
  then the early-mods line (when ModMux isn't first), `SAFE MODE: <reason>. No conflict was rewired, nothing parked, no
  timers.` in safe mode, `SAVES BLOCKED: this savegame had farms and loaded with none.` when saves are blocked, the hook
  recorder line (on or off, hooks recorded, by mods, the owner reading) and one line per scan.
- **REPORT-003** Then `CONFLICTS: <n>` and for each conflict `[<kind>] <title>  (<mods>)`, its explanation lines and, when
  a lever had a plan for it, `This load: <plan> (<status>)`.
- **REPORT-004** Then, when there are any: `PARKED: <mods>`; `KEYS: <n> shared by mods, <m> shared with the game` with one
  line per clash `- [controller ]<keys>: <action> (<mod|game>), ...`; `ERRORS: <e> errors, <w> warnings from <m> mods ...`
  with the entries grouped under `<title> (<mod>)` or `Game / not attributed` as `[<level> x<count>] <text>`;
  `REVIEW: <n>` with every finding (dismissed ones marked `(dismissed)`) and its evidence lines.

## The game's log
- **REPORT-010** When its scripts have loaded ModMux prints `[ModMux] <version> loaded at position <p> of <n> mods,
  <levers on | SAFE MODE (<reason>)>, hook recorder <on|off>, <owner reading>`, and when mods load before it the
  early-mods line.
- **REPORT-011** The early-mods line is `<n> mod(s) loaded before ModMux (<the first 5 names> +<more>): changes they made
  with Utils can't be seen. ModMux loads first when its zip is named FS25_0_ModMux.zip.`; early mods are the active mods
  (not DLCs) whose name sorts before ModMux's (case ignored), and ModMux's place is their count plus one.
- **REPORT-012** After the mission work ModMux prints `[ModMux] <n> conflicts (<a> serious, <b> may block, <c> shared),
  <r> rewired this load, <p> mods parked, report in modSettings/FS25_ModMux/ModMux.log` and one line
  `[ModMux]   lost changes in <id>: <mods>` per lost conflict.

## Console
- **REPORT-020** At its `loadMap` ModMux adds the console commands `modMux`, `modMuxReport`, `modMuxPick`, `modMuxPark`
  and `modMuxLevers`, and removes them when the map is left.
- **REPORT-021** `modMux` answers `ModMux: <n> conflicts, <p> changes wait for the next load[, SAFE MODE (<reason>)]` and
  one line per conflict `  [<kind>] <id>: <mods> -> <plan for the next load>`.
- **REPORT-022** `modMuxPick <id> <mod|shared|default>` sets the pick for the next load: an unknown id or a type conflict
  answers `Unknown conflict id (see 'modMux'): <id>`, a locked one `Locked: <id>`; `default` or no choice clears the pick,
  `shared` sets the shared chain, a mod name (case ignored) must be one of the conflict's mods (else `Not in this
  conflict: <name>`); a saved pick answers `Saved, applies on the next load: <plan>`.
- **REPORT-023** `modMuxPark <mod> [off]` parks the mod from the next load, or with `off` lets it run again, and answers
  `<mod> is parked on the next load` / `<mod> runs normally on the next load`; an unknown mod answers `Unknown mod: <name>`.
- **REPORT-024** `modMuxLevers on|off` turns the levers on or off from the next load (`Levers on from the next load`,
  `Levers off from the next load`); anything else answers `modMuxLevers on|off`.
- **REPORT-025** `modMuxReport` writes ModMux.log and answers `Written: <path>`, or `Could not write <path>` when the
  file can't be made.

## Notifications
- **REPORT-030** 8 s of play after the mission loaded, ModMux shows once: a critical notification when saves are blocked;
  a critical safe mode notification for the reasons killSwitch, lastLaunch and abnormal (not for suspended levers); and,
  only with the option "Warning on screen at start", a critical notification with the number of flat findings that
  aren't dismissed (see REV-041), or else an info notification with the number of lost conflicts. A lost change also
  makes a flat finding against the mod that blocks it (else the other mods in its chain), so the info notification
  shows once the player dismissed those findings on REVIEW, or when no other mod could be named.
- **REPORT-031** A minute of play after the mission loaded, ModMux starts the HUD scan once, when the option is on and it
  isn't a dedicated server.
- **REPORT-032** No notification is shown on a dedicated server.

## For other mods
- **REPORT-040** The game's global `g_modMux` offers `version`, `registerLiveSetting(def)` (see LIVE-001),
  `isSafeMode()` and `getConflictCount()`.

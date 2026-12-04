# Safety (SAFE)
ModMux must never be the reason a game doesn't start or a savegame is damaged. A start marker tells whether the last
start finished, a start that didn't makes the next one run with every lever off, a file switches everything off by
hand, a savegame that loads without its farms can't be saved, and ModMux's own errors never reach the game.

## Boot marker
- **SAFE-001** The boot marker is `modSettings/FS25_ModMux/boot.xml`: `<modMuxBoot state="..." date="..." levers="..."/>`.
- **SAFE-002** On ModMux's first update after the mission loaded, outside safe mode, when the load has anything
  structural to do (picks, rankings, parked mods or the timers) and saves aren't blocked, the marker becomes `loading`
  with the number of plans and parked mods.
- **SAFE-003** `loading` becomes `ok` after 10 s of play (counted by the game's frame time, or in real time since the
  mission loaded), and when the map is left after the mission had loaded.

## Safe mode
- **SAFE-010** A start that finds the marker `loading` (the last start didn't finish: reason `lastLaunch`) or `abnormal`
  (reason `abnormal`) runs in safe mode, sets `leversSuspended` in settings.xml, and sets the marker back to `ok`.
- **SAFE-011** With `MODMUX_SAFE_MODE.txt` in `modSettings/FS25_ModMux/` the start runs in safe mode (reason
  `killSwitch`) and doesn't install the hook recorder, the save guard or the error watch, and puts no counters on
  functions.
- **SAFE-012** With `leversSuspended` set (and no other reason) the start runs in safe mode with the reason `suspended`.
- **SAFE-013** In safe mode no chain is rebuilt, nothing is parked and no timers are installed; the scans, conflicts,
  REVIEW, the report and (except with the kill switch) the evidence still run.
- **SAFE-014** Turning the levers back on clears `leversSuspended`, switching them all off sets it; either takes effect
  at the next load.

## Abnormal loads
- **SAFE-020** On the server, when the savegame's `farms.xml` lists at least one farm (a `farm` with a `farmId` above 0
  or none) and the game came up with no farm (the spectator farm doesn't count), saves are blocked for this session, the
  marker becomes `abnormal` and an error is logged. A client, or a game without a savegame folder, is never checked.
- **SAFE-021** While saves are blocked, `FSBaseMission.saveSavegame` doesn't save: it logs a warning and shows a critical
  notification "not saved". Otherwise the game's save runs with all its arguments and return values.

## ModMux's own errors
- **SAFE-030** A step of ModMux's own work that stops with an error (boot, the scans, the mission work, settings, key
  bindings, the evidence read while playing, when the page opens or when the map is left, the report written when the
  map is left) is logged
  as `[ModMux] <step> stopped with an error, ModMux carries on without it: <error>`, noted, and skipped: the error never
  reaches the game or the other mods.
- **SAFE-031** A game without the `coroutine` library runs each step directly: it works the same, but an error in it is
  not caught.

## What ModMux writes
- **SAFE-040** ModMux writes only into `modSettings/FS25_ModMux/` in the game's profile folder: settings.xml,
  profiles.xml, boot.xml, evidence.xml and ModMux.log.

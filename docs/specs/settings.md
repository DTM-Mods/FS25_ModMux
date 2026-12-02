# Settings (SET)
What the player decided is kept in `modSettings/FS25_ModMux/settings.xml`: the setup (rankings, picks, parked mods, live
values) and a few options. A load runs with the setup as it was when the load started; every change made while playing
waits for the next load.

## Defaults
- **SET-001** Without a settings file ModMux starts with no ranking, no category rankings, no picks, nothing parked, no
  live values, nothing dismissed, and the options warning on screen on, frame budget 60 fps, timers on, HUD scan a minute
  into play on, levers not suspended.

## settings.xml
- **SET-010** settings.xml is `<modMux version="1">` with `options` (warnOnScreen, perfProbes, hudAutoScan,
  leversSuspended, budgetFps), `rank/mod(i)#name` (highest first), `categories/category(i)#name` with `mod(j)#name`
  (empty rankings left out, categories in name order), `picks/pick(i)` with `#slot` (the conflict id), `#mode` and `#mod`
  (in id order), `hibernate/mod(i)#name` (parked mods, in name order), `live/setting(i)` with `#id` and `#value`, and
  `dismissed/item(i)#id`; reading it back gives the same settings.
- **SET-011** When settings.xml is read, a pick whose mode is neither `winner` nor `shared` is dropped and an option that
  is missing keeps its default.
- **SET-012** Every change made on the page or with a console command is written to settings.xml at once.

## This load and the next
- **SET-020** A load runs with a copy of the setup (and the timers switch) taken when ModMux started; changes made after
  that only take effect at the next load.
- **SET-021** The number of changes waiting for the next load counts each conflict whose plan differs from this load's,
  each mod whose parking differs, the timers switch when it differs, and the levers switch when it differs from whether
  this load runs in safe mode (not with the kill switch).
- **SET-022** Two setups are the same when their overall ranking, their non-empty category rankings, their picks and their
  parked mods are the same (live values don't count).

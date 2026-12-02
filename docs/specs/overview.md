# The OVERVIEW tab (OV)
Where to start: one line per area with what was found, a verdict and a button that opens the area, and what waits for
the next load, with Undo all.

## Rows
- **OV-001** The rows, in this order: Safe mode (only in safe mode, verdict Broken, with Levers back on when the levers
  are suspended and it isn't the kill switch), Mod fights, Key clashes, Errors, Hints, Performance (when timers are off
  it says so; otherwise only when a mod was measured), Waiting for the next load, What ModMux sees.
- **OV-002** Mod fights: `<n> broken, <m> to check` (Broken) when a pair overwrites, `<m> to check` (Check) when a pair
  may overwrite, else Nothing (Fine); the details list up to 8 such pairs and how many more pairs share functions
  without a problem.
- **OV-003** Key clashes: `<n> between mods` (Check) or Nothing (Fine), up to 8 clashes in the details. Errors: `<n>
  mod(s) with errors` (Broken), `<n> mod(s) with warnings` (Check) or Nothing (Fine), only mods counted, the ones with
  most errors first. Hints: `<n> hint(s)` (Check) or Nothing (Fine), up to 8 titles. Performance: `Slowest: <mod>,
  <n.nn> ms`, Check when it takes 10 % or more of the frame budget, up to 6 mods in the details.
- **OV-004** What ModMux sees: `<watched> of <active> mods watched`, Check when mods load before ModMux (named in the
  details).
- **OV-005** Open (first button) goes to the area's tab: Mod fights to CONFLICTS in WHO BEATS WHOM, the others to KEYS,
  ERRORS, REVIEW and PERFORMANCE.

## Waiting for the next load
- **OV-010** The changes waiting for the next load are listed in words: per function `<function in words>: <Not set |
  Shared chain | <mod> wins>` (in id order), `Ranking: <mods joined by >>` or `Ranking cleared`, `Ranking in
  <category>: <mods or ->`, `Park <mod>` / `Unpark <mod>`, `Timers on` / `Timers off`, `All levers off` / `Levers back
  on`. The row says `<n> change(s)` (Check) or Nothing (Fine).
- **OV-011** Undo all (first button, after a confirmation, when something waits) sets the rankings, picks, parked mods
  and the timers switch back to what this load runs with, and the levers switch to whether this load is in safe mode
  (not with the kill switch), and saves.

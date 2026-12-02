# Hints (REV)
The REVIEW tab lists things worth a look, each with its evidence: two copies of one mod, pairs listed as incompatible,
mods whose changes another mod switches off, and mods drawing on the same part of the screen. A hint the player
dismissed stays hidden until restored.

## Findings
- **REV-001** Two or more active mods (not DLCs, not ModMux) are a possible duplicate when their file names are the same
  once lowercased and stripped of `.zip`, a ` (n)` copy number, a copy, update, old, new or backup suffix and a version
  suffix (`_v2`, `-1.2`); or when their titles are the same once lowercased and stripped of "fs25", version numbers and
  everything but letters and digits; or when their files have the same hash.
- **REV-002** A duplicate finding's id is `duplicate:<names in order, joined by |>` (one per set of mods), its evidence
  one line per mod `<name>: <title>, version <v>, by <author>` and the reason (same file name, same title, identical
  files).
- **REV-010** Known incompatible pairs are read from the shipped `config/knownIncompatible.xml` and from the player's
  `modSettings/FS25_ModMux/knownIncompatible.xml` (`<knownIncompatible><pair a="..." b="..." reason="..."/>`); a pair
  whose two mods are active (names with case ignored) is a finding `incompatible:<a>|<b>` (names in order) with the
  reason as evidence.
- **REV-020** For every lost change ModMux names the mod that switches it off: the mod whose plain replacement blocks it,
  else every other mod in the function's chain. One finding per pair, `hard:<mod whose change is lost>><mod>`, lists the
  functions (at most 8 shown, then `... and <n> more`).
- **REV-030** After a HUD scan, two mods whose rectangles overlap by at least 0.0004 of the screen in all are a finding
  `hud:<a>|<b>` that says where the largest overlap is (left below 0.33, right above 0.66, else center; bottom below
  0.33, top above 0.66, else middle) and how much of the screen overlaps (`<n.n> %`).
- **REV-031** The scan state is "not run yet", "running" or "done", shown above the list.

## Order, dismissing, the start warning
- **REV-040** Findings are listed incompatible pairs first, then mods switching each other off, then duplicates, then HUD
  overlaps; dismissed ones only when shown.
- **REV-041** Incompatible pairs and mods switching each other off are "flat": the start warning counts the flat
  findings that aren't dismissed (see REPORT-030).

## The REVIEW tab
- **REV-050** One row per finding: its title (`Possible duplicate: <names>`, `Known incompatible: <a> and <b>`, `<mod>
  switches off changes of <mod>`, `HUD overlap: <a> and <b>`), its kind, its mods and "Dismissed" when it is; flat ones
  red, others yellow, dismissed gray. The details list the evidence and what to do.
- **REV-051** Dismiss / Restore (first button) hides or shows a finding by id (saved); Show dismissed / Hide dismissed
  (second) switches the list; Scan HUD (third) starts a HUD scan and tells the player to close the menu, offered when
  timers are installed and no scan is running.

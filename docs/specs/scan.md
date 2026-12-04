# Finding conflicts (SCAN)
ModMux loads before the mods it watches and puts a recorder around the game's `Utils` helpers, so every hook a mod makes
is recorded as it is made. Scans then walk every class, take each changed function apart into its layers, and find the
changes that are gone (lost) or sit inside another mod's own version of the function (hidden). Two or more mods on one
function make a conflict.

## The recorder
- **SCAN-001** At ModMux's load (not with the kill switch, see SAFE-011) `Utils.appendedFunction`,
  `Utils.prependedFunction`, `Utils.overwrittenFunction` and the game's `addModEventListener` are replaced by recorders
  that call the originals; installing a second time changes nothing.
- **SCAN-002** Every helper call with two functions that returns a new wrapper is recorded with its kind (append,
  prepend, overwrite), the old function, the mod's function, the wrapper and its place in the order; a call with an
  argument that is not a function goes straight to the original helper and is not recorded.
- **SCAN-003** A mod's function is handed to the helper inside a probe that marks the record as run the first time it
  is called and passes all arguments and return values on; the game's and ModMux's own functions are handed on
  unchanged. What runs, and in what order, stays the same.
- **SCAN-004** A record belongs to the mod whose environment its function was written in, else to the mod that was
  loading when it was made; records of the game and of ModMux are used to read chains but never count as a mod's change.
- **SCAN-005** Hooks made by mods that load before ModMux aren't recorded: they look like the game's own function.

## Scans
- **SCAN-010** A scan runs when ModMux's scripts load (`boot`), at ModMux's `loadMap` (`loadMap`), after every mod's
  `loadMap` (`afterLoadMaps`, through a second listener registered during the `loadMap` round, so it runs last; only
  until the mission has loaded) and on ModMux's first update after the mission has loaded (`mission`); each scan's
  label, function count, count of functions changed by mods and time go into the report.
- **SCAN-011** A scan reads every table in the game's global table whose name starts with a capital letter, except
  `Utils`, `_G`, tables named `ModMux...` and the mods' environments, and in each mod's environment every such table that
  is not the same table as the game's global of that name (its id is `<mod>/<Class>`); each table once.
- **SCAN-012** A function counts as changed when it is a recorded wrapper or one of ModMux's own wrappers, or when its
  owner is a mod other than the table's owner and other than ModMux; a changed function whose chain holds no mod is not
  a hooked slot.
- **SCAN-013** A table of the game's global table that never held a game function in any scan, and whose own functions
  are more than half by one mod, is that mod's class: its own functions are its base, not changes.
- **SCAN-014** A changed function is taken apart outermost first along the recorded wrappers down to the game's function
  (the floor); a mod's plain replacement ends the walk as a closed box (layer kind `replace`, no floor). ModMux's own
  wrappers (recorders, timers, counters, the save guard) are looked through and never shown as a layer.
- **SCAN-015** A recorded wrapper found in one of the game's `g_*` objects or in one of their fields (one level deep) is a
  change to an object, not to the class, and never counts as lost.

## Lost and hidden changes
- **SCAN-020** A mod's recorded change that a scan saw in a function and that is no longer in that function's chain,
  while the chain is open down to the game's function, is lost.
- **SCAN-021** A change no scan ever saw (made and replaced between two scans) is lost only when it was made before the
  after-`loadMap` scan and the function it was made for holds neither the change nor the function it was built on; it is
  marked as not confirmed.
- **SCAN-022** A change no longer in the chain when the chain ends in a mod's plain replacement is hidden under that
  replacement (the replacer is that mod): state `hidden` until the evidence says `runs` or blocked (see EVID-002); a
  verdict from an earlier load counts at once.
- **SCAN-023** Changes inside vehicle or placeable type chains never count as lost or hidden.

## Conflicts
- **SCAN-030** A function is a conflict when two or more mods are in its chain or among its lost and hidden changes, or
  when a lost or hidden change of one mod sits in a chain of another mod. Its mods are listed with the ones of lost and
  hidden changes first, then the chain's mods innermost (loaded first) first; the game and ModMux are never listed.
- **SCAN-031** Its kind is `lost` when a change is lost; `replaced` when a mod's plain replacement sits over another
  mod's change and a hidden change isn't known yet; `overwrite` when a mod's overwritten wrapper sits over another mod's
  change, or a plain replacement does and every hidden change is known to run; else `shared`.
- **SCAN-032** Severity: lost 3, replaced 2, overwrite 2, shared 1, types 1. Conflicts are sorted by severity, highest
  first, then by id.
- **SCAN-033** A function conflict's id is `<Class>.<function>` (`<mod>/<Class>.<function>` for a mod's own class) and it
  carries its lock reason (see LEVER-001) and its category (see SCAN-050).

## Vehicle and placeable types
- **SCAN-040** For every vehicle and placeable type, a type function whose chain holds overwritten functions of two or
  more mods is a `types` conflict with the id `<vehicle|placeable>:<function>|<mod>+<mod>` (mods innermost first),
  listing every type with that chain in name order; a specialization's own new function (a plain one) doesn't count.
  Type conflicts are always locked (`types`).

## Categories
- **SCAN-050** A conflict's category is the first of wheels, hud, economy, weather, ai, animals, fields, production,
  placeables, player, vehicles, input, network whose words (`ModMuxScan.CATEGORIES`) appear in the class name, else in the
  function name (case ignored); `other` when none does. Each word is listed once in its category.

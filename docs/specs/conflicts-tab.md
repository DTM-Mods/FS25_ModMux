# The CONFLICTS tab (CTAB)
Four views of the same conflicts at different depths: WHO BEATS WHOM (one line per pair of mods), SIMPLE (the overall
ranking), BY CATEGORY (rankings per area) and ADVANCED (each function with its complete chain). Every decision made here
is saved at once and takes effect at the next load.

## Views
- **CTAB-001** The tab opens on WHO BEATS WHOM; View (sixth button, `View: <next view>`) goes on to SIMPLE, BY CATEGORY,
  ADVANCED and back to WHO BEATS WHOM.
- **CTAB-002** Above the list: `View: <view>  |  <n> conflicts: <a> overwritten, <b> taken over or may be, <c> both run`
  (WHO BEATS WHOM: `View: <view>  |  <n> pair(s) need a look, <m> more are fine (hidden)`), followed by
  `  |  <n> mod(s) loaded before ModMux, not watched` when mods load before it.
- **CTAB-003** With no conflicts the list says "No conflicts: no two mods change the same function."; when owners can't
  be read, that ModMux can't tell which mod a function comes from; when mods loaded before ModMux and nothing was found,
  that they can't be watched and the zip must stay `FS25_0_ModMux.zip`.

## WHO BEATS WHOM
- **CTAB-010** For each conflict, between mods only and never a mod with itself: each mod with a plain replacement in the
  chain (else each mod in the chain) "overwrites" every mod whose change is lost; the innermost layer's mod "may
  overwrite" every mod with a hidden change, or "takes over" when that change is known to run; in the chain each outer
  change over each inner one "takes over" (overwritten wrapper or plain replacement), "runs before" (prepended) or "runs
  after" (appended). A pair keeps its strongest relation: overwrites, may overwrite, takes over, runs after / before.
- **CTAB-011** The pairs over all conflicts are listed strongest first, then the one with more functions, then by name;
  each pair keeps its functions, strongest first, then by id.
- **CTAB-012** Only pairs that overwrite or may overwrite are listed; "Show all (<n> more)" (fifth button) lists the
  others too and "Only problems" hides them again; when only harmless pairs exist the empty list says how many.
- **CTAB-013** A pair row shows the top mod, the relation (red overwrites, yellow may overwrite and takes over), the other
  mod and the verdict Broken (red), Check (yellow), Probably fine (gray) or Fine (green), followed by `, set` when the
  pair has a pick or the two mods rank differently.
- **CTAB-014** Its details say what the top mod does to the other, the suggested fix, `Where:` with up to 12 functions
  `<Class in words>: <function in words> (<relation>)` (then `... and <n> more`), how many are locked or type chains,
  the ranking between the two when there is one, and what the buttons do.
- **CTAB-015** Its buttons, for pairs with at least one function that isn't locked: Both run (first, only when one of
  those functions has a lost or hidden change: sets the shared chain on those functions), `Let <other> win` and
  `Let <top> win` (rank that mod directly above the other in the overall ranking; no picks, nobody muted) and Clear picks
  (when the pair has picks or a ranking: clears the picks of its functions and takes both mods out of the ranking).
- **CTAB-016** A name in words splits words at capitals, digits and underscores and keeps acronyms
  (`drawControlledEntityHUD` is "Draw controlled entity HUD"); a function in words is `<class>: <function>` with the
  function's first letter small ("HUD: draw speed"); a type conflict keeps its title.

## SIMPLE
- **CTAB-020** One row per mod in function conflicts: ranked mods first in ranking order (`#<n>  <title>`), then the
  others by title (`-   <title>`), with the number of mods it fights, `<conflicts> (<serious> serious)` (red when any is
  serious) and Ranked / Not ranked, or Next load (yellow) when its place differs from this load's. The details give its
  rank and its conflicts (12 at most).
- **CTAB-021** Raise (first button) puts an unranked mod at the bottom of the ranking or moves a ranked one up one place;
  Lower (second) moves it down one place or, from the bottom, out of the ranking; Reset ranking (third, when the ranking
  isn't empty) empties it after a confirmation.

## BY CATEGORY
- **CTAB-030** For every category with function conflicts, one row per mod in them: the category, `#<n>  <title>` or
  `-   <title>`, its conflicts there and its status; Raise and Lower work on that category's ranking, Reset category
  (third, when it isn't empty) empties it. The details say the category ranking comes before the overall one.

## ADVANCED
- **CTAB-040** One row per conflict in conflict order (type chains included): its title, its mods (2, then `+<n>`), its
  kind (Overwritten red, May overwrite and Takes over yellow, Both run and Types gray) and the decision (`Next: ...` in
  yellow when the next load differs). The details give the explanation, the chain (after the levers when they rebuilt
  it), `This load: <decision> (<result>)`, `Next load: <decision>` when different, and the category.
- **CTAB-041** Its buttons, for function conflicts that aren't locked: `Winner: <mod>` (first) goes through the mods and
  back to no winner (`Winner: none`); Shared chain / Shared chain off (second, when the conflict has lost changes or the
  shared chain is set); Load order (third, when a pick is set) clears the pick.
- **CTAB-042** All levers off (fifth, after a confirmation) is offered only in ADVANCED and outside safe mode; in safe
  mode with the levers suspended (not with the kill switch) every view offers Levers back on.
- **CTAB-043** A decision reads Not set, `<mod> wins`, Shared chain, Ranked, `Ranked in <category>`, Locked (locked
  functions) or Read only (type chains).
- **CTAB-044** A conflict's title is `<Class>.<function>`, `<Class>.<function> [<mod title>]` for a mod's own class, and
  `Vehicle types: <function>` / `Building types: <function>` for type chains.

## Explanations
- **CTAB-050** A lost change is explained per mod: with its replacer and runs seen this load, that the function ran
  `<n>` times and the change not once; with its replacer from an earlier load, that it doesn't run; else that the other
  mods replaced the function without passing it on (or "most likely" when the change was never seen in place); then how
  to fix it.
- **CTAB-051** A function that is taken over or may be overwritten names the outermost mod that sits on top of other
  mods' changes and those mods (3, then `+<n>`); "may overwrite" adds that ModMux finds out while playing; every hidden
  change known to run is named; then what to do.
- **CTAB-052** A function where every change runs lists the mods innermost first, joined by ` > `; a type chain says in
  how many types which mods change it, the order, the types (6, then `+<n>`) and that it is read only; a locked function
  adds why it is locked (core, load, save, network).
- **CTAB-053** The chain reads outermost first `<n>. <mod>: <what it does>`, then `<n>. the game's original` when known,
  then the hidden changes (`INSIDE IT, NOT KNOWN YET` or `inside it, still runs`) and the lost ones (`NOT RUNNING`).

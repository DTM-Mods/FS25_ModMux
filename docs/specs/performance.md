# Performance (PERF)
What every mod costs per frame, measured with a timer around its per-frame code; parking a heavy mod's per-frame work
from the next load without uninstalling it; and the HUD overlap scan, which notes for a few seconds where each mod draws.

## Finding a mod's per-frame code
- **PERF-001** A mod's event listeners are the tables it passed to `addModEventListener` (the mod that was loading then,
  else the owner of the table's functions), the tables in `g_modEventListeners` (the owner of their functions), and
  tables in a mod's environment with an `update`, `updateTick` or `draw` function and a `loadMap` or `deleteMap`
  function of that mod; each table once, ModMux's own left out.
- **PERF-002** Registered listeners can be parked; a table found only in a mod's environment can be parked only when it
  has a `loadMap` and no `new`.

## Timers
- **PERF-010** With timers on and outside safe mode, on ModMux's first update after the mission loaded, every listener's
  `update`, `updateTick` and `draw` and every mod specialization's `onUpdate`, `onUpdateTick`, `onPostUpdate`,
  `onPostUpdateTick`, `onUpdateEnd` and `onDraw` in the vehicle and placeable types get a timer, each function once; the
  timer passes all arguments and return values on. A mod counts its timed functions and its listeners with at least one.
- **PERF-011** Once per frame (ModMux's update), each mod's time of the frame becomes its last value, its average moves
  5 % of the way towards it, and its peak is the larger of the last value and the old peak times 0.995. The frame time
  moves 5 % towards each frame's real time between 0 and 1000 ms.
- **PERF-012** The list holds every mod with at least one timed function and every parked mod, the most expensive first
  (by average), then by name with case ignored. The total is the sum of the averages; Reset numbers sets every average,
  peak and last value to 0.

## Parking
- **PERF-020** On ModMux's first update after the mission loaded, outside safe mode, every parked mod's parkable listeners
  get an empty function for `update`, `updateTick` and `draw`; its specializations keep running (its vehicles still
  work). ModMux counts the parked functions per mod.

## HUD overlap scan
- **PERF-030** The HUD scan only starts with the timers installed, no scan running and the game's `renderOverlay` or
  `renderText` there. For 300 frames in which no menu is open it wraps `renderOverlay`, `drawFilledRect`, `renderText`
  and `setTextAlignment` and notes, per mod, every rectangle drawn inside that mod's timed code: width and height above
  0 and at most 0.9 of the screen, each rectangle once, at most 64 per mod. Everything is passed on to the game's
  functions unchanged.
- **PERF-031** A text's rectangle is as wide as `getTextWidth(size, text)` and as high as its size, starting at its x, or
  half its width to the left when centered, or its width to the left when aligned right.
- **PERF-032** When the scan ends the game's functions are put back (unless something else replaced the wrapper in the
  meantime) and the rectangles go to REVIEW (see REV-030).
- **PERF-033** Leaving the map ends a running HUD scan the same way.

## The PERFORMANCE tab
- **PERF-040** One row per mod in the list: its title, its average `<n.nn> ms`, its share of the frame budget
  (1000 / budget fps ms) `<n.n> %` (red from 10 %, yellow from 3 %), and Parked / Parks next load / Runs next load.
  The details give average and peak, the share at the budget, the timed functions and listeners and what parking does.
- **PERF-041** Park / Unpark (first button) switches the mod's parking for the next load; it is offered when the mod
  can be parked or is set to be parked. Reset numbers (second) and Timers on / Timers off (third, next load) work on the
  whole tab.
- **PERF-042** The tab shows the frame time, the frame rate, the mods' total and the budget above the list, and "Timers
  are off" when no timers are installed.

# Live settings (LIVE)
Switches and values that mods hand to ModMux through `g_modMux.registerLiveSetting`. Changing one on the LIVE tab takes
effect at once, and ModMux gives the value back the next time the mod registers it.

## Registering
- **LIVE-001** A live setting needs a text `id` and the functions `get` and `set`; its `kind` is `bool` (the default),
  `number` (with numbers `min`, `max` and `step`, step above 0, max not below min) or `choice` (with a non-empty
  `choices` list, optional `texts`). Anything else logs a warning and is not registered.
- **LIVE-002** Registering an id again replaces the setting in its place in the list.
- **LIVE-003** A remembered value (unless `remember = false`) is handed to `set` when the setting registers: `true` for
  "true" for a toggle, the number for a number, the choice whose text matches for a choice.

## Changing
- **LIVE-010** One step: a toggle flips; a number moves by its step, rounded to the step and kept within min and max (a
  value that is not a number counts as min); a choice moves to the next or previous one, round. The new value is set and,
  when remembered, saved in settings.xml.
- **LIVE-011** A value reads On / Off, the number in its `format` (else as it is), or the choice's text (else the choice).

## ModMux's own
- **LIVE-020** ModMux registers three of its own, not remembered as live values but stored as options: "Warning on
  screen at start" (toggle), "Frame budget" (30, 45, 60, 75, 90, 120 or 144 fps) and "HUD overlap scan a minute into
  play" (toggle).

## Profiles
- **LIVE-030** A profile stores the value of every remembered setting as text and sets the stored values back, skipping
  ids that aren't registered or not remembered.

## The LIVE tab
- **LIVE-040** One row per setting in registration order: its title, its mod's title, its value and "Instant"; the
  details give the description, `From: <mod>`, the range of a number and that changes apply at once; a toggle has
  Switch, the others More and Less.

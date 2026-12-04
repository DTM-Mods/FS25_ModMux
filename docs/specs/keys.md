# Keys (KEYS)
The KEYS tab lists keys and buttons that two mods, or a mod and the game, use in a situation where both can fire, so one
press does two things. ModMux only reads the key settings; the player changes them under Settings > Controls.

## Reading
- **KEYS-001** Once per load, on ModMux's first update after the mission loaded, ModMux reads `config/gameActions.xml`
  (the game's actions and their categories), every active mod's `modDesc.xml` (except its own): `actions/action` with
  `#name` and `#category` (or the misspelled `#categoy` some mods ship; the first mod naming an action owns it) and
  `inputBinding/actionBinding` with its `binding`s (`#device`, `#input`), and the player's
  `<profile>/inputBinding.xml`.
- **KEYS-002** An action's keys are the player's from inputBinding.xml when the file has that action (even with no key),
  else the mod's default keys; empty inputs are skipped.
- **KEYS-003** A key combination is a device and its keys, the modifiers first (Ctrl, Shift, Alt), then the rest by
  name; an action counts once per combination.

## Clashes
- **KEYS-010** Two actions on one combination clash when at least one is a mod's, they belong to different owners (two
  mods, or a mod and the game) and their categories overlap: they share a word, or one of them is SYSTEM, or one has no
  category.
- **KEYS-011** A clash is `keys:<device>|<keys>` with the clashing actions in name order and their mods in name order;
  it is between mods (more important) when two or more mods take part, else between a mod and the game.
- **KEYS-012** A key combination reads `Left Ctrl + G`: the names of Ctrl, Shift, Alt, Space, Enter, Esc, Tab and the
  other named keys and mouse buttons, `KEY_x` as its letter in capitals, `KEY_KP_` as `Num `, `BUTTON_` as `Button `,
  `MOUSE_BUTTON_` as `Mouse `, joined with ` + `.
- **KEYS-013** A keyboard clash on one key (besides modifiers) suggests the first free combination of that key alone,
  with Left Alt, Left Shift, Left Ctrl, Left Alt + Left Shift, Left Ctrl + Left Shift, Left Ctrl + Left Alt.
- **KEYS-014** Clashes between mods come first, keyboard ones before others, then by the key text.

## The KEYS tab
- **KEYS-020** By default only clashes between mods that aren't dismissed are listed; "Show game overlaps (<n>)"
  (second button) adds the ones with the game, "Show dismissed" (third) the dismissed ones; Dismiss / Restore (first)
  hides or shows a clash (saved).
- **KEYS-021** A row shows the keys (`Controller: ` in front for other devices), the mods (`+ Game` when the game takes
  part), where the actions can fire (see KEYS-024), and Mods / Mod + game (or Dismissed). The details explain the clash, list
  each action as `- <owner>: <its name in the controls menu, or its id> (<where>)`, the free key and how to fix it.
- **KEYS-022** Where an action can fire: on foot (ONFOOT), in a vehicle (VEHICLE), always (SYSTEM), in a menu (MENU...),
  anywhere (no category), other words as they are.
- **KEYS-023** Above the list: `<n> keys shared by mods, <m> shared by a mod and the game | from <your keys from
  inputBinding.xml | the mods' default keys>`.
- **KEYS-024** The row's "where" names each situation once, in the order of the actions; an action without a category
  adds "anywhere" (once); an action whose situations were all named before adds nothing (1.0.0.3 wrongly added
  "anywhere" for it).

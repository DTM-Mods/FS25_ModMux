# Levers (LEVER)
How a player's decisions are put into effect. Once per load, right after the mission has loaded, the chain of every
conflict the setup has a plan for is rebuilt from its parts with the game's own `Utils` helpers, as if the mods had
loaded in another order (or one of them not at all). Functions that load, save or keep multiplayer in sync are never
touched.

## Locked functions
- **LEVER-001** A function is locked (`core`) when its class (the part after `/` for a mod's class) is one of Utils,
  Class, SpecializationUtil, SpecializationManager, TypeManager, VehicleTypeManager, PlaceableTypeManager, XMLFile,
  XMLSchema, XMLValueType, ModManager, I18N, Logging, Mission00, BaseMission, FSBaseMission, MissionInfo, FSMissionInfo,
  FSCareerMissionInfo, SavegameController, Gui, GuiElement, FocusManager, InputBinding, ConnectionManager, Connection,
  NetworkNode, Server, Client, MessageCenter, StartupScreen, MainScreen, CareerScreen, ModSelectionScreen, InGameMenu,
  TabbedMenu, TabbedMenuFrameElement, ItemSystem, VehicleSystem, PlaceableSystem, Event, EventIds.
- **LEVER-002** Otherwise it is locked (`network`) when its name contains "stream" or its class name ends in "Event".
- **LEVER-003** Otherwise it is locked (`save`) when its name starts with "save" or "onSave", ends in "XMLFile" or
  contains "savegame".
- **LEVER-004** Otherwise it is locked (`load`) when its name is "new" or starts with "load", "onLoad", "postLoad",
  "onPostLoad", "onPreLoad", "finalize", "onFinalize", "init", "register", "delete", "onDelete" or "prerequisites"
  (case ignored in LEVER-002 to LEVER-004); any other function is not locked.

## Plans
- **LEVER-010** What a setup asks for a conflict, first match wins: nothing for a type conflict or a locked one; the
  winner picked for it, when that mod is one of the conflict's mods (a pick of another mod is ignored); the shared chain
  picked for it; the ordering by its category's ranking, when that ranking names one of its mods; the ordering by the
  overall ranking, when that names one of its mods; else nothing (load order).
- **LEVER-011** A mod's priority in a ranking (highest first) is the number of mods in it minus its place plus one; an
  unranked mod has 0.
- **LEVER-012** The log names a plan `winner <mod>`, `shared chain`, `order by <category|rank>` or `load order`.

## Rebuilding a chain
- **LEVER-020** A chain is rebuilt from the game's function (or the outermost plain replacement that stays) outwards with
  the game's original `Utils` helpers, never with ModMux's recorders.
- **LEVER-021** Winner: only the winning mod's changes and the game's own stay; the other mods' changes are left out.
  The winner's lost changes come back on top.
- **LEVER-022** Shared chain: every change keeps its place, and every lost change goes back on top (outermost) in the
  order the changes were made.
- **LEVER-023** Ordering: the changes are sorted by their mod's priority, a higher mod outer (it runs last and has the
  last word); changes of equal priority keep their order. A lost change comes back only when its mod's
  priority is higher than that of every mod with a plain replacement in the chain and of the chain's mods innermost
  first up to the first ranked one (its own mod included).
- **LEVER-024** A plain replacement can't be taken apart: the outermost one that stays is a fixed base and only the
  changes on top of it are rebuilt; when a muted change sits inside it the result is `partial`.
- **LEVER-025** When a winner removes the plain replacement, the winner's changes hidden under it come back on the
  game's function, innermost.
- **LEVER-026** Nothing is rebuilt when the result would be the chain as it is (`same`); a chain without a known game
  function and without a plain replacement that stays can't be rebuilt (`noBase`).

## Applying
- **LEVER-030** The levers apply once per load, on ModMux's first update after the mission has loaded, with the setup the
  load started with, and never in safe mode. A rebuilt function goes into its class at once and is logged as info
  `[ModMux] <id>: <plan> (<status>)`; one that can't be rebuilt stays as it was and is logged as a warning
  `[ModMux] <id>: <plan> not possible (<status>), left as it was`; a `same` result is not logged.
- **LEVER-031** For every conflict with a plan ModMux keeps the plan, the status and whether the function was rebuilt,
  and counts the rebuilt functions.
- **LEVER-032** For a rebuilt function ADVANCED shows the chain the lever built instead of the one the mods loaded: its
  changes outermost first, then the plain replacement it is built on or the game's original, then the changes that stay
  inside that replacement and the lost changes that didn't come back. When the function no longer holds what the lever
  built (something put another change on top later), the chain is read again from the function instead, without the
  game's original and the lost and hidden lines.

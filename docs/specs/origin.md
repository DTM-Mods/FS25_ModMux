# Function owners (ORIGIN)
The game hides the debug library from mods, so ModMux tells which mod a function belongs to by the environment table the
function was written in: the game runs every script mod in its own environment, and the game's own functions have the
game's global table. Everything else in ModMux builds on this.

## Owners
- **ORIGIN-001** The owner of a function is the mod whose environment it was written in (`getfenv`); a function written
  in the game's global table belongs to the game (`"game"`); a function of an environment that is no mod's, and anything
  that is not a function, is unknown (`"?"`).
- **ORIGIN-002** The game's global table is the first of these that holds the game's `Utils`: the environment of a game
  function (`Utils.getNoNil`, `Logging.info`, `Utils.appendedFunction`), the tables behind ModMux's environment's
  metatable `__index` (up to 3 deep), `getfenv(0)`, `_G`. ModMux notes which way it found it (`"game function"`).
- **ORIGIN-003** Owners are only read when `getfenv` exists and ModMux's own environment is not the game's global table;
  otherwise every function's owner is unknown.

## Mod environments
- **ORIGIN-010** A mod's environment is the table stored under its name in the game's global table; ModMux's own
  environment is its own.
- **ORIGIN-011** A mod whose environment is not stored under its name gets it learned while it loads: the environment of
  the function of its first `Utils` hook or of its event listener, while `g_currentModName` names that mod. An
  environment is not learned for ModMux itself, for the game's table, or when the mod has another table under its name.
- **ORIGIN-012** An environment that matches no mod is looked up again once (a mod that registered after the last look
  is found); further lookups of it don't search again until the mod list is read anew.

## The mod list
- **ORIGIN-020** The active mods are the mod manager's (`getActiveMods()`, else `getMods()`) plus every name in
  `g_modIsLoaded` the manager missed, each once, sorted by name with case ignored; each keeps its title (its name when it
  has none), folder, author, version, DLC flag and file hash.
- **ORIGIN-021** A mod is shown by its title; the game as "Game"; an unknown owner as "an unknown script"; any other id as
  it is.
- **ORIGIN-022** The log and the report describe the owner reading as `function owners on (game globals via <how>, <n>
  mod environments, <m> learned while loading)`, with `OFF` when owners can't be read.

## In the game
- **ORIGIN-030** In the retail game every script mod runs in its own environment and `getfenv` of a mod's function names
  it: the boot log line shows owners `on`, the game's globals found `via game function`, and about one environment per
  active script mod. [manual]

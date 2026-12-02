# Package (MOD)
The files the mod ships and what the game reads from them: modDesc.xml, the scripts and their order, the zip name, the
texts, the shipped config files and the page layout. Numbers that the README or the modDesc description state are tied
to the code here, so the docs can't drift from the mod.

## modDesc.xml
- **MOD-001** modDesc.xml has descVersion 116, the English title "ModMux", the author "DTM Mods, Fennell", the icon
  `icon_ModMux.dds`, `<multiplayer supported="true"/>` and the texts in `translations/l10n_<language>.xml`.
- **MOD-002** modDesc loads 13 scripts in this order: ModMuxOrigin, ModMuxScan, ModMuxErrors, ModMuxKeys, ModMuxLevers,
  ModMuxPerf, ModMuxReview, ModMuxLive, ModMuxVehicle, ModMuxProfiles, ModMuxTabs, gui/ModMuxFrame and last ModMux
  (which starts everything); every Lua file under `scripts/` is in the list.
- **MOD-003** The mod ships as `FS25_0_ModMux.zip`: the build's `zip-name` and `ModMux.ZIP_NAME` are both
  `FS25_0_ModMux`, so the game (which loads mods by name) loads it before the mods it watches.
- **MOD-004** Settings live in `modSettings/FS25_ModMux/` whatever the zip is called, and ModMux names itself after the
  mod the game is loading (`g_currentModName`), `FS25_0_ModMux` when that is unset.

## Texts
- **MOD-010** `l10n_en.xml` and `l10n_de.xml` have the same keys.
- **MOD-011** Every `$l10n_` text in `gui/ModMuxFrame.xml` exists in `l10n_en.xml`.
- **MOD-012** Every text key the scripts name (`"mm_..."`) and every text the tests make ModMux look up exists in
  `l10n_en.xml`.

## Lua
- **MOD-020** The shipped Lua has no `pcall` or `xpcall` (GIANTS' TestRunner forbids them, even in comments), no Lua 5.2+
  syntax (`goto`, `continue`, `//`) and no line longer than 200 characters.

## Config files
- **MOD-030** `config/knownIncompatible.xml` ships with no pairs (only pairs confirmed in game belong there).
- **MOD-031** `config/gameActions.xml` lists 254 of the game's input actions, each once, each with a name and a category
  made of the words ONFOOT, VEHICLE and SYSTEM.

## Page layout
- **MOD-040** `gui/ModMuxFrame.xml` has every element the code fills: `headerIcon`, `mainPaging`, `subHeader`, `rowList`,
  `emptyText`, `detailTitle`, `footerText`, `colHead[1]` to `colHead[4]`, `detailLine[1]` to `detailLine[24]`, and
  `mainTabs[1]` to `mainTabs[9]` whose clicks call `onClickTab1` to `onClickTab9`; a list row has the cells `c1` to `c4`.

## Numbers the docs state
- **MOD-050** "after 20 runs" (README): a change under another mod's own version counts as blocked after its function
  ran 20 times without it (`ModMuxScan.EVIDENCE_CALLS`, see EVID-002).
- **MOD-051** The notification "shortly after the game starts" (README) comes 8 s into play (`ModMux.WARNING_DELAY_MS`
  8000, see REPORT-030), and a start counts as finished after 10 s of play (`ModMux.RECOVERY_MS` 10000, see SAFE-003).
- **MOD-052** The kill switch file named in the README and the description is `MODMUX_SAFE_MODE.txt` in
  `modSettings/FS25_ModMux/` (`ModMux.KILL_FILE`, see SAFE-011).
- **MOD-053** The HUD scan "for about 5 seconds" (the Scan HUD dialog) runs 300 frames (`ModMux.HUD_SCAN_FRAMES`), and
  "a minute into play" (REVIEW, LIVE) is 60000 ms (`ModMux.AUTO_HUD_SCAN_MS`).
- **MOD-054** "updated twice a second" (VEHICLE) is a refresh every 500 ms (`ModMuxFrame.REFRESH_MS`), and a detail
  line holds 60 characters, 24 lines per panel (`ModMuxFrame.DETAIL_CHARS`, `DETAIL_LINES`).

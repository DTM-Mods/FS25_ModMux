# Specs

What ModMux must do, as numbered requirements. The offline tests in `tests/` name the IDs they check;
`spec_coverage.py` lists the requirements no test covers (DTM-Mods/.github, `ci/README.md`, section "Specs"). Run
the tests with `python tests/run_all.py` and the check with `python ../.github/ci/spec_coverage.py --strict` from the
mod's folder; the CI build runs both (`spec-check: strict` in `.github/workflows/build.yml`).

New work starts here: change the spec first, then the code and the tests. A requirement that is dropped is
struck through and stays (`~~**SCAN-012**~~ Retired in 1.2.0.0, replaced by SCAN-031.`); its number is never used again.

| File | Area | IDs |
|------|------|-----|
| [package.md](package.md) | The mod's files: modDesc, script order, zip name, texts, shipped config, page layout, numbers the docs state | `MOD-` |
| [origin.md](origin.md) | Which mod a function belongs to: environments, the game's global table, the mod list | `ORIGIN-` |
| [scan.md](scan.md) | The hook recorder, the scans, taking a function apart, lost and hidden changes, conflicts, type chains, categories | `SCAN-` |
| [evidence.md](evidence.md) | Finding out while playing whether a change under another mod's own version still runs; evidence.xml | `EVID-` |
| [levers.md](levers.md) | Locked functions, what a setup asks for each conflict, rebuilding a chain, applying it at load | `LEVER-` |
| [settings.md](settings.md) | settings.xml, the defaults, the setup a load runs with, changes waiting for the next load | `SET-` |
| [safety.md](safety.md) | Boot marker, safe mode, kill switch, abnormal loads and blocked saves, ModMux's own errors, what it writes | `SAFE-` |
| [console.md](console.md) | ModMux.log, the log lines, the console commands, the start notifications, the `g_modMux` API | `REPORT-` |
| [performance.md](performance.md) | Per-mod timers, parking, the HUD overlap scan, the PERFORMANCE tab | `PERF-` |
| [review.md](review.md) | Duplicates, known incompatible pairs, mods switching each other off, HUD overlaps, the REVIEW tab | `REV-` |
| [errors.md](errors.md) | Errors and warnings per mod, stopped per-frame scripts, the ERRORS tab | `ERR-` |
| [keys.md](keys.md) | Keys two mods (or a mod and the game) use in the same situation, the KEYS tab | `KEYS-` |
| [live.md](live.md) | Live settings mods hand to ModMux, ModMux's own, the LIVE tab | `LIVE-` |
| [vehicle.md](vehicle.md) | The VEHICLE tab: readings of the vehicle you sit in | `VEH-` |
| [profiles.md](profiles.md) | Named setups in profiles.xml, the PROFILES tab | `PROF-` |
| [conflicts-tab.md](conflicts-tab.md) | The CONFLICTS tab: WHO BEATS WHOM, SIMPLE, BY CATEGORY, ADVANCED, the explanations | `CTAB-` |
| [overview.md](overview.md) | The OVERVIEW tab and what waits for the next load | `OV-` |
| [page.md](page.md) | The ESC menu page: adding it, tabs, buttons and dialogs, details panel, colors, refresh | `PAGE-` |

Tags at the end of a requirement: `[manual]` only checkable in the game (no test needed), `[todo]` planned, not built.

Written in American English, like everything the player reads (color, center, plow; cover crop, not `catch crop`):
the spec check reports British spellings and terms.

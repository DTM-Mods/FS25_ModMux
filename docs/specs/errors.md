# Errors and warnings (ERR)
The ERRORS tab sorts errors and warnings by mod: what the mods write to the log from ModMux's load on, and per-frame
scripts that stop with a Lua error. The engine gives mods no way to read log.txt, so messages only the engine writes
(missing textures) are not seen.

## Watching the log
- **ERR-001** From ModMux's load on (also in safe mode, not with the kill switch) ModMux watches `Logging.error`,
  `fatal`, `devError`, `xmlError` and `xmlDevError` (level error) and `Logging.warning`, `devWarning`, `xmlWarning` and
  `xmlDevWarning` (level warning), and `print` lines that start, after spaces and with case ignored, with "error" (error)
  or "warning" (warning). The game's functions still run with the same arguments.
- **ERR-002** A message is formatted without ever throwing: each `%` conversion takes the next value as text, numbers for
  `%f`, `%g`, `%e` with 3 decimals and trailing zeros cut, for `%d`, `%i` rounded down, `%%` is `%`, a table shows as
  `<table>`, a missing value as `nil`.
- **ERR-003** An `xml...` message whose first value is the XML file (not text) takes its text from the second value and
  ends with ` (<file name>)` (an XMLFile object's `filename`, or the name of an XML id).
- **ERR-004** A message belongs to the mod whose name it contains as a whole word (case ignored, the longest name wins),
  else to the mod that is loading, else to the game. ModMux's own messages are not listed, and what ModMux logs while it
  records a message is not recorded again.
- **ERR-005** The same mod, level and text count up one entry. Texts are trimmed and cut to 400 characters plus "...";
  at most 100 entries per mod and 2000 in all are kept. Each entry notes whether it came before the mission had loaded.

## Scripts that stop
- **ERR-010** A mod's timed per-frame function (see PERF-010) that started and hadn't returned by ModMux's next update
  stopped with a Lua error: an error entry `Its <function> stopped with a Lua error. The details (file and line) are in
  log.txt.` for that mod (`update`, `draw`, ... or `<Specialization>.onUpdate`).

## Lists
- **ERR-020** The list is sorted by mod title (the game and unknown sources last), errors before warnings, the most
  frequent first, then in order of appearance; sorted by count it skips the title; "only mods" leaves out what isn't a
  mod's. The counts are errors, warnings and mods with an entry. Clear list empties it.

## The ERRORS tab
- **ERR-030** Per mod (the default): one row per mod with `<n> error(s), <m> warning(s)` and the verdict Errors (red) or
  Warnings (yellow); the details list its messages as `<Error|Warning> x<count>: <text>` (16 at most, then `... and <n>
  more`) and what to do. The game's and unknown messages are under "Game / not attributed". Sorted by count, the rows
  go by the number of error entries, most first, then by the number of messages in all.
- **ERR-031** All messages: one row per entry with the mod, the text, the level (error red, warning yellow) and `<n>x`
  (yellow from 10); the details give the text, how it was seen (log, print, timers), how often and whether first while
  loading or while playing.
- **ERR-032** Buttons: All messages / Per mod (first), Sort: most frequent / Sort: by mod (second), Only mods / Show game
  messages (third), Clear list (fourth, after a confirmation).
- **ERR-033** Above the list: `<e> error(s), <w> warning(s) from <m> mod(s)`; with nothing listed "No errors or warnings
  so far.", or "Not watching (kill switch file)." when the watch isn't installed.

# Evidence while playing (EVID)
Whether a change still runs inside another mod's own version of a function can't be seen from the outside. ModMux puts a
counter on such functions and reads the probes of the changes under them: once the function has run often enough, it
knows whether each change runs or is blocked, and keeps that for the next loads.

## Watching
- **EVID-001** On ModMux's first update after the mission loaded, after the levers, every function conflict with changes
  hidden under a plain replacement gets a counter around its function and the probes of those changes start from zero;
  a conflict whose chain a lever rebuilt in this load is left out. This also happens in safe mode, but not with the kill
  switch.
- **EVID-002** A change whose probe ran is `runs`; a change whose function ran at least 20 times without it is `blocked`
  and from then on lost; with fewer runs it has no verdict yet. Each change notes how often its function ran.
- **EVID-003** A new verdict classifies the conflict again (see SCAN-031: a blocked change makes it `lost`, and it
  becomes `overwrite` once every hidden change is known to run), sorts the conflicts again, builds the REVIEW findings
  again and writes ModMux.log again.
- **EVID-004** The counter passes all arguments and return values on.
- **EVID-005** The probes are read every 5 s of play (`ModMux.EVIDENCE_INTERVAL_MS`), when the ModMux page opens and when
  the map is left; never before the mission has loaded.

## evidence.xml
- **EVID-010** Verdicts are kept in `modSettings/FS25_ModMux/evidence.xml` as
  `<modMuxEvidence><item key="<function id>|<mod>|<kind>|<replacer>" verdict="runs|blocked"/></modMuxEvidence>`,
  sorted by key, written whenever a verdict changed.
- **EVID-011** A start reads evidence.xml (other verdict values are skipped): a stored `blocked` makes the change lost
  from the first analysis of that load, a stored `runs` makes it `runs`.

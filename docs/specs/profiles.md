# Profiles (PROF)
A profile is a whole setup under a name: picks, rankings, parked mods and the live settings' values. Loading one replaces
the setup: picks, rankings and parking apply on the next load like any other change, live values at once.

## profiles.xml
- **PROF-001** Profiles are kept in `modSettings/FS25_ModMux/profiles.xml` as `<modMuxProfiles><profile name="..."
  saved="...">` with the setup in the same layout as settings.xml (see SET-010), and read back the same at the next
  start.

## Saving, loading, deleting
- **PROF-010** A name loses control characters and `<`, `>`, `"`, `&`, spaces at both ends and everything after 40
  characters; an empty name becomes `Profile <n>`, the first free number from the profile count plus one.
- **PROF-011** Saving stores the current rankings, picks, parked mods and live values with the date
  (`YYYY-MM-DD hh:mm`); a profile of the same name is replaced in its place, else the new one goes last.
- **PROF-012** Loading a profile replaces the overall ranking, the category rankings, the picks and the parked mods
  (saved for the next load) and sets its live values at once.
- **PROF-013** Deleting removes the profile from the list and the file.

## The PROFILES tab
- **PROF-020** One row per profile: its name, when it was saved, `<n> picks, <n> ranked, <n> parked` (ranked counts the
  category rankings too) and "Current" (green) when its setup equals the current one (see SET-022); the details add the
  number of live settings.
- **PROF-021** Load (first button), Overwrite (third) and Delete (fourth) each ask first; Save as new (second) asks for
  a name with `Profile <n>` filled in.

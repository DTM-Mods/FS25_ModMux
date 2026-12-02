# Vehicle readings (VEH)
The VEHICLE tab shows live numbers of the vehicle the player sits in, read through the vehicle's own functions. It
changes nothing; a value the vehicle doesn't offer shows as "-".

## The vehicle
- **VEH-001** The vehicle is the local player's current vehicle, else the mission's controlled vehicle; without one the
  tab says "Get into a vehicle to see its numbers."

## Readings
- **VEH-010** The rows, in this order: Vehicle (its full name, else its name, else its type name, else "?"; details
  `Type: <type>`), Speed `<n.n> km/h`, Total mass `<n.nn> t`, Damage and Wear in percent, Engine temperature `<n> °C`,
  Engine (only when the vehicle can say whether its motor runs: `Running, <n> % rpm`, On or Off), Operating hours
  `<n.n> h` (when it has an operating time), one row per wheel, the mods in the vehicle and its type conflicts. A value
  the vehicle doesn't give is "-".
- **VEH-011** Levels: Damage Watch from 20 %, High from 50 %; Wear Watch from 30 %, High from 60 %; Engine temperature
  Watch from 95 °C, High from 110 °C; else OK; shown as OK / Watch / High in green, yellow, red.
- **VEH-012** Up to 12 wheels with physics: `Wheel <i>` reading `<contact>, grip <g.gg>, slip <n> %`: contact "in the
  air" (none), "on an object" or "on the ground"; grip is the tire-ground friction times the friction scale (1 where
  missing); slip Watch from 15 %, High from 35 %.
- **VEH-013** The mods in the vehicle are the owners of its specializations (from `prerequisitesPresent`,
  `registerFunctions`, `registerEventListeners` or `onLoad`, else any function; ModMux's timers looked through), counted
  per mod: the row shows how many, the details `<title> (<n>)` in order, or "Only the game's own parts."
- **VEH-014** The conflicts in the vehicle type are the vehicle type conflicts that list the vehicle's type, shown as
  `<function>: <mods>`; their number is yellow when above 0, else green.

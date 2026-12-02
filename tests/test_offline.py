"""Offline test of FS25_ModMux: whole launches of a fake game (tests/harness.py) that share one modSettings folder,
so settings, the evidence, the boot marker, safe mode and profiles carry over from one start to the next.

Usage: python tests/test_offline.py          (needs: pip install lupa)"""
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *  # noqa: E402,F401,F403
from harness import finish  # noqa: E402


# ---------------------------------------------------------------------------------------------------------------
# Static checks
# ---------------------------------------------------------------------------------------------------------------

check(set(TEXTS) == set(TEXTS_DE), "MOD-010 l10n_en and l10n_de have different keys")
lua_files = sorted(os.path.relpath(os.path.join(d, f), PROJ).replace("\\", "/")
                   for d, _, fs in os.walk(os.path.join(PROJ, "scripts")) for f in fs if f.endswith(".lua"))
check(sorted(SCRIPTS) == lua_files, f"MOD-002 modDesc sourceFiles {SCRIPTS} != scripts {lua_files}")
for rel in lua_files:
    src = open(os.path.join(PROJ, rel), encoding="utf-8").read()
    check(re.search(r"(?<![\w.:])x?pcall\b", src) is None, f"MOD-020 {rel}: pcall/xpcall (TestRunner forbids them, even in comments)")
    for i, line in enumerate(src.splitlines(), 1):
        check(len(line) <= 200, f"MOD-020 {rel}:{i} longer than 200 characters")
    check(re.search(r"\bgoto\b|//|\bcontinue\b", src) is None, f"MOD-020 {rel}: Lua 5.2+ syntax")
    for key in re.findall(r'"(mm_[A-Za-z_]+)"', src):
        if not key.endswith("_"):
            check(key in TEXTS, f"MOD-012 {rel}: text key {key} missing in l10n")
gui = ET.parse(os.path.join(PROJ, "gui", "ModMuxFrame.xml")).getroot()
ids = {e.get("id") for e in gui.iter() if e.get("id")}
for needed in ["headerIcon", "mainPaging", "subHeader", "rowList", "emptyText", "detailTitle", "footerText", "colHead[4]",
               "detailLine[24]", "mainTabs[6]"]:
    check(needed in ids, f"MOD-040 gui id {needed} missing")
for e in gui.iter():
    for attr in ("text",):
        value = e.get(attr) or ""
        if value.startswith("$l10n_"):
            check(value[6:] in TEXTS, f"MOD-011 gui text {value} missing")


# ---------------------------------------------------------------------------------------------------------------
# Launch 1: nothing set, everything detected
# ---------------------------------------------------------------------------------------------------------------
print("launch 1: detection")
L = Launch()
ModMux, Scan, Origin = L.env.ModMux, L.env.ModMuxScan, L.env.ModMuxOrigin
check(Origin.hasFenv, "ORIGIN-003 function owners readable through getfenv")
check(Origin.globalsVia == "game function", f"ORIGIN-002 game globals found through a game function ({Origin.globalsVia})")
check(Scan.installed, "SCAN-001 hook recorder installed")
check(L.lua.eval("FS25_0_ModMux") is not None and L.lua.eval("g_modMux") is not None, "REPORT-040 g_modMux is in the game's globals")
L.load_mission()
ids = sorted(Scan.conflictById[k].id for k in Scan.conflictById)
print("  conflicts:", ids)
pi_env = Origin.modEnvs["FS25_PiTools"]
check(Origin.learned >= 1 and pi_env is not None and Origin.ofFunction(pi_env.PiTools.loadMap) == "FS25_PiTools",
      "an unregistered mod environment is learned while it loads")
check(ModMux.loadPosition() == 2 and lua_list(ModMux.earlyMods()) == ["ACM_EarlyBird"], "REPORT-011 ORIGIN-011 one mod loads before ModMux")
check(L.conflict("Vehicle.getFullName") is None, "SCAN-005 the early mod's change can't be seen (looks like the game's)")

c = L.conflict("Vehicle.update")
check(c is not None and c.kind == "shared", "SCAN-031 Vehicle.update is shared")
check(c is not None and lua_list(c.mods) == ["FS25_AlphaWheels", "FS25_NovaPhysics"], "SCAN-030 Vehicle.update mods in load order")

c = L.conflict("Vehicle.draw")
check(c is not None and c.kind == "replaced", "SCAN-031 SCAN-022 Vehicle.draw: Nova's change hidden under Omega's replacement (may skip)")
if c is not None:
    hidden = lua_list(c.hidden)
    check(len(hidden) == 1 and hidden[0].mod == "FS25_NovaPhysics" and hidden[0].replacer == "FS25_OmegaPlus"
          and hidden[0].state == "hidden", "SCAN-022 Vehicle.draw hidden entry is Nova, under Omega, not known yet")
    check(lua_list(c.slot.mods) == ["FS25_OmegaPlus"], "SCAN-014 Vehicle.draw now holds only Omega")

c = L.conflict("HUD.drawSpeed")
check(c is not None and c.kind == "replaced", "SCAN-022 HUD.drawSpeed: Pi's change hidden under Zeta's replacement")
if c is not None:
    check([e.mod for e in lua_list(c.hidden)] == ["FS25_PiTools"], "SCAN-015 HUD.drawSpeed: only Pi, Nova's object hook not counted")

c = L.conflict("HUD.drawControlledEntityHUD")
check(c is not None and c.kind == "overwrite", "SCAN-031 HUD.drawControlledEntityHUD may block (Omega wraps the others)")
check(c is not None and lua_list(c.mods) == ["FS25_BetaHud", "FS25_NovaPhysics", "FS25_OmegaPlus"], "SCAN-030 HUD mods in order")
check(c is not None and c.category == "hud", "SCAN-050 HUD category")

c = L.conflict("Vehicle.saveToXMLFile")
check(c is not None and c.locked and c.lockReason == "save", "LEVER-003 SCAN-033 Vehicle.saveToXMLFile is locked (save)")

c = L.conflict("WheelPhysics.updateContact")
check(c is not None and c.kind == "replaced" and c.category == "wheels", "SCAN-022 SCAN-050 updateContact: Nova's change hidden under Zeta's")
if c is not None:
    check(c.layers[1].kind == "replace" and c.floor is None, "SCAN-014 Zeta's plain replacement is a closed box")

types = [Scan.conflictById[k] for k in Scan.conflictById if Scan.conflictById[k].type == "types"]
check(len(types) == 1 and types[0].key == "getSpeedLimit" and lua_list(types[0].types) == ["tractor"], "SCAN-040 vehicle type chain found")

check(L.calls("Vehicle.draw({})") == ["omega:draw"], "Vehicle.draw runs only Omega before any lever")

# WHO BEATS WHOM: one row per pair, what the one does to the other
pairs = L.lua_in_env('''
    local out = {}
    for _, pair in ipairs(ModMuxTabs.pairList()) do
        out[pair.top .. ">" .. pair.under] = pair.rel
    end
    return out''')
print("  pairs:", dict(pairs.items()))
# Omega / Zeta put in their own versions: until playing shows the others are blocked, they "may overwrite"
check(pairs["FS25_OmegaPlus>FS25_NovaPhysics"] == "mayOverwrite", "CTAB-010 Omega may overwrite Nova (Vehicle.draw)")
check(pairs["FS25_ZetaDrive>FS25_PiTools"] == "mayOverwrite", "CTAB-010 Zeta may overwrite Pi (HUD.drawSpeed)")
check(pairs["FS25_OmegaPlus>FS25_BetaHud"] == "takesOver", "CTAB-010 Omega takes over from Beta (wraps it)")
check(pairs["FS25_NovaPhysics>FS25_BetaHud"] == "runsAfter", "CTAB-010 Nova runs after Beta (appends on top)")
check(pairs["FS25_NovaPhysics>FS25_AlphaWheels"] == "takesOver", "CTAB-010 Nova takes over from Alpha (vehicle type chain is strongest)")
check(pairs["FS25_AlphaWheels>FS25_NovaPhysics"] is None, "CTAB-010 no pair the wrong way round")
model = L.lua_in_env("return ModMuxTabs.build({tab = ModMuxTabs.CONFLICTS, view = ModMuxTabs.VIEW_PAIRS})")
first = model.rows[1]
check(first.cells[2] == "may overwrite", f"CTAB-011 CTAB-013 strongest pair first: {first.cells[1]} {first.cells[2]} {first.cells[3]}")
check(first.cells[4] == "Check", f"CTAB-013 verdict shown: {first.cells[4]}")
shown = [model.rows[i].cells[2] for i in range(1, len(model.rows) + 1)]
check("runs after" not in shown and "takes over" not in shown, f"CTAB-012 only pairs that need a look by default: {shown}")
model_all = L.lua_in_env("return ModMuxTabs.build({tab = ModMuxTabs.CONFLICTS, view = ModMuxTabs.VIEW_PAIRS, showHarmless = true})")
check(len(model_all.rows) > len(model.rows), "CTAB-012 Show all lists the harmless pairs too")
check(L.env.ModMuxTabs.humanize("drawControlledEntityHUD") == "Draw controlled entity HUD", "CTAB-016 function names in words")
check(L.env.ModMuxTabs.functionText(L.conflict("HUD.drawSpeed")) == "HUD: draw speed", "CTAB-016 class and function in words")
badges = L.lua_in_env("return ModMuxTabs.tabTexts()")
check(badges[2].startswith("CONFLICTS (") and badges[8].startswith("REVIEW ("), f"PAGE-011 counts on the tabs: {list(badges.values())}")

# OVERVIEW: one line per area, Open jumps there
overview = L.lua_in_env("return ModMuxTabs.build({tab = ModMuxTabs.OVERVIEW, view = 1})")
areas = [overview.rows[i].cells[1] for i in range(1, len(overview.rows) + 1)]
print("  overview:", [(overview.rows[i].cells[1], overview.rows[i].cells[2], overview.rows[i].cells[4])
                      for i in range(1, len(overview.rows) + 1)])
check(areas[:2] == ["Mod fights", "Key clashes"], f"OV-001 overview areas: {areas}")
check(overview.rows[1].cells[4] == "Check", "OV-002 mod fights: to check")
goto = L.lua_in_env('''
    local model = ModMuxTabs.build({tab = ModMuxTabs.OVERVIEW, view = 1})
    return model.rows[1].actions[1].run()''')
check(goto.gotoTab == L.env.ModMuxTabs.CONFLICTS, "OV-005 Open goes to CONFLICTS")
L.lua_in_env('ModMux.settings.picks["Vehicle.update"] = {mode = "shared"}')
pending = L.lua_in_env("return ModMuxTabs.pendingLines()")
check(len(pending) == 1 and "Vehicle: update" in pending[1], f"OV-010 pending change listed in words: {list(pending.values())}")
L.lua_in_env("ModMuxTabs.undoPending()")
check(len(L.lua_in_env("return ModMuxTabs.pendingLines()")) == 0, "OV-011 Undo all takes it back")
L.lua_in_env('''
    local model = ModMuxTabs.build({tab = ModMuxTabs.CONFLICTS, view = ModMuxTabs.VIEW_PAIRS})
    for _, row in ipairs(model.rows) do
        if row.id == "pair:FS25_OmegaPlus>FS25_NovaPhysics" then
            for _, a in ipairs(row.actions) do
                if a.id == "winUnder" then a.run() end
            end
        end
    end''')
rank = [L.env.ModMux.settings.rank[i] for i in range(1, len(L.env.ModMux.settings.rank) + 1)]
check(rank == ["FS25_NovaPhysics"], f"CTAB-015 Let Nova win ranks Nova above Omega: {rank}")
check(L.env.ModMux.settings.picks["HUD.drawControlledEntityHUD"] is None, "CTAB-015 a pair button mutes nobody (no winner picks)")
L.lua_in_env("ModMux.settings.rank = {} ModMux.saveSettings()")
check(L.calls("Vehicle.update({}, 16)") == ["game:update", "alpha:update", "nova:update"], "SCAN-003 Vehicle.update natural order")
check(L.calls("Vehicle.getFullName({})") == ["game:name", "early:name", "nova:name"], "SCAN-003 SCAN-005 probes don't change what runs")

# playing: the probes tell whether the hidden changes still run
check(not L.play("Vehicle.draw({})", 5), "EVID-002 a few runs are not enough for a verdict on a change that never ran")
check(L.play("Vehicle.draw({}) HUD.drawSpeed({}) WheelPhysics.updateContact({})", 25), "EVID-002 verdicts after playing")
c = L.conflict("Vehicle.draw")
check(c.kind == "lost" and lua_list(c.lost)[0].mod == "FS25_NovaPhysics" and lua_list(c.lost)[0].calls >= 20,
      "EVID-002 EVID-003 Vehicle.draw: Omega's version never passes Nova's change on (lost)")
c = L.conflict("HUD.drawSpeed")
check(c.kind == "lost" and lua_list(c.lost)[0].mod == "FS25_PiTools", "EVID-002 HUD.drawSpeed: Pi's change is lost")
c = L.conflict("WheelPhysics.updateContact")
check(c.kind == "overwrite" and lua_list(c.hidden)[0].state == "runs", "EVID-002 EVID-003 updateContact: Zeta's version still runs Nova's (may block)")
check(Scan.conflicts[1].kind == "lost", "EVID-003 SCAN-032 lost conflicts sorted first after the verdicts")
evidence = os.path.join(PROFILE, "modSettings", "FS25_ModMux", "evidence.xml")
check(os.path.exists(evidence) and open(evidence, encoding="utf-8").read().count("<item") == 3, "EVID-010 evidence.xml keeps the 3 verdicts")
lines = lua_list(L.env.ModMuxTabs.explain(L.conflict("Vehicle.draw")))
check(any("not once" in line for line in lines), f"CTAB-050 explanation says the change never ran: {lines}")

review = L.env.ModMuxReview
fids = sorted(review.findings[i].id for i in range(1, len(review.findings) + 1))
print("  review:", fids)
check("duplicate:FS25_ZetaDrive|FS25_ZetaDrive_v2" in fids, "REV-001 duplicate Zeta found")
check("hard:FS25_NovaPhysics>FS25_OmegaPlus" in fids, "REV-020 hard conflict Omega switches off Nova")
check("hard:FS25_PiTools>FS25_ZetaDrive" in fids, "REV-020 hard conflict Zeta switches off Pi")

report = os.path.join(PROFILE, "modSettings", "FS25_ModMux", "ModMux.log")
check(os.path.exists(report) and "Vehicle.draw" in open(report, encoding="utf-8").read(), "REPORT-001 ModMux.log written with the conflicts")
check(boot_state() == "loading", "SAFE-002 boot marker 'loading' while the first seconds run (timers are structural)")
check(L.env.ModMuxPerf.installed, "PERF-010 timers installed")
L.frames(3, dt=4000)
check(boot_state() == "ok", "SAFE-003 boot marker 'ok' after 10 s of play")
perf = L.env.ModMuxPerf
check(perf.stats["FS25_OmegaPlus"] is not None and perf.stats["FS25_OmegaPlus"].functions >= 2, "PERF-010 Omega listener timed")
check(perf.stats["FS25_NovaPhysics"] is not None and perf.stats["FS25_NovaPhysics"].functions >= 2, "PERF-010 Nova listener + spec timed")
check(len(lua_list(L.g.NOTES)) >= 1, "REPORT-030 start warning shown")

# HUD scan: Omega's overlay and Pi's text overlap at the top right
check(ModMux.startHudScan(), "PERF-030 HUD scan starts")
L.frames(ModMux.HUD_SCAN_FRAMES + 2)
hud = [review.hudFindings[i].id for i in range(1, len(review.hudFindings) + 1)]
check(hud == ["hud:FS25_OmegaPlus|FS25_PiTools"], f"REV-030 HUD overlap Omega/Pi found: {hud}")
check(L.lua.eval("renderText") is not None and review.hudScanState == "done", "PERF-032 REV-031 HUD scan finished")

# console
out = ModMux.consolePick(ModMux, "Vehicle.update", "FS25_NovaPhysics")
check("Saved" in out, "REPORT-022 console pick saved")
out = ModMux.consolePick(ModMux, "Vehicle.saveToXMLFile", "FS25_NovaPhysics")
check("Locked" in out, "REPORT-022 console pick refuses a locked conflict")
summary = ModMux.consoleSummary(ModMux)
check("Vehicle.draw" in summary, "REPORT-021 console summary lists conflicts")

# settings for the next launch (as a player would set them on the ModMux page)
L.lua_in_env('''
    ModMux.settings.picks["Vehicle.draw"] = {mode = "shared"}
    ModMux.settings.rank = {"FS25_PiTools"}
    ModMux.settings.categoryRank.hud = {"FS25_BetaHud"}
    ModMux.settings.hibernate["FS25_OmegaPlus"] = true
    ModMux.saveSettings()
''')
check(ModMux.pendingCount() >= 4, "SET-021 changes wait for the next load")
L.lua.execute("for _, l in ipairs(g_modEventListeners) do if l.deleteMap then l:deleteMap() end end")

# ---------------------------------------------------------------------------------------------------------------
# Launch 2: the levers apply
# ---------------------------------------------------------------------------------------------------------------
print("launch 2: levers")
L = Launch()
L.load_mission()
check(L.conflict("Vehicle.draw").kind == "lost", "EVID-011 launch 2: Vehicle.draw lost from the evidence of launch 1")
applied = L.env.ModMuxLevers.applied
for cid in ["Vehicle.update", "Vehicle.draw", "HUD.drawSpeed", "HUD.drawControlledEntityHUD"]:
    a = applied[cid]
    check(a is not None and a.done, f"LEVER-030 LEVER-031 {cid} rebuilt ({a.status if a is not None else 'no plan'})")
check(applied["Vehicle.saveToXMLFile"] is None, "LEVER-010 locked conflict untouched")
check(L.calls("Vehicle.update({}, 16)") == ["game:update", "nova:update"], "LEVER-021 winner Nova: Alpha muted")
check(L.calls("Vehicle.draw({})") == ["omega:draw", "nova:draw"], "LEVER-022 shared chain: Nova's lost change runs again")
check(L.calls("HUD.drawSpeed({})") == ["zeta:drawSpeed", "pi:drawSpeed"], "LEVER-023 rank: Pi outranks Zeta, its change is back on top")
check(L.calls("HUD.drawControlledEntityHUD({})") == ["beta:hud", "omega:hud", "game:hud", "nova:hud"],
      "category rank: Beta outermost in the HUD category")
check(L.calls("WheelPhysics.updateContact({})") == ["nova:contact", "game:contact", "zeta:contact"], "LEVER-023 untouched chain still runs")
L.frames(2)
check(L.lua.eval("FS25_OmegaPlus").OMEGA_UPDATES is None, "PERF-020 parked Omega: its update doesn't run")
check(L.env.ModMuxPerf.parked["FS25_OmegaPlus"] is not None, "PERF-020 Omega counted as parked")
check(L.env.ModMux.pendingCount() == 0, "SET-021 nothing pending after the levers applied")
# re-scanning after the levers must not show the rebuilt chains as new lost changes
check(L.conflict("Vehicle.draw").after is not None, "LEVER-031 chain after the levers kept for display")
# no structural change finished: simulate a crash in the first seconds (no frames, no deleteMap)
check(boot_state() == "loading", "SAFE-002 boot marker 'loading' while levers are fresh")

# ---------------------------------------------------------------------------------------------------------------
# Launch 3: safe mode after the crash
# ---------------------------------------------------------------------------------------------------------------
print("launch 3: safe mode after an unfinished start")
L = Launch()
check(L.env.ModMux.safeMode and L.env.ModMux.safeReason == "lastLaunch", "SAFE-010 safe mode after the unfinished start")
L.load_mission()
check(L.calls("Vehicle.draw({})") == ["omega:draw"], "SAFE-013 safe mode: no lever applied")
check(not L.env.ModMuxPerf.installed, "SAFE-013 safe mode: no timers")
check('leversSuspended="true"' in open(settings_path(), encoding="utf-8").read(), "SAFE-010 levers stay suspended")
L.frames(1, dt=20000)
L.lua_in_env("ModMux.resumeLevers()")
check(L.env.ModMux.pendingCount() >= 1, "SAFE-014 SET-021 resuming the levers waits for the next load")

# ---------------------------------------------------------------------------------------------------------------
# Launch 4: kill switch
# ---------------------------------------------------------------------------------------------------------------
print("launch 4: kill switch")
kill = os.path.join(PROFILE, "modSettings", "FS25_ModMux", "MODMUX_SAFE_MODE.txt")
open(kill, "w").close()
L = Launch()
check(L.env.ModMux.safeReason == "killSwitch" and not L.env.ModMuxScan.installed, "SAFE-011 kill switch: recorder off, safe mode")
L.load_mission()
check(L.calls("Vehicle.draw({})") == ["omega:draw"], "SAFE-011 kill switch: nothing applied")
os.remove(kill)

# ---------------------------------------------------------------------------------------------------------------
# Launch 5: a savegame with farms loads without any
# ---------------------------------------------------------------------------------------------------------------
print("launch 5: abnormal load")
with open(os.path.join(SAVEGAME, "farms.xml"), "w", encoding="utf-8") as f:
    f.write('<farms><farm farmId="1"/><farm farmId="2"/></farms>')
L = Launch(farms=0)
L.load_mission()
check(L.env.ModMux.blockSaves, "SAFE-020 saves blocked")
L.lua.execute("FSBaseMission.saveSavegame({})")
check(L.g.SAVED is None, "SAFE-021 the save didn't happen")
check(boot_state() == "abnormal", "SAFE-020 boot marker 'abnormal'")
L2 = Launch()
check(L2.env.ModMux.safeReason == "abnormal", "SAFE-010 next start in safe mode after the abnormal load")
os.remove(os.path.join(SAVEGAME, "farms.xml"))

# ---------------------------------------------------------------------------------------------------------------
# Launch 6: the ModMux page (every tab, view, row and button), profiles, live settings, vehicle
# ---------------------------------------------------------------------------------------------------------------
print("launch 6: the page")
L = Launch()
L.lua_in_env("ModMux.resumeLevers()")
L = Launch()
L.load_mission()
L.frames(3, dt=4000)
check(not L.env.ModMux.safeMode, "SAFE-014 levers back on")

ui_test = r'''
local results = {errors = {}, rows = 0, actions = 0}
-- a vehicle to look at
g_localPlayer = {getCurrentVehicle = function() return VEHICLE end}
VEHICLE = {typeName = "tractor", operatingTime = 7200000, spec_motorized = {motorTemperature = {value = 92}},
    specializations = {NovaSpec},
    getFullName = function() return "Test Tractor" end, getLastSpeed = function() return 23.4 end,
    getTotalMass = function() return 8.25 end, getDamageAmount = function() return 0.6 end,
    getWearTotalAmount = function() return 0.1 end, getIsMotorStarted = function() return true end,
    getMotorRpmPercentage = function() return 0.5 end,
    getWheels = function() return {{physics = {contact = 1, tireGroundFrictionCoeff = 0.9, frictionScale = 1, netInfo = {slip = 0.4}}}} end}
-- a mod's live setting through the public API
LIVE_VALUE = 5
g_modMux.registerLiveSetting({id = "test.width", modName = "FS25_PiTools", title = "Width", kind = "number", min = 1, max = 9,
    step = 2, get = function() return LIVE_VALUE end, set = function(v) LIVE_VALUE = v end, description = "How wide"})

local function fake()
    local e = {elements = {}, textColor = {1, 1, 1, 1}}
    function e:setText(t) self.text = t end
    function e:setVisible(v) self.visible = v end
    function e:setTextColor(r, g, b, a) self.color = {r, g, b, a} end
    function e:setSelected(v) self.selected = v end
    function e:setState(v) self.state = v end
    function e:setTexts(v) self.texts = v end
    function e:setImageFilename(v) self.image = v end
    function e:setImageUVs() end
    function e:reloadData() end
    function e:setSelectedItem() end
    function e:setDataSource() end
    function e:setDelegate() end
    return e
end
local frame = ModMuxFrame.new()
frame.headerIcon, frame.mainPaging, frame.subHeader, frame.footerText, frame.emptyText = fake(), fake(), fake(), fake(), fake()
frame.detailTitle, frame.rowList = fake(), fake()
frame.colHead, frame.detailLine, frame.mainTabs = {}, {}, {}
for i = 1, 4 do frame.colHead[i] = fake() end
for i = 1, 24 do frame.detailLine[i] = fake() end
for i = 1, 6 do frame.mainTabs[i] = fake() end
frame:initialize()
frame:onGuiSetupFinished()
local cell = {attrs = {}}
function cell:getAttribute(name) self.attrs[name] = self.attrs[name] or fake() return self.attrs[name] end
cell.elements = {}

for tab = 1, 9 do
    local views = tab == ModMuxTabs.CONFLICTS and 4 or 1
    for view = 1, views do
        frame.ui.view = view
        frame:showTab(tab)
        local count = #frame.model.rows
        if count == 0 then
            -- an empty list still has the tab's own buttons (Save as new, Scan HUD, ...)
            for slot = 1, 6 do
                if frame.actionBySlot[slot] ~= nil and frame.actionBySlot[slot].id ~= "view" then
                    frame:onSlotPressed(slot)
                    results.actions = results.actions + 1
                    results.maxProfiles = math.max(results.maxProfiles or 0, #ModMuxProfiles.list)
                end
            end
        end
        for index = 1, count do
            frame:populateCellForItemInSection(frame.rowList, 1, index, cell)
            frame:onListSelectionChanged(frame.rowList, 1, index)
            results.rows = results.rows + 1
            for slot = 1, 6 do
                if frame.actionBySlot[slot] ~= nil and frame.actionBySlot[slot].id ~= "view" then
                    frame:onSlotPressed(slot)
                    results.actions = results.actions + 1
                    results.maxProfiles = math.max(results.maxProfiles or 0, #ModMuxProfiles.list)
                    -- the list may have changed: keep going with the same index if it still exists
                    if #frame.model.rows < index then break end
                    frame:onListSelectionChanged(frame.rowList, 1, index)
                end
            end
        end
        frame:update(600)
    end
end
results.vehicleRows = #(ModMuxVehicle.rows(VEHICLE) or {})
results.liveValue = LIVE_VALUE
results.profiles = results.maxProfiles or 0
results.dialogs = #DIALOGS
results.wrapped = #ModMuxFrame.wrap(string.rep("word ", 40), 30)
return results
'''
res = L.lua_in_env(ui_test)
print(f"  rows {res.rows}, button presses {res.actions}, vehicle rows {res.vehicleRows}, dialogs {res.dialogs}")
check(res.rows >= 20, "the page showed rows on its tabs")
check(res.actions >= 20, "buttons pressed")
check(res.vehicleRows >= 10, "vehicle rows")
check(res.profiles >= 1, "PROF-021 profile saved through the dialog")
check(res.wrapped >= 6, "PAGE-031 detail text wraps")
report_text = L.env.ModMux.buildReport()
check("CONFLICTS" in report_text, "report builds after the UI test")

# profiles round trip
L.lua_in_env('''
    ModMux.settings.rank = {"FS25_ZetaDrive"}
    ModMuxProfiles.saveCurrent("Round trip")
    ModMux.settings.rank = {}
    ModMuxProfiles.apply(ModMuxProfiles.indexOf("Round trip"))
''')
check(lua_list(L.env.ModMux.settings.rank) == ["FS25_ZetaDrive"], "PROF-012 profile restores the ranking")
L7 = Launch()
check(L7.env.ModMuxProfiles is not None, "launch after the UI test")
L7.load_mission()
check(L7.env.ModMuxProfiles.indexOf("Round trip") is not None, "PROF-001 profiles kept on disk")

# a step of ModMux's own work that stops with an error is logged and skipped, never passed on to the game
ok = L7.env.ModMux.guard("test step", L7.lua.eval("function() error('boom') end"))
check(ok is False, "SAFE-030 guard catches an error in ModMux's own work")
check(any("test step" in L7.g.LOGS[i] for i in range(1, len(L7.g.LOGS) + 1)), "SAFE-030 guard logs the error")

# ---------------------------------------------------------------------------------------------------------------
# Launch 8: the zip renamed back to FS25_ModMux: ModMux loads after some mods and says so
# ---------------------------------------------------------------------------------------------------------------
print("launch 8: loaded late")
L8 = Launch(modmux="FS25_ModMux")
L8.load_mission()
check(L8.env.ModMux.loadPosition() == 4, "REPORT-011 three mods load before FS25_ModMux")
check(L8.conflict("HUD.drawControlledEntityHUD") is not None, "later mods are still watched")
check("loaded before ModMux" in L8.env.ModMux.buildReport(), "REPORT-011 report names the mods loaded before ModMux")
# the page test pressed every button ("Timers off", "Park"): launch 9 needs timers and nothing parked
L8.lua_in_env("ModMux.settings.options.perfProbes = true ModMux.settings.hibernate = {} ModMux.resumeLevers()")
L8.lua.execute("for _, l in ipairs(g_modEventListeners) do if l.deleteMap then l:deleteMap() end end")

# ---------------------------------------------------------------------------------------------------------------
# Launch 9: KEYS and ERRORS
# ---------------------------------------------------------------------------------------------------------------
print("launch 9: keys and errors")
# the player's saved keys: PI_MARK moved off Left Alt + K, the game's SWITCH_SEAT on Left Ctrl + G
with open(PROFILE + "inputBinding.xml", "w", encoding="utf-8") as f:
    f.write('<inputBinding><actionBinding action="SWITCH_SEAT"><binding device="KB_MOUSE_DEFAULT" input="KEY_lctrl KEY_g"/>'
            '</actionBinding><actionBinding action="PI_MARK"><binding device="KB_MOUSE_DEFAULT" input="KEY_lalt KEY_j"/>'
            '</actionBinding></inputBinding>')
L9 = Launch()
L9.load_mission()
keys = L9.env.ModMuxKeys
ids = [keys.conflicts[i].id for i in range(1, len(keys.conflicts) + 1)]
print("  key conflicts:", ids)
ctrl_g = next((keys.conflicts[i] for i in range(1, len(keys.conflicts) + 1)
               if keys.conflicts[i].id == "keys:KB_MOUSE_DEFAULT|KEY_lctrl KEY_g"), None)
check(ctrl_g is not None and ctrl_g.kind == "mods", "KEYS-011 Left Ctrl + G: Alpha Wheels and Omega Plus clash")
if ctrl_g is not None:
    names = sorted(ctrl_g.actions[i].name for i in range(1, len(ctrl_g.actions) + 1))
    check(names == ["AW_TOGGLE", "OP_MENU", "SWITCH_SEAT"], f"KEYS-010 Left Ctrl + G actions (the game's too): {names}")
    check(ctrl_g.keyText == "Left Ctrl + G", "KEYS-012 keys shown readable")
check(not any("KEY_lshift KEY_x" in i for i in ids), "KEYS-010 on foot vs. in a vehicle is no clash")
check(not any("KEY_lalt KEY_k" in i for i in ids), "KEYS-002 the player's own key (inputBinding.xml) wins over a mod's default")
check(L9.env.ModMuxKeys.stats.fromFile, "KEYS-001 keys read from inputBinding.xml")

errs = L9.env.ModMuxErrors
entries = [errs.entries[i] for i in range(1, len(errs.entries) + 1)]
for e in entries:
    print(f"  error entry: {e.mod} {e.level} {e.how} {e.text!r}")
check(any(e.mod == "FS25_ZetaDrive_v2" and e.level == "warning" and "wheelSize" in e.text and "3 places" in e.text
          for e in entries), "ERR-004 ERR-002 warning while a mod loads goes to that mod, formatted")
check(any(e.mod == "FS25_ZetaDrive_v2" and e.level == "error" and e.how == "print" for e in entries), "ERR-001 printed error recorded")
check(any(e.mod == "FS25_OmegaPlus" and "looks old" in e.text for e in entries), "ERR-004 a message naming a mod goes to that mod")
check(not any("ModMux" in e.mod for e in entries), "ERR-004 ModMux's own lines are not listed")
check(L9.env.ModMuxPerf.installed, "launch 9 has timers")
L9.lua.execute("BREAK_BRITTLE = true")
L9.lua.execute('''
    for i = 1, 3 do
        for _, listener in ipairs(g_modEventListeners) do
            if listener.update ~= nil then
                local ok = pcall(listener.update, listener, 16)  -- the engine catches a listener's error and goes on
            end
        end
    end''')
L9.lua.execute("BREAK_BRITTLE = nil")
L9.frames(1)
entries = [errs.entries[i] for i in range(1, len(errs.entries) + 1)]
stop = [e for e in entries if e.how == "stop"]
check(len(stop) == 1 and stop[0].mod == "FS25_ZetaDrive_v2" and stop[0].count >= 2, f"ERR-010 stopped update seen per frame: {[(e.mod, e.count) for e in stop]}")
check(L9.env.ModMuxPerf.open is None, "no call left open after a good frame")
model = L9.lua_in_env("return ModMuxTabs.build({tab = ModMuxTabs.ERRORS, view = 1})")
first = [model.rows[i].cells[1] for i in range(1, len(model.rows) + 1)]
check(first == sorted(first[:len([x for x in first if x != "Game / not attributed"])]) + [x for x in first if x == "Game / not attributed"],
      f"ERR-020 errors sorted by mod: {first}")
report = L9.env.ModMux.buildReport()
check("KEYS:" in report and "ERRORS:" in report and "stopped with a Lua error" in report, "REPORT-004 report has keys and errors")
check("Left Ctrl + G" in report, "REPORT-004 report lists the key clash")
os.remove(PROFILE + "inputBinding.xml")

finish()

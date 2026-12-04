"""Requirement tests of FS25_ModMux, part 2: settings, safety, ModMux.log and the console, profiles
(docs/specs: settings.md, safety.md, console.md, profiles.md). Every check names the requirement it checks.

Usage: python tests/test_specs_state.py          (needs: pip install lupa)"""
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *  # noqa: E402,F401,F403
from harness import finish, fresh, test, lua_dict, leave, WRITTEN  # noqa: E402

FOLDER = os.path.join(PROFILE, "modSettings", "FS25_ModMux")


def text_of(name):
    with open(os.path.join(FOLDER, name), encoding="utf-8") as f:
        return f.read()


def marker():
    path = os.path.join(FOLDER, "boot.xml")
    return ET.parse(path).getroot() if os.path.exists(path) else None


def prints(L):
    return lua_list(L.g.PRINTS)


# ---------------------------------------------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------------------------------------------


@test
def settings_defaults():
    L = fresh()
    res = L.lua_in_env('''local s = ModMux.settings
        return #s.rank, next(s.categoryRank) == nil, next(s.picks) == nil, next(s.hibernate) == nil, next(s.live) == nil,
            next(s.dismissed) == nil, s.options.warnOnScreen, s.options.budgetFps, s.options.perfProbes, s.options.hudAutoScan,
            s.options.leversSuspended''')
    check(res == (0, True, True, True, True, True, True, 60, True, True, False), "SET-001 the defaults: %s" % (res,))


@test
def settings_file():
    L = fresh()
    L.lua_in_env('''local s = ModMux.settings
        s.rank = {"FS25_PiTools", "FS25_AlphaWheels"}
        s.categoryRank = {hud = {"FS25_BetaHud"}, wheels = {}, ai = {"FS25_ZetaDrive", "FS25_PiTools"}}
        s.picks = {["Vehicle.update"] = {mode = "winner", mod = "FS25_NovaPhysics"}, ["HUD.drawSpeed"] = {mode = "shared"}}
        s.hibernate = {FS25_OmegaPlus = true, FS25_BetaHud = true}
        s.live = {["x.b"] = "true", ["x.a"] = "5"}
        s.dismissed = {["duplicate:a|b"] = true}
        s.options.budgetFps = 90
        s.options.warnOnScreen = false
        s.options.leversSuspended = true
        ModMux.saveSettings()''')
    root = ET.parse(os.path.join(FOLDER, "settings.xml")).getroot()
    check(root.tag == "modMux" and root.get("version") == "1", "SET-010 <modMux version=1>")
    check(root.find("options").attrib == {"warnOnScreen": "false", "perfProbes": "true", "hudAutoScan": "true",
                                          "leversSuspended": "true", "budgetFps": "90"}, "SET-010 options %s" % root.find("options").attrib)
    check([m.get("name") for m in root.findall("rank/mod")] == ["FS25_PiTools", "FS25_AlphaWheels"], "SET-010 rank highest first")
    cats = [(c.get("name"), [m.get("name") for m in c.findall("mod")]) for c in root.findall("categories/category")]
    check(cats == [("ai", ["FS25_ZetaDrive", "FS25_PiTools"]), ("hud", ["FS25_BetaHud"])],
          "SET-010 category rankings in name order, empty ones left out: %s" % cats)
    picks = [p.attrib for p in root.findall("picks/pick")]
    check(picks == [{"slot": "HUD.drawSpeed", "mode": "shared"},
                    {"slot": "Vehicle.update", "mode": "winner", "mod": "FS25_NovaPhysics"}], "SET-010 picks: %s" % picks)
    check([m.get("name") for m in root.findall("hibernate/mod")] == ["FS25_BetaHud", "FS25_OmegaPlus"], "SET-010 parked mods")
    check([s.attrib for s in root.findall("live/setting")] == [{"id": "x.a", "value": "5"}, {"id": "x.b", "value": "true"}],
          "SET-010 live values")
    check([d.get("id") for d in root.findall("dismissed/item")] == ["duplicate:a|b"], "SET-010 dismissed")
    res = L.lua_in_env('''local a, b = ModMux.settings, ModMux.loadSettings()
        local same = ModMux.setupKey(a) == ModMux.setupKey(b) and b.live["x.a"] == "5" and b.live["x.b"] == "true"
            and b.dismissed["duplicate:a|b"] == true
        for k, v in pairs(a.options) do same = same and b.options[k] == v end
        return same''')
    check(res is True, "SET-010 read back the same")


@test
def settings_read_rules():
    reset_settings()
    os.makedirs(FOLDER, exist_ok=True)
    with open(os.path.join(FOLDER, "settings.xml"), "w", encoding="utf-8") as f:
        f.write('<modMux version="1"><options budgetFps="45"/><picks><pick slot="A.f" mode="bogus" mod="x"/>'
                '<pick slot="B.f" mode="winner" mod="FS25_PiTools"/></picks></modMux>')
    L = Launch(quiet=True)
    res = L.lua_in_env('''local s = ModMux.settings
        return s.picks["A.f"] == nil, s.picks["B.f"] ~= nil and s.picks["B.f"].mod, s.options.budgetFps, s.options.warnOnScreen,
            s.options.perfProbes, s.options.hudAutoScan, s.options.leversSuspended''')
    check(res[:2] == (True, "FS25_PiTools"), "SET-011 a pick of another mode is dropped: %s" % (res,))
    check(res[2:] == (45, True, True, True, False), "SET-011 missing options keep their defaults: %s" % (res,))


@test
def settings_saved_at_once():
    L = fresh()
    L.load_mission()
    L.lua_in_env('''local model = ModMuxTabs.build({tab = ModMuxTabs.CONFLICTS, view = ModMuxTabs.VIEW_SIMPLE})
        model.rows[1].actions[1].run()''')
    root = ET.parse(os.path.join(FOLDER, "settings.xml")).getroot()
    check(len(root.findall("rank/mod")) == 1, "SET-012 a button's change is in settings.xml at once")
    L.env.ModMux.consolePark(L.env.ModMux, "FS25_PiTools")
    root = ET.parse(os.path.join(FOLDER, "settings.xml")).getroot()
    check([m.get("name") for m in root.findall("hibernate/mod")] == ["FS25_PiTools"], "SET-012 a console command's too")


@test
def settings_this_load():
    L = fresh()
    res = L.lua_in_env('''ModMux.settings.rank[1] = "FS25_PiTools"
        ModMux.settings.options.perfProbes = false
        return #ModMux.applied.rank, ModMux.applied.perfProbes''')
    check(res == (0, True), "SET-020 this load keeps its own copy of the setup and the timers switch: %s" % (res,))
    L = fresh()
    L.load_mission()
    P = L.env.ModMux.pendingCount
    check(P() == 0, "SET-021 nothing waits after a plain start")
    L.lua_in_env('ModMux.settings.picks["Vehicle.draw"] = {mode = "shared"}')
    check(P() == 1, "SET-021 one conflict with another plan")
    L.lua_in_env('ModMux.settings.rank = {"FS25_PiTools"}')
    check(P() == 2, "SET-021 the ranking changes the plan of HUD.drawSpeed")
    L.lua_in_env('ModMux.settings.hibernate.FS25_OmegaPlus = true')
    check(P() == 3, "SET-021 a parked mod")
    L.lua_in_env('ModMux.settings.options.perfProbes = false')
    check(P() == 4, "SET-021 the timers switch")
    L.lua_in_env('ModMux.settings.options.leversSuspended = true')
    check(P() == 5, "SET-021 the levers switch")
    L.lua_in_env('ModMux.safeReason = "killSwitch" ModMux.safeMode = true')
    check(P() == 4, "SET-021 not the levers switch with the kill switch")
    L.lua_in_env('ModMux.settings.options.leversSuspended = false')
    check(P() == 4, "SET-021 not the levers switch with the kill switch, either way")
    L = fresh()
    L.lua_in_env('ModMux.settings.picks["Vehicle.update"] = {mode = "winner", mod = "FS25_NovaPhysics"} ModMux.saveSettings()')
    L = Launch(quiet=True)
    L.load_mission()
    check(L.env.ModMux.pendingCount() == 0, "SET-021 the same winner: nothing waits")
    L.lua_in_env('ModMux.settings.picks["Vehicle.update"].mod = "FS25_AlphaWheels"')
    check(L.env.ModMux.pendingCount() == 1, "SET-021 another winner is another plan")
    res = L.lua_in_env('''local a = {rank = {"A"}, categoryRank = {hud = {}}, picks = {}, hibernate = {}, live = {x = "1"}}
        local b = {rank = {"A"}, categoryRank = {}, picks = {}, hibernate = {B = false}, live = {}}
        local c = {rank = {"A"}, categoryRank = {}, picks = {["X.f"] = {mode = "shared"}}, hibernate = {}, live = {}}
        local d = {rank = {"A"}, categoryRank = {}, picks = {}, hibernate = {B = true}, live = {}}
        local e = {rank = {"A"}, categoryRank = {ai = {"A"}}, picks = {}, hibernate = {}, live = {}}
        local f = {rank = {"B"}, categoryRank = {}, picks = {}, hibernate = {}, live = {}}
        local k = ModMux.setupKey
        return k(a) == k(b), k(a) == k(c), k(a) == k(d), k(a) == k(e), k(a) == k(f)''')
    check(res == (True, False, False, False, False), "SET-022 the same setup: live values and empty rankings don't count %s"
          % (res,))


# ---------------------------------------------------------------------------------------------------------------
# Safety
# ---------------------------------------------------------------------------------------------------------------


@test
def boot_marker():
    L = fresh()
    L.lua_in_env('''ModMux.settings.picks["Vehicle.update"] = {mode = "winner", mod = "FS25_NovaPhysics"}
        ModMux.settings.hibernate.FS25_OmegaPlus = true
        ModMux.saveSettings()''')
    L = Launch(quiet=True)
    L.load_mission()
    root = marker()
    check(root.tag == "modMuxBoot" and root.get("state") == "loading" and root.get("date") == "2026-11-17 12:00",
          "SAFE-001 boot.xml state and date: %s" % root.attrib)
    check(root.get("levers") == "2", "SAFE-002 the number of plans and parked mods: %s" % root.get("levers"))
    leave(L)
    check(marker().get("state") == "ok", "SAFE-003 leaving the map: ok")
    L = fresh()
    L.lua_in_env("ModMux.settings.options.perfProbes = false ModMux.saveSettings()")
    L = Launch(quiet=True)
    L.load_mission()
    check(marker() is None, "SAFE-002 nothing structural: no marker")
    # real time: 10 s since the mission loaded, without frame time
    L = fresh()
    L.lua.execute("T_NOW = 100 getTimeSec = function() return T_NOW end")
    L.load_mission()
    check(marker().get("state") == "loading", "SAFE-002 loading")
    L.lua.execute("T_NOW = 109.9")
    L.frames(1, dt=0)
    check(marker().get("state") == "loading", "SAFE-003 not before 10 s")
    L.lua.execute("T_NOW = 110")
    L.frames(1, dt=0)
    check(marker().get("state") == "ok", "SAFE-003 10 s in real time")
    L = fresh()
    L.load_mission()
    L.frames(1, dt=9999)
    check(marker().get("state") == "loading", "SAFE-003 9999 ms of play is not enough")
    L.frames(1, dt=1)
    check(marker().get("state") == "ok", "SAFE-003 10 s of play")


@test
def safe_mode_reasons():
    L = fresh()
    L.load_mission()  # leaves "loading" behind: the start didn't finish
    L = Launch(quiet=True)
    check(L.env.ModMux.safeMode and L.env.ModMux.safeReason == "lastLaunch", "SAFE-010 lastLaunch")
    check(marker().get("state") == "ok", "SAFE-010 the marker is set back to ok")
    root = ET.parse(os.path.join(FOLDER, "settings.xml")).getroot()
    check(root.find("options").get("leversSuspended") == "true", "SAFE-010 leversSuspended set")
    reset_settings()
    os.makedirs(FOLDER, exist_ok=True)
    with open(os.path.join(FOLDER, "boot.xml"), "w", encoding="utf-8") as f:
        f.write('<modMuxBoot state="abnormal"/>')
    L = Launch(quiet=True)
    check(L.env.ModMux.safeReason == "abnormal" and marker().get("state") == "ok", "SAFE-010 abnormal")
    L = Launch(quiet=True)
    check(L.env.ModMux.safeReason == "suspended", "SAFE-012 levers suspended: safe mode, suspended")
    L.lua_in_env("ModMux.resumeLevers()")
    root = ET.parse(os.path.join(FOLDER, "settings.xml")).getroot()
    check(root.find("options").get("leversSuspended") == "false", "SAFE-014 levers back on, saved")
    L = Launch(quiet=True)
    check(not L.env.ModMux.safeMode, "SAFE-014 ... from the next load")
    L.lua_in_env("ModMux.suspendLevers()")
    check(ET.parse(os.path.join(FOLDER, "settings.xml")).getroot().find("options").get("leversSuspended") == "true",
          "SAFE-014 all levers off, saved")
    check(not L.env.ModMux.safeMode, "SAFE-014 ... this load goes on")


@test
def kill_switch():
    reset_settings()
    os.makedirs(FOLDER, exist_ok=True)
    open(os.path.join(FOLDER, "MODMUX_SAFE_MODE.txt"), "w").close()
    L = Launch(quiet=True)
    E = L.env
    check(E.ModMux.safeReason == "killSwitch", "SAFE-011 safe mode killSwitch")
    check(not E.ModMuxScan.installed and not E.ModMuxErrors.installed, "SAFE-011 no recorder, no error watch")
    check(E.ModMuxScan.transparent[L.lua.eval("FSBaseMission.saveSavegame")] is None, "SAFE-011 no save guard")
    L.load_mission()
    check(not any(c.watch is not None for c in lua_list(E.ModMuxScan.conflicts)), "SAFE-011 no counters")
    os.remove(os.path.join(FOLDER, "MODMUX_SAFE_MODE.txt"))


@test
def safe_mode_runs():
    L = fresh()
    L.lua_in_env('''ModMux.settings.picks["Vehicle.update"] = {mode = "winner", mod = "FS25_NovaPhysics"}
        ModMux.settings.hibernate.FS25_OmegaPlus = true
        ModMux.suspendLevers()''')
    L = Launch(quiet=True)
    L.load_mission()
    L.frames(2)
    E = L.env
    check(E.ModMux.safeReason == "suspended", "SAFE-013 safe mode")
    check(L.calls("Vehicle.update({}, 16)") == ["game:update", "alpha:update", "nova:update"], "SAFE-013 no chain rebuilt")
    check(L.lua.eval("FS25_OmegaPlus").OMEGA_UPDATES is not None and len(lua_dict(E.ModMuxPerf.parked)) == 0,
          "SAFE-013 nothing parked")
    check(not E.ModMuxPerf.installed, "SAFE-013 no timers")
    check(len(lua_list(E.ModMuxScan.conflicts)) == 7 and len(lua_list(E.ModMuxReview.findings)) >= 1,
          "SAFE-013 conflicts and REVIEW still there")
    check(any(c.watch is not None for c in lua_list(E.ModMuxScan.conflicts)), "SAFE-013 the evidence still runs")
    report = text_of("ModMux.log")
    check("SAFE MODE: suspended. No conflict was rewired, nothing parked, no timers." in report, "REPORT-002 safe mode line")
    check(E.ModMux.consoleSummary(E.ModMux).startswith("ModMux: 7 conflicts, 0 changes wait for the next load, SAFE MODE (suspended)"),
          "REPORT-021 safe mode in the console summary")
    boot = [p for p in prints(L) if " loaded at position " in p]
    check(len(boot) == 1 and ", SAFE MODE (suspended), " in boot[0], "REPORT-010 safe mode in the boot line: %s" % boot)


@test
def abnormal_load():
    def setup(farms_xml, current="{{farmId = 1}}", server=True, directory=True):
        reset_settings()
        path = os.path.join(SAVEGAME, "farms.xml")
        with open(path, "w", encoding="utf-8") as f:
            f.write(farms_xml)
        L = Launch(quiet=True)
        L.lua.execute("g_farmManager.farms = %s" % current)
        if not server:
            L.lua.execute("g_currentMission.getIsServer = function() return false end")
        if not directory:
            L.lua.execute("g_currentMission.missionInfo.savegameDirectory = nil")
        L.load_mission()
        os.remove(path)
        return L
    two = '<farms><farm farmId="1"/><farm farmId="2"/></farms>'
    L = setup(two, current="{}")
    check(L.env.ModMux.blockSaves and marker().get("state") == "abnormal", "SAFE-020 farms gone: saves blocked, abnormal")
    check(any(line.startswith("error: [ModMux] this savegame had 2 farm(s) and loaded with none") for line in lua_list(L.g.LOGS)),
          "SAFE-020 an error is logged")
    check("SAVES BLOCKED: this savegame had farms and loaded with none." in text_of("ModMux.log"), "REPORT-002 blocked line")
    L.lua.execute("NOTES = {} NOTE_KINDS = {} FSBaseMission.saveSavegame({})")
    check(L.g.SAVED is None, "SAFE-021 no save")
    check(any(line.startswith("warning: [ModMux] save blocked") for line in lua_list(L.g.LOGS)), "SAFE-021 a warning")
    check(lua_list(L.g.NOTES) == [TEXTS["mm_notify_saveBlocked"]] and lua_list(L.g.NOTE_KINDS) == [2],
          "SAFE-021 a critical notification: %s" % lua_list(L.g.NOTES))
    L = setup(two, current="{{farmId = 0}}")
    check(L.env.ModMux.blockSaves, "SAFE-020 the spectator farm doesn't count")
    L = setup('<farms><farm/></farms>', current="{}")
    check(L.env.ModMux.blockSaves, "SAFE-020 a farm without farmId counts")
    L = setup('<farms><farm farmId="0"/></farms>', current="{}")
    check(not L.env.ModMux.blockSaves, "SAFE-020 a farm 0 in farms.xml doesn't count")
    L = setup(two, current="{}", server=False)
    check(not L.env.ModMux.blockSaves, "SAFE-020 a client is never checked")
    L = setup(two, current="{}", directory=False)
    check(not L.env.ModMux.blockSaves, "SAFE-020 a game without a savegame folder is never checked")
    L = setup(two)
    check(not L.env.ModMux.blockSaves, "SAFE-020 farms there: nothing blocked")
    reset_settings()
    L = Launch(quiet=True, game_extra='function FSBaseMission.saveSavegame(self, a, b) SAVE_ARGS = {a, b} return "r1", "r2" end')
    res = L.lua.eval("function() local x, y = FSBaseMission.saveSavegame({}, 1, 2) return x, y, SAVE_ARGS[1], SAVE_ARGS[2] end")()
    check(L.env.ModMuxScan.transparent[L.lua.eval("FSBaseMission.saveSavegame")] is not None and res == ("r1", "r2", 1, 2),
          "SAFE-021 not blocked: the game's save with its arguments and results %s" % (res,))


@test
def own_errors_leaving():
    # the evidence read when the map is left stops with an error: logged and skipped, leaving goes on
    L = fresh()
    L.load_mission()
    L.lua_in_env('ModMuxScan.updateEvidence = function() error("evidence boom") end')
    report = os.path.join(os.path.dirname(settings_path()), "ModMux.log")
    if os.path.exists(report):
        os.remove(report)
    leave(L)
    logs = [line for line in lua_list(L.g.LOGS) if "evidence boom" in line]
    check(len(logs) == 1 and logs[0].startswith("error: [ModMux] evidence stopped with an error, ModMux carries on without it: "),
          "SAFE-030 the evidence read when the map is left: logged and skipped: %s" % logs)
    check(L.lua_in_env("return ModMux.errors[#ModMux.errors]") == "evidence", "SAFE-030 the step is noted")
    check(os.path.exists(report), "SAFE-030 leaving goes on: the report is still written")


@test
def own_errors():
    L = fresh()
    res = L.lua_in_env('''local got
        local ok = ModMux.guard("good step", function(a, b) got = a + b end, 2, 3)
        local bad = ModMux.guard("test step", function() error("boom") end)
        return ok, got, bad, ModMux.errors[#ModMux.errors]''')
    check(res == (True, 5, False, "test step"), "SAFE-030 a step runs with its arguments; one that fails is skipped %s" % (res,))
    logs = [line for line in lua_list(L.g.LOGS) if "test step" in line]
    check(len(logs) == 1 and logs[0].startswith("error: [ModMux] test step stopped with an error, ModMux carries on without it: ")
          and "boom" in logs[0], "SAFE-030 logged: %s" % logs)
    res = L.lua_in_env('''local G = ModMuxOrigin.G
        local saved = G.coroutine
        G.coroutine = nil
        local got
        local ok = ModMux.guard("plain step", function(a) got = a end, 7)
        local errors = #ModMux.errors
        local caught = pcall(ModMux.guard, "plain failing step", function() error("bang") end)
        G.coroutine = saved
        return ok, got, caught, #ModMux.errors == errors''')
    check(res == (True, 7, False, True), "SAFE-031 without coroutines a step runs directly and its error isn't caught: %s"
          % (res,))


# ---------------------------------------------------------------------------------------------------------------
# ModMux.log, the log, the console
# ---------------------------------------------------------------------------------------------------------------


@test
def report_file():
    L = fresh()
    L.load_mission()
    path = os.path.join(FOLDER, "ModMux.log")
    check(os.path.exists(path), "REPORT-001 written on the mission's first update")
    os.remove(path)
    L.lua.execute("for i = 1, 20 do Vehicle.draw({}) end")
    L.env.ModMux.checkEvidence()
    check(os.path.exists(path), "REPORT-001 written when a verdict changes")
    os.remove(path)
    answer = L.env.ModMux.consoleReport(L.env.ModMux)
    check(os.path.exists(path) and answer == "Written: " + FOLDER.replace("\\", "/") + "/ModMux.log",
          "REPORT-025 modMuxReport writes it: %s" % answer)
    os.remove(path)
    L.lua.execute("SAVED_CREATE = createFile createFile = function() return 0 end")
    answer = L.env.ModMux.consoleReport(L.env.ModMux)
    L.lua.execute("createFile = SAVED_CREATE")
    check(not os.path.exists(path) and answer == "Could not write " + FOLDER.replace("\\", "/") + "/ModMux.log",
          "REPORT-025 a file it can't make: %s" % answer)
    leave(L)
    check(os.path.exists(path), "REPORT-001 written when the map is left")


@test
def report_content():
    L = fresh()
    L.lua.execute('Logging.error("engine thing %d", 5)')
    L.load_mission()
    E = L.env
    E.ModMux.settings.dismissed["duplicate:FS25_ZetaDrive|FS25_ZetaDrive_v2"] = True
    report = E.ModMux.buildReport()
    lines = report.split("\n")
    mods = len(lua_list(E.ModMuxOrigin.mods))
    check(lines[0] == "ModMux 1.0.0.0 report, 2026-11-17 12:00", "REPORT-002 first line: %s" % lines[0])
    check(lines[1] == "Mods: %d active, ModMux loaded as number 2" % mods, "REPORT-002 second line: %s" % lines[1])
    check(lines[2] == E.ModMux.earlyText(), "REPORT-002 the early-mods line")
    check(re.match(r"Hook recorder: on, hooks recorded: \d+ \(by mods: \d+\), function owners on \(", lines[3]) is not None,
          "REPORT-002 the recorder line: %s" % lines[3])
    check(lines[4].startswith("Scan boot"), "REPORT-002 then the scans")
    check("CONFLICTS: 7" in lines, "REPORT-003 CONFLICTS: 7")
    i = lines.index("[Both run] Vehicle.update  (AlphaWheels, NovaPhysics)")
    check(lines[i + 1] == "    " + TEXTS["mm_ex_shared"].replace("%s", "AlphaWheels > NovaPhysics"),
          "REPORT-003 the explanation follows: %s" % lines[i + 1])
    check("KEYS: 2 shared by mods, 0 shared with the game" in lines, "REPORT-004 KEYS line: %s" % [x for x in lines if "KEYS" in x])
    check("- Left Ctrl + G: AW_TOGGLE (FS25_AlphaWheels), OP_MENU (FS25_OmegaPlus)" in lines, "REPORT-004 a clash")
    err = [x for x in lines if x.startswith("ERRORS: ")]
    check(len(err) == 1 and re.match(r"ERRORS: \d+ errors, \d+ warnings from \d+ mods", err[0]) is not None, "REPORT-004 %s" % err)
    check("  Zeta Drive (FS25_ZetaDrive_v2)" in lines and "    [warning x1] Unknown config value 'wheelSize' in 3 places" in lines,
          "REPORT-004 entries under their mod")
    check("  Game / not attributed" in lines and "    [error x1] engine thing 5" in lines, "REPORT-004 the game's entries")
    rev = [x for x in lines if x.startswith("REVIEW: ")]
    check(len(rev) == 1 and "- Possible duplicate: FS25_ZetaDrive, FS25_ZetaDrive_v2 (dismissed)" in lines,
          "REPORT-004 REVIEW with a dismissed finding")
    check(not any(x.startswith("PARKED") for x in lines), "REPORT-004 no PARKED line without parked mods")
    boot = [p for p in prints(L) if " loaded at position " in p]
    check(len(boot) == 1 and re.match(r"\[ModMux\] 1\.0\.0\.0 loaded at position 2 of %d mods, levers on, hook recorder on, "
                                      r"function owners on \(" % mods, boot[0]) is not None, "REPORT-010 boot line: %s" % boot)
    check("[ModMux] " + E.ModMux.earlyText() in prints(L), "REPORT-010 the early-mods line printed")
    sev = [c.severity for c in lua_list(E.ModMuxScan.conflicts)]
    summary = ("[ModMux] 7 conflicts (%d serious, %d may block, %d shared), 0 rewired this load, 0 mods parked, "
               "report in modSettings/FS25_ModMux/ModMux.log" % (sev.count(3), sev.count(2), sev.count(1)))
    check(summary in prints(L), "REPORT-012 the summary line: %s" % [p for p in prints(L) if "conflicts (" in p])
    # with a lever and a parked mod, and a lost conflict
    E.ModMux.settings.picks["Vehicle.update"] = L.lua.table_from({"mode": "winner", "mod": "FS25_NovaPhysics"})
    L.lua_in_env("ModMux.settings.hibernate.FS25_OmegaPlus = true ModMux.saveSettings()")
    L.lua.execute("for i = 1, 20 do Vehicle.draw({}) end")
    E.ModMux.checkEvidence()
    leave(L)
    L = Launch(quiet=True)
    L.load_mission()
    lines = L.env.ModMux.buildReport().split("\n")
    i = lines.index("[Both run] Vehicle.update  (AlphaWheels, NovaPhysics)")
    check("    This load: winner FS25_NovaPhysics (ok)" in lines[i:i + 8], "REPORT-003 This load line")
    check("PARKED: FS25_OmegaPlus" in lines, "REPORT-004 PARKED line")
    check("[ModMux]   lost changes in Vehicle.draw: NovaPhysics, OmegaPlus" in prints(L), "REPORT-012 the lost line")
    check(any("1 rewired this load, 1 mods parked" in p for p in prints(L)), "REPORT-012 rewired and parked counts")


@test
def early_mods():
    L = fresh()
    L.lua.execute('''for i = 1, 7 do table.insert(MODS, {modName = "AAA" .. i, title = "A" .. i}) end
        table.insert(MODS, {modName = "AAA_dlc", title = "DLC", isDLC = true})''')
    L.lua_in_env("ModMuxOrigin.refreshMods()")
    early = lua_list(L.env.ModMux.earlyMods())
    check(early == ["AAA1", "AAA2", "AAA3", "AAA4", "AAA5", "AAA6", "AAA7", "ACM_EarlyBird"], "REPORT-011 early mods, no DLC: %s" % early)
    check(L.env.ModMux.loadPosition() == 9, "REPORT-011 ModMux's place")
    check(L.env.ModMux.earlyText() == "8 mod(s) loaded before ModMux (AAA1, AAA2, AAA3, AAA4, AAA5 +3): changes they made with "
          "Utils can't be seen. ModMux loads first when its zip is named FS25_0_ModMux.zip.", "REPORT-011 %s" % L.env.ModMux.earlyText())


@test
def console():
    L = fresh()
    check(len(lua_dict(L.g.CONSOLE)) == 0, "REPORT-020 no commands before loadMap")
    L.load_mission()
    E, M = L.env, L.env.ModMux
    check(sorted(lua_dict(L.g.CONSOLE)) == ["modMux", "modMuxLevers", "modMuxPark", "modMuxPick", "modMuxReport"],
          "REPORT-020 the five commands")
    lines = M.consoleSummary(M).split("\n")
    check(lines[0] == "ModMux: 7 conflicts, 0 changes wait for the next load", "REPORT-021 %s" % lines[0])
    check("  [Both run] Vehicle.update: FS25_AlphaWheels, FS25_NovaPhysics -> load order" in lines and len(lines) == 8,
          "REPORT-021 one line per conflict")
    check(M.consolePick(M, "Nope.f", "shared") == "Unknown conflict id (see 'modMux'): Nope.f", "REPORT-022 unknown id")
    check(M.consolePick(M, "vehicle:getSpeedLimit|FS25_AlphaWheels+FS25_NovaPhysics", "shared").startswith("Unknown conflict id"),
          "REPORT-022 a type conflict")
    check(M.consolePick(M, "Vehicle.saveToXMLFile", "shared") == "Locked: Vehicle.saveToXMLFile", "REPORT-022 locked")
    check(M.consolePick(M, "Vehicle.update", "fs25_novaphysics") == "Saved, applies on the next load: winner FS25_NovaPhysics"
          and M.settings.picks["Vehicle.update"].mod == "FS25_NovaPhysics", "REPORT-022 a mod name, case ignored")
    check(M.consolePick(M, "Vehicle.update", "FS25_PiTools") == "Not in this conflict: FS25_PiTools", "REPORT-022 not its mod")
    check(M.consolePick(M, "Vehicle.update", "shared") == "Saved, applies on the next load: shared chain"
          and M.settings.picks["Vehicle.update"].mode == "shared", "REPORT-022 shared")
    check(M.consolePick(M, "Vehicle.update", "default") == "Saved, applies on the next load: load order"
          and M.settings.picks["Vehicle.update"] is None, "REPORT-022 default clears")
    M.consolePick(M, "Vehicle.update", "shared")
    M.consolePick(M, "Vehicle.update")
    check(M.settings.picks["Vehicle.update"] is None, "REPORT-022 no choice clears")
    check(M.consolePark(M, "FS25_Nope") == "Unknown mod: FS25_Nope", "REPORT-023 unknown mod")
    check(M.consolePark(M, "FS25_PiTools") == "FS25_PiTools is parked on the next load" and M.settings.hibernate["FS25_PiTools"],
          "REPORT-023 park")
    check(M.consolePark(M, "FS25_PiTools", "off") == "FS25_PiTools runs normally on the next load"
          and M.settings.hibernate["FS25_PiTools"] is None, "REPORT-023 unpark")
    check(M.consoleLevers(M, "off") == "Levers off from the next load" and M.settings.options.leversSuspended, "REPORT-024 off")
    check(M.consoleLevers(M, "on") == "Levers on from the next load" and not M.settings.options.leversSuspended, "REPORT-024 on")
    check(M.consoleLevers(M, "maybe") == "modMuxLevers on|off", "REPORT-024 usage")
    leave(L)
    check(len(lua_dict(L.g.CONSOLE)) == 0, "REPORT-020 removed when the map is left")


@test
def start_notifications():
    def run(setup="", farms=None, seconds=8.0, before_mission=""):
        L = fresh()
        if setup:
            L.lua_in_env(setup + " ModMux.saveSettings()")
            L = Launch(quiet=True)
        if farms is not None:
            L.lua.execute("g_farmManager.farms = {}")
            with open(os.path.join(SAVEGAME, "farms.xml"), "w", encoding="utf-8") as f:
                f.write('<farms><farm farmId="1"/></farms>')
        L.lua.execute(before_mission)
        L.load_mission()
        if farms is not None:
            os.remove(os.path.join(SAVEGAME, "farms.xml"))
        L.lua.execute("NOTES = {} NOTE_KINDS = {}")
        L.frames(1, dt=int(seconds * 1000))
        return L, lua_list(L.g.NOTES), lua_list(L.g.NOTE_KINDS)
    flat_text = TEXTS["mm_notify_flat"] % 1
    L, notes, kinds = run(seconds=7.9)
    check(notes == [], "REPORT-030 not before 8 s")
    L.lua.execute("for i = 1, 20 do Vehicle.draw({}) end")
    L.env.ModMux.checkEvidence()
    L.frames(1, dt=100)
    check(lua_list(L.g.NOTES) == [flat_text] and lua_list(L.g.NOTE_KINDS) == [2],
          "REPORT-030 a lost change makes a flat finding: critical %s" % lua_list(L.g.NOTES))
    L.frames(1, dt=10000)
    check(len(lua_list(L.g.NOTES)) == 1, "REPORT-030 only once")
    L.lua_in_env('ModMux.settings.dismissed["hard:FS25_NovaPhysics>FS25_OmegaPlus"] = true ModMux.saveSettings()')
    leave(L)
    L = Launch(quiet=True)
    L.load_mission()
    L.frames(1, dt=8000)
    check(lua_list(L.g.NOTES) == [TEXTS["mm_notify_lost"] % 1] and lua_list(L.g.NOTE_KINDS) == [1],
          "REPORT-030 lost conflicts, flat findings dismissed: info %s" % lua_list(L.g.NOTES))
    folder_pair = os.path.join(FOLDER, "knownIncompatible.xml")
    L, notes, kinds = run()
    check(notes == [], "REPORT-030 nothing to say: no notification")
    reset_settings()
    os.makedirs(FOLDER, exist_ok=True)
    with open(folder_pair, "w", encoding="utf-8") as f:
        f.write('<knownIncompatible><pair a="FS25_PiTools" b="FS25_BetaHud" reason="x"/></knownIncompatible>')
    L = Launch(quiet=True)
    L.load_mission()
    L.frames(1, dt=8000)
    check(lua_list(L.g.NOTES) == [TEXTS["mm_notify_flat"] % 1] and lua_list(L.g.NOTE_KINDS) == [2],
          "REPORT-030 a flatly incompatible pair: critical %s" % lua_list(L.g.NOTES))
    leave(L)
    L = Launch(quiet=True)
    L.lua_in_env("ModMux.settings.options.warnOnScreen = false")
    L.load_mission()
    L.frames(1, dt=8000)
    check(lua_list(L.g.NOTES) == [], "REPORT-030 only with the option on")
    os.remove(folder_pair)
    L, notes, kinds = run(farms=True)
    check(notes == [TEXTS["mm_notify_abnormal"]] and kinds == [2], "REPORT-030 saves blocked: critical %s" % notes)
    L = Launch(quiet=True)  # after the abnormal load
    L.load_mission()
    L.frames(1, dt=8000)
    check(lua_list(L.g.NOTES) == [TEXTS["mm_notify_safe_abnormal"]] and lua_list(L.g.NOTE_KINDS) == [2],
          "REPORT-030 safe mode abnormal: critical %s" % lua_list(L.g.NOTES))
    L = fresh()
    L.load_mission()
    L = Launch(quiet=True)  # after an unfinished start
    L.load_mission()
    L.frames(1, dt=8000)
    check(lua_list(L.g.NOTES) == [TEXTS["mm_notify_safe_lastLaunch"]], "REPORT-030 safe mode lastLaunch %s" % lua_list(L.g.NOTES))
    leave(L)
    L = Launch(quiet=True)  # levers still suspended
    L.load_mission()
    L.frames(1, dt=8000)
    check(L.env.ModMux.safeReason == "suspended" and lua_list(L.g.NOTES) == [], "REPORT-030 not for suspended levers")
    reset_settings()
    os.makedirs(FOLDER, exist_ok=True)
    open(os.path.join(FOLDER, "MODMUX_SAFE_MODE.txt"), "w").close()
    L = Launch(quiet=True)
    L.load_mission()
    L.frames(1, dt=8000)
    check(lua_list(L.g.NOTES) == [TEXTS["mm_notify_safe_killSwitch"]], "REPORT-030 kill switch %s" % lua_list(L.g.NOTES))
    os.remove(os.path.join(FOLDER, "MODMUX_SAFE_MODE.txt"))
    L, notes, kinds = run(farms=True, before_mission="g_dedicatedServer = {}")
    check(notes == [], "REPORT-032 no notification on a dedicated server")


@test
def auto_hud_scan():
    L = fresh()
    L.load_mission()
    L.frames(1, dt=59999)
    check(L.env.ModMuxReview.hudScanState == "never", "REPORT-031 not before a minute")
    L.frames(1, dt=1)
    check(L.env.ModMuxReview.hudScanState == "running", "REPORT-031 a minute into play")
    L = fresh()
    L.lua_in_env("ModMux.settings.options.hudAutoScan = false")
    L.load_mission()
    L.frames(1, dt=60000)
    check(L.env.ModMuxReview.hudScanState == "never", "REPORT-031 only with the option on")
    L = fresh()
    L.load_mission()
    L.lua.execute("g_dedicatedServer = {}")
    L.frames(1, dt=60000)
    check(L.env.ModMuxReview.hudScanState == "never", "REPORT-031 not on a dedicated server")


@test
def api():
    L = fresh()
    L.load_mission()
    api = L.lua.eval("g_modMux")
    check(api.version == "1.0.0.0" and api.isSafeMode() is False and api.getConflictCount() == 7, "REPORT-040 version, safe mode, count")
    ok = api.registerLiveSetting(L.lua.eval('{id = "api.test", get = function() return true end, set = function() end}'))
    check(ok is True and L.env.ModMuxLive.byId["api.test"] is not None, "REPORT-040 registerLiveSetting")


# ---------------------------------------------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------------------------------------------


@test
def profiles():
    L = fresh()
    L.load_mission()
    E = L.env
    L.lua.execute('''LIVE_V = 3
        g_modMux.registerLiveSetting({id = "p.width", modName = "FS25_PiTools", kind = "number", min = 1, max = 9, step = 1,
            get = function() return LIVE_V end, set = function(v) LIVE_V = v end})''')
    L.lua_in_env('''ModMux.settings.rank = {"FS25_ZetaDrive"}
        ModMux.settings.categoryRank = {hud = {"FS25_BetaHud", "FS25_OmegaPlus"}}
        ModMux.settings.picks = {["Vehicle.update"] = {mode = "shared"}}
        ModMux.settings.hibernate = {FS25_OmegaPlus = true}''')
    index = E.ModMuxProfiles.saveCurrent("  Mine<>\"&\1  ")
    profile = E.ModMuxProfiles.list[index]
    check(profile.name == "Mine" and profile.saved == "2026-11-17 12:00", "PROF-010 PROF-011 cleaned name, date: %r" % profile.name)
    check(profile.setup.live["p.width"] == "3", "PROF-011 the live values as text")
    root = ET.parse(os.path.join(FOLDER, "profiles.xml")).getroot()
    p = root.find("profile")
    check(root.tag == "modMuxProfiles" and p.get("name") == "Mine" and p.get("saved") == "2026-11-17 12:00"
          and [m.get("name") for m in p.findall("rank/mod")] == ["FS25_ZetaDrive"]
          and p.find("picks/pick").attrib == {"slot": "Vehicle.update", "mode": "shared"}
          and [m.get("name") for m in p.findall("hibernate/mod")] == ["FS25_OmegaPlus"]
          and p.find("live/setting").attrib == {"id": "p.width", "value": "3"}, "PROF-001 profiles.xml layout")
    check(E.ModMuxProfiles.cleanName("x" * 50) == "x" * 40, "PROF-010 40 characters at most")
    second = E.ModMuxProfiles.saveCurrent("")
    check(second == 2 and E.ModMuxProfiles.list[2].name == "Profile 2", "PROF-010 an empty name: Profile <n>, new ones last")
    L.lua_in_env('table.insert(ModMuxProfiles.list, {name = "Profile 4", saved = "", setup = ModMux.copySetup(ModMux.settings)})')
    check(E.ModMuxProfiles.uniqueName() == "Profile 5", "PROF-010 from the count plus one: %s" % E.ModMuxProfiles.uniqueName())
    L.lua_in_env("table.remove(ModMuxProfiles.list, 3)")
    L.lua_in_env('ModMux.settings.rank = {"FS25_PiTools"}')
    again = E.ModMuxProfiles.saveCurrent("Mine")
    check(again == 1 and len(lua_list(E.ModMuxProfiles.list)) == 2 and E.ModMuxProfiles.list[1].setup.rank[1] == "FS25_PiTools",
          "PROF-011 the same name is replaced in its place")
    # load: replaces the setup (saved), live values at once
    L.lua_in_env('ModMux.settings.rank = {"FS25_ZetaDrive"} ModMuxProfiles.saveCurrent("Mine")')
    L.lua_in_env('''ModMux.settings.rank = {} ModMux.settings.categoryRank = {} ModMux.settings.picks = {}
        ModMux.settings.hibernate = {}''')
    L.lua.execute("LIVE_V = 8")
    check(E.ModMuxProfiles.apply(1) is True, "PROF-012 a profile loads")
    res = L.lua_in_env('''local s = ModMux.settings
        return s.rank[1], s.categoryRank.hud[2], s.picks["Vehicle.update"].mode, s.hibernate.FS25_OmegaPlus''')
    check(res == ("FS25_ZetaDrive", "FS25_OmegaPlus", "shared", True), "PROF-012 the setup replaced: %s" % (res,))
    check(L.g.LIVE_V == 3, "PROF-012 the live value at once")
    root = ET.parse(os.path.join(FOLDER, "settings.xml")).getroot()
    check([m.get("name") for m in root.findall("rank/mod")] == ["FS25_ZetaDrive"], "PROF-012 saved for the next load")
    check(E.ModMuxProfiles.apply(9) is False, "PROF-012 an unknown profile does nothing")
    # read back at the next start
    leave(L)
    L2 = Launch(quiet=True)
    L2.load_mission()
    names = [x.name for x in lua_list(L2.env.ModMuxProfiles.list)]
    check(names == ["Mine", "Profile 2"], "PROF-001 read back at the next start: %s" % names)
    same = L2.lua_in_env('return ModMux.setupKey(ModMuxProfiles.list[1].setup)') == E.ModMux.setupKey(E.ModMuxProfiles.list[1].setup)
    check(same, "PROF-001 the same setup")
    check(E.ModMuxProfiles.remove(2) is True and len(lua_list(E.ModMuxProfiles.list)) == 1, "PROF-013 deleted from the list")
    check(len(ET.parse(os.path.join(FOLDER, "profiles.xml")).getroot().findall("profile")) == 1, "PROF-013 and the file")
    check(E.ModMuxProfiles.remove(5) is False, "PROF-013 an unknown profile")


@test
def profiles_tab():
    L = fresh()
    L.load_mission()
    L.lua_in_env('''ModMux.settings.rank = {"FS25_ZetaDrive", "FS25_PiTools"}
        ModMux.settings.categoryRank = {hud = {"FS25_BetaHud"}}
        ModMux.settings.picks = {["Vehicle.update"] = {mode = "shared"}}
        ModMux.settings.hibernate = {FS25_OmegaPlus = true}
        ModMuxProfiles.saveCurrent("One")
        ModMux.settings.rank = {}
        ModMuxProfiles.saveCurrent("Two")''')
    model = L.lua_in_env("return ModMuxTabs.build({tab = ModMuxTabs.PROFILES, view = 1})")
    rows = lua_list(model.rows)
    check([r.cells[1] for r in rows] == ["One", "Two"], "PROF-020 one row per profile")
    check(lua_list(rows[0].cells) == ["One", "2026-11-17 12:00", "1 picks, 3 ranked, 1 parked", ""],
          "PROF-020 cells: %s" % lua_list(rows[0].cells))
    check(rows[1].cells[4] == "Current" and rows[1].colors[4] == "good", "PROF-020 the current setup")
    check(TEXTS["mm_profile_counts"] % (1, 3, 1, 0) in lua_list(rows[0].detail), "PROF-020 the details with the live count")
    acts = [(a.id, a.slot) for a in lua_list(rows[0].actions)] + [(a.id, a.slot) for a in lua_list(model.globalActions)]
    check(acts == [("load", 1), ("overwrite", 3), ("delete", 4), ("saveNew", 2)], "PROF-021 buttons: %s" % acts)
    for a in lua_list(rows[0].actions):
        req = a.run()
        check(req is not None and req.confirm is not None and req.onYes is not None, "PROF-021 %s asks first" % a.id)
    req = lua_list(model.globalActions)[0].run()
    check(req.askText == TEXTS["mm_ask_profileName"] and req.default == "Profile 3", "PROF-021 Save as new asks for a name")
    req.onText("Three")
    check(L.env.ModMuxProfiles.indexOf("Three") == 3, "PROF-021 saved under the name typed")


# ---------------------------------------------------------------------------------------------------------------
# What ModMux writes (over every launch of this file)
# ---------------------------------------------------------------------------------------------------------------


@test
def written_files():
    allowed = {"settings.xml", "profiles.xml", "boot.xml", "evidence.xml", "ModMux.log"}
    folder = (PROFILE + "modSettings/FS25_ModMux/").replace("\\", "/")
    bad = []
    for path in WRITTEN:
        path = path.replace("\\", "/")
        if path in (PROFILE + "modSettings/", folder):
            continue
        if not (path.startswith(folder) and path[len(folder):] in allowed):
            bad.append(path)
    check(len(WRITTEN) > 20 and not bad, "SAFE-040 only modSettings/FS25_ModMux/ and its five files: %s" % bad)


finish()

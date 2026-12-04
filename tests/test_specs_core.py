"""Requirement tests of FS25_ModMux, part 1: the package, function owners, the scans, the evidence and the levers
(docs/specs: package.md, origin.md, scan.md, evidence.md, levers.md). Every check names the requirement it checks.

Usage: python tests/test_specs_core.py          (needs: pip install lupa)"""
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *  # noqa: E402,F401,F403
from harness import finish, fresh, in_mod, test, lua_dict, leave, same, has  # noqa: E402

# ---------------------------------------------------------------------------------------------------------------
# A second fake game for the scan's edge cases: game classes Field and Calc, a placeable type, and mods that throw
# each other's changes away in every way the scan tells apart.
# ---------------------------------------------------------------------------------------------------------------

EXTRA = r'''
Field = {}
function Field.update(self) table.insert(CALLS, "game:field") end
function Field.draw(self) table.insert(CALLS, "game:fieldDraw") end
function Field.cut(self) table.insert(CALLS, "game:cut") end
function Field.mow(self) end
function Field.spare(self) end
Calc = {}
function Calc.get(self, x) return x, "game" end
g_placeableTypeManager = {types = {silo = {name = "silo", functions = {getCapacity = function(self) return 1 end},
    eventListeners = {}}}, getTypes = function(self) return self.types end}
'''

SCEN = {
    # loads first: keeps the game's Field.update and puts it back in its loadMap (Bloom's change is gone: lost)
    "FS25_Acorn": r'''
Acorn = {}
local orig = Field.update
function Acorn:loadMap()
    Field.update = Utils.appendedFunction(orig, function(self) table.insert(CALLS, "acorn:field") end)
end
addModEventListener(Acorn)
''',
    "FS25_Bloom": r'''
Bloom = {}
Field.update = Utils.appendedFunction(Field.update, function(self) table.insert(CALLS, "bloom:field") end)
function Bloom:loadMap()
    -- made between two scans and thrown away before the next one by Cedar
    Field.cut = Utils.appendedFunction(Field.cut, function(self) table.insert(CALLS, "bloom:cut") end)
end
addModEventListener(Bloom)
''',
    "FS25_Cedar": r'''
Cedar = {}
function Cedar:loadMap()
    Field.cut = Utils.appendedFunction(Field.draw, function(self) table.insert(CALLS, "cedar:cut") end)
end
addModEventListener(Cedar)
''',
    "FS25_Dune": r'''
Calc.get = Utils.appendedFunction(Calc.get, function(self, x) table.insert(CALLS, "dune:get") end)
''',
    "FS25_Elm": r'''
Elm = {}
function Elm:loadMap()
    Calc.get = function(self, x) return x * 2, "elm" end
end
addModEventListener(Elm)
''',
    "FS25_Fern": r'''
FernTool = {}
function FernTool.run(self) table.insert(CALLS, "fern:run") end
_G.FernGlobal = {}
FernGlobal = _G.FernGlobal
FernAlias = _G.FernGlobal
function _G.FernGlobal.a() end
function _G.FernGlobal.b() end
_G.MixedTool = {}
function _G.MixedTool.x() end
FernListener = {}
function FernListener:loadMap() end
function FernListener:update(dt) end
FernObj = {new = function() end}
function FernObj:loadMap() end
function FernObj:draw() end
FernPlain = {}
function FernPlain:update(dt) end
g_placeableTypeManager.types.silo.functions.getFernValue = function(self) return 5 end
''',
    "FS25_Gale": r'''
FS25_Fern.FernTool.run = Utils.appendedFunction(FS25_Fern.FernTool.run, function(self) table.insert(CALLS, "gale:run") end)
_G.MixedTool.y = function() end
SpecializationUtil.registerOverwrittenFunction(g_placeableTypeManager.types.silo, "getCapacity",
    function(self, superFunc) return superFunc(self) + 1 end)
SpecializationUtil.registerOverwrittenFunction(g_placeableTypeManager.types.silo, "getFernValue",
    function(self, superFunc) return superFunc(self) + 1 end)
''',
    "FS25_Hazel": r'''
FS25_Fern.FernTool.run = Utils.appendedFunction(FS25_Fern.FernTool.run, function(self) table.insert(CALLS, "hazel:run") end)
SpecializationUtil.registerOverwrittenFunction(g_placeableTypeManager.types.silo, "getCapacity",
    function(self, superFunc) return superFunc(self) * 10 end)
''',
}


def scenario():
    launch = fresh(before={}, after=SCEN, game_extra=EXTRA, unregistered=set())
    launch.load_mission()
    return launch


# ---------------------------------------------------------------------------------------------------------------
# Package
# ---------------------------------------------------------------------------------------------------------------


@test
def package_moddesc():
    check(MODDESC.get("descVersion") == "116", "MOD-001 descVersion 116")
    check(MODDESC.find("title/en").text == "ModMux", "MOD-001 English title")
    check(MODDESC.find("author").text == "DTM Mods, Fennell", "MOD-001 author")
    check(MODDESC.find("iconFilename").text == "icon_ModMux.dds", "MOD-001 icon")
    check(MODDESC.find("multiplayer").get("supported") == "true", "MOD-001 multiplayer supported")
    check(MODDESC.find("l10n").get("filenamePrefix") == "translations/l10n", "MOD-001 texts in translations/l10n_*.xml")
    expected = ["scripts/ModMuxOrigin.lua", "scripts/ModMuxScan.lua", "scripts/ModMuxErrors.lua", "scripts/ModMuxKeys.lua",
                "scripts/ModMuxLevers.lua", "scripts/ModMuxPerf.lua", "scripts/ModMuxReview.lua", "scripts/ModMuxLive.lua",
                "scripts/ModMuxVehicle.lua", "scripts/ModMuxProfiles.lua", "scripts/ModMuxTabs.lua",
                "scripts/gui/ModMuxFrame.lua", "scripts/ModMux.lua"]
    check(SCRIPTS == expected, "MOD-002 the 13 scripts in this order: %s" % SCRIPTS)
    workflow = open(os.path.join(PROJ, ".github", "workflows", "build.yml"), encoding="utf-8").read()
    check(re.search(r"^\s*zip-name:\s*FS25_0_ModMux\b", workflow, re.M) is not None, "MOD-003 build.yml zip-name FS25_0_ModMux")


@test
def package_names():
    L = fresh()
    check(L.env.ModMux.ZIP_NAME == "FS25_0_ModMux", "MOD-003 ModMux.ZIP_NAME")
    check(L.env.ModMux.MOD_NAME == "FS25_0_ModMux", "MOD-004 ModMux is named after the mod being loaded")
    check(L.env.ModMux.settingsDir == PROFILE + "modSettings/FS25_ModMux/", "MOD-004 settings folder %s" % L.env.ModMux.settingsDir)
    renamed = fresh(modmux="FS25_00_Renamed")
    check(renamed.env.ModMux.MOD_NAME == "FS25_00_Renamed", "MOD-004 another zip name is ModMux's name")
    check(renamed.env.ModMux.settingsDir == PROFILE + "modSettings/FS25_ModMux/", "MOD-004 the settings folder stays FS25_ModMux")
    # without g_currentModName (ModMuxOrigin alone in a bare Lua)
    bare = lua51.LuaRuntime()
    bare.execute("Utils = {}")
    bare.execute(open(os.path.join(PROJ, "scripts", "ModMuxOrigin.lua"), encoding="utf-8").read())
    check(bare.eval("ModMuxOrigin.OWN_NAME") == "FS25_0_ModMux", "MOD-004 FS25_0_ModMux when g_currentModName is unset")


@test
def package_config():
    root = ET.parse(os.path.join(PROJ, "config", "knownIncompatible.xml")).getroot()
    check(root.tag == "knownIncompatible" and len(root.findall("pair")) == 0, "MOD-030 knownIncompatible.xml ships empty")
    actions = ET.parse(os.path.join(PROJ, "config", "gameActions.xml")).getroot().findall("action")
    names = [a.get("name") for a in actions]
    check(len(actions) == 254 and len(set(names)) == 254, "MOD-031 254 actions, each once (%d)" % len(actions))
    words = set()
    for a in actions:
        check(bool(a.get("name")) and bool(a.get("category")), "MOD-031 action %s has a name and a category" % a.attrib)
        words.update((a.get("category") or "").split())
    check(words == {"ONFOOT", "VEHICLE", "SYSTEM"}, "MOD-031 categories made of ONFOOT, VEHICLE, SYSTEM: %s" % words)


@test
def package_layout():
    root = ET.parse(os.path.join(PROJ, "gui", "ModMuxFrame.xml")).getroot()
    ids = {e.get("id"): e for e in root.iter() if e.get("id")}
    needed = ["headerIcon", "mainPaging", "subHeader", "rowList", "emptyText", "detailTitle", "footerText"]
    needed += ["colHead[%d]" % i for i in range(1, 5)] + ["detailLine[%d]" % i for i in range(1, 25)]
    for name in needed:
        check(name in ids, "MOD-040 element %s" % name)
    for i in range(1, 10):
        tab = ids.get("mainTabs[%d]" % i)
        check(tab is not None and tab.get("onClick") == "onClickTab%d" % i, "MOD-040 mainTabs[%d] calls onClickTab%d" % (i, i))
    check("mainTabs[10]" not in ids, "MOD-040 nine tabs")
    cells = {e.get("name") for e in root.iter("Text") if e.get("name")}
    check({"c1", "c2", "c3", "c4"} <= cells, "MOD-040 list cells c1..c4: %s" % cells)


@test
def package_numbers():
    L = fresh()
    readme = open(os.path.join(PROJ, "README.md"), encoding="utf-8").read()
    desc = MODDESC.find("description/en").text
    check("after 20 runs" in readme and L.env.ModMuxScan.EVIDENCE_CALLS == 20, "MOD-050 20 runs")
    check("shortly after the game starts" in readme and L.env.ModMux.WARNING_DELAY_MS == 8000, "MOD-051 notification 8 s")
    check(L.env.ModMux.RECOVERY_MS == 10000, "MOD-051 a start counts as finished after 10 s")
    check("MODMUX_SAFE_MODE.txt" in readme and "MODMUX_SAFE_MODE.txt" in desc and L.env.ModMux.KILL_FILE == "MODMUX_SAFE_MODE.txt",
          "MOD-052 kill switch file name")
    check("for about 5 seconds" in TEXTS["mm_info_hudScan"] and L.env.ModMux.HUD_SCAN_FRAMES == 300, "MOD-053 HUD scan 300 frames")
    check("a minute into play" in TEXTS["mm_live_hudScan"] and L.env.ModMux.AUTO_HUD_SCAN_MS == 60000, "MOD-053 60000 ms")
    check("twice a second" in TEXTS["mm_sub_vehicle"] and L.env.ModMuxFrame.REFRESH_MS == 500, "MOD-054 refresh 500 ms")
    check(L.env.ModMuxFrame.DETAIL_CHARS == 60 and L.env.ModMuxFrame.DETAIL_LINES == 24, "MOD-054 60 characters, 24 lines")


# ---------------------------------------------------------------------------------------------------------------
# Function owners
# ---------------------------------------------------------------------------------------------------------------

U = fresh()
U.load_mission()
O = U.env.ModMuxOrigin


@test
def origin_owners():
    alpha = U.lua.eval("FS25_AlphaWheels").AlphaWheels.loadMap
    check(O.ofFunction(alpha) == "FS25_AlphaWheels", "ORIGIN-001 a mod's function belongs to the mod")
    check(O.ofFunction(U.env.ModMuxScan.original.append) == "game", "ORIGIN-001 the game's function belongs to the game")
    stray = U.lua.eval("function() local f = function() end setfenv(f, {}) return f end")()
    check(O.ofFunction(stray) == "?", "ORIGIN-001 a function of no mod's environment is unknown")
    check(O.ofFunction(42) == "?" and O.ofFunction(None) == "?", "ORIGIN-001 not a function: unknown")
    check(same(U, O.G, U.lua.globals()) and O.globalsVia == "game function", "ORIGIN-002 the game's globals through a game function")
    check(O.hasFenv, "ORIGIN-003 owners on when getfenv works")
    O.hasFenv = False
    check(O.ofFunction(alpha) == "?", "ORIGIN-003 owners off: every owner is unknown")
    check(O.describe().startswith("function owners OFF"), "ORIGIN-022 OFF when owners can't be read")
    O.hasFenv = True


@test
def origin_globals_fallback():
    # the game's functions live in another table than the one holding Utils: the environment metatable is next
    hide = """local hidden = setmetatable({}, {__index = _G})
        setfenv(Logging.info, hidden)
        setfenv(Utils.appendedFunction, hidden)"""
    L = fresh(game_extra=hide)
    check(same(L, L.env.ModMuxOrigin.G, L.lua.globals()) and L.env.ModMuxOrigin.globalsVia == "environment metatable",
          "ORIGIN-002 then through the environment's metatable (%s)" % L.env.ModMuxOrigin.globalsVia)


@test
def origin_envs():
    check(same(U, O.modEnvs["FS25_AlphaWheels"], U.lua.eval("FS25_AlphaWheels")), "ORIGIN-010 env under the mod's name")
    check(same(U, O.modEnvs["FS25_0_ModMux"], U.env), "ORIGIN-010 ModMux's own environment")
    learned = O.learned
    U.lua_in_env('ModMuxOrigin.learnEnv(setmetatable({}, {__index = ModMuxOrigin.G}), "FS25_AlphaWheels")')
    check(O.learned == learned and same(U, O.modEnvs["FS25_AlphaWheels"], U.lua.eval("FS25_AlphaWheels")),
          "ORIGIN-011 no environment learned for a mod with another table under its name")
    U.lua_in_env('ModMuxOrigin.learnEnv(ModMuxOrigin.G, "FS25_PiTools")')
    check(O.learned == learned, "ORIGIN-011 the game's table is never learned")
    U.lua.execute('g_currentModName = "FS25_0_ModMux"')
    check(O.loadingMod() is None, "ORIGIN-011 ModMux itself is never the loading mod")
    U.lua.execute('g_currentModName = "FS25_PiTools"')
    check(O.loadingMod() == "FS25_PiTools", "ORIGIN-011 the mod being loaded")
    U.lua.execute('g_currentModName = nil')
    check(O.loadingMod() is None, "ORIGIN-011 nobody loading")


@test
def origin_lookup_again():
    L = fresh()
    res = L.lua_in_env('''
        local refreshes = 0
        local refresh = ModMuxOrigin.refreshEnvs
        ModMuxOrigin.refreshEnvs = function() refreshes = refreshes + 1 return refresh() end
        local entry = {name = "FS25_LateComer", title = "Late Comer"}
        table.insert(ModMuxOrigin.mods, entry)
        ModMuxOrigin.byName[entry.name] = entry
        local env = setmetatable({}, {__index = ModMuxOrigin.G})
        rawset(ModMuxOrigin.G, "FS25_LateComer", env)
        local f = setfenv(function() end, env)
        local owner = ModMuxOrigin.ofFunction(f)
        local stray = setfenv(function() end, {})
        local a = ModMuxOrigin.ofFunction(stray)
        local before = refreshes
        local b = ModMuxOrigin.ofFunction(stray)
        ModMuxOrigin.refreshEnvs = refresh
        return owner, a, b, before, refreshes''')
    owner, a, b, before, after = res
    check(owner == "FS25_LateComer", "ORIGIN-012 a mod that registered after the last look is found")
    check(a == "?" and b == "?" and after == before, "ORIGIN-012 an unknown environment is looked up again only once")


@test
def origin_mod_list():
    L = fresh(mod_list=lambda mods: list(reversed(mods)))
    names = [m.name for m in lua_list(L.env.ModMuxOrigin.mods)]
    check(names == sorted(names, key=str.lower), "ORIGIN-020 sorted by name, case ignored: %s" % names)
    L.lua.execute('g_modIsLoaded["aa_Extra"] = true g_modIsLoaded["FS25_AlphaWheels"] = true')
    L.lua_in_env("ModMuxOrigin.refreshMods()")
    mods = lua_list(L.env.ModMuxOrigin.mods)
    names = [m.name for m in mods]
    check(names.count("FS25_AlphaWheels") == 1, "ORIGIN-020 each mod once")
    extra = L.env.ModMuxOrigin.byName["aa_Extra"]
    check(extra is not None and extra.title == "aa_Extra" and names[0] == "aa_Extra", "ORIGIN-020 g_modIsLoaded adds missing mods")
    alpha = L.env.ModMuxOrigin.byName["FS25_AlphaWheels"]
    check(alpha.title == "AlphaWheels" and alpha.author == "Tester" and alpha.version == "1.0.0.0"
          and alpha.dir.endswith("/FS25_AlphaWheels/") and alpha.isDLC is False, "ORIGIN-020 title, folder, author, version, DLC")
    L.lua.execute('g_modManager.getMods = g_modManager.getActiveMods g_modManager.getActiveMods = nil g_modIsLoaded = {}')
    L.lua_in_env("ModMuxOrigin.refreshMods()")
    check(L.env.ModMuxOrigin.byName["FS25_ZetaDrive"] is not None and L.env.ModMuxOrigin.byName["aa_Extra"] is None,
          "ORIGIN-020 getMods() when there is no getActiveMods()")


@test
def origin_titles():
    check(O.title("FS25_ZetaDrive") == "Zeta Drive", "ORIGIN-021 a mod by its title")
    check(O.title("game") == "Game", "ORIGIN-021 the game")
    check(O.title("?") == "an unknown script", "ORIGIN-021 unknown")
    check(O.title("somethingElse") == "somethingElse", "ORIGIN-021 any other id as it is")
    envs = len(lua_dict(O.modEnvs))
    check(O.describe() == "function owners on (game globals via game function, %d mod environments, %d learned while loading)"
          % (envs, O.learned), "ORIGIN-022 %s" % O.describe())


# ---------------------------------------------------------------------------------------------------------------
# The recorder and the scans
# ---------------------------------------------------------------------------------------------------------------

S = scenario()
SS = S.env.ModMuxScan


@test
def recorder_installed():
    scan = U.env.ModMuxScan
    for kind, name in [("append", "appendedFunction"), ("prepend", "prependedFunction"), ("overwrite", "overwrittenFunction")]:
        recorder = U.lua.eval("Utils." + name)
        check(same(U, scan.transparent[recorder], scan.original[kind]) and not same(U, recorder, scan.original[kind]),
              "SCAN-001 Utils.%s is a recorder around the game's helper" % name)
    add = U.lua.eval("addModEventListener")
    check(scan.transparent[add] is not None, "SCAN-001 addModEventListener is a recorder")
    before = U.lua.eval("Utils.appendedFunction")
    U.lua_in_env("ModMuxScan.install()")
    check(same(U, U.lua.eval("Utils.appendedFunction"), before) and same(U, scan.transparent[before], scan.original.append),
          "SCAN-001 installing again doesn't put a second recorder on")


@test
def recorder_records():
    scan = U.env.ModMuxScan
    count = len(scan.records)
    res = in_mod(U, "FS25_AlphaWheels", '''
        local old = function(self, x) return x end
        local new = function(self, superFunc, x) return superFunc(self, x) + 1, "alpha" end
        local wrapper = Utils.overwrittenFunction(old, new)
        local unrecorded = Utils.appendedFunction(nil, new)
        return old, new, wrapper, unrecorded''')
    old, new, wrapper, unrecorded = res
    records = lua_list(scan.records)
    check(len(records) == count + 1, "SCAN-002 one record for one call with two functions (a nil old function isn't)")
    r = records[-1]
    check(r.kind == "overwrite" and same(U, r.old, old) and same(U, r.new, new) and same(U, r.wrapper, wrapper) and r.seq == count + 1,
          "SCAN-002 kind, old, new, wrapper and place recorded")
    check(same(U, unrecorded, new), "SCAN-002 a call with a non-function goes straight to the helper")
    check(r.ran is False, "SCAN-003 not run yet")
    a, b = U.lua.eval("function(w) return w({}, 41) end")(wrapper)
    check(a == 42 and b == "alpha", "SCAN-003 the probe passes arguments and return values on")
    check(r.ran is True, "SCAN-003 the probe marks the record as run")
    game = U.run('''
        local new = function() end
        local wrapper = Utils.appendedFunction(function() end, new)
        wrapper()
        return wrapper''', "@dataS/scripts/gameHook.lua")
    rg = lua_list(scan.records)[-1]
    check(same(U, rg.wrapper, game) and rg.ran is False, "SCAN-003 the game's function is handed on without a probe")


@test
def recorder_owner():
    scan = U.env.ModMuxScan
    U.lua_in_env("ModMuxScan.resolveRecords()")
    records = lua_list(scan.records)
    game = [r for r in records if r.mod == "game"]
    alpha = [r for r in records if r.mod == "FS25_AlphaWheels"]
    mod_records = lua_list(scan.modRecords)
    check(len(game) >= 1 and not any(r.mod == "game" for r in mod_records), "SCAN-004 the game's records are no mod's changes")
    check(len(alpha) >= 1 and all(has(U, mod_records, r) for r in alpha), "SCAN-004 a mod's records are its changes")
    check(not any(r.mod == "FS25_0_ModMux" for r in mod_records), "SCAN-004 ModMux's own records are no mod's change")
    # a function of an environment ModMux doesn't know, made while a mod loads: the loading mod's
    U.lua.execute('g_currentModName = "FS25_ZetaDrive"')
    U.lua_in_env('''ModMuxScan.loading = true
        local f = setfenv(function() end, {})
        Utils.appendedFunction(function() end, f)
        ModMuxScan.loading = false''')
    U.lua.execute('g_currentModName = nil')
    U.lua_in_env("ModMuxScan.resolveRecords()")
    check(lua_list(scan.records)[-1].mod == "FS25_ZetaDrive", "SCAN-004 the mod that was loading")
    early = U.lua.eval("ACM_EarlyBird")
    check(not any(same(U, r.env, early) for r in lua_list(scan.records)), "SCAN-005 hooks of mods before ModMux aren't recorded")


@test
def scans_when():
    labels = [s.label for s in lua_list(U.env.ModMuxScan.scanLog)]
    check(labels == ["boot", "loadMap", "afterLoadMaps", "mission"], "SCAN-010 the four scans: %s" % labels)
    report = U.env.ModMux.buildReport()
    for label in labels:
        check(re.search(r"Scan %s\s+\d+ functions, +\d+ changed by mods, \d+ ms" % label, report) is not None,
              "SCAN-010 report line for scan %s" % label)
    U.lua_in_env("ModMux.onAllLoadMaps()")
    check(len(U.env.ModMuxScan.scanLog) == 4, "SCAN-010 no after-loadMap scan once the mission has loaded")


@test
def scans_what():
    containers = lua_dict(SS.containers)
    check("Field" in containers and "Vehicle" in containers, "SCAN-011 the game's classes")
    for name in ["Utils", "_G", "ModMuxScan", "ModMux", "FS25_Fern", "g_modManager"]:
        check(name not in containers, "SCAN-011 %s is not scanned" % name)
    check("FS25_Fern/FernTool" in containers and containers["FS25_Fern/FernTool"].mod == "FS25_Fern",
          "SCAN-011 a mod's own class: <mod>/<Class>")
    check("FS25_Fern/FernGlobal" not in containers and "FS25_Fern/FernAlias" not in containers,
          "SCAN-011 a mod's table that is the game's global of that name is read once, as the game's")
    slots = lua_dict(SS.slots)
    check("Field.update" in slots and "Field.draw" not in slots, "SCAN-012 changed functions only")
    check("FS25_Fern/FernTool.run" in slots, "SCAN-012 a recorded wrapper in a mod's class")
    S.run('''GameOnly = {}
        function GameOnly.f() end
        GameOnly.f = Utils.appendedFunction(GameOnly.f, function() end)''', "@dataS/scripts/gameOnly.lua")
    S.lua_in_env('ModMuxScan.resolveRecords() ModMuxScan.scan("test")')
    check("GameOnly.f" not in lua_dict(SS.slots), "SCAN-012 a changed function without a mod isn't a hooked slot")
    containers = lua_dict(SS.containers)
    check(containers["FernGlobal"].mod == "FS25_Fern", "SCAN-013 a mod's class in the game's globals belongs to it")
    slots = lua_dict(SS.slots)
    check("FernGlobal.a" not in slots and "FernGlobal.b" not in slots, "SCAN-013 its own functions are its base")
    check(containers["MixedTool"].mod is None and "MixedTool.x" in slots and "MixedTool.y" in slots,
          "SCAN-013 one of two functions is not more than half")
    check(SS.gameContainers[S.lua.eval("Field")] is True, "SCAN-013 a table that held a game function is a game class")


@test
def scans_layers():
    scan = U.env.ModMuxScan
    value = U.lua.eval("HUD.drawControlledEntityHUD")
    layers, floor = U.env.ModMuxScan.parse(value, "HUD.drawControlledEntityHUD", None)
    got = [(l.kind, l.owner) for l in lua_list(layers)]
    check(got == [("overwrite", "FS25_OmegaPlus"), ("append", "FS25_NovaPhysics"), ("overwrite", "FS25_BetaHud")],
          "SCAN-014 layers outermost first: %s" % got)
    check(floor is not None and same(U, scan.bestFloor["HUD.drawControlledEntityHUD"], floor)
          and U.env.ModMuxOrigin.ofFunction(floor) == "game", "SCAN-014 the game's function is the floor")
    contact = U.lua.eval("WheelPhysics.updateContact")
    check(scan.transparent[contact] is not None, "SCAN-014 the evidence counter sits around updateContact")
    layers, floor = scan.parse(contact, "WheelPhysics.updateContact", None)
    got = [(l.kind, l.owner) for l in lua_list(layers)]
    check(got == [("replace", "FS25_ZetaDrive")] and floor is None, "SCAN-014 counter looked through, replacement closed: %s" % got)


@test
def scans_objects():
    L = fresh()
    L.load_mission()
    res = in_mod(L, "FS25_AlphaWheels", '''
        _G.g_testOne = {f = Utils.appendedFunction(function() end, function() end), sub = {}}
        _G.g_testOne.sub.f = Utils.appendedFunction(function() end, function() end)
        _G.g_testOne.sub.deeper = {f = Utils.appendedFunction(function() end, function() end)}
        return g_testOne.f, g_testOne.sub.f, g_testOne.sub.deeper.f''')
    one, two, three = res
    L.lua_in_env("ModMuxScan.scanObjects()")
    el = L.env.ModMuxScan.elsewhere
    check(el[one] is True and el[two] is True, "SCAN-015 wrappers in a g_ object and one level below")
    check(el[three] is None, "SCAN-015 not deeper than one level")
    nova = [r for r in lua_list(L.env.ModMuxScan.modRecords) if r.mod == "FS25_NovaPhysics" and el[r.wrapper]]
    check(len(nova) == 1, "SCAN-015 Nova's change on g_currentMission.hud is an object change")
    lost = [e for c in lua_list(L.env.ModMuxScan.conflicts) for e in lua_list(c.entries) if same(L, e.record, nova[0])]
    check(nova and not lost, "SCAN-015 never lost or hidden")


@test
def scans_lost():
    c = SS.conflictById["Field.update"]
    check(c is not None and c.kind == "lost", "SCAN-020 Bloom's change, seen and then gone, is lost")
    entries = lua_list(c.lost) if c is not None else []
    check(len(entries) == 1 and entries[0].mod == "FS25_Bloom" and entries[0].confirmed is True and entries[0].replacer is None,
          "SCAN-020 lost, confirmed, no replacer (open chain)")
    check(S.calls("Field.update({})") == ["game:field", "acorn:field"], "SCAN-020 Bloom's change really doesn't run")
    c = SS.conflictById["Field.cut"]
    entries = lua_list(c.lost) if c is not None else []
    check(c is not None and c.kind == "lost" and len(entries) == 1 and entries[0].mod == "FS25_Bloom"
          and entries[0].confirmed is False, "SCAN-021 a change never seen in place is lost, not confirmed")
    check(c is not None and lua_list(c.mods) == ["FS25_Bloom", "FS25_Cedar"], "SCAN-030 the lost change's mod first")
    lines = lua_list(S.env.ModMuxTabs.explain(c))
    check(any("most likely" in line for line in lines), "CTAB-050 not confirmed: most likely: %s" % lines)
    # made right after the after-loadMap scan (same generation) and thrown away: not lost
    in_mod(S, "FS25_Cedar", "Field.mow = Utils.appendedFunction(Field.mow, function() end)")
    S.lua_in_env("ModMuxScan.records[#ModMuxScan.records].generation = ModMuxScan.lateGeneration")
    in_mod(S, "FS25_Bloom", "Field.mow = Utils.appendedFunction(Field.spare, function() end)")
    S.lua_in_env("ModMuxScan.resolveRecords() ModMuxScan.scan('test') ModMuxScan.analyze()")
    c = SS.conflictById["Field.mow"]
    check(c is None or len(lua_list(c.entries)) == 0, "SCAN-021 a change made after the after-loadMap scan isn't lost")


@test
def scans_hidden():
    c = SS.conflictById["Calc.get"]
    hidden = lua_list(c.hidden) if c is not None else []
    check(c is not None and c.kind == "replaced" and len(hidden) == 1 and hidden[0].mod == "FS25_Dune"
          and hidden[0].replacer == "FS25_Elm" and hidden[0].state == "hidden", "SCAN-022 Dune's change hidden under Elm's")
    check(lua_list(c.mods) == ["FS25_Dune", "FS25_Elm"], "SCAN-030 one mod's hidden change in another mod's chain")
    records = [r for r in lua_list(U.env.ModMuxScan.records) if r.inTypes]
    check(len(records) >= 2, "SCAN-023 records of the type chain are marked")
    entries = [e.record for cc in lua_list(U.env.ModMuxScan.conflicts) for e in lua_list(cc.entries)]
    check(not any(has(U, entries, r) for r in records), "SCAN-023 never lost or hidden")


@test
def conflicts_kinds():
    classify = U.lua_in_env('''return function(spec)
        local A, B = "FS25_AlphaWheels", "FS25_BetaHud"
        local layers, lost, hidden = {}, {}, {}
        for _, l in ipairs(spec.layers or {}) do table.insert(layers, {kind = l[1], owner = l[2] == "A" and A or B}) end
        for _, h in ipairs(spec.hidden or {}) do table.insert(hidden, {mod = h[1] == "A" and A or B, state = h[2]}) end
        if spec.lost then lost = {{mod = A}} end
        return ModMuxScan.classify(layers, lost, hidden)
    end''')
    t = U.lua.table_from
    case = lambda **kw: classify(t({k: (t([t(x) for x in v]) if isinstance(v, list) else v) for k, v in kw.items()}))
    check(case(lost=True, layers=[["append", "B"]]) == "lost", "SCAN-031 a lost change: lost")
    check(case(layers=[["replace", "B"]], hidden=[["A", "hidden"]]) == "replaced", "SCAN-031 unknown hidden under a replacement")
    check(case(layers=[["replace", "B"]], hidden=[["A", "runs"]]) == "overwrite", "SCAN-031 hidden known to run: overwrite")
    check(case(layers=[["overwrite", "B"], ["append", "A"]]) == "overwrite", "SCAN-031 an overwritten wrapper over another mod")
    check(case(layers=[["append", "B"], ["overwrite", "A"]]) == "shared", "SCAN-031 an overwrite over no other mod")
    check(case(layers=[["append", "B"], ["prepend", "A"]]) == "shared", "SCAN-031 appended and prepended: shared")
    check(lua_dict(U.env.ModMuxScan.SEVERITY) == {"lost": 3, "replaced": 2, "overwrite": 2, "shared": 1, "types": 1},
          "SCAN-032 severities")
    conflicts = lua_list(U.env.ModMuxScan.conflicts)
    keys = [(-c.severity, c.id) for c in conflicts]
    check(keys == sorted(keys), "SCAN-032 sorted by severity, then id: %s" % keys)


@test
def conflicts_ids():
    c = SS.conflictById["FS25_Fern/FernTool.run"]
    check(c is not None and lua_list(c.mods) == ["FS25_Gale", "FS25_Hazel"] and c.slot.containerMod == "FS25_Fern",
          "SCAN-033 a mod's own class: <mod>/<Class>.<function>, the class owner isn't listed")
    check(S.env.ModMuxTabs.conflictTitle(c) == "FernTool.run [Fern]", "CTAB-044 a mod's class title with the mod's title")
    check(SS.conflictById["MixedTool.x"] is None, "SCAN-030 one mod alone is no conflict")
    hud = U.env.ModMuxScan.conflictById["HUD.drawControlledEntityHUD"]
    check(hud.lockReason is None and hud.locked is False and hud.category == "hud", "SCAN-033 lock reason and category")
    save = U.env.ModMuxScan.conflictById["Vehicle.saveToXMLFile"]
    check(save.locked is True and save.lockReason == "save", "SCAN-033 a locked function")


@test
def conflicts_types():
    c = U.env.ModMuxScan.conflictById["vehicle:getSpeedLimit|FS25_AlphaWheels+FS25_NovaPhysics"]
    check(c is not None and c.type == "types" and c.kind == "types" and c.locked and c.lockReason == "types"
          and lua_list(c.types) == ["tractor"], "SCAN-040 vehicle type chain conflict")
    p = SS.conflictById["placeable:getCapacity|FS25_Gale+FS25_Hazel"]
    check(p is not None and p.typeKind == "placeable" and lua_list(p.types) == ["silo"], "SCAN-040 placeable type chain")
    check(not any(k.startswith("placeable:getFernValue") for k in lua_dict(SS.conflictById)),
          "SCAN-040 a specialization's own function doesn't count")
    check(S.env.ModMuxTabs.conflictTitle(p) == "Building types: getCapacity", "CTAB-044 type chain title")
    check(U.env.ModMuxTabs.conflictTitle(c) == "Vehicle types: getSpeedLimit", "CTAB-044 vehicle type chain title")


@test
def categories():
    cat = U.env.ModMuxScan.categoryOf
    cases = [("WheelPhysics", "updateContact", "wheels"), ("HUD", "drawSpeed", "hud"), ("Vehicle", "update", "vehicles"),
             ("Vehicle", "getPrice", "vehicles"), ("Foo", "getPrice", "economy"), ("FOO", "TYRE", "wheels"),
             ("FS25_X/WheelThing", "run", "wheels"), ("Foo", "bar", "other"), ("Weather", "update", "weather"),
             ("AIJob", "start", "ai"), ("Husbandry", "x", "animals"), ("FieldManager", "x", "fields"),
             ("ProductionPoint", "x", "production"), ("Placeable", "x", "placeables"), ("Player", "x", "player"),
             ("Keyboard", "x", "input"), ("Foo", "syncNow", "network"), ("InputHelper", "x", "hud")]
    for container, key, expected in cases:
        check(cat(container, key) == expected, "SCAN-050 %s.%s is %s (%s)" % (container, key, expected, cat(container, key)))
    ids = lua_list(U.env.ModMuxScan.categoryIds())
    check(ids == ["wheels", "hud", "economy", "weather", "ai", "animals", "fields", "production", "placeables", "player",
                  "vehicles", "input", "network", "other"], "SCAN-050 the categories in order: %s" % ids)
    doubled = U.lua_in_env('''local t = {}
        for _, category in ipairs(ModMuxScan.CATEGORIES) do
            local seen = {}
            for _, word in ipairs(category.words) do
                if seen[word] then table.insert(t, category.id .. ":" .. word) end
                seen[word] = true
            end
        end
        return table.concat(t, " ")''')
    check(doubled == "", "SCAN-050 each word is listed once in its category: %r" % doubled)


# ---------------------------------------------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------------------------------------------


@test
def evidence_watch():
    watched = sorted(c.id for c in lua_list(U.env.ModMuxScan.conflicts) if c.watch is not None)
    check(watched == ["HUD.drawSpeed", "Vehicle.draw", "WheelPhysics.updateContact"], "EVID-001 the watched functions: %s" % watched)
    a, b = S.lua.eval("function() return Calc.get({}, 21) end")()
    check(a == 42 and b == "elm", "EVID-004 the counter passes arguments and return values on")
    check(SS.transparent[S.lua.eval("Calc.get")] is not None, "EVID-004 Calc.get is watched")
    # a lever rebuilt Vehicle.draw: not watched; safe mode: still watched
    reset_settings()
    first = Launch(quiet=True)
    first.lua_in_env('ModMux.settings.picks["Vehicle.draw"] = {mode = "winner", mod = "FS25_NovaPhysics"} ModMux.saveSettings()')
    L = Launch(quiet=True)
    L.load_mission()
    watched = sorted(c.id for c in lua_list(L.env.ModMuxScan.conflicts) if c.watch is not None)
    check("Vehicle.draw" not in watched and "HUD.drawSpeed" in watched, "EVID-001 a rebuilt chain isn't watched: %s" % watched)
    L.lua_in_env("ModMux.suspendLevers()")
    L.lua.execute("for _, l in ipairs(g_modEventListeners) do if l.deleteMap then l:deleteMap() end end")
    L = Launch(quiet=True)
    L.load_mission()
    check(L.env.ModMux.safeReason == "suspended", "EVID-001 safe mode")
    watched = sorted(c.id for c in lua_list(L.env.ModMuxScan.conflicts) if c.watch is not None)
    check("Vehicle.draw" in watched, "EVID-001 safe mode still watches: %s" % watched)
    entry = lua_list(L.env.ModMuxScan.conflictById["Vehicle.draw"].watch.entries)[0]
    entry.record.ran = True
    L.lua_in_env("ModMuxScan.startEvidence()")
    check(entry.record.ran is False, "EVID-001 the probes start from zero")


@test
def evidence_verdicts():
    L = fresh()
    L.load_mission()
    c = L.conflict("Vehicle.draw")
    check(not L.play("Vehicle.draw({})", 19) and c.kind == "replaced", "EVID-002 19 runs: no verdict yet")
    check(lua_list(c.hidden)[0].calls == 19, "EVID-002 the change notes how often its function ran")
    before = open(os.path.join(PROFILE, "modSettings", "FS25_ModMux", "ModMux.log"), encoding="utf-8").read()
    check(L.play("Vehicle.draw({})", 1) and c.kind == "lost", "EVID-002 20 runs without it: blocked, lost")
    check(L.env.ModMuxScan.conflicts[1].id == "Vehicle.draw", "EVID-003 sorted again: the lost conflict first")
    fids = [f.id for f in lua_list(L.env.ModMuxReview.findings)]
    check("hard:FS25_NovaPhysics>FS25_OmegaPlus" in fids, "EVID-003 REVIEW built again: %s" % fids)
    after = open(os.path.join(PROFILE, "modSettings", "FS25_ModMux", "ModMux.log"), encoding="utf-8").read()
    check("[May overwrite] Vehicle.draw" in before and "[Overwritten] Vehicle.draw" in after, "EVID-003 ModMux.log written again")
    check(L.play("WheelPhysics.updateContact({})", 1), "EVID-002 a change that ran: runs at once")
    contact = L.conflict("WheelPhysics.updateContact")
    check(lua_list(contact.hidden)[0].state == "runs" and contact.kind == "overwrite", "EVID-003 runs: overwrite")
    root = ET.parse(os.path.join(PROFILE, "modSettings", "FS25_ModMux", "evidence.xml")).getroot()
    items = [(i.get("key"), i.get("verdict")) for i in root.findall("item")]
    check(root.tag == "modMuxEvidence" and items == sorted(items) and items == [
        ("Vehicle.draw|FS25_NovaPhysics|append|FS25_OmegaPlus", "blocked"),
        ("WheelPhysics.updateContact|FS25_NovaPhysics|prepend|FS25_ZetaDrive", "runs")], "EVID-010 evidence.xml: %s" % items)


@test
def evidence_when():
    L = fresh()
    check(L.env.ModMux.checkEvidence() is False, "EVID-005 never before the mission has loaded")
    L.load_mission()
    L.lua.execute("for i = 1, 25 do Vehicle.draw({}) end")
    L.frames(1, dt=4000)
    check(L.conflict("Vehicle.draw").kind == "replaced", "EVID-005 not read before 5 s")
    L.frames(1, dt=1000)
    check(L.conflict("Vehicle.draw").kind == "lost", "EVID-005 read after 5 s of play")
    L.lua.execute("for i = 1, 25 do HUD.drawSpeed({}) end")
    L.lua.execute("for _, l in ipairs(g_modEventListeners) do if l.deleteMap then l:deleteMap() end end")
    check(L.conflict("HUD.drawSpeed").kind == "lost", "EVID-005 read when the map is left")
    L = fresh()
    L.load_mission()
    L.lua.execute("for i = 1, 25 do Vehicle.draw({}) end")
    frame = L.lua_in_env('''
        local frame = ModMuxFrame.new()
        frame.rebuild = function() end
        frame:onFrameOpen()
        return frame''')
    check(frame is not None and L.conflict("Vehicle.draw").kind == "lost", "EVID-005 read when the page opens")


@test
def evidence_file():
    reset_settings()
    folder = os.path.join(PROFILE, "modSettings", "FS25_ModMux")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "evidence.xml"), "w", encoding="utf-8") as f:
        f.write('<modMuxEvidence><item key="Vehicle.draw|FS25_NovaPhysics|append|FS25_OmegaPlus" verdict="blocked"/>'
                '<item key="WheelPhysics.updateContact|FS25_NovaPhysics|prepend|FS25_ZetaDrive" verdict="runs"/>'
                '<item key="HUD.drawSpeed|FS25_PiTools|append|FS25_ZetaDrive" verdict="maybe"/></modMuxEvidence>')
    L = Launch(quiet=True)
    check(lua_dict(L.env.ModMuxScan.verdicts) == {"Vehicle.draw|FS25_NovaPhysics|append|FS25_OmegaPlus": "blocked",
          "WheelPhysics.updateContact|FS25_NovaPhysics|prepend|FS25_ZetaDrive": "runs"}, "EVID-011 other values are skipped")
    L.load_mission()
    check(L.conflict("Vehicle.draw").kind == "lost", "EVID-011 a stored blocked: lost from the first analysis")
    contact = L.conflict("WheelPhysics.updateContact")
    check(contact.kind == "overwrite" and lua_list(contact.hidden)[0].state == "runs", "EVID-011 a stored runs: runs")
    check(L.conflict("HUD.drawSpeed").kind == "replaced", "EVID-011 an unknown verdict counts as none")
    check(lua_list(L.conflict("Vehicle.draw").lost)[0].state == "lost", "SCAN-022 a verdict from an earlier load counts at once")


# ---------------------------------------------------------------------------------------------------------------
# Levers
# ---------------------------------------------------------------------------------------------------------------

LV = U.env.ModMuxLevers
LOCKED = ["Utils", "Class", "SpecializationUtil", "SpecializationManager", "TypeManager", "VehicleTypeManager",
          "PlaceableTypeManager", "XMLFile", "XMLSchema", "XMLValueType", "ModManager", "I18N", "Logging", "Mission00",
          "BaseMission", "FSBaseMission", "MissionInfo", "FSMissionInfo", "FSCareerMissionInfo", "SavegameController", "Gui",
          "GuiElement", "FocusManager", "InputBinding", "ConnectionManager", "Connection", "NetworkNode", "Server", "Client",
          "MessageCenter", "StartupScreen", "MainScreen", "CareerScreen", "ModSelectionScreen", "InGameMenu", "TabbedMenu",
          "TabbedMenuFrameElement", "ItemSystem", "VehicleSystem", "PlaceableSystem", "Event", "EventIds"]


@test
def lever_locks():
    check(sorted(lua_dict(LV.LOCKED_CLASSES)) == sorted(LOCKED), "LEVER-001 the locked classes")
    for name in LOCKED:
        check(LV.lockReason(name, "update") == "core", "LEVER-001 %s is core" % name)
    check(LV.lockReason("FS25_X/Utils", "update") == "core", "LEVER-001 the class after / counts")
    check(LV.lockReason("Vehicle", "update") is None, "LEVER-004 an ordinary function isn't locked")
    for key in ["readStream", "writeUpdateStream", "STREAMING"]:
        check(LV.lockReason("Vehicle", key) == "network", "LEVER-002 %s: network" % key)
    check(LV.lockReason("MyEvent", "run") == "network" and LV.lockReason("FS25_X/SellEvent", "run") == "network",
          "LEVER-002 a class ending in Event")
    for key in ["saveToXMLFile", "SaveState", "onSaveThing", "loadFromXMLFile", "getSavegameName"]:
        check(LV.lockReason("Vehicle", key) == "save", "LEVER-003 %s: save" % key)
    for key in ["new", "load", "loadMap", "onLoad", "postLoad", "onPostLoad", "onPreLoad", "finalize", "onFinalize", "initialize",
                "registerFunctions", "delete", "onDelete", "prerequisitesPresent", "LOADER"]:
        check(LV.lockReason("Vehicle", key) == "load", "LEVER-004 %s: load" % key)
    for key in ["renew", "update", "draw", "getSpeedLimit", "reload", "unregister"]:
        check(LV.lockReason("Vehicle", key) is None, "LEVER-004 %s is not locked" % key)


@test
def lever_plans():
    plan = U.lua_in_env('''return function(conflict, setup)
        local p = ModMuxLevers.planFor(conflict, setup)
        return p.mode, p.mod, p.source, p.rank and table.concat(p.rank, ",") or nil
    end''')
    t = lambda d: U.lua.table_from({k: (U.lua.table_from(v) if isinstance(v, list) else v) for k, v in d.items()})

    def setup(picks=None, rank=None, cat=None):
        return U.lua.table_from({"picks": U.lua.table_from({k: t(v) for k, v in (picks or {}).items()}),
                                 "rank": U.lua.table_from(rank or []),
                                 "categoryRank": U.lua.table_from({k: U.lua.table_from(v) for k, v in (cat or {}).items()})})
    A, B, C = "FS25_AlphaWheels", "FS25_BetaHud", "FS25_PiTools"
    slot = t({"id": "X.f", "type": "slot", "locked": False, "mods": [A, B], "category": "hud"})
    full = setup(picks={"X.f": {"mode": "winner", "mod": B}}, rank=[A], cat={"hud": [B]})
    check(plan(t({"id": "t", "type": "types", "locked": True, "mods": [A, B]}), full)[0] == "default", "LEVER-010 types: nothing")
    locked = t({"id": "X.f", "type": "slot", "locked": True, "mods": [A, B], "category": "hud"})
    check(plan(locked, full)[:3] == ("default", None, "locked"), "LEVER-010 locked: nothing")
    check(plan(slot, full)[:3] == ("winner", B, "pick"), "LEVER-010 the winner pick first")
    check(plan(slot, setup(picks={"X.f": {"mode": "winner", "mod": C}}, rank=[A]))[:3] == ("order", None, "rank"),
          "LEVER-010 a pick of a mod not in the conflict is ignored")
    check(plan(slot, setup(picks={"X.f": {"mode": "shared"}}, rank=[A], cat={"hud": [B]}))[0] == "shared", "LEVER-010 shared pick")
    check(plan(slot, setup(rank=[A], cat={"hud": [B]})) == ("order", None, "category", B), "LEVER-010 category ranking first")
    check(plan(slot, setup(rank=[A], cat={"hud": [C]})) == ("order", None, "rank", A),
          "LEVER-010 a category ranking without its mods doesn't count")
    check(plan(slot, setup(rank=[C]))[:3] == ("default", None, "none"), "LEVER-010 a ranking without its mods: load order")
    check(LV.priority(U.lua.table_from(["a", "b", "c"]), "a") == 3 and LV.priority(U.lua.table_from(["a", "b", "c"]), "c") == 1
          and LV.priority(U.lua.table_from(["a"]), "z") == 0, "LEVER-011 priorities")
    texts = U.lua_in_env('''return ModMuxLevers.planText({mode = "winner", mod = "M"}), ModMuxLevers.planText({mode = "shared"}),
        ModMuxLevers.planText({mode = "order", source = "category"}), ModMuxLevers.planText({mode = "order", source = "rank"}),
        ModMuxLevers.planText({mode = "default"})''')
    check(texts == ("winner M", "shared chain", "order by category", "order by rank", "load order"), "LEVER-012 %s" % (texts,))


BUILD = r'''
local A, B, N, Z, P = "FS25_AlphaWheels", "FS25_BetaHud", "FS25_NovaPhysics", "FS25_ZetaDrive", "FS25_PiTools"
local G = ModMuxOrigin.G
local function fn(mod, name)
    return setfenv(function() table.insert(G.CALLS, name) end, ModMuxOrigin.modEnvs[mod])
end
local game = function() table.insert(G.CALLS, "g") end
local fa, fb, fn_, fz, fp = fn(A, "a"), fn(B, "b"), fn(N, "n"), fn(Z, "z"), fn(P, "p")
local unit = {[A] = fa, [B] = fb, [N] = fn_, [Z] = fz, [P] = fp}
local names = {a = A, b = B, n = N, z = Z, p = P}
-- spec: layers = {"append a", ...} outermost first, lost / hidden = {"append p"}, floor = true|false, plan = {...}
return function(spec, plan)
    local function parts(list, key)
        local out = {}
        for _, text in ipairs(list or {}) do
            local kind, who = text:match("^(%a+) (%a)$")
            local entry = {kind = kind, fn = unit[names[who]]}
            entry[key] = names[who]
            table.insert(out, entry)
        end
        return out
    end
    local conflict = {id = spec.id or "Test.f", layers = parts(spec.layers, "owner"), lost = parts(spec.lost, "mod"),
        hidden = parts(spec.hidden, "mod"), floor = spec.floor and game or nil}
    local recordsBefore = #ModMuxScan.records
    local f, status = ModMuxLevers.build(conflict, plan)
    G.CALLS = {}
    if f ~= nil then f() end
    return status, table.concat(G.CALLS, " "), #ModMuxScan.records - recordsBefore, ModMuxScan.recordByWrapper[f] ~= nil
end
'''


@test
def lever_build():
    build = U.lua_in_env(BUILD)
    T = U.lua.table_from

    def b(plan, **spec):
        return build(T({k: (T(v) if isinstance(v, list) else v) for k, v in spec.items()}),
                     T({k: (T(v) if isinstance(v, list) else v) for k, v in plan.items()}))
    status, calls, new_records, recorded = b({"mode": "winner", "mod": "FS25_BetaHud"},
                                              layers=["append n", "append b", "append a"], floor=True)
    check(status == "ok" and calls == "g b", "LEVER-021 winner: only its change and the game's (%s, %s)" % (status, calls))
    check(new_records == 0 and not recorded, "LEVER-020 rebuilt with the game's helpers, nothing recorded")
    status, calls, _, _ = b({"mode": "winner", "mod": "FS25_AlphaWheels"}, layers=["append b"], lost=["append a"], floor=True)
    check(calls == "g a", "LEVER-021 the winner's lost change comes back (%s)" % calls)
    status, calls, _, _ = b({"mode": "shared"}, layers=["append b", "append a"], lost=["append n", "append p"], floor=True)
    check(status == "ok" and calls == "g a b n p", "LEVER-022 shared: every change keeps its place, lost ones on top (%s)" % calls)
    status, calls, _, _ = b({"mode": "order", "rank": ["FS25_AlphaWheels", "FS25_NovaPhysics"], "source": "rank"},
                            layers=["append n", "append b", "append a"], floor=True)
    check(calls == "g b n a", "LEVER-023 ordered by priority, the higher outer (%s)" % calls)
    status, calls, _, _ = b({"mode": "order", "rank": ["FS25_PiTools"], "source": "rank"}, layers=["replace z"], lost=["append p"])
    check(status == "ok" and calls == "z p", "LEVER-023 a lost change above the replacer comes back (%s)" % calls)
    status, calls, _, _ = b({"mode": "order", "rank": ["FS25_ZetaDrive", "FS25_PiTools"], "source": "rank"},
                            layers=["replace z"], lost=["append p"])
    check(status == "same", "LEVER-023 not when the replacer ranks higher (%s)" % status)
    status, calls, _, _ = b({"mode": "order", "rank": ["FS25_AlphaWheels", "FS25_PiTools"], "source": "rank"},
                            layers=["replace z", "append a"], lost=["append p"])
    check(status == "same", "LEVER-023 nor when the chain's innermost ranked mod ranks higher (%s)" % status)
    status, calls, _, _ = b({"mode": "order", "rank": ["FS25_PiTools"], "source": "rank"},
                            layers=["append b", "append a"], lost=["append p"], floor=True)
    check(calls == "g a b p", "LEVER-023 equal priorities keep their order (%s)" % calls)
    status, calls, _, _ = b({"mode": "winner", "mod": "FS25_ZetaDrive"}, layers=["append b", "replace z"], hidden=["append a"])
    check(status == "partial" and calls == "z", "LEVER-024 the replacement stays the base, a muted change inside: partial (%s %s)"
          % (status, calls))
    status, calls, _, _ = b({"mode": "shared"}, layers=["append b", "replace z"], lost=["append a"])
    check(status == "ok" and calls == "z b a", "LEVER-024 only the changes on top of the replacement are rebuilt (%s)" % calls)
    U.lua_in_env('ModMuxScan.bestFloor["Test.hidden"] = function() table.insert(ModMuxOrigin.G.CALLS, "g") end')
    status, calls, _, _ = b({"mode": "winner", "mod": "FS25_AlphaWheels"}, id="Test.hidden", layers=["replace z"],
                            hidden=["append a", "append n"])
    check(status == "ok" and calls == "g a", "LEVER-025 the winner's hidden change comes back on the game's function (%s)" % calls)
    status, calls, _, _ = b({"mode": "winner", "mod": "FS25_AlphaWheels"}, id="Test.nothing", layers=["replace z"],
                            hidden=["append a"])
    check(status == "noBase", "LEVER-026 no game function known: noBase (%s)" % status)
    status, calls, _, _ = b({"mode": "shared"}, layers=["append b", "append a"], floor=True)
    check(status == "same" and calls == "", "LEVER-026 nothing to change: same (%s)" % status)


@test
def lever_built_chain():
    lines = U.lua_in_env('''
        local A, B, Z, P = "FS25_AlphaWheels", "FS25_BetaHud", "FS25_ZetaDrive", "FS25_PiTools"
        local function fn(mod) return setfenv(function() end, ModMuxOrigin.modEnvs[mod]) end
        local fa, fb, fz, fp = fn(A), fn(B), fn(Z), fn(P)
        local game = function() end
        local function lines(conflict, plan)
            local f, status, chain = ModMuxLevers.build(conflict, plan)
            return table.concat(ModMuxTabs.chainLines(chain.layers, chain.floor, chain.lost, chain.hidden), "|")
        end
        -- shared on a plain replacement: B on top of Z's replacement, A hidden inside it, P lost
        local shared = lines({id = "X.shared", layers = {{kind = "append", fn = fb, owner = B}, {kind = "replace", fn = fz, owner = Z}},
            hidden = {{kind = "append", fn = fa, mod = A, state = "hidden"}}, lost = {{kind = "prepend", fn = fp, mod = P}}},
            {mode = "shared"})
        -- winner A on the game's function: B muted, P's lost change stays lost
        local winner = lines({id = "X.winner", layers = {{kind = "append", fn = fb, owner = B}, {kind = "append", fn = fa, owner = A}},
            hidden = {}, lost = {{kind = "prepend", fn = fp, mod = P}}, floor = game}, {mode = "winner", mod = A})
        return shared, winner''')
    head = TEXTS["mm_chain_head"]
    check(lines[0] == "|".join([head, "1. PiTools: " + TEXTS["mm_layer_prepend"], "2. BetaHud: " + TEXTS["mm_layer_append"],
                                "3. Zeta Drive: " + TEXTS["mm_layer_replace"], TEXTS["mm_layer_hidden"] % ("AlphaWheels", TEXTS["mm_layer_append"])]),
          "LEVER-032 built on a plain replacement: the changes, the replacement, what stays inside it: %r" % lines[0])
    check(lines[1] == "|".join([head, "1. AlphaWheels: " + TEXTS["mm_layer_append"], "2. " + TEXTS["mm_layer_floor"],
                                TEXTS["mm_layer_lost"] % ("PiTools", TEXTS["mm_layer_prepend"])]),
          "LEVER-032 built on the game's function: the winner, the game's original, the lost change that didn't come back: %r"
          % lines[1])


@test
def lever_apply():
    L = fresh()
    L.lua_in_env('ModMux.settings.picks["Vehicle.update"] = {mode = "winner", mod = "FS25_NovaPhysics"}')
    L.load_mission()
    check(L.calls("Vehicle.update({}, 16)") == ["game:update", "alpha:update", "nova:update"],
          "LEVER-030 a pick made after the load started waits for the next load")
    check(L.env.ModMuxLevers.applied["Vehicle.update"] is None, "LEVER-030 not applied in this load")
    L.lua_in_env("ModMux.saveSettings()")
    leave(L)
    L = Launch(quiet=True)
    check(L.calls("Vehicle.update({}, 16)") == ["game:update", "alpha:update", "nova:update"], "LEVER-030 not before the mission")
    L.load_mission()
    check(L.calls("Vehicle.update({}, 16)") == ["game:update", "nova:update"], "LEVER-030 applied on the first update")
    logs = lua_list(L.g.LOGS)
    check("info: [ModMux] Vehicle.update: winner FS25_NovaPhysics (ok)" in logs, "LEVER-030 logged: %s" % logs)
    applied = L.env.ModMuxLevers.applied["Vehicle.update"]
    check(applied.plan.mode == "winner" and applied.status == "ok" and applied.done is True, "LEVER-031 plan, status, done")
    check(L.env.ModMuxLevers.appliedCount == 1, "LEVER-031 one function rebuilt")
    after = L.conflict("Vehicle.update").after
    check(after is not None and [x.owner for x in lua_list(after)] == ["FS25_NovaPhysics"],
          "LEVER-032 the chain the lever built is kept: %s" % ([x.owner for x in lua_list(after)] if after is not None else None))
    advanced = '''
        local model = ModMuxTabs.build({tab = ModMuxTabs.CONFLICTS, view = ModMuxTabs.VIEW_ADVANCED})
        for _, row in ipairs(model.rows) do if row.id == "Vehicle.update" then return table.concat(row.detail, "|") end end'''
    chain = L.lua_in_env(advanced).split(TEXTS["mm_chain_head"])[1].split("This load")[0]
    check(chain == "|1. NovaPhysics: %s|2. %s||" % (TEXTS["mm_layer_append"], TEXTS["mm_layer_floor"]),
          "LEVER-032 ADVANCED shows the built chain, outermost first, then the game's original: %r" % chain)
    # a timer around the rebuilt function changes nothing: it is looked through
    L.lua_in_env('''local built = Vehicle.update
        local timer = function(...) return built(...) end
        ModMuxScan.transparent[timer] = built
        Vehicle.update = timer
        ModMux.refreshAppliedChains()''')
    chain = L.lua_in_env(advanced).split(TEXTS["mm_chain_head"])[1].split("This load")[0]
    check(chain == "|1. NovaPhysics: %s|2. %s||" % (TEXTS["mm_layer_append"], TEXTS["mm_layer_floor"]),
          "LEVER-032 a timer around the built function is looked through: %r" % chain)
    # another change put on top later: the chain is read from the function again (no game's original line)
    in_mod(L, "FS25_BetaHud", "Vehicle.update = Utils.appendedFunction(Vehicle.update, function() end)")
    L.lua_in_env("ModMux.refreshAppliedChains()")
    chain = L.lua_in_env(advanced).split(TEXTS["mm_chain_head"])[1].split("This load")[0]
    check(chain == "|1. BetaHud: %s||" % TEXTS["mm_layer_append"],
          "LEVER-032 a function changed since the levers is read again, without the game's original: %r" % chain)
    # a plan that can't be built: a warning, nothing changes
    res = L.lua_in_env('''
        local T = {f = function() end}
        local before = T.f
        local z = setfenv(function() end, ModMuxOrigin.modEnvs["FS25_ZetaDrive"])
        local a = setfenv(function() end, ModMuxOrigin.modEnvs["FS25_AlphaWheels"])
        local conflict = {id = "Nowhere.f", type = "slot", locked = false, mods = {"FS25_AlphaWheels", "FS25_ZetaDrive"},
            category = "other", slot = {table = T, key = "f"}, layers = {{kind = "replace", fn = z, owner = "FS25_ZetaDrive"}},
            lost = {}, hidden = {{kind = "append", fn = a, mod = "FS25_AlphaWheels"}}}
        local count = ModMuxLevers.applyAll({conflict}, {picks = {["Nowhere.f"] = {mode = "winner", mod = "FS25_AlphaWheels"}},
            categoryRank = {}, rank = {}})
        local applied = ModMuxLevers.applied["Nowhere.f"]
        return count, T.f == before, applied.status, applied.done''')
    check(res == (0, True, "noBase", False), "LEVER-030 a chain that can't be rebuilt stays as it was: %s" % (res,))
    check("warning: [ModMux] Nowhere.f: winner FS25_AlphaWheels not possible (noBase), left as it was" in lua_list(L.g.LOGS),
          "LEVER-030 a warning is logged")


finish()

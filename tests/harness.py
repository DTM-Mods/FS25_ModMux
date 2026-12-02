"""The fake game FS25_ModMux's offline tests run in: the game's Lua version (5.1, through lupa) with a small fake game.

The fake game works like the real one where ModMux depends on it: no debug library, every mod runs in its own
environment table (registered under the mod's name in the global table, except one), the game's globals sit behind
that environment's metatable __index, and g_currentModName names the mod only while its scripts load. It has Utils with
the real wrapper semantics, a few classes, a vehicle type, mod event listeners, and fake mods that fight over functions
the way real mods do (appended / overwritten / plain replacements that keep or drop the old function, a change put on
an object instead of the class), one of them loading before ModMux. Several launches share one modSettings folder, so
settings, the evidence, the boot marker, safe mode and profiles carry over.

Used by tests/test_offline.py (whole launches in a row) and tests/test_specs_*.py (one requirement at a time)."""
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

try:
    from lupa import lua51  # the game's Lua version (lupa 2.x)
except ImportError:  # older lupa: its default runtime
    import lupa as lua51

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = tempfile.mkdtemp(prefix="modmux_test_")
PROFILE = os.path.join(WORK, "profile").replace("\\", "/") + "/"
SAVEGAME = os.path.join(WORK, "savegame1").replace("\\", "/")
os.makedirs(PROFILE)
os.makedirs(SAVEGAME)

FAILURES = []
WRITTEN = []  # every file and folder the scripts wrote or made, over all launches
MISSING_TEXTS = set()


def check(condition, message):
    if not condition:
        FAILURES.append(message)
        print("FAIL:", message)


def load_texts(lang):
    root = ET.parse(os.path.join(PROJ, "translations", f"l10n_{lang}.xml")).getroot()
    return {e.get("name"): e.get("text") for e in root.iter("text")}


TEXTS = load_texts("en")
TEXTS_DE = load_texts("de")
MODDESC = ET.parse(os.path.join(PROJ, "modDesc.xml")).getroot()
SCRIPTS = [e.get("filename") for e in MODDESC.iter("sourceFile")]

# ---------------------------------------------------------------------------------------------------------------
# Engine stubs on the Python side: GIANTS-style XML, files
# ---------------------------------------------------------------------------------------------------------------


class Engine:
    def __init__(self):
        self.xml = {}
        self.files = {}
        self.next = 1
        self.log = []

    def new_id(self):
        i = self.next
        self.next += 1
        return i

    @staticmethod
    def parse(path):
        attr = None
        if "#" in path:
            path, attr = path.split("#", 1)
        parts = []
        for seg in path.split("."):
            m = re.match(r"^([^()]+)(?:\((\d+)\))?$", seg)
            parts.append((m.group(1), int(m.group(2) or 0)))
        return parts, attr

    def node(self, xml_id, path, create=False):
        root = self.xml[xml_id][0]
        parts, attr = self.parse(path)
        if parts[0][0] != root.tag:
            return None, attr
        node = root
        for tag, idx in parts[1:]:
            children = [c for c in node if c.tag == tag]
            if idx < len(children):
                node = children[idx]
            elif create:
                while len(children) <= idx:
                    children.append(ET.SubElement(node, tag))
                node = children[idx]
            else:
                return None, attr
        return node, attr

    def loadXMLFile(self, name, path):
        try:
            root = ET.parse(path).getroot()
        except Exception:
            return 0
        i = self.new_id()
        self.xml[i] = (root, path)
        return i

    def createXMLFile(self, name, path, root):
        i = self.new_id()
        self.xml[i] = (ET.Element(root), path)
        return i

    def get(self, xml_id, path):
        node, attr = self.node(int(xml_id), path)
        if node is None:
            return None
        return node.get(attr) if attr else node.text

    def getXMLString(self, xml_id, path):
        return self.get(xml_id, path)

    def getXMLInt(self, xml_id, path):
        v = self.get(xml_id, path)
        return int(float(v)) if v is not None else None

    def getXMLBool(self, xml_id, path):
        v = self.get(xml_id, path)
        return None if v is None else v.lower() == "true"

    def set(self, xml_id, path, value):
        node, attr = self.node(int(xml_id), path, create=True)
        if attr:
            node.set(attr, value)
        else:
            node.text = value

    def setXMLString(self, xml_id, path, value):
        self.set(xml_id, path, str(value))

    def setXMLInt(self, xml_id, path, value):
        self.set(xml_id, path, str(int(value)))

    def setXMLBool(self, xml_id, path, value):
        self.set(xml_id, path, "true" if value else "false")

    def hasXMLProperty(self, xml_id, path):
        node, attr = self.node(int(xml_id), path)
        return node is not None and (attr is None or node.get(attr) is not None)

    def saveXMLFile(self, xml_id):
        root, path = self.xml[int(xml_id)]
        WRITTEN.append(path)
        ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)

    def delete(self, handle):
        handle = int(handle)
        self.xml.pop(handle, None)
        if handle in self.files:
            path, chunks = self.files.pop(handle)
            WRITTEN.append(path)
            with open(path, "w", encoding="utf-8") as f:
                f.write("".join(chunks))

    def createFile(self, path, mode):
        i = self.new_id()
        self.files[i] = (path, [])
        return i

    def fileWrite(self, handle, text):
        self.files[int(handle)][1].append(text)

    def fileExists(self, path):
        return os.path.exists(path)

    def createFolder(self, path):
        WRITTEN.append(path)
        os.makedirs(path, exist_ok=True)

    def getUserProfileAppPath(self):
        return PROFILE

    def hasText(self, key):
        return key in TEXTS

    def getText(self, key):
        if key not in TEXTS:
            MISSING_TEXTS.add(key)
            return key
        return TEXTS[key]

    def logLine(self, text):
        self.log.append(text)


PY_FUNCTIONS = ["loadXMLFile", "createXMLFile", "getXMLString", "getXMLInt", "getXMLBool", "setXMLString", "setXMLInt",
                "setXMLBool", "hasXMLProperty", "saveXMLFile", "delete", "createFile", "fileWrite", "fileExists",
                "createFolder", "getUserProfileAppPath"]

# ---------------------------------------------------------------------------------------------------------------
# The fake game (its chunks are named like the game's files, so ModMux sees them as the game's)
# ---------------------------------------------------------------------------------------------------------------

UTILS = r'''
Utils = {}
function Utils.appendedFunction(oldFunc, newFunc)
    if oldFunc ~= nil then
        return function(...)
            oldFunc(...)
            newFunc(...)
        end
    end
    return newFunc
end
function Utils.prependedFunction(oldFunc, newFunc)
    if oldFunc ~= nil then
        return function(...)
            newFunc(...)
            oldFunc(...)
        end
    end
    return newFunc
end
function Utils.overwrittenFunction(oldFunc, newFunc)
    return function(self, ...)
        return newFunc(self, oldFunc, ...)
    end
end
'''

GAME = r'''
CALLS = {}
LOGS = {}
NOTES = {}
NOTE_KINDS = {}
PRINTS = {}
local rawPrint = print
print = function(...)
    local parts = {}
    for i = 1, select("#", ...) do
        parts[i] = tostring((select(i, ...)))
    end
    table.insert(PRINTS, table.concat(parts, " "))
    if not QUIET_PRINT then
        return rawPrint(...)
    end
end
CONSOLE = {}
local function call(name) table.insert(CALLS, name) end
for _, name in ipairs(PY_FUNCTIONS) do
    local f = PY[name]
    _G[name] = function(...) return f(...) end
end
function getTimeSec() return os.clock() end
function getDate(format) return "2026-11-17 12:00" end
local function logLine(kind, fmt, ...) table.insert(LOGS, kind .. ": " .. string.format(fmt, ...)) end
Logging = {info = function(...) logLine("info", ...) end, warning = function(...) logLine("warning", ...) end,
    error = function(...) logLine("error", ...) end}
function addConsoleCommand(name) CONSOLE[name] = true end
function removeConsoleCommand(name) CONSOLE[name] = nil end
FileAccess = {WRITE = 2}

Vehicle = {}
function Vehicle.update(self, dt) call("game:update") end
function Vehicle.draw(self) call("game:draw") end
function Vehicle.getSpeedLimit(self) return 10 end
function Vehicle.getFullName(self) call("game:name") end
function Vehicle.saveToXMLFile(self) call("game:save") end
HUD = {}
function HUD.drawSpeed(self) call("game:drawSpeed") end
function HUD.drawControlledEntityHUD(self) call("game:hud") end
WheelPhysics = {}
function WheelPhysics.updateContact(self) call("game:contact") end
Mission00 = {}
function Mission00.loadMission00Finished(self) end
FSBaseMission = {INGAME_NOTIFICATION_INFO = 1, INGAME_NOTIFICATION_CRITICAL = 2, INGAME_NOTIFICATION_OK = 3}
function FSBaseMission.saveSavegame(self) SAVED = (SAVED or 0) + 1 end
SpecializationUtil = {}
function SpecializationUtil.registerOverwrittenFunction(objectType, name, func)
    if objectType.functions[name] ~= nil then
        objectType.functions[name] = Utils.overwrittenFunction(objectType.functions[name], func)
    end
end
g_modEventListeners = {}
function addModEventListener(listener) table.insert(g_modEventListeners, listener) end

function Class(members, base)
    members.superClass = function() return base end
    return {__index = setmetatable(members, {__index = base})}
end
TabbedMenuFrameElement = {}
function TabbedMenuFrameElement.new(target, mt) return setmetatable({}, mt) end
function TabbedMenuFrameElement:onGuiSetupFinished() end
function TabbedMenuFrameElement:onFrameOpen() end
function TabbedMenuFrameElement:onFrameClose() end
function TabbedMenuFrameElement:update(dt) end
function TabbedMenuFrameElement:setMenuButtonInfo(buttons) self.shownButtons = buttons end
function TabbedMenuFrameElement:setMenuButtonInfoDirty() end
function TabbedMenuFrameElement:getIsVisible() return true end
InputAction = {MENU_BACK = "MENU_BACK", MENU_ACCEPT = "MENU_ACCEPT", MENU_EXTRA_1 = "MENU_EXTRA_1", MENU_EXTRA_2 = "MENU_EXTRA_2",
    MENU_ACTIVATE = "MENU_ACTIVATE", MENU_CANCEL = "MENU_CANCEL", MENU_EXTRA_3 = "MENU_EXTRA_3"}
GuiUtils = {getUVs = function() return {0, 0, 1, 1} end}
FocusManager = {setFocus = function() end}
DIALOGS = {}
YesNoDialog = {show = function(callback, target, text) table.insert(DIALOGS, text) callback(target, true) end}
TextInputDialog = {show = function(callback, target, default) callback(target, "Typed " .. default, true) end}
InfoDialog = {show = function(text) table.insert(DIALOGS, text) end}
RenderText = {ALIGN_LEFT = 0, ALIGN_CENTER = 1, ALIGN_RIGHT = 2}
function renderOverlay() end
function renderText() end
function drawFilledRect() end
function setTextAlignment() end
function getTextWidth(size, text) return size * 0.5 * #text end
WheelContactType = {NONE = 0, GROUND = 1, GROUND_HEIGHT = 2, OBJECT = 3}
FarmManager = {SPECTATOR_FARM_ID = 0}
g_farmManager = {farms = {{farmId = 1}}, getFarms = function(self) return self.farms end}
g_vehicleTypeManager = {types = {tractor = {name = "tractor", functions = {getSpeedLimit = Vehicle.getSpeedLimit},
    eventListeners = {onUpdate = {}}}}, getTypes = function(self) return self.types end}
g_i18n = {getText = function(self, key) return PY.getText(key) end, hasText = function(self, key) return PY.hasText(key) end}
g_currentMission = {missionInfo = {savegameDirectory = SAVEGAME}, hud = {drawSpeed = HUD.drawSpeed},
    getIsServer = function() return true end,
    addIngameNotification = function(self, kind, text) table.insert(NOTES, text) table.insert(NOTE_KINDS, kind) end}
g_modIsLoaded = {}
g_modManager = {getActiveMods = function(self) return MODS end,
    getModByName = function(self, name) for _, m in ipairs(MODS) do if m.modName == name then return m end end end}
'''

# loads before ModMux (its name sorts first): its Utils change can't be seen
MODS_BEFORE = {
    "ACM_EarlyBird": r'''
Vehicle.getFullName = Utils.appendedFunction(Vehicle.getFullName, function(self) table.insert(CALLS, "early:name") end)
''',
}

MODS_AFTER = {
    "FS25_AlphaWheels": r'''
AlphaWheels = {}
Vehicle.update = Utils.appendedFunction(Vehicle.update, function(self, dt) table.insert(CALLS, "alpha:update") end)
AlphaSpec = {}
function AlphaSpec.getSpeedLimit(self, superFunc) return superFunc(self) + 1 end
SpecializationUtil.registerOverwrittenFunction(g_vehicleTypeManager.types.tractor, "getSpeedLimit", AlphaSpec.getSpeedLimit)
function AlphaWheels:loadMap() end
function AlphaWheels:update(dt) end
addModEventListener(AlphaWheels)
''',
    "FS25_BetaHud": r'''
HUD.drawControlledEntityHUD = Utils.overwrittenFunction(HUD.drawControlledEntityHUD, function(self, superFunc)
    table.insert(CALLS, "beta:hud")
    superFunc(self)
end)
local originalSave = Vehicle.saveToXMLFile
Vehicle.saveToXMLFile = function(self, ...)
    originalSave(self, ...)
end
''',
    "FS25_NovaPhysics": r'''
NovaPhysics = {}
Vehicle.update = Utils.appendedFunction(Vehicle.update, function(self, dt) table.insert(CALLS, "nova:update") end)
Vehicle.draw = Utils.appendedFunction(Vehicle.draw, function(self) table.insert(CALLS, "nova:draw") end)
HUD.drawControlledEntityHUD = Utils.appendedFunction(HUD.drawControlledEntityHUD, function(self) table.insert(CALLS, "nova:hud") end)
WheelPhysics.updateContact = Utils.prependedFunction(WheelPhysics.updateContact, function(self) table.insert(CALLS, "nova:contact") end)
Vehicle.saveToXMLFile = Utils.appendedFunction(Vehicle.saveToXMLFile, function(self) end)
Vehicle.getFullName = Utils.appendedFunction(Vehicle.getFullName, function(self) table.insert(CALLS, "nova:name") end)
NovaSpec = {}
function NovaSpec.getSpeedLimit(self, superFunc) return superFunc(self) * 2 end
function NovaSpec.onUpdate(self, dt) end
SpecializationUtil.registerOverwrittenFunction(g_vehicleTypeManager.types.tractor, "getSpeedLimit", NovaSpec.getSpeedLimit)
table.insert(g_vehicleTypeManager.types.tractor.eventListeners.onUpdate, NovaSpec)
function NovaPhysics:loadMap()
    -- a change put on an object, not on the class: must not count as lost when the class changes later
    g_currentMission.hud.drawSpeed = Utils.appendedFunction(g_currentMission.hud.drawSpeed, function() end)
end
function NovaPhysics:update(dt) end
addModEventListener(NovaPhysics)
''',
    "FS25_OmegaPlus": r'''
OmegaPlus = {}
HUD.drawControlledEntityHUD = Utils.overwrittenFunction(HUD.drawControlledEntityHUD, function(self, superFunc)
    table.insert(CALLS, "omega:hud")
    superFunc(self)
end)
function OmegaPlus:loadMap()
    -- replaces the function without passing on what was there: Nova's draw change is lost
    Vehicle.draw = function(self) table.insert(CALLS, "omega:draw") end
end
function OmegaPlus:update(dt) OMEGA_UPDATES = (OMEGA_UPDATES or 0) + 1 end
function OmegaPlus:draw() renderOverlay(1, 0.80, 0.80, 0.10, 0.10) end
addModEventListener(OmegaPlus)
''',
    "FS25_PiTools": r'''
PiTools = {}
function PiTools:loadMap()
    HUD.drawSpeed = Utils.appendedFunction(HUD.drawSpeed, function(self) table.insert(CALLS, "pi:drawSpeed") end)
end
function PiTools:draw() renderText(0.82, 0.82, 0.02, "hello world") end
addModEventListener(PiTools)
''',
    "FS25_ZetaDrive": r'''
ZetaDrive = {}
local oldContact = WheelPhysics.updateContact
WheelPhysics.updateContact = function(self)
    oldContact(self)
    table.insert(CALLS, "zeta:contact")
end
function ZetaDrive:loadMap()
    HUD.drawSpeed = function(self) table.insert(CALLS, "zeta:drawSpeed") end
end
addModEventListener(ZetaDrive)
''',
    "FS25_ZetaDrive_v2": r'''
-- a mod whose update can break (ERRORS: a per-frame script that stops), and log lines while it loads
Brittle = {}
function Brittle:loadMap() end
function Brittle:update(dt) if BREAK_BRITTLE then error("brittle broke") end end
addModEventListener(Brittle)
Logging.warning("Unknown config value '%s' in %d places", "wheelSize", 3)
print("Error: could not find the store image")
Logging.warning("FS25_OmegaPlus looks old, %s", "please update")
''',
}

# modDesc.xml of some fake mods: their input actions and default keys (KEYS tab)
MOD_DESCS = {
    "FS25_AlphaWheels": '<modDesc><actions><action name="AW_TOGGLE" category="VEHICLE"/></actions><inputBinding>'
                        '<actionBinding action="AW_TOGGLE"><binding device="KB_MOUSE_DEFAULT" input="KEY_lctrl KEY_g"/>'
                        '</actionBinding></inputBinding></modDesc>',
    "FS25_OmegaPlus": '<modDesc><actions><action name="OP_MENU" category="VEHICLE ONFOOT"/></actions><inputBinding>'
                      '<actionBinding action="OP_MENU"><binding device="KB_MOUSE_DEFAULT" input="KEY_g KEY_lctrl"/>'
                      '</actionBinding></inputBinding></modDesc>',
    "FS25_PiTools": '<modDesc><actions><action name="PI_MARK" category="ONFOOT"/><action name="PI_DRIVE" category="VEHICLE"/>'
                    '</actions><inputBinding><actionBinding action="PI_MARK"><binding device="KB_MOUSE_DEFAULT" input="KEY_lalt KEY_k"/>'
                    '</actionBinding><actionBinding action="PI_DRIVE"><binding device="KB_MOUSE_DEFAULT" input="KEY_lshift KEY_x"/>'
                    '</actionBinding></inputBinding></modDesc>',
    "FS25_ZetaDrive": '<modDesc><actions><action name="ZD_X" category="ONFOOT"/></actions><inputBinding>'
                      '<actionBinding action="ZD_X"><binding device="KB_MOUSE_DEFAULT" input="KEY_lshift KEY_x"/>'
                      '</actionBinding><actionBinding action="ZD_X"><binding device="KB_MOUSE_DEFAULT" input="KEY_lalt KEY_k"/>'
                      '</actionBinding></inputBinding></modDesc>',
}
MODS_DIR = os.path.join(WORK, "mods").replace("\\", "/") + "/"
for _name, _xml in MOD_DESCS.items():
    os.makedirs(MODS_DIR + _name, exist_ok=True)
    with open(MODS_DIR + _name + "/modDesc.xml", "w", encoding="utf-8") as _f:
        _f.write(_xml)

TITLES = {"FS25_ZetaDrive": "Zeta Drive", "FS25_ZetaDrive_v2": "Zeta Drive", "ACM_EarlyBird": "Early Bird"}
# a mod whose environment the game doesn't keep under its name: ModMux learns it while the mod loads
UNREGISTERED = {"FS25_PiTools"}
MODMUX = "FS25_0_ModMux"


class Launch:
    """One start of the game: fresh Lua, the same modSettings folder."""

    def __init__(self, farms=1, modmux=MODMUX, before=None, after=None, titles=None, unregistered=None, mod_list=None,
                 game_extra=None, quiet=False):
        before = MODS_BEFORE if before is None else before
        after = MODS_AFTER if after is None else after
        titles = TITLES if titles is None else titles
        unregistered = UNREGISTERED if unregistered is None else unregistered
        self.engine = Engine()
        self.lua = lua51.LuaRuntime(unpack_returned_tuples=True)
        g = self.lua.globals()
        self.g = g
        g.PY = self.lua.table_from({name: getattr(self.engine, name) for name in PY_FUNCTIONS + ["getText", "hasText"]})
        g.PY_FUNCTIONS = self.lua.table_from(PY_FUNCTIONS)
        g.SAVEGAME = SAVEGAME
        g.QUIET_PRINT = quiet
        self.loader = self.lua.eval('''function(src, chunkname, env)
            local f, e = loadstring(src, chunkname)
            if not f then error(e) end
            if env ~= nil then setfenv(f, env) end
            return f()
        end''')
        self.run(UTILS, "@dataS/scripts/utils/Utils.lua")
        self.run(GAME, "@dataS/scripts/game.lua")
        if game_extra is not None:
            self.run(game_extra, "@dataS/scripts/extra.lua")
        # the game hides the debug library from mods
        self.lua.execute("debug = nil")
        if farms == 0:
            self.lua.execute("g_farmManager.farms = {}")
        names = sorted(list(before) + [modmux] + list(after), key=str.lower)
        mods = []
        for name in names:
            mods.append({"modName": name, "title": titles.get(name, name[5:]), "modDir": MODS_DIR + name + "/",
                         "version": "1.0.0.0", "author": "Tester"})
        if mod_list is not None:
            mods = mod_list(mods)
        g.MODS = self.lua.table_from([self.lua.table_from(m) for m in mods])
        # like the game: an environment per mod whose lookups fall through to the game's globals, and
        # g_currentModName / g_currentModDirectory (game globals) only while the mod's scripts load
        self.make_env = self.lua.eval('''function(name, register, dir)
            local env = setmetatable({}, {__index = _G})
            if register then rawset(_G, name, env) end
            g_modIsLoaded[name] = true
            g_currentModName = name
            g_currentModDirectory = dir or ("C:/mods/" .. name .. "/")
            return env
        end''')
        self.done_loading = self.lua.eval('''function() g_currentModName = nil g_currentModDirectory = nil end''')
        for name in names:
            # ModMux's own folder is the project, so it finds its config files like in the game
            env = self.make_env(name, name not in unregistered, PROJ.replace(os.sep, "/") + "/" if name == modmux else None)
            if name == modmux:
                for rel in SCRIPTS:
                    src = open(os.path.join(PROJ, rel), encoding="utf-8").read()
                    self.loader(src, f"@C:/mods/{modmux}/{rel}", env)
                self.env = env
            else:
                src = before.get(name, after.get(name))
                self.loader(src, f"@C:/mods/{name}/scripts/main.lua", env)
            self.done_loading()

    def run(self, src, chunkname):
        return self.loader(src, chunkname, None)

    def lua_in_env(self, src):
        """runs Lua inside ModMux's environment (to reach ModMux's tables)"""
        return self.loader(src, "@test", self.env)

    def load_mission(self):
        self.lua.execute('''
            for _, listener in ipairs(g_modEventListeners) do
                if listener.loadMap ~= nil then listener:loadMap("map") end
            end
            Mission00.loadMission00Finished({})
            -- ModMux does its work on its first update after the mission loaded
            for _, listener in ipairs(g_modEventListeners) do
                if listener.update ~= nil then listener:update(0) end
            end
        ''')

    def frames(self, count, dt=16):
        self.lua.execute(f'''
            for i = 1, {count} do
                for _, listener in ipairs(g_modEventListeners) do
                    if listener.update ~= nil then listener:update({dt}) end
                end
                for _, listener in ipairs(g_modEventListeners) do
                    if listener.draw ~= nil then listener:draw() end
                end
                for _, spec in ipairs(g_vehicleTypeManager.types.tractor.eventListeners.onUpdate) do
                    spec.onUpdate({{}}, {dt})
                end
            end''')

    def calls(self, code):
        self.lua.execute("CALLS = {}")
        self.lua.execute(code)
        calls = self.g.CALLS
        return [calls[i] for i in range(1, len(calls) + 1)]

    def conflict(self, cid):
        return self.env.ModMuxScan.conflictById[cid]

    def play(self, code, times):
        """runs game code a number of times, then lets ModMux read its probes"""
        self.lua.execute(f"for i = 1, {times} do {code} end")
        return self.env.ModMux.checkEvidence()


def lua_quote(text):
    return "[==[" + text + "]==]"


def lua_list(table):
    return [table[i] for i in range(1, len(table) + 1)] if table is not None else []


def boot_state():
    path = os.path.join(PROFILE, "modSettings", "FS25_ModMux", "boot.xml")
    return ET.parse(path).getroot().get("state") if os.path.exists(path) else None


def settings_path():
    return os.path.join(PROFILE, "modSettings", "FS25_ModMux", "settings.xml")



def reset_settings():
    """a fresh modSettings folder and no player key file: the next Launch starts like a first start"""
    shutil.rmtree(os.path.join(PROFILE, "modSettings"), ignore_errors=True)
    if os.path.exists(PROFILE + "inputBinding.xml"):
        os.remove(PROFILE + "inputBinding.xml")


def finish():
    """removes the work folder, prints the result and exits non-zero on any failure"""
    check(not MISSING_TEXTS, f"MOD-012 texts used but missing in l10n: {sorted(MISSING_TEXTS)}")
    if os.environ.get("MODMUX_KEEP") is None:
        shutil.rmtree(WORK, ignore_errors=True)
    else:
        print("kept", WORK)
    if FAILURES:
        print()
        print("%d FAILED" % len(FAILURES))
        sys.exit(1)
    print()
    print("ALL OK")


def in_mod(launch, mod, src):
    """runs Lua in a mod's environment (as that mod's own code)"""
    env = launch.env.ModMuxOrigin.modEnvs[mod]
    return launch.loader(src, "@C:/mods/" + mod + "/scripts/test.lua", env)


def fresh(**kwargs):
    """a first start: empty modSettings, quiet Lua prints"""
    reset_settings()
    kwargs.setdefault("quiet", True)
    return Launch(**kwargs)


def test(func):
    """runs one test function at once; a Lua or Python error in it is a failure"""
    try:
        func()
    except Exception as error:  # noqa: BLE001
        check(False, "%s raised %r" % (func.__name__, error))
    return func


def lua_dict(table):
    return dict(table.items()) if table is not None else {}


def leave(launch):
    """leaves the map (deleteMap of every listener): the boot marker says the start finished"""
    launch.lua.execute("for _, l in ipairs(g_modEventListeners) do if l.deleteMap then l:deleteMap() end end")


def same(launch, a, b):
    """whether two Lua values are the same object (lupa's Python wrappers can't tell)"""
    return bool(launch.lua.eval("function(a, b) return rawequal(a, b) end")(a, b))


def has(launch, items, value):
    """whether a Python list of Lua values holds this very Lua value"""
    return any(same(launch, item, value) for item in items)

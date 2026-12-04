"""Requirement tests of FS25_ModMux, part 3: performance, hints, errors, keys, live settings, the vehicle, the CONFLICTS
and OVERVIEW tabs and the page (docs/specs: performance.md, review.md, errors.md, keys.md, live.md, vehicle.md,
conflicts-tab.md, overview.md, page.md). Every check names the requirement it checks.

Usage: python tests/test_specs_tabs.py          (needs: pip install lupa)"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import *  # noqa: E402,F401,F403
from harness import finish, fresh, in_mod, test, lua_dict, leave, same  # noqa: E402

FOLDER = os.path.join(PROFILE, "modSettings", "FS25_ModMux")


def T(L, value):
    """a Python value as a Lua value (dicts and lists become tables, deeply)"""
    if isinstance(value, dict):
        return L.lua.table_from({k: T(L, v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return L.lua.table_from([T(L, v) for v in value])
    return value


def build(L, tab, **ui):
    ui.setdefault("view", 1)
    ui["tab"] = getattr(L.env.ModMuxTabs, tab)
    table = T(L, ui)
    return L.env.ModMuxTabs.build(table), table


def rows(model):
    return lua_list(model.rows)


def cells(row):
    return lua_list(row.cells)


def acts(model, row=None):
    out = [(a.id, a.slot, a.text) for a in lua_list(row.actions)] if row is not None else []
    return out + [(a.id, a.slot, a.text) for a in lua_list(model.globalActions)]


def action(model, row, ident):
    for a in (lua_list(row.actions) if row is not None else []) + lua_list(model.globalActions):
        if a.id == ident:
            return a
    return None


def row_by(model, ident):
    for r in rows(model):
        if r.id == ident:
            return r
    return None


def tx(key, *args):
    """a text with its values, like the game's string.format: values beyond the text's placeholders are left out"""
    args = list(args)
    while True:
        try:
            return TEXTS[key] % tuple(args) if args else TEXTS[key]
        except TypeError:
            if not args:
                raise
            args.pop()


# one start with every fake mod, the mission loaded
U = fresh()
U.load_mission()
E = U.env

# ---------------------------------------------------------------------------------------------------------------
# Performance
# ---------------------------------------------------------------------------------------------------------------

FERN = r'''
FernListener = {}
function FernListener:loadMap() end
function FernListener:update(dt) end
FernObj = {new = function() end}
function FernObj:loadMap() end
function FernObj:draw() end
FernPlain = {}
function FernPlain:update(dt) end
FernDirect = {}
function FernDirect:update(dt) end
table.insert(g_modEventListeners, FernDirect)
'''


@test
def perf_listeners():
    L = fresh(after=dict(MODS_AFTER, FS25_Fern=FERN))
    L.load_mission()
    byMod = L.env.ModMuxPerf.listenersByMod
    fern = {}
    env = L.lua.eval("FS25_Fern")
    for entry in lua_list(byMod["FS25_Fern"]):
        for name in ["FernListener", "FernObj", "FernPlain", "FernDirect"]:
            if same(L, entry.listener, env[name]):
                fern[name] = entry.parkable
    check(fern == {"FernListener": True, "FernObj": False, "FernDirect": True},
          "PERF-001 PERF-002 a mod's tables found, parkable only when registered or a listener without new: %s" % fern)
    omega = lua_list(byMod["FS25_OmegaPlus"])
    check(len(omega) == 1 and same(L, omega[0].listener, L.lua.eval("FS25_OmegaPlus").OmegaPlus) and omega[0].parkable,
          "PERF-001 a listener registered with addModEventListener")
    pi = lua_list(byMod["FS25_PiTools"])
    check(len(pi) == 1, "PERF-001 the listener of a mod with a learned environment")
    check(byMod["FS25_0_ModMux"] is None, "PERF-001 ModMux's own left out")
    stats = L.env.ModMuxPerf.stats
    check(stats["FS25_OmegaPlus"].functions == 2 and stats["FS25_OmegaPlus"].listeners == 1, "PERF-010 Omega: update and draw")
    check(stats["FS25_NovaPhysics"].functions == 2 and stats["FS25_NovaPhysics"].listeners == 1,
          "PERF-010 Nova: its listener's update and its specialization's onUpdate")
    check(stats["FS25_Fern"].functions == 3 and stats["FS25_Fern"].listeners == 3, "PERF-010 Fern's three listeners")
    parked = L.env.ModMuxPerf.park("FS25_Fern")
    check(parked == 2 and same(L, env.FernListener.update, L.env.ModMuxPerf.noop) and same(L, env.FernDirect.update, L.env.ModMuxPerf.noop)
          and not same(L, env.FernObj.draw, L.env.ModMuxPerf.noop), "PERF-002 PERF-020 only parkable listeners are parked (%s)" % parked)
    res = L.lua_in_env('''local t = {f = function(self, a, b) return a + b, "x" end}
        local first = ModMuxPerf.wrap(t, "f", "FS25_PiTools")
        local second = ModMuxPerf.wrap(t, "f", "FS25_PiTools")
        local a, b = t:f(2, 3)
        return first, second, a, b''')
    check(res == (True, False, 5, "x"), "PERF-010 a timer passes arguments and results, each function once: %s" % (res,))
    L = fresh()
    L.lua_in_env("ModMux.settings.options.perfProbes = false ModMux.saveSettings()")
    L = Launch(quiet=True)
    L.load_mission()
    check(not L.env.ModMuxPerf.installed, "PERF-010 timers off: none installed")


@test
def perf_numbers():
    L = fresh()
    L.load_mission()
    res = L.lua_in_env('''local G = ModMuxOrigin.G
        local now = 100
        G.getTimeSec = function() return now end
        ModMuxPerf.stats = {}
        local s = ModMuxPerf.getStats("FS25_PiTools")
        s.functions = 1
        ModMuxPerf.frameMs = 0
        ModMuxPerf.lastFrameAt = 100
        s.acc = 10
        now = 100.02
        ModMuxPerf.endFrame()
        local r1 = {s.last, s.ms, s.peak, s.acc, ModMuxPerf.frameMs}
        now = 102.02
        ModMuxPerf.endFrame()
        local r2 = {s.last, s.ms, s.peak, ModMuxPerf.frameMs}
        return r1, r2''')
    r1, r2 = [lua_list(x) for x in res]
    check(r1[0] == 10 and abs(r1[1] - 0.5) < 1e-9 and r1[2] == 10 and r1[3] == 0, "PERF-011 last, average 5 %%, peak: %s" % r1)
    check(abs(r1[4] - 1.0) < 1e-6, "PERF-011 the frame time moves 5 %% towards 20 ms: %s" % r1[4])
    check(r2[0] == 0 and abs(r2[1] - 0.475) < 1e-9 and abs(r2[2] - 9.95) < 1e-9, "PERF-011 the peak falls by 0.995: %s" % r2)
    check(abs(r2[3] - 1.0) < 1e-6, "PERF-011 a frame of 2000 ms doesn't count: %s" % r2[3])
    res = L.lua_in_env('''ModMuxPerf.stats = {}
        local function set(mod, ms, f) local s = ModMuxPerf.getStats(mod) s.ms, s.functions, s.peak, s.last = ms, f, ms, ms end
        set("FS25_ZetaDrive", 1, 1) set("FS25_BetaHud", 2, 1) set("FS25_AlphaWheels", 1, 1) set("FS25_NovaPhysics", 5, 0)
        ModMuxPerf.parked = {FS25_OmegaPlus = 2}
        local names = {}
        for _, e in ipairs(ModMuxPerf.list()) do table.insert(names, e.mod) end
        local total = ModMuxPerf.totalMs()
        ModMuxPerf.resetStats()
        local z = ModMuxPerf.stats.FS25_BetaHud
        return table.concat(names, ","), total, z.ms + z.peak + z.last + z.acc''')
    check(res[0] == "FS25_BetaHud,FS25_AlphaWheels,FS25_ZetaDrive,FS25_OmegaPlus",
          "PERF-012 timed mods by cost then name, parked mods too: %s" % res[0])
    check(res[1] == 9, "PERF-012 the total of the averages: %s" % res[1])
    check(res[2] == 0, "PERF-012 Reset numbers")


@test
def perf_parking():
    L = fresh()
    L.lua_in_env('ModMux.settings.hibernate.FS25_NovaPhysics = true ModMux.saveSettings()')
    L = Launch(quiet=True)
    L.load_mission()
    nova = L.lua.eval("FS25_NovaPhysics")
    check(same(L, nova.NovaPhysics.update, L.env.ModMuxPerf.noop), "PERF-020 its listener's update is empty")
    check(L.env.ModMuxPerf.parked["FS25_NovaPhysics"] == 1, "PERF-020 one function parked")
    check(not same(L, nova.NovaSpec.onUpdate, L.env.ModMuxPerf.noop) and L.env.ModMuxPerf.stats["FS25_NovaPhysics"].functions == 1,
          "PERF-020 its specialization keeps running (and is timed)")
    check(L.env.ModMuxPerf.canPark("FS25_NovaPhysics") and not L.env.ModMuxPerf.canPark("FS25_BetaHud"),
          "PERF-041 can park: a parkable listener")


@test
def hud_scan():
    L = fresh()
    L.lua_in_env("ModMux.settings.options.perfProbes = false ModMux.saveSettings()")
    L = Launch(quiet=True)
    L.load_mission()
    check(L.env.ModMux.startHudScan() is False, "PERF-030 no HUD scan without timers")
    L = fresh()
    L.load_mission()
    L.lua.execute("renderOverlay, renderText = nil, nil")
    check(L.env.ModMux.startHudScan() is False and L.env.ModMuxPerf.hud is None,
          "PERF-030 no HUD scan when the game has neither renderOverlay nor renderText")
    L = fresh()
    L.load_mission()
    L.lua.execute("ORIGINAL_TEXT = renderText")
    check(L.env.ModMux.startHudScan() is True, "PERF-033 a scan runs")
    leave(L)
    check(L.env.ModMuxPerf.hud is None and L.env.ModMuxReview.hudScanState == "done"
          and same(L, L.lua.eval("renderText"), L.g.ORIGINAL_TEXT), "PERF-033 leaving the map stops it and puts renderText back")
    L = fresh()
    L.lua.execute('''DRAWN = {}
        renderOverlay = function(...) table.insert(DRAWN, {...}) return "drawn" end''')
    L.load_mission()
    P = L.env.ModMuxPerf
    L.lua.execute("ORIGINAL_TEXT, ORIGINAL_OVERLAY = renderText, renderOverlay")
    check(L.env.ModMux.startHudScan() is True and L.env.ModMuxReview.hudScanState == "running", "PERF-030 REV-031 running")
    check(L.env.ModMux.startHudScan() is False, "PERF-030 not twice")
    res = L.lua_in_env('''local G = ModMuxOrigin.G
        ModMuxPerf.current = "FS25_PiTools"
        local back = G.renderOverlay(7, 0.1, 0.2, 0.3, 0.4, "more")
        G.renderOverlay(7, 0.1, 0.2, 0.3, 0.4)
        G.drawFilledRect(0.5, 0.5, 0, 0.1)
        G.drawFilledRect(0.5, 0.5, 0.95, 0.1)
        G.drawFilledRect(0.5, 0.5, 0.9, 0.9)
        for i = 1, 80 do G.drawFilledRect(i / 1000, 0.1, 0.01, 0.01) end
        ModMuxPerf.current = nil
        G.renderOverlay(7, 0.5, 0.5, 0.1, 0.1)
        local rects = ModMuxPerf.hud.rects
        local last = G.DRAWN[#G.DRAWN]
        return back, #G.DRAWN, last[6], #rects.FS25_PiTools, rects.FS25_OmegaPlus == nil''')
    check(res[0] == "drawn" and res[1] == 3 and res[2] is None, "PERF-030 everything passed on unchanged: %s" % (res,))
    check(res[3] == 64, "PERF-030 sizes 0 < w, h <= 0.9, each once, 64 per mod: %s" % res[3])
    check(res[4] is True, "PERF-030 only inside a mod's timed code")
    res = L.lua_in_env('''local G = ModMuxOrigin.G
        ModMuxPerf.hud.rects = {}
        ModMuxPerf.current = "FS25_BetaHud"
        G.setTextAlignment(RenderText.ALIGN_LEFT) G.renderText(0.5, 0.5, 0.02, "abcd")
        G.setTextAlignment(RenderText.ALIGN_CENTER) G.renderText(0.5, 0.6, 0.02, "abcd")
        G.setTextAlignment(RenderText.ALIGN_RIGHT) G.renderText(0.5, 0.7, 0.02, "abcd")
        ModMuxPerf.current = nil
        local out = {}
        for _, r in ipairs(ModMuxPerf.hud.rects.FS25_BetaHud) do table.insert(out, string.format("%.2f %.2f %.2f %.2f", r.x, r.y, r.w, r.h)) end
        return table.concat(out, ";")''')
    check(res == "0.50 0.50 0.04 0.02;0.48 0.60 0.04 0.02;0.46 0.70 0.04 0.02", "PERF-031 text rectangles: %s" % res)
    L.lua.execute("g_gui = {getIsGuiVisible = function() return true end}")
    left = P.hud.framesLeft
    L.frames(5)
    check(P.hud.framesLeft == left, "PERF-030 frames with a menu open don't count")
    L.lua.execute("g_gui = nil")
    wrapper = L.lua.eval("renderText")
    L.lua.execute("MINE = function() end drawFilledRect = MINE")  # someone replaces a wrapper meanwhile
    L.frames(300)
    check(P.hud is None and L.env.ModMuxReview.hudScanState == "done", "PERF-030 300 frames, then REVIEW gets it (REV-031 done)")
    check(not same(L, L.lua.eval("renderText"), wrapper) and same(L, L.lua.eval("renderText"), L.g.ORIGINAL_TEXT)
          and same(L, L.lua.eval("renderOverlay"), L.g.ORIGINAL_OVERLAY), "PERF-032 the game's functions are put back")
    check(same(L, L.lua.eval("drawFilledRect"), L.g.MINE), "PERF-032 a replaced wrapper is left alone")


@test
def perf_tab():
    L = fresh()
    L.lua_in_env('ModMux.settings.hibernate.FS25_OmegaPlus = true ModMux.saveSettings()')
    L = Launch(quiet=True)
    L.load_mission()
    L.lua_in_env('''for mod, s in pairs(ModMuxPerf.stats) do s.ms, s.peak = 0, 0 end
        ModMuxPerf.stats.FS25_BetaHud = {ms = 2.0, peak = 3, last = 0, acc = 0, functions = 1, listeners = 1}
        ModMuxPerf.stats.FS25_PiTools.ms = 0.6
        ModMuxPerf.stats.FS25_ZetaDrive_v2.ms = 0.4
        ModMux.settings.options.budgetFps = 50
        ModMux.settings.hibernate.FS25_PiTools = true
        ModMux.settings.hibernate.FS25_OmegaPlus = nil''')
    model, ui = build(L, "PERFORMANCE")
    rs = {r.id: r for r in rows(model)}
    beta, pi, z2, omega = rs["perf:FS25_BetaHud"], rs["perf:FS25_PiTools"], rs["perf:FS25_ZetaDrive_v2"], rs["perf:FS25_OmegaPlus"]
    check(cells(beta) == ["BetaHud", "2.00 ms", "10.0 %", ""] and beta.colors[3] == "bad", "PERF-040 %s" % cells(beta))
    check(cells(pi)[2] == "3.0 %" and pi.colors[3] == "warn" and cells(pi)[3] == "Parks next load", "PERF-040 %s" % cells(pi))
    check(cells(z2)[2] == "2.0 %" and z2.colors[3] is None, "PERF-040 below 3 %% no color: %s" % cells(z2))
    check(cells(omega)[3] == "Runs next load", "PERF-040 parked now, not next load")
    check(lua_list(model.rows)[0].id == "perf:FS25_BetaHud", "PERF-040 the most expensive first")
    check(tx("mm_perf_avg", 2.0, 3.0) in lua_list(beta.detail) and tx("mm_perf_share", 10.0, 50) in lua_list(beta.detail),
          "PERF-040 details")
    check(acts(model, pi)[0][:2] == ("park", 1) and acts(model, pi)[0][2] == "Unpark", "PERF-041 Unpark for a mod set to park")
    check(action(model, beta, "park") is None and tx("mm_perf_cantPark") in lua_list(beta.detail),
          "PERF-041 no Park without a parkable listener")
    action(model, rs["perf:FS25_ZetaDrive_v2"], "park").run()
    check(L.env.ModMux.settings.hibernate["FS25_ZetaDrive_v2"] is True, "PERF-041 Park sets parking for the next load")
    check([(a[0], a[1]) for a in acts(model)] == [("resetStats", 2), ("probes", 3)] and acts(model)[1][2] == "Timers off",
          "PERF-041 the tab's buttons")
    action(model, None, "probes").run()
    check(L.env.ModMux.settings.options.perfProbes is False, "PERF-041 Timers off for the next load")
    check(model.subHeader.startswith("Frame ") and "budget 50 fps = 20.0 ms" in model.subHeader, "PERF-042 %s" % model.subHeader)
    L = fresh()
    L.lua_in_env("ModMux.settings.options.perfProbes = false ModMux.saveSettings()")
    L = Launch(quiet=True)
    L.load_mission()
    model, ui = build(L, "PERFORMANCE")
    check(model.emptyText == tx("mm_empty_perfOff") and len(rows(model)) == 0, "PERF-042 timers off")


# ---------------------------------------------------------------------------------------------------------------
# Hints
# ---------------------------------------------------------------------------------------------------------------


@test
def review_duplicates():
    n = E.ModMuxReview.normalizeName
    for name in ["FS25_Mod.zip", "FS25_Mod (2)", "FS25_Mod_copy", "FS25_Mod - Copy", "FS25_Mod_update", "FS25_Mod_old",
                 "FS25_Mod-new", "FS25_Mod_backup", "FS25_Mod_v2", "FS25_Mod-1.2", "FS25_Mod_v1_2", "fs25_mod"]:
        check(n(name) == "fs25_mod", "REV-001 %s is fs25_mod (%s)" % (name, n(name)))
    check(n("FS25_Model") == "fs25_model", "REV-001 other names stay")
    tt = E.ModMuxReview.normalizeTitle
    check(tt("FS25 Super Tool v1.2") == "supertool" and tt("Super-Tool 2.0.1") == "supertool", "REV-001 titles: %s" % tt("FS25 Super Tool v1.2"))
    res = U.lua_in_env('''local saved = ModMuxOrigin.mods
        ModMuxOrigin.mods = {
            {name = "FS25_A", title = "Tool X"}, {name = "FS25_B", title = "FS25 Tool X v1.0", version = "2", author = "Me"},
            {name = "FS25_C", title = "C one", fileHash = "abc"}, {name = "FS25_D", title = "D two", fileHash = "abc"},
            {name = "FS25_E", title = "E", isDLC = true}, {name = "FS25_E_copy", title = "E2"},
            {name = ModMux.MOD_NAME, title = "Tool X"}}
        local findings = ModMuxReview.build({})
        ModMuxOrigin.mods = saved
        ModMuxReview.build(ModMuxScan.conflicts)
        local out = {}
        for _, f in ipairs(findings) do
            table.insert(out, f.id .. "=" .. table.concat(ModMuxTabs.evidenceLines(f), "/"))
        end
        return table.concat(out, ";")''')
    found = res.split(";")
    check(len(found) == 2, "REV-001 a title and a hash duplicate, no DLC, not ModMux: %s" % found)
    check("duplicate:FS25_A|FS25_B=FS25_A: Tool X, version ?, by ?/FS25_B: FS25 Tool X v1.0, version 2, by Me/Same title." in found,
          "REV-002 id and evidence: %s" % found)
    check("duplicate:FS25_C|FS25_D=FS25_C: C one, version ?, by ?/FS25_D: D two, version ?, by ?/Identical files (same hash)."
          in found, "REV-002 hash duplicate")
    check([f.id for f in lua_list(E.ModMuxReview.findings)].count("duplicate:FS25_ZetaDrive|FS25_ZetaDrive_v2") == 1,
          "REV-002 one finding for name and title duplicates of the same mods")


@test
def review_known_pairs():
    shipped = os.path.join(WORK, "shippedPairs.xml")
    with open(shipped, "w", encoding="utf-8") as f:
        f.write('<knownIncompatible><pair a="fs25_pitools" b="FS25_BETAHUD" reason="Both draw the speed"/>'
                '<pair a="FS25_PiTools" b="FS25_Missing"/><pair a="FS25_PiTools" b="FS25_PiTools"/></knownIncompatible>')
    player = os.path.join(WORK, "playerPairs.xml")
    with open(player, "w", encoding="utf-8") as f:
        f.write('<knownIncompatible><pair a="FS25_ZetaDrive" b="FS25_AlphaWheels"/><pair a="" b="FS25_AlphaWheels"/>'
                '</knownIncompatible>')
    L = fresh()
    L.load_mission()
    res = L.lua_in_env('''ModMuxReview.loadKnownPairs({%r, %r, "nowhere.xml"})
        local out = {}
        for _, f in ipairs(ModMuxReview.build(ModMuxScan.conflicts)) do
            if f.kind == "incompatible" then
                table.insert(out, f.id .. "=" .. table.concat(ModMuxTabs.evidenceLines(f), "/") .. "=" .. f.severity)
            end
        end
        return table.concat(out, ";"), #ModMuxReview.knownPairs''' % (shipped.replace("\\", "/"), player.replace("\\", "/")))
    found = res[0].split(";")
    check(res[1] == 4, "REV-010 pairs from both files (empty names skipped): %s" % res[1])
    check(found == ["incompatible:FS25_BetaHud|FS25_PiTools=%s/Both draw the speed=3" % tx("mm_ev_knownPair"),
                    "incompatible:FS25_AlphaWheels|FS25_ZetaDrive=%s=3" % tx("mm_ev_knownPair")],
          "REV-010 active pairs only, names in order, reason as evidence: %s" % found)
    model = L.lua_in_env('''ModMuxReview.knownPairs = {}
        ModMuxReview.loadKnownPairs({ModMux.MOD_DIR .. "config/knownIncompatible.xml", ModMux.settingsDir .. "knownIncompatible.xml"})
        return #ModMuxReview.knownPairs''')
    check(model == 0, "REV-010 the shipped list is empty")


@test
def review_hard():
    res = U.lua_in_env('''local A, B, C, D = "FS25_AlphaWheels", "FS25_BetaHud", "FS25_PiTools", "FS25_ZetaDrive"
        local conflicts = {}
        for i = 1, 10 do
            table.insert(conflicts, {id = "F.f" .. i, kind = "lost", slot = {mods = {B, D}},
                lost = {{mod = A, replacer = B}, {mod = C}}})
        end
        table.insert(conflicts, {id = "G.g", kind = "shared", slot = {mods = {A}}, lost = {{mod = D, replacer = A}}})
        local out = {}
        for _, f in ipairs(ModMuxReview.build(conflicts)) do
            if f.kind == "hard" then
                table.insert(out, f.id .. "=" .. #f.functions .. "=" .. table.concat(ModMuxTabs.evidenceLines(f), "/")
                    .. "=" .. f.severity .. tostring(f.flat))
            end
        end
        ModMuxReview.build(ModMuxScan.conflicts)
        return table.concat(out, ";")''')
    found = res.split(";")
    ids = [x.split("=")[0] for x in found]
    check(ids == ["hard:FS25_AlphaWheels>FS25_BetaHud", "hard:FS25_PiTools>FS25_BetaHud", "hard:FS25_PiTools>FS25_ZetaDrive"],
          "REV-020 the replacer, else every other mod in the chain; only lost conflicts: %s" % ids)
    lines = found[0].split("=")[2].split("/")
    check(found[0].split("=")[1] == "10" and lines[0] == tx("mm_ev_hardCount", 10) and len(lines) == 10
          and lines[-1] == tx("mm_ev_more", 2) and lines[1] == "  F.f1", "REV-020 at most 8 functions shown: %s" % lines)
    check(found[0].endswith("=3true"), "REV-041 flat, severity 3")


@test
def review_hud():
    res = U.lua_in_env('''local saved = ModMuxReview.hudFindings
        ModMuxReview.onHudScan({
            FS25_PiTools = {{x = 0.80, y = 0.80, w = 0.10, h = 0.10}},
            FS25_BetaHud = {{x = 0.88, y = 0.87, w = 0.10, h = 0.10}},
            FS25_ZetaDrive = {{x = 0.89, y = 0.89, w = 0.005, h = 0.005}},
            FS25_AlphaWheels = {{x = 0.40, y = 0.40, w = 0.2, h = 0.2}},
            FS25_NovaPhysics = {{x = 0.45, y = 0.05, w = 0.1, h = 0.4}},
            FS25_OmegaPlus = {{x = 0.0, y = 0.0, w = 0.1, h = 0.1}, {x = 0.05, y = 0.05, w = 0.1, h = 0.1}}})
        local out = {}
        for _, f in ipairs(ModMuxReview.hudFindings) do
            table.insert(out, f.id .. "=" .. table.concat(ModMuxTabs.evidenceLines(f), "/"))
        end
        return table.concat(out, ";"), ModMuxReview.hudScanState''')
    found = res[0].split(";")
    expected = ["hud:FS25_AlphaWheels|FS25_NovaPhysics=" + tx("mm_ev_hudWhere", "middle", "center") + "/" + tx("mm_ev_hudArea", "0.5"),
                "hud:FS25_BetaHud|FS25_PiTools=" + tx("mm_ev_hudWhere", "top", "right") + "/" + tx("mm_ev_hudArea", "0.1")]
    check(found == expected, "REV-030 overlaps of 0.0004 and more, where and how much: %s" % found)
    check(res[1] == "done", "REV-031 done")
    pos = U.lua_in_env('''ModMuxReview.onHudScan({FS25_PiTools = {{x = 0.0, y = 0.0, w = 0.1, h = 0.1}},
        FS25_BetaHud = {{x = 0.05, y = 0.05, w = 0.1, h = 0.1}}})
        return ModMuxTabs.evidenceLines(ModMuxReview.hudFindings[1])[1]''')
    check(pos == tx("mm_ev_hudWhere", "bottom", "left"), "REV-030 bottom left: %s" % pos)
    model, ui = build(U, "REVIEW")
    check(model.subHeader == tx("mm_sub_review_done"), "REV-031 shown above the list")
    L = fresh()
    check(L.env.ModMuxReview.hudScanState == "never", "REV-031 not run yet at start")
    model, ui = build(L, "REVIEW")
    check(model.subHeader == tx("mm_sub_review_never"), "REV-031 not run yet, above the list")


@test
def review_list():
    L = fresh()
    pairs_file = os.path.join(FOLDER, "knownIncompatible.xml")
    os.makedirs(FOLDER, exist_ok=True)
    with open(pairs_file, "w", encoding="utf-8") as f:
        f.write('<knownIncompatible><pair a="FS25_PiTools" b="FS25_BetaHud"/></knownIncompatible>')
    L = Launch(quiet=True)
    L.load_mission()
    os.remove(pairs_file)
    L.lua.execute("for i = 1, 20 do Vehicle.draw({}) end")
    L.env.ModMux.checkEvidence()
    L.lua_in_env('''ModMuxReview.onHudScan({FS25_PiTools = {{x = 0.8, y = 0.8, w = 0.1, h = 0.1}},
        FS25_OmegaPlus = {{x = 0.8, y = 0.8, w = 0.1, h = 0.1}}})''')
    kinds = [f.kind for f in lua_list(L.env.ModMuxReview.list(L.env.ModMux.settings.dismissed, False))]
    check(kinds == ["incompatible", "hard", "duplicate", "hud"], "REV-040 the order: %s" % kinds)
    flat = L.env.ModMuxReview.flatCount(L.env.ModMux.settings.dismissed)
    check(flat == 2, "REV-041 incompatible and switched off are flat: %s" % flat)
    model, ui = build(L, "REVIEW")
    rs = rows(model)
    check([cells(r)[0] for r in rs] == ["Known incompatible: PiTools and BetaHud", "OmegaPlus switches off changes of NovaPhysics",
                                       "Possible duplicate: FS25_ZetaDrive, FS25_ZetaDrive_v2", "HUD overlap: OmegaPlus and PiTools"],
          "REV-050 the titles: %s" % [cells(r)[0] for r in rs])
    check(cells(rs[0])[1:] == ["Incompatible", "PiTools, BetaHud", ""] and rs[0].colors[2] == "bad" and rs[2].colors[2] == "warn",
          "REV-050 kind, mods, status, colors: %s" % cells(rs[0]))
    check(lua_list(rs[0].detail)[-1] == tx("mm_rev_help_incompatible"), "REV-050 what to do")
    check([(a[0], a[1]) for a in acts(model, rs[0])] == [("dismiss", 1), ("showDismissed", 2), ("hudScan", 3)],
          "REV-051 buttons: %s" % acts(model, rs[0]))
    action(model, rs[0], "dismiss").run()
    check(L.env.ModMux.settings.dismissed["incompatible:FS25_BetaHud|FS25_PiTools"] is True, "REV-051 dismissed by id")
    check(L.env.ModMuxReview.flatCount(L.env.ModMux.settings.dismissed) == 1, "REV-041 a dismissed one doesn't count")
    model, ui = build(L, "REVIEW")
    check(len(rows(model)) == 3, "REV-040 dismissed ones hidden")
    action(model, rows(model)[0], "showDismissed").run()
    model = L.env.ModMuxTabs.build(ui)
    r = rows(model)[0]
    check(len(rows(model)) == 4 and cells(r)[3] == "Dismissed" and r.colors[1] == "dim" and r.colors[2] == "dim",
          "REV-050 REV-051 shown when asked, dimmed")
    check(action(model, r, "dismiss").text == "Restore", "REV-051 Restore")
    action(model, r, "dismiss").run()
    check(L.env.ModMux.settings.dismissed["incompatible:FS25_BetaHud|FS25_PiTools"] is None, "REV-051 restored")
    req = action(model, r, "hudScan").run()
    check(req.info == tx("mm_info_hudScan") and L.env.ModMuxReview.hudScanState == "running", "REV-051 Scan HUD")
    model = L.env.ModMuxTabs.build(ui)
    check(action(model, rows(model)[0], "hudScan") is None, "REV-051 not while a scan runs")


# ---------------------------------------------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------------------------------------------

ERR = fresh(game_extra="""for _, name in ipairs({"fatal", "devError", "xmlError", "xmlDevError", "devWarning", "xmlWarning",
    "xmlDevWarning"}) do
    Logging[name] = function(...) table.insert(LOGS, name) end
end""")
ERR.load_mission()
EE = ERR.env.ModMuxErrors


def entries():
    return lua_list(EE.entries)


@test
def errors_watch():
    EE.clear()
    ERR.lua.execute('''getXMLFilename = function(id) return "C:/mods/FS25_PiTools/xml" .. id .. ".xml" end
        LOGS = {}
        Logging.error("e %s", "one")
        Logging.warning("w %s", "two")
        print("  ERROR: printed %d", 5)
        print("   Warning: printed")
        print("nothing to see")
        print(42)''')
    got = [(e.level, e.how, e.text) for e in entries()]
    check(got == [("error", "error", "e one"), ("warning", "warning", "w two"), ("error", "print", "ERROR: printed 5"),
                  ("warning", "print", "Warning: printed")], "ERR-001 log functions and print lines: %s" % got)
    check(lua_list(ERR.g.LOGS) == ["error: e one", "warning: w two"], "ERR-001 the game's functions still run")
    levels = {}
    for name in ["error", "fatal", "devError", "xmlError", "xmlDevError", "warning", "devWarning", "xmlWarning", "xmlDevWarning"]:
        check(EE.LOGGING[name] is not None, "ERR-001 %s watched" % name)
        levels[name] = EE.LOGGING[name]
    check(levels == {"error": "error", "fatal": "error", "devError": "error", "xmlError": "error", "xmlDevError": "error",
                     "warning": "warning", "devWarning": "warning", "xmlWarning": "warning", "xmlDevWarning": "warning"},
          "ERR-001 levels")
    check(EE.LOGGING["info"] is None, "ERR-001 info isn't watched")
    EE.clear()
    ERR.lua.execute('''LOGS = {}
        for _, name in ipairs({"error", "fatal", "devError", "xmlError", "xmlDevError", "warning", "devWarning", "xmlWarning",
            "xmlDevWarning", "info"}) do Logging[name]("via " .. name) end''')
    got = {e.text[4:]: e.level for e in entries()}
    check(got == levels, "ERR-001 each function's level: %s" % got)
    check(len(lua_list(ERR.g.LOGS)) == 10, "ERR-001 every one of them still runs")


@test
def errors_format():
    f = EE.looseFormat
    t = ERR.lua.eval("{}")
    check(f("a %s b %d c %.1f d %g %% %i", "x", 3.7, 2.5, 1.0 / 3, -1.5) == "a x b 3 c 2.5 d 0.333 % -2", "ERR-002 %s"
          % f("a %s b %d c %.1f d %g %% %i", "x", 3.7, 2.5, 1.0 / 3, -1.5))
    check(f("%f and %e", 2.0, 100.25) == "2 and 100.25", "ERR-002 trailing zeros cut: %s" % f("%f and %e", 2.0, 100.25))
    check(f("t %s %s %s", t, None) == "t <table> nil nil", "ERR-002 tables and missing values: %s" % f("t %s %s %s", t, None))
    check(f("plain %d") == "plain %d", "ERR-002 no values: the text as it is")
    check(f(ERR.lua.eval("{}")) == "<table>", "ERR-002 a table as the text")
    EE.clear()
    ERR.lua.execute('''Logging.xmlWarning({filename = "C:/mods/FS25_BetaHud/vehicle.xml"}, "bad value %s", "x")
        Logging.xmlError(4, "missing %s", "node")
        Logging.xmlError("text first %s", "y")''')
    got = [(e.mod, e.text) for e in entries()]
    check(got == [("FS25_BetaHud", "bad value x (C:/mods/FS25_BetaHud/vehicle.xml)"),
                  ("FS25_PiTools", "missing node (C:/mods/FS25_PiTools/xml4.xml)"), ("game", "text first y")],
          "ERR-003 the file is appended and tells the mod: %s" % got)


@test
def errors_owner():
    EE.clear()
    m = EE.modFromText
    check(m("problem in fs25_pitools/x.lua") == "FS25_PiTools", "ERR-004 a mod name in the text, case ignored")
    check(m("C:\\mods\\FS25_PiTools\\x.lua") == "FS25_PiTools", "ERR-004 backslashes as slashes")
    check(m("FS25_PiToolsX broke") is None, "ERR-004 only whole words")
    check(m("FS25_ZetaDrive_v2 and FS25_ZetaDrive") == "FS25_ZetaDrive_v2", "ERR-004 the longest name wins")
    ERR.lua.execute('g_currentModName = "FS25_AlphaWheels" Logging.warning("while loading") g_currentModName = nil')
    ERR.lua.execute('Logging.warning("nobody")')
    ERR.lua.execute('Logging.warning("[ModMux] FS25_0_ModMux says hi")')
    ERR.lua_in_env('ModMuxErrors.busy = true Logging.warning("while recording") ModMuxErrors.busy = false')
    got = [(e.mod, e.text) for e in entries()]
    check(got == [("FS25_AlphaWheels", "while loading"), ("game", "nobody")],
          "ERR-004 the loading mod, else the game; ModMux's own and while recording not: %s" % got)


@test
def errors_limits():
    EE.clear()
    ERR.lua.execute('''for i = 1, 3 do Logging.warning("  same text  ") end
        Logging.error("same text")
        Logging.warning(string.rep("x", 450))''')
    got = [(e.level, e.text, e.count) for e in entries()]
    check(got[0] == ("warning", "same text", 3) and got[1] == ("error", "same text", 1), "ERR-005 counted up, trimmed: %s" % got[:2])
    check(got[2][1] == "x" * 400 + "...", "ERR-005 cut to 400 characters")
    check(all(e.duringLoad is False for e in entries()), "ERR-005 after the mission: not while loading")
    first = [e for e in lua_list(U.env.ModMuxErrors.entries) if e.mod == "FS25_ZetaDrive_v2"]
    check(first and all(e.duringLoad is True for e in first), "ERR-005 messages while loading are marked")
    EE.clear()
    ERR.lua.execute('''for i = 1, 120 do Logging.warning("FS25_PiTools message %d", i) end''')
    check(len(entries()) == 100, "ERR-005 100 per mod")
    ERR.lua_in_env('''for i = 1, 150 do ModMuxErrors.add("warning", "m" .. i, "warning", "FS25_BetaHud") end''')
    check(len(entries()) == 200, "ERR-005 100 per mod for Beta too (%d)" % len(entries()))
    ERR.lua_in_env('''for round = 1, 25 do
            ModMuxErrors.perMod = {}
            for i = 1, 100 do ModMuxErrors.add("warning", "n" .. round .. "." .. i, "warning", "FS25_AlphaWheels") end
        end''')
    check(len(entries()) == 2000, "ERR-005 2000 in all (%d)" % len(entries()))


@test
def errors_stop():
    L = fresh()
    L.load_mission()
    res = L.lua_in_env('''ModMuxErrors.clear()
        local spec = {onUpdate = setfenv(function() error("broken") end, ModMuxOrigin.modEnvs["FS25_NovaPhysics"])}
        ModMuxPerf.wrap(spec, "onUpdate", "FS25_NovaPhysics", "NovaSpec.onUpdate")
        local ok = pcall(spec.onUpdate, spec)
        ModMuxPerf.endFrame()
        ModMuxPerf.endFrame()
        local e = ModMuxErrors.entries[1]
        return ok, #ModMuxErrors.entries, e.mod, e.level, e.how, e.text''')
    check(res == (False, 1, "FS25_NovaPhysics", "error", "stop", TEXTS["mm_err_stopped"] % "NovaSpec.onUpdate"),
          "ERR-010 a per-frame function that didn't return: %s" % (res,))


@test
def errors_list():
    EE.clear()
    ERR.lua_in_env('''local function add(mod, level, text, n)
            for i = 1, n do ModMuxErrors.add(level, text, level, mod) end
        end
        add("FS25_ZetaDrive", "warning", "z warn", 1)
        add("FS25_AlphaWheels", "warning", "a warn", 5)
        add("FS25_AlphaWheels", "error", "a err", 1)
        add("FS25_AlphaWheels", "error", "a err2", 2)
        add("game", "error", "g err", 1)
        add("FS25_BetaHud", "error", "b err", 9)''')
    L = lambda by, hide: [e.text for e in lua_list(EE.list(by, hide))]
    check(L(False, False) == ["a err2", "a err", "a warn", "b err", "z warn", "g err"],
          "ERR-020 by title, errors first, most frequent first, the game last: %s" % L(False, False))
    check(L(True, False) == ["b err", "a err2", "a err", "g err", "a warn", "z warn"], "ERR-020 by count: %s" % L(True, False))
    check("g err" not in L(False, True), "ERR-020 only mods")
    check(EE.counts() == (4, 2, 3), "ERR-020 counts: %s" % (EE.counts(),))
    model, ui = build(ERR, "ERRORS")
    rs = rows(model)
    check([cells(r)[0] for r in rs] == ["AlphaWheels", "BetaHud", "Zeta Drive", "Game / not attributed"],
          "ERR-030 one row per mod: %s" % [cells(r)[0] for r in rs])
    check(cells(rs[0]) == ["AlphaWheels", "2 error(s), 1 warning(s)", "", "Errors"] and rs[0].colors[4] == "bad",
          "ERR-030 %s" % cells(rs[0]))
    check(cells(rs[2])[3] == "Warnings" and rs[2].colors[4] == "warn", "ERR-030 warnings only")
    detail = lua_list(rs[0].detail)
    check(detail[:3] == ["Error x2: a err2", "Error x1: a err", "Warning x5: a warn"] and detail[-1] == tx("mm_err_helpError"),
          "ERR-030 details: %s" % detail)
    check(tx("mm_err_unattributed") in lua_list(rs[3].detail), "ERR-030 the game's row")
    by_count, _ = build(ERR, "ERRORS", errorsByCount=True)
    order = [cells(r)[0] for r in rows(by_count)]
    check(order == ["AlphaWheels", "BetaHud", "Game / not attributed", "Zeta Drive"],
          "ERR-030 sorted by count: most error entries first, then most messages: %s" % order)
    check(model.subHeader.startswith("4 error(s), 2 warning(s) from 3 mod(s)  |"), "ERR-033 %s" % model.subHeader)
    check([(a[0], a[1], a[2]) for a in acts(model)] == [("allMessages", 1, "All messages"), ("sort", 2, "Sort: most frequent"),
                                                        ("hideGame", 3, "Only mods"), ("clear", 4, "Clear list")],
          "ERR-032 buttons: %s" % acts(model))
    action(model, None, "allMessages").run()
    model = ERR.env.ModMuxTabs.build(ui)
    rs = rows(model)
    first = rs[0]
    check(len(rs) == 6 and cells(first) == ["AlphaWheels", "a err2", "Error", "2x"] and first.colors[3] == "bad",
          "ERR-031 one row per entry: %s" % cells(first))
    beta = [r for r in rs if cells(r)[1] == "b err"][0]
    check(beta.colors[4] is None, "ERR-031 9x: no color")
    ERR.lua_in_env('ModMuxErrors.add("error", "b err", "error", "FS25_BetaHud")')
    model = ERR.env.ModMuxTabs.build(ui)
    beta = [r for r in rows(model) if cells(r)[1] == "b err"][0]
    check(cells(beta)[3] == "10x" and beta.colors[4] == "warn", "ERR-031 yellow from 10")
    detail = lua_list(beta.detail)
    check(detail[0] == "b err" and detail[2] == tx("mm_err_how_log") and detail[3] == tx("mm_err_count", 10, tx("mm_err_whenPlay")),
          "ERR-031 details: %s" % detail)
    check(acts(model)[0][2] == "Per mod", "ERR-032 Per mod")
    action(model, None, "sort").run()
    action(model, None, "hideGame").run()
    model = ERR.env.ModMuxTabs.build(ui)
    check(not any(cells(r)[0] == "Game / not attributed" for r in rows(model)) and acts(model)[2][2] == "Show game messages",
          "ERR-032 only mods")
    req = action(model, None, "clear").run()
    check(req.confirm == tx("mm_confirm_errClear") and len(entries()) == 6, "ERR-032 clearing asks first")
    req.onYes()
    check(len(entries()) == 0, "ERR-020 ERR-032 Clear list empties it")
    model = ERR.env.ModMuxTabs.build(ui)
    check(model.emptyText == tx("mm_empty_errors"), "ERR-033 nothing listed")
    ERR.env.ModMuxErrors.installed = False
    model = ERR.env.ModMuxTabs.build(ui)
    check(model.emptyText == tx("mm_empty_errorsOff"), "ERR-033 not watching")
    ERR.env.ModMuxErrors.installed = True


# ---------------------------------------------------------------------------------------------------------------
# Keys
# ---------------------------------------------------------------------------------------------------------------

K = E.ModMuxKeys


@test
def keys_text():
    split = lambda s: lua_list(K.splitKeys(s))
    check(split("KEY_g KEY_lalt KEY_lctrl KEY_lshift") == ["KEY_lctrl", "KEY_lshift", "KEY_lalt", "KEY_g"], "KEYS-003 modifiers first")
    check(split("KEY_b KEY_a") == ["KEY_a", "KEY_b"], "KEYS-003 then by name")
    text = lambda s: K.keyText(K.splitKeys(s))
    check(text("KEY_g KEY_lctrl") == "Left Ctrl + G", "KEYS-012 %s" % text("KEY_g KEY_lctrl"))
    check(text("KEY_KP_5") == "Num 5" and text("BUTTON_3") == "Button 3" and text("MOUSE_BUTTON_X1") == "Mouse X1",
          "KEYS-012 prefixes")
    check(text("KEY_space KEY_rshift") == "Right Shift + Space" and text("KEY_f5") == "f5" and text("MOUSE_BUTTON_WHEEL_UP") == "Wheel up",
          "KEYS-012 named keys: %s" % text("KEY_space KEY_rshift"))
    ov = K.overlap
    check(ov("VEHICLE", "ONFOOT VEHICLE") and not ov("VEHICLE", "ONFOOT"), "KEYS-010 a shared word")
    check(ov("SYSTEM", "ONFOOT") and ov("ONFOOT", "SYSTEM") and ov(None, "ONFOOT") and ov("VEHICLE", None) and ov("", "VEHICLE") and ov("vehicle", "VEHICLE"),
          "KEYS-010 SYSTEM, no category, case")


@test
def keys_analyze():
    L = U
    res = L.lua_in_env('''
        local mods = {A_X = {mod = "FS25_A", category = "VEHICLE"}, B_X = {mod = "FS25_B", category = "VEHICLE"},
            C_X = {mod = "FS25_C", category = "ONFOOT"}, A_Y = {mod = "FS25_A", category = "VEHICLE"},
            D_Z = {mod = "FS25_D"}, E_Q = {mod = "FS25_E", category = "MENU"}}
        local game = {GAME_V = "VEHICLE", GAME_S = "SYSTEM", GAME_F = "ONFOOT"}
        local defaults = {A_X = {{device = "KB_MOUSE_DEFAULT", input = "KEY_lctrl KEY_g"}},
            B_X = {{device = "KB_MOUSE_DEFAULT", input = "KEY_g KEY_lctrl"}, {device = "KB_MOUSE_DEFAULT", input = "KEY_lctrl KEY_g"}},
            C_X = {{device = "KB_MOUSE_DEFAULT", input = "KEY_lctrl KEY_g"}},
            A_Y = {{device = "KB_MOUSE_DEFAULT", input = "KEY_h"}},
            D_Z = {{device = "0_XINPUT_GAMEPAD", input = "BUTTON_1"}},
            E_Q = {{device = "KB_MOUSE_DEFAULT", input = "KEY_j"}}}
        local user = {GAME_V = {{device = "KB_MOUSE_DEFAULT", input = "KEY_h"}},
            GAME_S = {{device = "0_XINPUT_GAMEPAD", input = "BUTTON_1"}},
            GAME_F = {{device = "KB_MOUSE_DEFAULT", input = "KEY_j"}},
            C_X = {}}
        local out = {}
        for _, c in ipairs(ModMuxKeys.analyze(user, mods, defaults, game)) do
            local names = {}
            for _, a in ipairs(c.actions) do table.insert(names, a.name) end
            table.insert(out, c.id .. "=" .. c.kind .. "=" .. c.severity .. "=" .. table.concat(names, ",") .. "=" ..
                table.concat(c.mods, ",") .. "=" .. c.keyText .. "=" .. tostring(c.free))
        end
        return table.concat(out, ";")''')
    got = res.split(";")
    check(got == ["keys:KB_MOUSE_DEFAULT|KEY_lctrl KEY_g=mods=2=A_X,B_X=FS25_A,FS25_B=Left Ctrl + G=G",
                  "keys:KB_MOUSE_DEFAULT|KEY_h=game=1=A_Y,GAME_V=FS25_A=H=Left Alt + H",
                  "keys:0_XINPUT_GAMEPAD|BUTTON_1=game=1=D_Z,GAME_S=FS25_D=Button 1=nil"],
          "KEYS-002 KEYS-010 KEYS-011 KEYS-013 KEYS-014 the clashes: %s" % got)
    free = L.lua_in_env('''
        local mods = {A = {mod = "FS25_A", category = "VEHICLE"}, B = {mod = "FS25_B", category = "VEHICLE"},
            C = {mod = "FS25_C", category = "ONFOOT"}}
        local function b(input) return {{device = "KB_MOUSE_DEFAULT", input = input}} end
        local list = ModMuxKeys.analyze({}, mods, {A = b("KEY_k"), B = b("KEY_k"), C = b("KEY_lalt KEY_k")}, {})
        local list2 = ModMuxKeys.analyze({}, mods, {A = b("KEY_k KEY_l"), B = b("KEY_k KEY_l")}, {})
        return list[1].free, tostring(list2[1].free)''')
    check(free == ("Left Shift + K", "nil"), "KEYS-013 the first free combination; none for two keys: %s" % (free,))


@test
def keys_reading():
    mods_dir = os.path.join(WORK, "keymods")
    for name, xml in {"FS25_K1": '<modDesc><actions><action name="K1_A" categoy="ONFOOT"/><action name="SHARED"/></actions>'
                                  '<inputBinding><actionBinding action="K1_A"><binding device="KB_MOUSE_DEFAULT" input="KEY_k"/>'
                                  '<binding device="KB_MOUSE_DEFAULT" input=""/></actionBinding></inputBinding></modDesc>',
                      "FS25_K2": '<modDesc><actions><action name="SHARED" category="VEHICLE"/></actions></modDesc>'}.items():
        os.makedirs(os.path.join(mods_dir, name), exist_ok=True)
        with open(os.path.join(mods_dir, name, "modDesc.xml"), "w", encoding="utf-8") as f:
            f.write(xml)
    res = U.lua_in_env('''local dir = %r
        local actions, defaults = ModMuxKeys.readModActions({{name = "FS25_K1", dir = dir .. "FS25_K1"},
            {name = "FS25_K2", dir = dir .. "FS25_K2/"}, {name = ModMux.MOD_NAME, dir = ModMux.MOD_DIR}, {name = "FS25_none"}})
        return actions.K1_A.mod, actions.K1_A.category, actions.SHARED.mod, tostring(actions.SHARED.category), #defaults.K1_A,
            defaults.K1_A[1].input''' % (mods_dir.replace("\\", "/") + "/"))
    check(res == ("FS25_K1", "ONFOOT", "FS25_K1", "nil", 1, "KEY_k"),
          "KEYS-001 actions, the misspelled category, the first mod owns, empty inputs skipped: %s" % (res,))
    count = U.lua_in_env('return ModMuxKeys.loadGameActions(ModMux.MOD_DIR .. "config/gameActions.xml"), ModMuxKeys.gameCategories.SWITCH_SEAT')
    check(count == (254, "VEHICLE"), "KEYS-001 the game's actions: %s" % (count,))
    with open(PROFILE + "inputBinding.xml", "w", encoding="utf-8") as f:
        f.write('<inputBinding><actionBinding action="A"><binding device="D" input="KEY_x"/><binding device="D" input=""/>'
                '</actionBinding><actionBinding action="B"/></inputBinding>')
    res = U.lua_in_env('''local b = ModMuxKeys.readUserBindings(getUserProfileAppPath() .. "inputBinding.xml")
        return #b.A, b.A[1].input, #b.B, ModMuxKeys.readUserBindings("nowhere.xml") == nil''')
    os.remove(PROFILE + "inputBinding.xml")
    check(res == (1, "KEY_x", 0, True), "KEYS-001 KEYS-002 the player's file, an action without keys: %s" % (res,))
    stats = E.ModMuxKeys.stats
    check(stats.fromFile is False, "KEYS-001 no inputBinding.xml in the first start")


@test
def keys_tab():
    L = fresh()
    with open(PROFILE + "inputBinding.xml", "w", encoding="utf-8") as f:
        f.write('<inputBinding><actionBinding action="SWITCH_SEAT"><binding device="KB_MOUSE_DEFAULT" input="KEY_lctrl KEY_g"/>'
                '</actionBinding><actionBinding action="AXIS_RUN"><binding device="KB_MOUSE_DEFAULT" input="KEY_lalt KEY_k"/>'
                '</actionBinding><actionBinding action="MENU_X"><binding device="0_XINPUT" input="BUTTON_9"/></actionBinding>'
                '<actionBinding action="PI_DRIVE"><binding device="0_XINPUT" input="BUTTON_9"/></actionBinding></inputBinding>')
    L.lua.execute('''g_i18n.hasText = function(self, key, mod) return key == "input_AW_TOGGLE" end
        local getText = g_i18n.getText
        g_i18n.getText = function(self, key, mod) if key == "input_AW_TOGGLE" then return "Toggle wheels" end return getText(self, key, mod) end''')
    L.load_mission()
    os.remove(PROFILE + "inputBinding.xml")
    model, ui = build(L, "KEYS")
    rs = rows(model)
    check([r.id for r in rs] == ["keys:KB_MOUSE_DEFAULT|KEY_lalt KEY_k", "keys:KB_MOUSE_DEFAULT|KEY_lctrl KEY_g"],
          "KEYS-020 KEYS-014 only clashes between mods, by key text: %s" % [r.id for r in rs])
    first = rs[1]
    check(cells(first) == ["Left Ctrl + G", "AlphaWheels, OmegaPlus + Game", "in a vehicle, on foot", "Mods"]
          and first.colors[4] == "warn", "KEYS-021 KEYS-022 KEYS-024 cells: %s" % cells(first))
    check(cells(rs[0])[2] == "on foot", "KEYS-024 a repeated situation adds nothing: %s" % cells(rs[0])[2])
    detail = lua_list(first.detail)
    check(detail[0] == tx("mm_keys_explainMods", "Left Ctrl + G"), "KEYS-021 the explanation")
    check(detail[2:5] == ["- AlphaWheels: Toggle wheels (in a vehicle)", "- OmegaPlus: OP_MENU (in a vehicle, on foot)",
                          "- Game: SWITCH_SEAT (in a vehicle)"], "KEYS-021 KEYS-022 the actions: %s" % detail[2:5])
    check(tx("mm_keys_free", "G") in detail and detail[-1] == tx("mm_keys_fix"), "KEYS-021 free key and fix")
    check(model.subHeader == tx("mm_sub_keys", 2, 1, tx("mm_keys_sourceFile")), "KEYS-023 %s" % model.subHeader)
    check([(a[0], a[1], a[2]) for a in acts(model, first)] == [("dismiss", 1, "Dismiss"), ("showGame", 2, "Show game overlaps (1)"),
                                                              ("showDismissed", 3, "Show dismissed")], "KEYS-020 buttons")
    action(model, first, "dismiss").run()
    check(L.env.ModMux.settings.dismissed["keys:KB_MOUSE_DEFAULT|KEY_lctrl KEY_g"] is True, "KEYS-020 dismissed (saved)")
    model = L.env.ModMuxTabs.build(ui)
    check(len(rows(model)) == 1, "KEYS-020 a dismissed clash is hidden")
    action(model, None, "showGame").run()
    action(model, None, "showDismissed").run()
    model = L.env.ModMuxTabs.build(ui)
    rs = {r.id: r for r in rows(model)}
    pad = rs.get("keys:0_XINPUT|BUTTON_9")
    check(len(rs) == 3 and pad is not None and cells(pad)[0] == "Controller: Button 9" and cells(pad)[3] == "Mod + game",
          "KEYS-020 KEYS-021 the game's overlaps and the dismissed one: %s" % list(rs))
    check(cells(pad)[2] == "anywhere, in a vehicle", "KEYS-022 an action without a category: anywhere: %s" % cells(pad))
    check(cells(rs["keys:KB_MOUSE_DEFAULT|KEY_lctrl KEY_g"])[3] == "Dismissed", "KEYS-021 Dismissed")
    check(L.env.ModMuxKeys.actionText(T(L, {"name": "XYZ", "mod": "FS25_PiTools"})) == "XYZ", "KEYS-021 no controls text: the id")
    L2 = fresh()
    L2.load_mission()
    model, ui = build(L2, "KEYS")
    check(model.subHeader == tx("mm_sub_keys", 2, 0, tx("mm_keys_sourceDefaults")), "KEYS-023 the mods' default keys")
    any_row = [r for r in rows(model) if r.id == "keys:KB_MOUSE_DEFAULT|KEY_lalt KEY_k"][0]
    check(cells(any_row)[2] == "on foot", "KEYS-022 KEYS-024 on foot, named once: %s" % cells(any_row)[2])
    cat = L2.lua_in_env('''local t = {}
        for _, c in ipairs({"SYSTEM", "", "PLAYER", "MENU_GAMEPAD"}) do
            local conflict = {id = "k", device = "KB_MOUSE_DEFAULT", keyText = "X", kind = "mods", mods = {"FS25_A", "FS25_B"},
                actions = {{name = "A", mod = "FS25_A", category = c}, {name = "B", mod = "FS25_B", category = "VEHICLE"}}}
            ModMuxKeys.conflicts = {conflict}
            local m = ModMuxTabs.build({tab = ModMuxTabs.KEYS, view = 1})
            table.insert(t, m.rows[1].cells[3])
        end
        return table.concat(t, "|")''')
    check(cat == "always, in a vehicle|anywhere, in a vehicle|player, in a vehicle|in a menu, in a vehicle",
          "KEYS-022 always, anywhere, in a menu, other words: %s" % cat)
    where = L2.lua_in_env('''local t = {}
        for _, set in ipairs({{"VEHICLE", "VEHICLE", ""}, {"", "", "ONFOOT"}, {"VEHICLE ONFOOT", "ONFOOT", "VEHICLE"}}) do
            local actions = {}
            for i, c in ipairs(set) do
                table.insert(actions, {name = "A" .. i, mod = "FS25_M" .. i, category = c})
            end
            ModMuxKeys.conflicts = {{id = "k", device = "KB_MOUSE_DEFAULT", keyText = "X", kind = "mods",
                mods = {"FS25_M1", "FS25_M2", "FS25_M3"}, actions = actions}}
            local m = ModMuxTabs.build({tab = ModMuxTabs.KEYS, view = 1})
            table.insert(t, m.rows[1].cells[3])
        end
        return table.concat(t, "|")''')
    check(where == "in a vehicle, anywhere|anywhere, on foot|in a vehicle, on foot",
          "KEYS-024 situations named once, anywhere only for an action without a category: %s" % where)


# ---------------------------------------------------------------------------------------------------------------
# Live settings
# ---------------------------------------------------------------------------------------------------------------


@test
def live_register():
    L = fresh()
    L.load_mission()
    reg = L.lua.eval("g_modMux.registerLiveSetting")
    bad = ['{get = function() end, set = function() end}', '{id = "x", set = function() end}', '{id = "x", get = function() end}',
           '{id = "x", kind = "slider", get = function() end, set = function() end}',
           '{id = "x", kind = "number", min = 1, max = 5, get = function() end, set = function() end}',
           '{id = "x", kind = "number", min = 5, max = 1, step = 1, get = function() end, set = function() end}',
           '{id = "x", kind = "number", min = 1, max = 5, step = 0, get = function() end, set = function() end}',
           '{id = "x", kind = "choice", choices = {}, get = function() end, set = function() end}']
    for src in bad:
        logs = len(lua_list(L.g.LOGS))
        check(reg(L.lua.eval(src)) is False and len(lua_list(L.g.LOGS)) == logs + 1, "LIVE-001 refused with a warning: %s" % src)
    check(reg(L.lua.eval('{id = "ok.bool", get = function() return true end, set = function() end}')) is True
          and L.env.ModMuxLive.byId["ok.bool"].kind == "bool", "LIVE-001 bool by default")
    L.lua.execute('''CH = "b" NUM = 2 FLAG = false
        g_modMux.registerLiveSetting({id = "t.num", title = "Num", modName = "FS25_PiTools", kind = "number", min = 0, max = 1,
            step = 0.25, format = "%.2f m", get = function() return NUM end, set = function(v) NUM = v end, description = "Desc"})
        g_modMux.registerLiveSetting({id = "t.choice", title = "Choice", modName = "FS25_PiTools", kind = "choice",
            choices = {"a", "b", "c"}, texts = {"Ay", "Bee", "Cee"}, get = function() return CH end, set = function(v) CH = v end})
        g_modMux.registerLiveSetting({id = "t.flag", title = "Flag", kind = "bool", get = function() return FLAG end,
            set = function(v) FLAG = v end})''')
    first = [x.id for x in lua_list(L.env.ModMuxLive.list)]
    L.lua.execute('''g_modMux.registerLiveSetting({id = "t.choice", title = "Choice 2", kind = "choice", choices = {"a", "b", "c"},
        get = function() return CH end, set = function(v) CH = v end})''')
    again = [x.id for x in lua_list(L.env.ModMuxLive.list)]
    check(again == first and L.env.ModMuxLive.byId["t.choice"].title == "Choice 2", "LIVE-002 replaced in its place")
    Lv = L.env.ModMuxLive
    num = Lv.byId["t.num"]
    check(Lv.step(num, 1) == 1 and L.g.NUM == 1, "LIVE-010 a number is kept within max")
    L.lua.execute("NUM = 0.3")
    check(Lv.step(num, -1) == 0, "LIVE-010 rounded to the step: %s" % L.g.NUM)
    check(Lv.step(num, -1) == 0, "LIVE-010 kept within min: %s" % L.g.NUM)
    L.lua.execute("NUM = 0.5")
    check(Lv.step(num, 1) == 0.75, "LIVE-010 one step up")
    L.lua.execute('NUM = "x"')
    check(Lv.step(num, 1) == 0.25, "LIVE-010 not a number counts as min")
    check(Lv.valueText(num) == "0.25 m", "LIVE-011 a number in its format")
    ch = Lv.byId["t.choice"]
    L.lua.execute('CH = "c"')
    check(Lv.step(ch, 1) == "a" and Lv.step(ch, -1) == "c" and Lv.step(ch, -1) == "b", "LIVE-010 a choice goes round")
    check(Lv.valueText(ch) == "b", "LIVE-011 a choice without texts")
    L.lua.execute('''g_modMux.registerLiveSetting({id = "t.choice", title = "Choice", kind = "choice", choices = {"a", "b", "c"},
        texts = {"Ay", "Bee", "Cee"}, get = function() return CH end, set = function(v) CH = v end})''')
    check(Lv.valueText(Lv.byId["t.choice"]) == "Bee", "LIVE-011 a choice's text")
    fl = Lv.byId["t.flag"]
    check(Lv.step(fl, -1) is True and Lv.valueText(fl) == "On" and Lv.step(fl, 1) is False and Lv.valueText(fl) == "Off",
          "LIVE-010 LIVE-011 a toggle flips")
    L.lua.execute('''g_modMux.registerLiveSetting({id = "t.temp", kind = "number", min = 0, max = 9, step = 1, remember = false,
        get = function() return 3 end, set = function(v) end})''')
    check(Lv.valueText(Lv.byId["t.temp"]) == "3", "LIVE-011 a number without format")
    Lv.step(Lv.byId["t.temp"], 1)
    import xml.etree.ElementTree as ET
    saved = {s.get("id"): s.get("value") for s in ET.parse(os.path.join(FOLDER, "settings.xml")).getroot().findall("live/setting")}
    check(saved.get("t.num") == "0.25" and saved.get("t.choice") == "b" and saved.get("t.flag") == "false" and "t.temp" not in saved,
          "LIVE-010 remembered values saved, not the others: %s" % saved)
    leave(L)
    L = Launch(quiet=True)
    L.load_mission()
    L.lua.execute('''NUM, CH, FLAG, TEMP = 9, "a", true, 1
        g_modMux.registerLiveSetting({id = "t.num", kind = "number", min = 0, max = 1, step = 0.25, get = function() return NUM end,
            set = function(v) NUM = v end})
        g_modMux.registerLiveSetting({id = "t.choice", kind = "choice", choices = {"a", "b", "c"}, get = function() return CH end,
            set = function(v) CH = v end})
        g_modMux.registerLiveSetting({id = "t.flag", get = function() return FLAG end, set = function(v) FLAG = v end})
        g_modMux.registerLiveSetting({id = "t.temp", kind = "number", min = 0, max = 9, step = 1, remember = false,
            get = function() return TEMP end, set = function(v) TEMP = v end})''')
    check((L.g.NUM, L.g.CH, L.g.FLAG, L.g.TEMP) == (0.25, "b", False, 1), "LIVE-003 remembered values handed back: %s"
          % ((L.g.NUM, L.g.CH, L.g.FLAG, L.g.TEMP),))
    snap = lua_dict(L.env.ModMuxLive.snapshot())
    check(snap.get("t.num") == "0.25" and snap.get("t.flag") == "false" and "t.temp" not in snap
          and "modMux.budgetFps" not in snap, "LIVE-030 snapshot of remembered settings: %s" % snap)
    L.env.ModMuxLive.applySnapshot(T(L, {"t.num": "0.5", "t.choice": "c", "t.temp": "7", "t.unknown": "1"}))
    check((L.g.NUM, L.g.CH, L.g.TEMP) == (0.5, "c", 1), "LIVE-030 stored values set back, not remembered / unknown skipped")


@test
def live_own_and_tab():
    L = fresh()
    L.load_mission()
    Lv = L.env.ModMuxLive
    own = [x.id for x in lua_list(Lv.list)]
    check(own == ["modMux.warnOnScreen", "modMux.budgetFps", "modMux.hudAutoScan"], "LIVE-020 ModMux's three: %s" % own)
    b = Lv.byId["modMux.budgetFps"]
    check(lua_list(b.choices) == [30, 45, 60, 75, 90, 120, 144] and Lv.valueText(b) == "60 fps" and b.remember is False,
          "LIVE-020 the frame budget")
    Lv.step(b, 1)
    Lv.step(Lv.byId["modMux.warnOnScreen"], 1)
    import xml.etree.ElementTree as ET
    root = ET.parse(os.path.join(FOLDER, "settings.xml")).getroot()
    check(root.find("options").get("budgetFps") == "75" and root.find("options").get("warnOnScreen") == "false"
          and root.find("live") is None, "LIVE-020 stored as options, not as live values")
    L.lua.execute('''NUM = 2
        g_modMux.registerLiveSetting({id = "t.num", title = "Width", modName = "FS25_PiTools", kind = "number", min = 1, max = 9,
            step = 2, get = function() return NUM end, set = function(v) NUM = v end, description = "How wide"})''')
    model, ui = build(L, "LIVE")
    rs = rows(model)
    check([r.id for r in rs] == ["live:modMux.warnOnScreen", "live:modMux.budgetFps", "live:modMux.hudAutoScan", "live:t.num"],
          "LIVE-040 in registration order")
    num = rs[3]
    check(cells(num) == ["Width", "PiTools", "2", "Instant"], "LIVE-040 cells: %s" % cells(num))
    check(lua_list(num.detail) == ["How wide", "", tx("mm_live_from", "PiTools"), tx("mm_live_range", "1", "9", "2"), tx("mm_live_help")],
          "LIVE-040 details: %s" % lua_list(num.detail))
    check([(a[0], a[1], a[2]) for a in acts(model, num)] == [("next", 1, "More"), ("previous", 2, "Less")], "LIVE-040 More, Less")
    check([(a[0], a[1], a[2]) for a in acts(model, rs[0])] == [("toggle", 1, "Switch")], "LIVE-040 Switch")
    action(model, num, "next").run()
    check(L.g.NUM == 4, "LIVE-040 More sets the value at once")


# ---------------------------------------------------------------------------------------------------------------
# Vehicle
# ---------------------------------------------------------------------------------------------------------------

VEHICLE = r'''
VEHICLE = {typeName = "tractor", operatingTime = 7200000, spec_motorized = {motorTemperature = {value = 95}},
    specializations = {NovaSpec, AlphaSpec, {}},
    getFullName = function() return "Test Tractor" end, getLastSpeed = function() return 23.44 end,
    getTotalMass = function() return 8.254 end, getDamageAmount = function() return 0.5 end,
    getWearTotalAmount = function() return 0.29 end, getIsMotorStarted = function() return true end,
    getMotorRpmPercentage = function() return 0.5 end,
    getWheels = function()
        local wheels = {}
        for i = 1, 14 do
            wheels[i] = {physics = {contact = (i == 1 and WheelContactType.NONE) or (i == 2 and WheelContactType.OBJECT) or 1,
                tireGroundFrictionCoeff = 0.9, frictionScale = i == 3 and nil or 1, netInfo = {slip = i == 4 and 0.35 or 0.149}}}
        end
        wheels[5] = {}
        return wheels
    end}
'''


@test
def vehicle_rows():
    L = fresh()
    L.load_mission()
    model, ui = build(L, "VEHICLE")
    check(len(rows(model)) == 0 and model.emptyText == tx("mm_empty_vehicle"), "VEH-001 no vehicle")
    L.lua.execute("g_currentMission.controlledVehicle = {typeName = 'cart'}")
    model, ui = build(L, "VEHICLE")
    check(cells(rows(model)[0])[1] == "cart", "VEH-001 the mission's controlled vehicle, its type name")
    L.lua.execute("NovaSpec = FS25_NovaPhysics.NovaSpec AlphaSpec = FS25_AlphaWheels.AlphaSpec")
    L.lua.execute(VEHICLE)
    L.lua.execute("g_localPlayer = {getCurrentVehicle = function() return VEHICLE end}")
    model, ui = build(L, "VEHICLE")
    rs = rows(model)
    labels = [cells(r)[0] for r in rs]
    check(labels[:8] == ["Vehicle", "Speed", "Total mass", "Damage", "Wear", "Engine temperature", "Engine", "Operating hours"]
          and labels[-2:] == ["Mods in this vehicle", "Conflicts in this vehicle type"], "VEH-010 the rows in order: %s" % labels)
    values = [cells(r)[1] for r in rs]
    check(values[:8] == ["Test Tractor", "23.4 km/h", "8.25 t", "50 %", "29 %", "95 °C", "Running, 50 % rpm", "2.0 h"],
          "VEH-010 the values: %s" % values[:8])
    check(lua_list(rs[0].detail) == [tx("mm_veh_type", "tractor")], "VEH-010 the type in the details")
    status = [cells(r)[3] for r in rs[:6]]
    check(status == ["", "", "", "High", "OK", "Watch"] and rs[3].colors[4] == "bad" and rs[5].colors[4] == "warn"
          and rs[4].colors[4] == "good", "VEH-011 levels: %s" % status)
    wheels = [r for r in rs if cells(r)[0].startswith("Wheel ")]
    check(len(wheels) == 11 and cells(wheels[0])[0] == "Wheel 1" and cells(wheels[-1])[0] == "Wheel 12",
          "VEH-012 up to 12 wheels with physics: %s" % [cells(w)[0] for w in wheels])
    check(cells(wheels[0])[1] == "in the air, grip 0.90, slip 15 %" and cells(wheels[1])[1].startswith("on an object")
          and cells(wheels[2])[1] == "on the ground, grip 0.90, slip 15 %", "VEH-012 wheel values: %s" % cells(wheels[0]))
    check(cells(wheels[3])[3] == "High" and cells(wheels[0])[3] == "OK", "VEH-012 slip levels")
    mods = rs[-2]
    check(cells(mods)[1] == "2" and lua_list(mods.detail) == ["AlphaWheels (1)", "NovaPhysics (1)"], "VEH-013 %s" % lua_list(mods.detail))
    fights = rs[-1]
    check(cells(fights)[1] == "1" and fights.colors[4] == "warn"
          and lua_list(fights.detail) == ["getSpeedLimit: AlphaWheels, NovaPhysics"], "VEH-014 %s" % lua_list(fights.detail))
    L.lua.execute('''VEHICLE = {typeName = "trailer", getName = function() return "Plain" end, specializations = {},
        getDamageAmount = function() return 0.2 end, getWearTotalAmount = function() return 0.6 end,
        spec_motorized = {motorTemperature = {value = 110}}, getIsMotorStarted = function() return false end}''')
    model, ui = build(L, "VEHICLE")
    rs = rows(model)
    values = [cells(r)[1] for r in rs]
    labels = [cells(r)[0] for r in rs]
    check(values[:3] == ["Plain", "-", "-"] and "Operating hours" not in labels, "VEH-010 missing values: %s" % values)
    check([cells(r)[3] for r in rs[3:6]] == ["Watch", "High", "High"], "VEH-011 boundaries")
    check(values[6] == "Off", "VEH-010 motor off")
    check(lua_list(rs[-2].detail) == [tx("mm_veh_noMods")] and cells(rs[-1])[1] == "0" and rs[-1].colors[4] == "good",
          "VEH-013 VEH-014 nothing")
    L.lua.execute('''VEHICLE = {getIsMotorStarted = function() return true end}''')
    rs = rows(build(L, "VEHICLE")[0])
    check(cells(rs[0])[1] == "?" and [cells(r)[1] for r in rs if cells(r)[0] == "Engine"] == ["On"], "VEH-010 no name: ?; no rpm: On")
    res = L.lua_in_env('''local spec = {onLoad = setfenv(function() end, ModMuxOrigin.modEnvs["FS25_PiTools"])}
        ModMuxPerf.wrap(spec, "onLoad", "FS25_PiTools")
        local other = {foo = setfenv(function() end, ModMuxOrigin.modEnvs["FS25_BetaHud"])}
        local counts = ModMuxVehicle.modsOf({specializations = {spec, other, spec}})
        return counts.FS25_PiTools, counts.FS25_BetaHud''')
    check(res == (2, 1), "VEH-013 owners through ModMux's timers, any function: %s" % (res,))


# ---------------------------------------------------------------------------------------------------------------
# The CONFLICTS tab
# ---------------------------------------------------------------------------------------------------------------


@test
def conflicts_views():
    model, ui = build(U, "CONFLICTS")
    names = []
    for i in range(5):
        view = action(model, None, "view")
        names.append(view.text)
        check(view.slot == 6, "CTAB-001 View is the sixth button")
        view.run()
        model = E.ModMuxTabs.build(ui)
    check(names == ["View: SIMPLE", "View: BY CATEGORY", "View: ADVANCED", "View: WHO BEATS WHOM", "View: SIMPLE"],
          "CTAB-001 the views go round: %s" % names)
    check(U.lua_in_env("return ModMuxFrame.new().ui.view") == E.ModMuxTabs.VIEW_PAIRS, "CTAB-001 opens on WHO BEATS WHOM")
    model, ui = build(U, "CONFLICTS", view=2)
    sev = [c.severity for c in lua_list(E.ModMuxScan.conflicts)]
    check(model.subHeader == tx("mm_sub_conflicts", "SIMPLE", 7, sev.count(3), sev.count(2), sev.count(1)) + tx("mm_sub_early", 1),
          "CTAB-002 %s" % model.subHeader)
    model, ui = build(U, "CONFLICTS", view=1)
    shown = len(rows(model))
    harmless = len(lua_list(E.ModMuxTabs.pairList())) - shown
    check(model.subHeader == tx("mm_sub_viewPrefix", "WHO BEATS WHOM") + tx("mm_sub_pairs", shown, harmless) + tx("mm_sub_early", 1),
          "CTAB-002 pairs: %s" % model.subHeader)
    L = fresh(before={})
    L.load_mission()
    model, ui = build(L, "CONFLICTS", view=2)
    check(tx("mm_sub_early", 1) not in model.subHeader, "CTAB-002 no early-mods part when ModMux is first")
    L.lua_in_env("ModMuxScan.conflicts = {}")
    model, ui = build(L, "CONFLICTS", view=2)
    check(model.emptyText == tx("mm_empty_conflicts"), "CTAB-003 no conflicts")
    L = fresh()
    L.load_mission()
    L.lua_in_env("ModMuxScan.conflicts = {}")
    model, ui = build(L, "CONFLICTS", view=4)
    check(model.emptyText == tx("mm_empty_conflictsEarly", 1, "FS25_0_ModMux.zip"), "CTAB-003 early mods, nothing found")
    L.env.ModMuxOrigin.hasFenv = False
    model, ui = build(L, "CONFLICTS", view=4)
    check(model.emptyText == tx("mm_empty_noOwners"), "CTAB-003 owners can't be read")


REL = r'''
return function(spec)
    local names = {a = "FS25_AlphaWheels", b = "FS25_BetaHud", n = "FS25_NovaPhysics", z = "FS25_ZetaDrive", g = "game"}
    local layers, lost, hidden = {}, {}, {}
    for _, text in ipairs(spec.layers or {}) do
        local kind, who = text:match("^(%a+) (%a)$")
        table.insert(layers, {kind = kind, owner = names[who]})
    end
    for _, who in ipairs(spec.lost or {}) do table.insert(lost, {mod = names[who]}) end
    for _, text in ipairs(spec.hidden or {}) do
        local who, state = text:match("^(%a) (%a+)$")
        table.insert(hidden, {mod = names[who], state = state})
    end
    local slotMods = {}
    for _, who in ipairs(spec.slot or {}) do table.insert(slotMods, names[who]) end
    local out = {}
    for _, r in ipairs(ModMuxTabs.relations({layers = layers, lost = lost, hidden = hidden, slot = {mods = slotMods}})) do
        table.insert(out, r.top:sub(6, 6):lower() .. ">" .. r.under:sub(6, 6):lower() .. "=" .. r.rel)
    end
    table.sort(out)
    return table.concat(out, " ")
end
'''


@test
def conflicts_relations():
    rel = U.lua_in_env(REL)
    r = lambda **kw: rel(T(U, kw))
    check(r(layers=["replace z", "append b"], lost=["a"]) == "z>a=overwrites z>b=takesOver",
          "CTAB-010 the mod with a replacement overwrites the lost one: %s" % r(layers=["replace z", "append b"], lost=["a"]))
    check(r(layers=["append b"], lost=["a"], slot=["b", "n"]) == "b>a=overwrites n>a=overwrites",
          "CTAB-010 no replacement: every chain mod: %s" % r(layers=["append b"], lost=["a"], slot=["b", "n"]))
    check(r(layers=["append b", "replace z"], hidden=["a hidden", "n runs"]) == "b>z=runsAfter z>a=mayOverwrite z>n=takesOver",
          "CTAB-010 hidden: may overwrite, known to run: takes over: %s" % r(layers=["append b", "replace z"], hidden=["a hidden", "n runs"]))
    got = r(layers=["prepend b", "overwrite a", "append n", "append b"])
    check(got == "a>b=takesOver a>n=takesOver b>a=runsBefore b>n=runsBefore n>b=runsAfter",
          "CTAB-010 the chain, strongest kept, never a mod with itself or the game: %s" % got)
    pairs = lua_list(E.ModMuxTabs.pairList())
    rank = {"overwrites": 4, "mayOverwrite": 3, "takesOver": 2, "runsAfter": 1, "runsBefore": 1}
    keys = [(-rank[p.rel], -len(lua_list(p["items"])), p.key) for p in pairs]
    check(keys == sorted(keys), "CTAB-011 strongest first, more functions, name: %s" % keys)
    for p in pairs:
        items = [(-rank[i.rel], i.conflict.id) for i in lua_list(p["items"])]
        check(items == sorted(items), "CTAB-011 each pair's functions strongest first, then by id")


@test
def conflicts_pairs():
    L = fresh()
    L.load_mission()
    L.lua.execute("for i = 1, 20 do Vehicle.draw({}) end")
    L.env.ModMux.checkEvidence()
    model, ui = build(L, "CONFLICTS", view=1)
    rs = rows(model)
    check([cells(r)[1] for r in rs] == ["overwrites", "may overwrite", "may overwrite"], "CTAB-012 only problems: %s" % [cells(r)[1] for r in rs])
    broken = rs[0]
    check(cells(broken) == ["OmegaPlus", "overwrites", "NovaPhysics", "Broken"] and broken.colors[2] == "bad"
          and broken.colors[4] == "bad", "CTAB-013 %s" % cells(broken))
    check(cells(rs[1])[3] == "Check" and rs[1].colors[2] == "warn" and rs[1].colors[4] == "warn", "CTAB-013 Check")
    harmless = len(lua_list(L.env.ModMuxTabs.pairList())) - 3
    toggle = action(model, broken, "harmless")
    check(toggle.slot == 5 and toggle.text == tx("mm_act_showHarmless", harmless), "CTAB-012 Show all (n more)")
    detail = lua_list(broken.detail)
    check(detail[0] == tx("mm_relx_overwrites", "OmegaPlus", "NovaPhysics") and detail[2] == tx("mm_suggest_broken", "NovaPhysics")
          and detail[4] == "Where:" and detail[5] == tx("mm_pair_line", "Vehicle: draw", "overwrites"), "CTAB-014 %s" % detail[:6])
    check(detail[-1] == tx("mm_pair_help"), "CTAB-014 what the buttons do")
    check([(a[0], a[1], a[2]) for a in acts(model, broken)[:3]] == [("both", 1, "Both run"), ("winUnder", 2, "Let NovaPhysics win"),
                                                                    ("winTop", 3, "Let OmegaPlus win")], "CTAB-015 %s" % acts(model, broken))
    action(model, broken, "both").run()
    check(L.env.ModMux.settings.picks["Vehicle.draw"].mode == "shared", "CTAB-015 Both run: the shared chain")
    model = L.env.ModMuxTabs.build(ui)
    broken = rows(model)[0]
    check(cells(broken)[3] == "Broken, set", "CTAB-013 , set: %s" % cells(broken)[3])
    reset = action(model, broken, "reset")
    check(reset.slot == 4 and reset.text == "Clear picks", "CTAB-015 Clear picks")
    action(model, broken, "winTop").run()
    check(lua_list(L.env.ModMux.settings.rank) == ["FS25_OmegaPlus"], "CTAB-015 Let the top win: ranked")
    action(model, broken, "winUnder").run()
    check(lua_list(L.env.ModMux.settings.rank) == ["FS25_NovaPhysics", "FS25_OmegaPlus"], "CTAB-015 directly above the other")
    model = L.env.ModMuxTabs.build(ui)
    broken = rows(model)[0]
    check(tx("mm_pair_ranked", "NovaPhysics", "OmegaPlus") in lua_list(broken.detail), "CTAB-014 the ranking between the two")
    action(model, broken, "reset").run()
    check(L.env.ModMux.settings.picks["Vehicle.draw"] is None and len(lua_list(L.env.ModMux.settings.rank)) == 0,
          "CTAB-015 Clear picks clears picks and ranking")
    toggle.run()
    model = L.env.ModMuxTabs.build(ui)
    check(len(rows(model)) == 3 + harmless and action(model, None, "harmless").text == tx("mm_act_hideHarmless"),
          "CTAB-012 Show all lists the others, Only problems")
    hud = row_by(model, "pair:FS25_OmegaPlus>FS25_BetaHud")
    check(cells(hud)[1] == "takes over" and cells(hud)[3] == "Probably fine" and hud.colors[4] == "dim" and hud.colors[2] == "warn",
          "CTAB-013 takes over, Probably fine")
    check([a[0] for a in acts(model, hud)][:2] == ["winUnder", "winTop"] and acts(model, hud)[0][1] == 1,
          "CTAB-015 no Both run without lost or hidden changes")
    fine = row_by(model, "pair:FS25_NovaPhysics>FS25_BetaHud")
    check(cells(fine)[3] == "Fine" and fine.colors[4] == "good" and fine.colors[2] is None, "CTAB-013 Fine")
    types = row_by(model, "pair:FS25_NovaPhysics>FS25_AlphaWheels")
    check(tx("mm_pair_locked", 1) in lua_list(types.detail), "CTAB-014 locked and type chains counted")
    lock_only = L.lua_in_env('''local c = ModMuxScan.conflictById["Vehicle.saveToXMLFile"]
        local row = ModMuxTabs.pairRow({key = "x>y", top = "FS25_NovaPhysics", under = "FS25_BetaHud", rel = "runsAfter",
            items = {{conflict = c, rel = "runsAfter"}}}, ModMux.settings)
        return #row.actions''')
    check(lock_only == 0, "CTAB-015 no buttons when every function is locked")
    many = L.lua_in_env('''local items = {}
        for i = 1, 14 do table.insert(items, {conflict = ModMuxScan.conflictById["Vehicle.update"], rel = "runsAfter"}) end
        local row = ModMuxTabs.pairRow({key = "x>y", top = "FS25_NovaPhysics", under = "FS25_AlphaWheels", rel = "runsAfter",
            items = items}, ModMux.settings)
        local n = 0
        for _, line in ipairs(row.detail) do if line == "  Vehicle: update (runs after)" then n = n + 1 end end
        return n, row.detail[#row.detail - 2]''')
    check(many == (12, tx("mm_ev_more", 2)), "CTAB-014 12 functions at most: %s" % (many,))
    L.lua_in_env('''local keep = {}
        for _, c in ipairs(ModMuxScan.conflicts) do if c.kind == "shared" or c.type == "types" then table.insert(keep, c) end end
        ModMuxScan.conflicts = keep''')
    ui.showHarmless = False
    model = L.env.ModMuxTabs.build(ui)
    n = len(lua_list(L.env.ModMuxTabs.pairList()))
    check(len(rows(model)) == 0 and model.emptyText == tx("mm_empty_pairsHarmless", n), "CTAB-012 only harmless pairs: %s" % model.emptyText)


@test
def conflicts_words():
    h = E.ModMuxTabs.humanize
    cases = {"drawControlledEntityHUD": "Draw controlled entity HUD", "ProductionPoint": "Production point",
             "update_tick2": "Update tick 2", "HUD": "HUD", "getAIJob": "Get AI job"}
    for name, words in cases.items():
        check(h(name) == words, "CTAB-016 %s is %s (%s)" % (name, words, h(name)))
    check(E.ModMuxTabs.functionText(E.ModMuxScan.conflictById["WheelPhysics.updateContact"]) == "Wheel physics: update contact",
          "CTAB-016 function in words")
    c = E.ModMuxScan.conflictById["vehicle:getSpeedLimit|FS25_AlphaWheels+FS25_NovaPhysics"]
    check(E.ModMuxTabs.functionText(c) == "Vehicle types: getSpeedLimit", "CTAB-016 a type chain keeps its title")


@test
def conflicts_simple():
    L = fresh()
    L.load_mission()
    L.lua_in_env('ModMux.settings.rank = {"FS25_ZetaDrive"} ModMux.saveSettings()')
    leave(L)
    L = Launch(quiet=True)
    L.load_mission()
    L.lua.execute("for i = 1, 20 do Vehicle.draw({}) end")
    L.env.ModMux.checkEvidence()
    model, ui = build(L, "CONFLICTS", view=2)
    rs = rows(model)
    firsts = [cells(r)[0] for r in rs]
    check(firsts[0] == "#1  Zeta Drive" and firsts[1:] == sorted(firsts[1:], key=str.lower)
          and all(f.startswith("-   ") for f in firsts[1:]), "CTAB-020 ranked first, then by title: %s" % firsts)
    nova = row_by(model, "mod:FS25_NovaPhysics")
    check(cells(nova)[1:] == ["4 mod(s)", "5 (1 serious)", "Not ranked"] and nova.colors[3] == "bad",
          "CTAB-020 %s" % cells(nova))
    check(cells(rs[0])[3] == "Ranked", "CTAB-020 Ranked")
    detail = lua_list(nova.detail)
    check(detail[0] == tx("mm_simple_unranked") and detail[3] == tx("mm_simple_fightsHead"), "CTAB-020 details: %s" % detail[:4])
    check([a[0] for a in acts(model, nova)] == ["raise", "lower", "resetRank", "view"], "CTAB-021 buttons")
    action(model, nova, "raise").run()
    check(lua_list(L.env.ModMux.settings.rank) == ["FS25_ZetaDrive", "FS25_NovaPhysics"], "CTAB-021 Raise: at the bottom")
    model = L.env.ModMuxTabs.build(ui)
    nova = row_by(model, "mod:FS25_NovaPhysics")
    check(cells(nova)[0] == "#2  NovaPhysics" and cells(nova)[3] == "Next load" and nova.colors[4] == "warn", "CTAB-020 Next load")
    action(model, nova, "raise").run()
    check(lua_list(L.env.ModMux.settings.rank) == ["FS25_NovaPhysics", "FS25_ZetaDrive"], "CTAB-021 Raise: one up")
    action(model, nova, "raise").run()
    check(lua_list(L.env.ModMux.settings.rank) == ["FS25_NovaPhysics", "FS25_ZetaDrive"], "CTAB-021 the top stays")
    action(model, nova, "lower").run()
    action(model, nova, "lower").run()
    check(lua_list(L.env.ModMux.settings.rank) == ["FS25_ZetaDrive"], "CTAB-021 Lower from the bottom: out")
    action(model, nova, "lower").run()
    check(lua_list(L.env.ModMux.settings.rank) == ["FS25_ZetaDrive"], "CTAB-021 Lower an unranked mod: nothing")
    req = action(model, nova, "resetRank").run()
    check(req.confirm == tx("mm_confirm_resetRank"), "CTAB-021 Reset asks first")
    req.onYes()
    check(len(lua_list(L.env.ModMux.settings.rank)) == 0, "CTAB-021 Reset empties the ranking")
    model = L.env.ModMuxTabs.build(ui)
    check(action(model, rows(model)[0], "resetRank") is None, "CTAB-021 no Reset when empty")


@test
def conflicts_category():
    L = fresh()
    L.load_mission()
    model, ui = build(L, "CONFLICTS", view=3)
    rs = rows(model)
    cats = []
    for r in rs:
        if cells(r)[0] not in cats:
            cats.append(cells(r)[0])
    check(cats == ["Wheels", "HUD and menus", "Vehicles"], "CTAB-030 categories in order: %s" % cats)
    beta = row_by(model, "cat:hud:FS25_BetaHud")
    check(cells(beta)[:3] == ["HUD and menus", "-   BetaHud", "1 (0 serious)"], "CTAB-030 %s" % cells(beta))
    check(lua_list(beta.detail)[1] == tx("mm_category_help", "HUD and menus"), "CTAB-030 the details")
    action(model, beta, "raise").run()
    check(lua_list(L.env.ModMux.settings.categoryRank.hud) == ["FS25_BetaHud"] and len(lua_list(L.env.ModMux.settings.rank)) == 0,
          "CTAB-030 Raise in the category's ranking")
    model = L.env.ModMuxTabs.build(ui)
    beta = row_by(model, "cat:hud:FS25_BetaHud")
    check(cells(beta)[1] == "#1  BetaHud" and action(model, beta, "resetCategory") is not None, "CTAB-030 ranked, Reset category")
    check(action(model, row_by(model, "cat:wheels:FS25_ZetaDrive"), "resetCategory") is None, "CTAB-030 no Reset for an empty one")
    action(model, beta, "resetCategory").run()
    check(len(lua_list(L.env.ModMux.settings.categoryRank.hud)) == 0, "CTAB-030 Reset category empties it")


@test
def conflicts_advanced():
    L = fresh()
    L.load_mission()
    L.lua.execute("for i = 1, 20 do Vehicle.draw({}) end")
    L.env.ModMux.checkEvidence()
    model, ui = build(L, "CONFLICTS", view=4)
    rs = rows(model)
    check([r.id for r in rs] == [c.id for c in lua_list(L.env.ModMuxScan.conflicts)], "CTAB-040 one row per conflict, in order")
    draw = row_by(model, "Vehicle.draw")
    check(cells(draw) == ["Vehicle.draw", "NovaPhysics, OmegaPlus", "Overwritten", "Not set"] and draw.colors[3] == "bad",
          "CTAB-040 %s" % cells(draw))
    hud = row_by(model, "HUD.drawControlledEntityHUD")
    check(cells(hud)[1] == "BetaHud, NovaPhysics +1" and hud.colors[3] == "warn", "CTAB-040 mods: 2 then +n")
    types = row_by(model, "vehicle:getSpeedLimit|FS25_AlphaWheels+FS25_NovaPhysics")
    check(cells(types)[2:] == ["Types", "Read only"] and types.colors[3] == "dim" and len(lua_list(types.actions)) == 0,
          "CTAB-040 CTAB-043 type chains, no buttons")
    save = row_by(model, "Vehicle.saveToXMLFile")
    check(cells(save)[3] == "Locked" and len(lua_list(save.actions)) == 0, "CTAB-043 locked")
    detail = lua_list(draw.detail)
    check(tx("mm_chain_head") in detail and tx("mm_ex_thisLoad", "Not set", tx("mm_build_none")) in detail
          and detail[-1] == tx("mm_ex_category", "Vehicles"), "CTAB-040 the details")
    acts_draw = [(a[0], a[1], a[2]) for a in acts(model, draw)]
    check(acts_draw[:2] == [("winner", 1, "Winner: NovaPhysics"), ("shared", 2, "Shared chain")], "CTAB-041 %s" % acts_draw)
    check(("suspend", 5, "All levers off") in acts_draw, "CTAB-042 All levers off in ADVANCED")
    action(model, draw, "winner").run()
    model = L.env.ModMuxTabs.build(ui)
    draw = row_by(model, "Vehicle.draw")
    check(cells(draw)[3] == "Next: NovaPhysics wins" and draw.colors[4] == "warn", "CTAB-040 CTAB-043 next load: %s" % cells(draw))
    check(tx("mm_ex_nextLoad", "NovaPhysics wins") in lua_list(draw.detail), "CTAB-040 Next load line")
    check(action(model, draw, "winner").text == "Winner: OmegaPlus" and action(model, draw, "reset").text == "Load order",
          "CTAB-041 the next winner, Load order")
    action(model, draw, "winner").run()
    model = L.env.ModMuxTabs.build(ui)
    draw = row_by(model, "Vehicle.draw")
    check(action(model, draw, "winner").text == "Winner: none", "CTAB-041 then no winner")
    action(model, draw, "winner").run()
    check(L.env.ModMux.settings.picks["Vehicle.draw"] is None, "CTAB-041 back to no winner")
    model = L.env.ModMuxTabs.build(ui)
    draw = row_by(model, "Vehicle.draw")
    action(model, draw, "shared").run()
    model = L.env.ModMuxTabs.build(ui)
    draw = row_by(model, "Vehicle.draw")
    check(cells(draw)[3] == "Next: Shared chain" and action(model, draw, "shared").text == "Shared chain off", "CTAB-041 shared on")
    action(model, draw, "reset").run()
    check(L.env.ModMux.settings.picks["Vehicle.draw"] is None, "CTAB-041 Load order clears")
    check(action(model, row_by(model, "Vehicle.update"), "shared") is None, "CTAB-041 no shared button without lost changes")
    req = action(model, draw, "suspend").run()
    check(req.confirm == tx("mm_confirm_suspend"), "CTAB-042 asks first")
    req.onYes()
    check(L.env.ModMux.settings.options.leversSuspended is True, "CTAB-042 suspended for the next load")
    model, ui = build(L, "CONFLICTS", view=2)
    check(action(model, None, "suspend") is None, "CTAB-042 only in ADVANCED")
    leave(L)
    L = Launch(quiet=True)
    L.load_mission()
    for view in range(1, 5):
        model, ui = build(L, "CONFLICTS", view=view)
        resume = action(model, None, "resume")
        check(resume is not None and resume.slot == 5 and action(model, None, "suspend") is None,
              "CTAB-042 safe mode: Levers back on in view %d" % view)
    req = resume.run()
    req.onYes()
    check(L.env.ModMux.settings.options.leversSuspended is False, "CTAB-042 levers back on")
    model, ui = build(L, "CONFLICTS", view=4)
    check(action(model, None, "resume") is None, "CTAB-042 not once resumed")
    words = L.lua_in_env('''local c = {type = "slot", locked = false, category = "hud"}
        local p = function(plan) return ModMuxTabs.planShort(c, plan) end
        return p({mode = "default"}), p({mode = "winner", mod = "FS25_PiTools"}), p({mode = "shared"}),
            p({mode = "order", source = "rank"}), p({mode = "order", source = "category"})''')
    check(words == ("Not set", "PiTools wins", "Shared chain", "Ranked", "Ranked in HUD and menus"), "CTAB-043 %s" % (words,))


@test
def conflicts_explain():
    ex = lambda cid: lua_list(E.ModMuxTabs.explain(E.ModMuxScan.conflictById[cid]))
    shared = ex("Vehicle.update")
    check(shared == [tx("mm_ex_shared", "AlphaWheels > NovaPhysics"), tx("mm_ex_sharedFix")], "CTAB-052 %s" % shared)
    hud = ex("HUD.drawControlledEntityHUD")
    check(hud == [tx("mm_ex_overwrite", "OmegaPlus", "NovaPhysics, BetaHud"), tx("mm_ex_blockFix")], "CTAB-051 %s" % hud)
    draw = ex("Vehicle.draw")
    check(draw == [tx("mm_ex_replaced", "OmegaPlus", "NovaPhysics"), tx("mm_ex_replacedWatch"), tx("mm_ex_blockFix")],
          "CTAB-051 may overwrite adds the watch line: %s" % draw)
    save = ex("Vehicle.saveToXMLFile")
    check(save[-1] == tx("mm_ex_locked_save"), "CTAB-052 locked reason: %s" % save[-1])
    types = ex("vehicle:getSpeedLimit|FS25_AlphaWheels+FS25_NovaPhysics")
    check(types == [tx("mm_ex_types", 1, "AlphaWheels, NovaPhysics", "getSpeedLimit"), tx("mm_ex_typesOrder", "NovaPhysics > AlphaWheels"),
                    tx("mm_ex_typesList", "tractor"), tx("mm_ex_typesReadOnly")], "CTAB-052 type chain: %s" % types)
    res = U.lua_in_env('''local c = {type = "types", mods = {"FS25_PiTools"}, key = "f", layers = {}, types = {}}
        for i = 1, 8 do table.insert(c.types, "t" .. i) end
        return ModMuxTabs.explain(c)[3]''')
    check(res == tx("mm_ex_typesList", "t1, t2, t3, t4, t5, t6, +2"), "CTAB-052 6 types, then +n: %s" % res)
    L = fresh()
    L.load_mission()
    L.lua.execute("for i = 1, 20 do Vehicle.draw({}) end WheelPhysics.updateContact({})")
    L.env.ModMux.checkEvidence()
    seen = lua_list(L.env.ModMuxTabs.explain(L.conflict("Vehicle.draw")))
    check(seen == [tx("mm_ex_lostSeen", "NovaPhysics", "OmegaPlus", 20, "NovaPhysics"), tx("mm_ex_lostFix")], "CTAB-050 %s" % seen)
    runs = lua_list(L.env.ModMuxTabs.explain(L.conflict("WheelPhysics.updateContact")))
    check(runs == [tx("mm_ex_overwrite", "Zeta Drive", "NovaPhysics"), tx("mm_ex_hiddenRuns", "NovaPhysics"), tx("mm_ex_blockFix")],
          "CTAB-051 a hidden change known to run is named: %s" % runs)
    leave(L)
    L = Launch(quiet=True)
    L.load_mission()
    earlier = lua_list(L.env.ModMuxTabs.explain(L.conflict("Vehicle.draw")))
    check(earlier == [tx("mm_ex_lostEarlier", "NovaPhysics", "OmegaPlus", "NovaPhysics"), tx("mm_ex_lostFix")], "CTAB-050 %s" % earlier)
    res = U.lua_in_env('''local c = {type = "slot", kind = "lost", slot = {mods = {"FS25_BetaHud", "FS25_PiTools"}}, layers = {},
            lost = {{mod = "FS25_PiTools", confirmed = true}, {mod = "FS25_NovaPhysics"}}}
        local lines = ModMuxTabs.explain(c)
        c.slot.mods = {"FS25_PiTools"}
        c.lost = {{mod = "FS25_PiTools", confirmed = true}}
        return lines[1], lines[2], ModMuxTabs.explain(c)[1]''')
    check(res == (tx("mm_ex_lost", "PiTools", "BetaHud", "PiTools"), tx("mm_ex_lostLikely", "NovaPhysics", "BetaHud, PiTools", "NovaPhysics"),
                  tx("mm_ex_lost", "PiTools", "an unknown script", "PiTools")), "CTAB-050 without a replacer: %s" % (res,))


@test
def conflicts_chain():
    L = fresh()
    L.load_mission()
    L.lua.execute("WheelPhysics.updateContact({})")
    L.env.ModMux.checkEvidence()
    lines = L.lua_in_env('''local c = ModMuxScan.conflictById["HUD.drawControlledEntityHUD"]
        return ModMuxTabs.chainLines(c.layers, c.floor, c.lost, c.hidden)''')
    check(lua_list(lines) == [tx("mm_chain_head"), "1. OmegaPlus: " + tx("mm_layer_overwrite"), "2. NovaPhysics: " + tx("mm_layer_append"),
                              "3. BetaHud: " + tx("mm_layer_overwrite"), "4. " + tx("mm_layer_floor")], "CTAB-053 %s" % lua_list(lines))
    lines = L.lua_in_env('''local c = ModMuxScan.conflictById["Vehicle.draw"]
        local d = ModMuxScan.conflictById["WheelPhysics.updateContact"]
        return ModMuxTabs.chainLines(c.layers, c.floor, c.lost, c.hidden), ModMuxTabs.chainLines(d.layers, d.floor, d.lost, d.hidden),
            ModMuxTabs.chainLines({}, nil, {{mod = "FS25_PiTools", kind = "prepend"}}, nil)''')
    draw, contact, lost = [lua_list(x) for x in lines]
    check(draw == [tx("mm_chain_head"), "1. OmegaPlus: " + tx("mm_layer_replace"), tx("mm_layer_hidden", "NovaPhysics", tx("mm_layer_append"))],
          "CTAB-053 hidden: %s" % draw)
    check(contact[-1] == tx("mm_layer_hiddenRuns", "NovaPhysics", tx("mm_layer_prepend")), "CTAB-053 still runs: %s" % contact)
    check(lost == [tx("mm_chain_head"), tx("mm_layer_lost", "PiTools", tx("mm_layer_prepend"))], "CTAB-053 not running: %s" % lost)


# ---------------------------------------------------------------------------------------------------------------
# OVERVIEW
# ---------------------------------------------------------------------------------------------------------------


@test
def overview_rows():
    L = fresh()
    L.load_mission()
    model, ui = build(L, "OVERVIEW")
    rs = rows(model)
    check([cells(r)[0] for r in rs] == ["Mod fights", "Key clashes", "Errors", "Hints", "Performance", "Waiting for the next load",
                                        "What ModMux sees"], "OV-001 the rows: %s" % [cells(r)[0] for r in rs])
    fights, keys, errors, hints, perf, pending, watch = rs
    check(cells(fights)[1] == tx("mm_ov_fights_check", 3) and cells(fights)[3] == "Check", "OV-002 to check: %s" % cells(fights))
    check(lua_list(fights.detail)[-1] == tx("mm_ov_harmless", len(lua_list(L.env.ModMuxTabs.pairList())) - 3), "OV-002 harmless count")
    check(len(lua_list(fights.detail)) == 2 + 3 + 1, "OV-002 the pairs that need a look in the details")
    check(cells(keys)[1] == tx("mm_ov_keys_some", 2) and cells(keys)[3] == "Check", "OV-003 keys: %s" % cells(keys))
    check(cells(errors)[3] == "Broken" and cells(errors)[1] == tx("mm_ov_errors_some", 1, 0), "OV-003 errors: %s" % cells(errors))
    check(cells(hints)[1] == tx("mm_ov_review_some", 1) and cells(hints)[3] == "Check", "OV-003 hints: %s" % cells(hints))
    check(cells(perf)[1].startswith("Slowest: "), "OV-003 performance: %s" % cells(perf))
    check(cells(pending)[1:] == ["Nothing", "", "Fine"] and len(lua_list(pending.actions)) == 0, "OV-010 nothing waits")
    mods = len(lua_list(L.env.ModMuxOrigin.mods))
    check(cells(watch)[1] == tx("mm_ov_watch_count", mods - 1, mods) and cells(watch)[3] == "Check"
          and lua_list(watch.detail)[-1] == L.env.ModMux.earlyText(), "OV-004 %s" % cells(watch))
    opens = [(a.run().gotoTab, a.run().view) for r in rs for a in lua_list(r.actions) if a.id == "open"]
    tabs = L.env.ModMuxTabs
    check(opens == [(tabs.CONFLICTS, tabs.VIEW_PAIRS), (tabs.KEYS, None), (tabs.ERRORS, None), (tabs.REVIEW, None),
                    (tabs.PERFORMANCE, None)], "OV-005 Open: %s" % opens)
    check(lua_list(fights.actions)[0].text == "Open CONFLICTS" and lua_list(fights.actions)[0].slot == 1, "OV-005 Open is the first button")
    L.lua.execute("for i = 1, 20 do Vehicle.draw({}) end")
    L.env.ModMux.checkEvidence()
    L.lua_in_env('''ModMuxErrors.clear() ModMuxErrors.add("warning", "w", "warning", "FS25_PiTools")
        ModMuxKeys.conflicts = {}
        for _, s in pairs(ModMuxPerf.stats) do s.ms = 0 end
        ModMuxPerf.stats.FS25_PiTools.ms = 1.7''')
    model, ui = build(L, "OVERVIEW")
    fights, keys, errors, hints, perf = rows(model)[:5]
    check(cells(fights)[1] == tx("mm_ov_fights_broken", 1, 2) and cells(fights)[3] == "Broken", "OV-002 broken: %s" % cells(fights))
    check(cells(keys)[1:] == ["Nothing", "", "Fine"], "OV-003 no key clashes")
    check(cells(errors)[1] == tx("mm_ov_errors_warn", 1) and cells(errors)[3] == "Check", "OV-003 warnings only")
    L.lua_in_env('''ModMuxErrors.add("error", "x", "error", "FS25_AlphaWheels") ModMuxErrors.add("error", "y", "error", "FS25_BetaHud")
        ModMuxErrors.add("error", "z", "error", "FS25_BetaHud")''')
    errors = rows(build(L, "OVERVIEW")[0])[2]
    lines = lua_list(errors.detail)[2:]
    check(lines == [tx("mm_ov_errorLine", "BetaHud", 2, 0), tx("mm_ov_errorLine", "AlphaWheels", 1, 0),
                    tx("mm_ov_errorLine", "PiTools", 0, 1)] and cells(errors)[1] == tx("mm_ov_errors_some", 2, 1),
          "OV-003 the mods with most errors first: %s" % lines)
    check(cells(perf)[1] == tx("mm_ov_perf_slowest", "PiTools", 1.7) and cells(perf)[3] == "Check", "OV-003 10 %% of 16.7 ms")
    L.lua_in_env("ModMuxPerf.stats.FS25_PiTools.ms = 1.6")
    perf = rows(build(L, "OVERVIEW")[0])[4]
    check(cells(perf)[3] == "Fine", "OV-003 below 10 %")
    L.lua_in_env("ModMuxPerf.installed = false")
    perf = rows(build(L, "OVERVIEW")[0])[4]
    check(cells(perf)[0:2] == ["Performance", tx("mm_ov_perf_off")] and cells(perf)[3] == "Fine", "OV-001 timers off")
    L.lua_in_env("ModMuxPerf.installed = true ModMuxPerf.stats = {} ModMuxPerf.parked = {}")
    titles = [cells(r)[0] for r in rows(build(L, "OVERVIEW")[0])]
    check("Performance" not in titles, "OV-001 no Performance row before a mod was measured: %s" % titles)
    L.lua_in_env("ModMuxErrors.clear() ModMuxReview.findings = {} ModMuxReview.hudFindings = {}")
    rs = rows(build(L, "OVERVIEW")[0])
    check(cells(rs[2])[1:] == ["Nothing", "", "Fine"] and cells(rs[3])[1:] == ["Nothing", "", "Fine"], "OV-003 nothing found: Fine")
    L.lua_in_env("ModMuxScan.conflicts = {}")
    check(cells(rows(build(L, "OVERVIEW")[0])[0])[1:] == ["Nothing", "", "Fine"], "OV-002 no fights")
    leave(L)
    L.lua_in_env("ModMux.suspendLevers()")
    L = Launch(quiet=True, before={})
    L.load_mission()
    rs = rows(build(L, "OVERVIEW")[0])
    check(cells(rs[0]) == ["Safe mode", tx("mm_ov_safe_suspended"), "", "Broken"] and lua_list(rs[0].actions)[0].id == "resume",
          "OV-001 the safe mode row with Levers back on: %s" % cells(rs[0]))
    check(cells(rs[-1])[3] == "Fine", "OV-004 no early mods: Fine")
    req = lua_list(rs[0].actions)[0].run()
    req.onYes()
    check(L.env.ModMux.settings.options.leversSuspended is False, "OV-001 Levers back on")


@test
def overview_pending():
    L = fresh()
    L.lua_in_env('ModMux.settings.hibernate.FS25_BetaHud = true ModMux.settings.categoryRank.hud = {"FS25_BetaHud"} ModMux.saveSettings()')
    L = Launch(quiet=True)
    L.load_mission()
    L.lua_in_env('''local s = ModMux.settings
        s.picks["Vehicle.update"] = {mode = "winner", mod = "FS25_NovaPhysics"}
        s.picks["Vehicle.draw"] = {mode = "shared"}
        s.rank = {"FS25_PiTools", "FS25_ZetaDrive"}
        s.categoryRank.hud = {}
        s.categoryRank.wheels = {"FS25_ZetaDrive"}
        s.hibernate = {FS25_OmegaPlus = true}
        s.options.perfProbes = false
        s.options.leversSuspended = true''')
    lines = lua_list(L.env.ModMuxTabs.pendingLines())
    expected = ["Vehicle: draw: Shared chain", "Vehicle: update: NovaPhysics wins", "Ranking: PiTools > Zeta Drive",
                "Ranking in HUD and menus: -", "Ranking in Wheels: Zeta Drive", "Park OmegaPlus", "Unpark BetaHud", "Timers off",
                "All levers off"]
    check(sorted(lines) == sorted(expected) and lines[:3] == expected[:3], "OV-010 in words: %s" % lines)
    model, ui = build(L, "OVERVIEW")
    pending = row_by(model, "overview:pending")
    check(cells(pending)[1] == tx("mm_ov_pending_some", 9) and cells(pending)[3] == "Check", "OV-010 %s" % cells(pending))
    check(lua_list(pending.detail)[0] == tx("mm_ov_pending_help") and "- Park OmegaPlus" in lua_list(pending.detail),
          "OV-010 the details")
    undo = lua_list(pending.actions)[0]
    check(undo.id == "undo" and undo.slot == 1 and undo.text == "Undo all", "OV-011 Undo all")
    req = undo.run()
    check(req.confirm == tx("mm_confirm_undoAll"), "OV-011 asks first")
    req.onYes()
    check(len(lua_list(L.env.ModMuxTabs.pendingLines())) == 0 and L.env.ModMux.pendingCount() == 0, "OV-011 everything back")
    import xml.etree.ElementTree as ET
    root = ET.parse(os.path.join(FOLDER, "settings.xml")).getroot()
    check([m.get("name") for m in root.findall("hibernate/mod")] == ["FS25_BetaHud"] and root.find("options").get("perfProbes") == "true",
          "OV-011 saved")
    L.lua_in_env('ModMux.applied.rank = {"FS25_PiTools"}')
    check(lua_list(L.env.ModMuxTabs.pendingLines()) == ["Ranking cleared"], "OV-010 Ranking cleared")
    L.lua_in_env('ModMux.applied.rank = {} ModMux.safeReason = "killSwitch" ModMux.safeMode = true ModMux.settings.options.leversSuspended = false')
    L.env.ModMuxTabs.undoPending()
    check(L.env.ModMux.settings.options.leversSuspended is False and lua_list(L.env.ModMuxTabs.pendingLines()) == [],
          "OV-010 OV-011 the levers switch is left alone with the kill switch")


# ---------------------------------------------------------------------------------------------------------------
# The page
# ---------------------------------------------------------------------------------------------------------------

FRAME = r'''
local function fake()
    local e = {elements = {}, textColor = {0.1, 0.2, 0.3, 1}}
    function e:setText(t) self.text = t end
    function e:setVisible(v) self.visible = v end
    function e:setTextColor(r, g, b, a) self.color = {r, g, b, a} end
    function e:setSelected(v) self.selected = v end
    function e:setState(v) self.state = v end
    function e:setTexts(v) self.texts = v end
    function e:setImageFilename(v) self.image = v end
    function e:setImageUVs() end
    function e:reloadData() end
    function e:setSelectedItem(section, index) self.selectedIndex = index end
    function e:setDataSource() end
    function e:setDelegate() end
    return e
end
FAKE = fake
local frame = ModMuxFrame.new()
frame.headerIcon, frame.mainPaging, frame.subHeader, frame.footerText, frame.emptyText = fake(), fake(), fake(), fake(), fake()
frame.detailTitle, frame.rowList = fake(), fake()
frame.colHead, frame.detailLine, frame.mainTabs = {}, {}, {}
for i = 1, 4 do frame.colHead[i] = fake() end
for i = 1, 24 do frame.detailLine[i] = fake() end
for i = 1, 9 do frame.mainTabs[i] = fake() end
frame:initialize()
frame:onGuiSetupFinished()
return frame
'''


@test
def page_register():
    L = fresh()
    L.lua.execute('''PAGES = {}
        local function element(name) return {name = name} end
        local finances = element("finances")
        local paging = {elements = {element("a"), finances, element("b")}, pages = {}}
        for _, e in ipairs(paging.elements) do table.insert(paging.pages, {element = e}) end
        function paging:addElement(e) table.insert(self.elements, e) table.insert(self.pages, {element = e}) end
        function paging:updateAbsolutePosition() end
        function paging:updatePageMapping() end
        InGameMenu = {}
        local menu = {pagingElement = paging, controlIDs = {}, pageFinances = finances, pageFrames = {}}
        function menu:exposeControlsAsFields() end
        function menu:registerPage(frame, position) table.insert(PAGES, position) end
        function menu:addPageTab(frame, icon) TAB_ICON = icon end
        function menu:rebuildTabList() end
        g_gui = {screenControllers = {[InGameMenu] = menu}, loadGui = function(self, path) GUI_PATH = path end}
        MENU = menu''')
    L.load_mission()
    names = [e.name for e in lua_list(L.lua.eval("MENU.pagingElement.elements"))]
    check(names[:2] == ["a", "finances"] and names[2] is None and names[3] == "b" and lua_list(L.g.PAGES) == [3],
          "PAGE-001 right after the finances page: %s" % names)
    check(L.g.TAB_ICON.endswith("gui/modMux_tabIcon.dds") and L.g.GUI_PATH.endswith("gui/ModMuxFrame.xml"), "PAGE-001 the tab icon")
    check("[ModMux] page added to the ESC menu" in lua_list(L.g.PRINTS) and L.env.ModMuxFrame.instance is not None,
          "PAGE-001 added and printed")
    L.env.ModMuxFrame.register()
    check(len(lua_list(L.g.PAGES)) == 1, "PAGE-001 once")
    L = fresh()
    L.lua.execute('InGameMenu = {} g_gui = {screenControllers = {}}')
    L.load_mission()
    check(L.env.ModMuxFrame.instance is None and any("the ESC menu can't take new pages" in x for x in lua_list(L.g.LOGS)),
          "PAGE-001 a warning when the menu can't take pages")
    L = fresh()
    L.lua.execute('InGameMenu = {} g_gui = {screenControllers = {}} g_dedicatedServer = {}')
    L.load_mission()
    check(not any("the ESC menu can't take new pages" in x for x in lua_list(L.g.LOGS)), "PAGE-001 not on a dedicated server")


@test
def page_left():
    L = fresh()
    L.load_mission()
    frame = L.lua_in_env(FRAME)
    L.env.ModMuxFrame.instance = frame
    leave(L)
    check(L.env.ModMuxFrame.instance is None, "PAGE-003 leaving the map lets the page go")
    frame.rebuild = L.lua.eval("function() BUILT = (BUILT or 0) + 1 end")
    L.lua_in_env("ModMux.onReviewChanged()")
    check(not L.g.BUILT, "PAGE-003 a change no longer rebuilds it")


@test
def page_images():
    L = fresh()
    L.load_mission()
    L.lua_in_env(FRAME)
    res = L.lua_in_env('''local G = ModMuxOrigin.G
        local getUVs = G.GuiUtils.getUVs
        G.GuiUtils.getUVs = function(rect, size) UV_SIZE = {rect[3], rect[4], size[1], size[2]} return {0, 0.5, 1, 0.5} end
        local root, a, b, c, d = FAKE(), FAKE(), FAKE(), FAKE(), FAKE()
        root.name, a.name, b.id, c.name, d.name = "root", "mmImg_bg", "mmImg_line", "other", "mmImg_deep"
        for _, e in ipairs({a, b, d}) do e.setImageUVs = function(self, _, ...) self.uvs = {...} end end
        c.elements = {d}
        root.elements = {a, b, c}
        ModMuxFrame.applyImages(root)
        a.image = "kept"
        ModMuxFrame.applyImages(root)
        G.GuiUtils.getUVs = getUVs
        return a.image, b.image, d.image, tostring(c.image), tostring(root.image), table.concat(d.uvs, " "),
            table.concat(UV_SIZE, " ")''')
    ui = (L.env.ModMux.MOD_DIR + "gui/modMux_ui.dds")
    check(res[1:3] == (ui, ui) and res[3:5] == ("nil", "nil"), "PAGE-004 mmImg_ elements (by name or id, nested) get the image: %s"
          % (res,))
    check(res[0] == "kept", "PAGE-004 each element once")
    check(res[5] == "0 0.5 1 0.5" and res[6] == "64 64 64 64", "PAGE-004 the whole 64 px image: %s" % (res,))


@test
def page_tabs():
    L = fresh()
    L.load_mission()
    frame = L.lua_in_env(FRAME)
    tabs = [TEXTS[k] for k in lua_list(L.env.ModMuxTabs.TAB_KEYS)]
    check(tabs == ["OVERVIEW", "CONFLICTS", "KEYS", "ERRORS", "LIVE", "VEHICLE", "PERFORMANCE", "REVIEW", "PROFILES"],
          "PAGE-010 the tabs in order: %s" % tabs)
    check(frame.ui.tab == 1, "PAGE-010 opens on OVERVIEW")
    frame.onFrameOpen(frame)
    texts = [frame.mainTabs[i].text for i in range(1, 10)]
    pairs_look = len([p for p in lua_list(L.env.ModMuxTabs.pairList()) if p.rel in ("overwrites", "mayOverwrite")])
    errors = len([e for e in lua_list(L.env.ModMuxErrors.entries) if e.level == "error" and e.mod.startswith("FS25_")])
    check(texts == ["OVERVIEW", "CONFLICTS (%d)" % pairs_look, "KEYS (2)", "ERRORS (%d)" % errors, "LIVE", "VEHICLE", "PERFORMANCE",
                    "REVIEW (1)", "PROFILES"], "PAGE-011 counts on the tabs: %s" % texts)
    L.lua_in_env('ModMux.settings.dismissed["keys:KB_MOUSE_DEFAULT|KEY_lctrl KEY_g"] = true')
    frame.showTab(frame, 1)
    check(frame.mainTabs[3].text == "KEYS (1)" and lua_list(frame.mainPaging.texts)[2] == "KEYS (1)", "PAGE-011 dismissed ones don't count")
    for i in range(1, 10):
        getattr(frame, "onClickTab%d" % i)(frame)
        check(frame.ui.tab == i and frame.mainTabs[i].selected is True and frame.mainPaging.state == i, "PAGE-010 tab %d opens" % i)
    frame.onClickMainPaging(frame, 2)
    check(frame.ui.tab == 2, "PAGE-010 the paging selector")


@test
def page_buttons():
    L = fresh()
    L.load_mission()
    frame = L.lua_in_env(FRAME)
    slots = [frame.buttonInfos[i].inputAction for i in range(1, 7)]
    check(slots == ["MENU_ACCEPT", "MENU_EXTRA_1", "MENU_EXTRA_2", "MENU_ACTIVATE", "MENU_CANCEL", "MENU_EXTRA_3"],
          "PAGE-020 the slots: %s" % slots)
    frame.showTab(frame, 2)
    shown = lua_list(frame.shownButtons)
    check(shown[0].inputAction == "MENU_BACK", "PAGE-020 the back button first")
    texts = [(b.inputAction, b.text) for b in shown[1:]]
    check(texts == [("MENU_ACCEPT", "Both run"), ("MENU_EXTRA_1", "Let NovaPhysics win"), ("MENU_EXTRA_2", "Let OmegaPlus win"),
                    ("MENU_CANCEL", "Show all (%d more)" % (len(lua_list(L.env.ModMuxTabs.pairList())) - 3)),
                    ("MENU_EXTRA_3", "View: SIMPLE")], "PAGE-020 row and tab buttons in slot order: %s" % texts)
    merged = L.lua_in_env('''local model = {globalActions = {{id = "g1", slot = 1, text = "G1"}, {id = "g3", slot = 3, text = "G3"}}}
        local row = {actions = {{id = "r2", slot = 2}, {id = "r1", slot = 1}, {id = "r1b", slot = 1}}}
        local out = {}
        for _, a in ipairs(ModMuxTabs.actionsFor(model, row)) do table.insert(out, a.id) end
        return table.concat(out, ",")''')
    check(merged == "r1,r2,g3", "PAGE-020 the row's buttons win their slots: %s" % merged)
    frame.onSlotPressed(frame, 1)
    check(L.env.ModMux.settings.picks["Vehicle.draw"].mode == "shared", "PAGE-021 a pressed button runs")
    check(frame.model.rows[1].cells[4].endswith(", set"), "PAGE-021 and the tab is built again")


@test
def page_dialogs():
    L = fresh()
    L.load_mission()
    L.lua_in_env(FRAME)
    res = L.lua_in_env('''local frame = ModMuxFrame.new()
        frame.rebuild = function() end
        frame.showTab = function(self, tab) self.ui.tab = tab end
        DIALOGS = {}
        local answer = false
        YesNoDialog = {show = function(cb, target, text) table.insert(DIALOGS, text) cb(target, answer) end}
        local ran = 0
        frame:handleRequest({confirm = "Sure?", onYes = function() ran = ran + 1 end})
        answer = true
        frame:handleRequest({confirm = "Sure?", onYes = function() ran = ran + 1 end})
        local typed
        TextInputDialog = {show = function(cb, target, default, prompt, title, max, okText)
            INPUT = {default, prompt, max, okText} cb(target, "Typed", true) end}
        frame:handleRequest({askText = "Name?", default = "Profile 1", onText = function(t) typed = t end})
        local G = ModMuxOrigin.G
        local saved, savedG = TextInputDialog, G.TextInputDialog
        TextInputDialog, G.TextInputDialog = nil, nil
        local fallback
        frame:handleRequest({askText = "Name?", default = "Profile 9", onText = function(t) fallback = t end})
        TextInputDialog, G.TextInputDialog = saved, savedG
        InfoDialog = {show = function(text) table.insert(DIALOGS, "info:" .. text) end}
        frame:handleRequest({info = "Hello"})
        frame:handleRequest({gotoTab = ModMuxTabs.CONFLICTS, view = ModMuxTabs.VIEW_ADVANCED})
        return ran, #DIALOGS, typed, INPUT[1], INPUT[3], INPUT[4], fallback, DIALOGS[#DIALOGS], frame.ui.tab, frame.ui.view''')
    check(res == (1, 3, "Typed", "Profile 1", 40, "Save", "Profile 9", "info:Hello", 2, 4), "PAGE-021 the dialogs: %s" % (res,))


@test
def page_list_and_details():
    L = fresh()
    L.load_mission()
    frame = L.lua_in_env(FRAME)
    frame.showTab(frame, 2)
    frame.onListSelectionChanged(frame, frame.rowList, 1, 2)
    second = frame.selectedId
    frame.rebuild(frame)
    check(frame.selectedId == second and frame.rowList.selectedIndex == 2, "PAGE-030 the selected row is kept")
    frame.showTab(frame, 8)
    check(frame.selectedId == frame.model.rows[1].id, "PAGE-030 else the first row")
    check(frame.emptyText.visible is False and frame.colHead[1].text == "Finding" and frame.subHeader.text == frame.model.subHeader
          and frame.footerText.text == frame.model.footer, "PAGE-030 heads, line above, footer, no empty text")
    frame.showTab(frame, 5)
    L.lua_in_env("ModMuxLive.list = {}")
    frame.rebuild(frame)
    check(frame.emptyText.visible is True and frame.emptyText.text == tx("mm_empty_live"), "PAGE-030 the empty text without rows")
    wrap = lambda text, width: lua_list(L.env.ModMuxFrame.wrap(text, width))
    check(wrap("aaa bbb ccc ddd", 7) == ["aaa bbb", "  ccc", "  ddd"], "PAGE-031 wrapped at spaces, indented two more: %s"
          % wrap("aaa bbb ccc ddd", 7))
    check(wrap("  - xx yy", 7) == ["  - xx", "    yy"], "PAGE-031 keeps the indent: %s" % wrap("  - xx yy", 7))
    check(wrap("abcdefghij", 4) == ["abcd", "  ef", "  gh", "  ij"], "PAGE-031 long words cut: %s" % wrap("abcdefghij", 4))
    check(wrap("", 5) == [""], "PAGE-031 an empty line")
    lines = L.lua_in_env('''local row = {detail = {}}
        for i = 1, 30 do table.insert(row.detail, "line " .. i) end
        return ModMuxFrame.detailLines(row, 24, 60)''')
    lines = lua_list(lines)
    check(len(lines) == 24 and lines[22] == "line 23" and lines[23] == "...", "PAGE-031 24 lines, the last ...")
    frame.showTab(frame, 2)
    detail = [frame.detailLine[i].text for i in range(1, 25)]
    check(all(len(x) <= 60 for x in detail) and any(x for x in detail), "PAGE-031 the panel lines hold 60 characters")
    colors = lua_dict(L.env.ModMuxFrame.COLORS)
    check({k: lua_list(v) for k, v in colors.items()} == {"good": [0.47, 0.70, 0.06, 1], "warn": [0.91, 0.69, 0.13, 1],
                                                          "bad": [0.89, 0.36, 0.30, 1], "dim": [0.55, 0.55, 0.55, 1]},
          "PAGE-032 the colors")
    res = L.lua_in_env('''local frame = ModMuxFrame.new()
        frame.model = {rows = {{cells = {"a", "b", "c", "d"}, colors = {nil, "bad", nil, nil}}}}
        local cell = {attrs = {}}
        function cell:getAttribute(name) self.attrs[name] = self.attrs[name] or FAKE() return self.attrs[name] end
        frame:populateCellForItemInSection(nil, 1, 1, cell)
        local red = cell.attrs.c2.color
        frame.model.rows[1].colors = {}
        frame:populateCellForItemInSection(nil, 1, 1, cell)
        local back = cell.attrs.c2.color
        return cell.attrs.c1.text, red[1], red[2], back[1], back[2]''')
    check(res == ("a", 0.89, 0.36, 0.1, 0.2), "PAGE-032 a color, and the element's own color back: %s" % (res,))


@test
def page_refresh():
    L = fresh()
    L.load_mission()
    frame = L.lua_in_env(FRAME)
    L.lua_in_env('''BUILDS = 0
        local build = ModMuxTabs.build
        ModMuxTabs.build = function(ui) BUILDS = BUILDS + 1 return build(ui) end''')
    builds = lambda: L.env.BUILDS
    frame.showTab(frame, 6)
    n = builds()
    frame.update(frame, 499)
    check(builds() == n, "PAGE-033 not before 500 ms")
    frame.update(frame, 1)
    check(builds() == n + 1, "PAGE-033 VEHICLE every 500 ms")
    frame.showTab(frame, 7)
    n = builds()
    frame.update(frame, 500)
    check(builds() == n + 1, "PAGE-033 PERFORMANCE too")
    frame.showTab(frame, 2)
    n = builds()
    frame.update(frame, 5000)
    check(builds() == n, "PAGE-033 other tabs are not rebuilt by time")
    L.env.ModMuxFrame.instance = frame
    n = builds()
    L.lua_in_env('ModMuxReview.onHudScan({})')
    check(builds() == n + 1, "PAGE-033 a HUD scan that ends rebuilds the open page")
    L.lua_in_env('''ModMuxTabs.tabTexts = (function(f) return function() TABTEXTS = (TABTEXTS or 0) + 1 return f() end end)(ModMuxTabs.tabTexts)''')
    frame.showTab(frame, 6)
    t = L.env.TABTEXTS
    frame.update(frame, 500)
    check(L.env.TABTEXTS == t, "PAGE-033 a live tab's rebuilds don't redo the tab texts")
    frame.showTab(frame, 2)
    frame.rebuild(frame)
    check(L.env.TABTEXTS == t + 2, "PAGE-033 other tabs redo them every build")


@test
def page_footer():
    L = fresh()
    L.load_mission()
    f = lambda: L.env.ModMuxTabs.footer()
    check(f() == (tx("mm_footer_ok"), None), "PAGE-034 nothing waits")
    L.lua_in_env('ModMux.settings.rank = {"FS25_PiTools"}')
    check(f() == (tx("mm_footer_pending", 1), "warn"), "PAGE-034 changes wait: %s" % (f(),))
    for reason in ["killSwitch", "lastLaunch", "abnormal", "suspended"]:
        L.lua_in_env('ModMux.safeMode = true ModMux.safeReason = "%s" ModMux.settings.options.leversSuspended = true' % reason)
        check(f() == (tx("mm_footer_safe_" + reason), "bad"), "PAGE-034 safe mode %s" % reason)
    L.lua_in_env('ModMux.settings.options.leversSuspended = false')
    check(f() == (tx("mm_footer_safeResumed"), "bad"), "PAGE-034 resumed")
    L.lua_in_env('ModMux.safeReason = "killSwitch"')
    check(f() == (tx("mm_footer_safe_killSwitch"), "bad"), "PAGE-034 the kill switch stays")


finish()

"""(0.109) The bait room, and a beast set down by an open gate.

  * lua/ai-bait.lua on drawn ground: where the room fits and where not, the whole build a step at a
    time judged by the map, the table broken, a trap sprung, the dry run;
  * brain/planner_bait.py: off by default, only in quiet times, its parts ordered;
  * the bench: beast_surface's `near`, the scenarios beast_gate and beast_bait, the run's own settings;
  * ai-lure's `destroyer`, which read a caste flag DF has not.

What only a game can say: whether a beast goes for the table. The game's side is faked here.

    python tests/test_109_beast_bait.py
"""

from __future__ import annotations

import ast
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import features  # noqa: E402
import planner_bait as PB  # noqa: E402
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_times as ST  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

features.load()

SIM = r"""
local src, feat = ...
local W = {tiles = {}, bld = {}, orders = {}, tick = 1000000, store = {}, mech = 9, dangers = {}, group = 1, asked = 0}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
W.k = k
-- open ground at z 100, soil under it, the fort's way in at 100, 100
function W.get(x, y, z)
    if W.unread then return nil end
    local t = W.tiles[k(x, y, z)]
    if t then return t end
    if z == 100 then return {shape = 'FLOOR', material = 'GRASS_DARK', outside = true} end
    if z < 100 then return {shape = 'WALL', material = 'SOIL', hidden = true} end
    return {shape = 'EMPTY', material = 'AIR', outside = true}
end
function W.set(x, y, z, shape, more)
    local t = {shape = shape, material = 'SOIL'}
    for a, b in pairs(more or {}) do t[a] = b end
    W.tiles[k(x, y, z)] = t
end
local env = setmetatable({}, {__index = _G})
env.reqscript = function(n) error('no ' .. n) end
assert(load(src, 'ai-bait', 't', env))()
local G = env.GAME
local function copy(v) if type(v) ~= 'table' then return v end local o = {} for a, b in pairs(v) do o[a] = copy(b) end return o end
G.tick = function() return W.tick end
G.read = function(x, y, z) return copy(W.get(x, y, z)) end
G.forbid = function() end
G.load = function() return copy(W.store) end
G.save = function(d) W.store = copy(d) end
G.anchors = function() if W.unmapped then return nil end return {{x = 100, y = 100, z = 99}} end
G.home = function() return 1 end
G.group = function() return W.group end
G.free_ground = function() return true end
G.dangers = function() if W.dangers == 'unread' then error('x') end return W.dangers end
G.mechanisms = function() return W.mech end
G.tables = function() return 1 end
G.cages = function() return 4 end
G.look = function(kind, p) return copy((W.bld[k(p.x, p.y, p.z)] or {})[kind]) end
G.unit = function(id) return id == 7 and {name = 'Cyclops', great = true, pos = W.beast} or nil end
G.dig = function(cells, dry)
    if dry then return true end
    for _, c in ipairs(cells) do
        local t = copy(W.get(c.x, c.y, c.z)); t.designated = true; W.tiles[k(c.x, c.y, c.z)] = t
        table.insert(W.orders, c)
    end
    return true
end
G.build = function(text, p, dry)
    if dry then return true end
    W.bld[k(p.x, p.y, p.z)] = text == 't' and {bait = {built = false}} or {trap = {built = false}}
    if text == 'Tc' then W.mech = W.mech - 1 end
    return true
end
function W.work()
    local shapes = {j = 'STAIR_DOWN', u = 'STAIR_UP', d = 'FLOOR'}
    for _, c in ipairs(W.orders) do W.set(c.x, c.y, c.z, shapes[c.key], {outside = c.key == 'j'}) end
    W.orders = {}
    for _, b in pairs(W.bld) do for kind, v in pairs(b) do v.built = true if kind == 'trap' and not W.no_cages then v.loaded = true end end end
end
W.env = env
local fenv = setmetatable({reqscript = function(n) assert(n == 'ai-bait') return env end}, {__index = _G})
assert(load(feat, 'ai-feat-bait', 't', fenv))()
W.F = fenv.FEATURE
return W
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / n).read_text(encoding="utf-8") for n in ("ai-bait.lua", "ai-feat-bait.lua")]
    return lua, lua.execute(SIM, *src)


def back(v):
    if type(v).__name__ != "_LuaTable":
        return v
    keys = list(v.keys())
    return [back(v[k]) for k in sorted(keys)] if keys and all(isinstance(k, int) for k in keys) else {k: back(v[k]) for k in keys}


def act(lua, W, **kw):
    return back(W.F.actions.bait_room(lua.table_from(kw)))


def sec(W):
    return back(W.F.sections.bait())


def built():
    lua, W = world()
    for _ in range(3):
        assert act(lua, W)["ok"] is True
        W.work()
    assert sec(W)["state"] == "ready", sec(W)
    return lua, W


@test("lua: the dry run names the stair, four traps and the table, what it needs, and changes nothing")
def _():
    lua, W = world()
    r = act(lua, W, dry_run=True)
    assert r["ok"] and r["dry_run"] and len(r["traps"]) == 4, r
    assert r["needs"] == {"mechanisms": 4, "cages": 4, "tables": 1} and r["digs"] == 7
    st, far = r["stair"], r["bait"]
    assert max(abs(st["x"] - 100), abs(st["y"] - 100)) == 12 and st["z"] == 100
    assert far["z"] == 99 and abs(far["x"] - st["x"]) + abs(far["y"] - st["y"]) == 5
    # the traps lie on every tile between them
    line = [(t["x"], t["y"], t["z"]) for t in r["traps"]]
    dx, dy = (far["x"] - st["x"]) // 5, (far["y"] - st["y"]) // 5
    assert line == [(st["x"] + dx * i, st["y"] + dy * i, 99) for i in range(1, 5)]
    assert not back(W.store) and len(W.orders) == 0 and sec(W)["state"] == "none"


@test("lua: dug, the traps placed, the table last, once every trap is armed: each once the one before stands; then ready; nothing more is asked")
def _():
    lua, W = world()
    r = act(lua, W)
    assert r["stage"] == "dig" and r["tiles"] == 7
    assert sorted(o["key"] for o in back(W.orders)) == ["d"] * 5 + ["j", "u"]
    r = act(lua, W)
    assert r["ok"] is False and r["waiting"] and "being dug" in r["error"]
    W.work()
    assert act(lua, W)["stage"] == "traps"
    assert sec(W)["state"] == "building"
    W.no_cages = True
    W.work()
    s = sec(W)
    assert s["stage"] == "cages" and s["traps"] == {"planned": 4, "built": 4, "loaded": 0, "full": 0}, s
    assert act(lua, W)["waiting"] and sec(W)["bait"] is False, "a bait before the traps are armed"
    W.no_cages = False
    W.work()
    assert act(lua, W)["stage"] == "bait"
    W.work()
    assert sec(W)["state"] == "ready" and act(lua, W)["nothing"] is True
    assert W.mech == 5


@test("lua: the table broken: set again; a beast in a trap: written down once, and kept when the full cage is gone")
def _():
    lua, W = built()
    p = back(W.env.parts(W.store.site))
    key = lambda c: f"{c['x']},{c['y']},{c['z']}"           # noqa: E731
    W.bld[key(p["bait"])] = None
    s = sec(W)
    assert s["state"] == "building" and s["stage"] == "bait" and s["bait"] is False
    assert act(lua, W)["stage"] == "bait"
    W.work()
    W.beast = lua.table_from(p["traps"][0])
    assert back(W.env.bench(lua.table_from([7])))["inside"] == [7]
    W.bld[key(p["traps"][0])]["trap"] = lua.table_from({"built": True, "caught": 7})
    for _ in range(2):
        s = sec(W)
        assert s["traps"]["full"] == 1 and [c["id"] for c in s["caught"]] == [7] and s["caught"][0]["great"], s
    assert s["state"] == "building" and s["stage"] == "cages", "a full trap is not armed"
    W.bld[key(p["traps"][0])]["trap"] = lua.table_from({"built": True})
    s = sec(W)
    assert s["stage"] == "cages" and s["caught"][0]["name"] == "Cyclops", s


@test("lua: no place: an aquifer or water under or beside it, a hole, a dug room or a cavern next to it; "
      "never nearer than 12 tiles; nothing read: nothing dug")
def _():
    lua, W = world()
    site = {"x": 88, "y": 100, "z": 100, "dx": -1, "dy": 0}
    fault = lambda: W.env.site_fault(W.env.GAME.read, W.env.GAME.forbid, lua.table_from(site))       # noqa: E731
    assert fault() is None
    for at, shape, more, word in (((86, 100, 99), "WALL", {"aquifer": True}, "aquifer"), ((86, 101, 99), "FLOOR", {}, "open space"),
                                  ((86, 101, 99), "WALL", {"designated": True}, "dig already ordered beside"),
                                  ((86, 101, 99), "WALL", {"material": "CONSTRUCTION"}, "built wall beside"),
                                  ((83, 100, 99), "WALL", {"feature": True}, "cavern"), ((82, 99, 99), "WALL", {"liquid": True}, "water"),
                                  ((85, 100, 100), "EMPTY", {}, "hole"), ((85, 100, 100), "FLOOR", {"building": True}, "building"),
                                  ((88, 100, 100), "FLOOR", {"outside": False}, "open ground")):
        W.set(*at, shape, lua.table_from(more))
        assert word in str(fault()), (at, fault())
        W.tiles[W.k(*at)] = None
    assert fault() is None
    W.unread = True
    r = act(lua, W)
    assert r["ok"] is False and len(W.orders) == 0
    lua, W = world()
    W.unmapped = True
    assert act(lua, W)["waiting"] and not back(W.store)
    lua, W = world()
    W.group = 2                                             # the gates shut: no lasting refusal
    r = act(lua, W)
    assert r["waiting"] and "gates" in r["error"] and not back(W.store), r


@test("lua: a danger within 40 tiles, or dangers that can't be read: nothing is dug or built; a place spoilt since: another is looked for")
def _():
    lua, W = world()
    W.dangers = lua.table_from([lua.table_from({"name": "Giant", "d": 30})])
    r = act(lua, W)
    assert r["waiting"] and "Giant" in r["error"] and len(W.orders) == 0
    W.dangers = "unread"
    assert act(lua, W)["waiting"] and len(W.orders) == 0
    W.dangers = lua.table()
    p = back(W.env.parts(W.store.site))
    c = p["traps"][2]
    W.set(c["x"], c["y"], c["z"], "FLOOR")                  # someone dug there: not all seven are to do any more
    r = act(lua, W)
    assert r["ok"] is True and r["tiles"] == 6              # (its own half-dug room is gone on with)
    for t in W.tiles.values():
        t.designated = None                                 # the marks taken off
    W.set(p["bait"]["x"], p["bait"]["y"], p["bait"]["z"], "WALL", lua.table_from({"warm": True}))
    n = len(W.orders)
    r = act(lua, W)
    assert r["rejected"] and "warm" in r["error"] and len(W.orders) == n and sec(W)["retry_ticks"] > 0, r
    lua, W = world()
    W.dangers = lua.table_from([lua.table_from({"name": "Giant", "d": 30})])
    act(lua, W)
    b = back(W.env.parts(W.store.site))["bait"]
    W.dangers = lua.table()
    W.set(b["x"], b["y"], b["z"], "WALL", lua.table_from({"aquifer": True}))
    r = act(lua, W)
    assert r["rejected"] and "place is taken" in r["error"] and sec(W)["retry_ticks"] == 0, r
    assert act(lua, W)["ok"] is True


@test("lua: the game's side: the dig goes a level at a time and whole; a full cage names its unit; a lever is no cage trap; "
      "caverns are no anchors; the walk area most citizens stand in")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    r = lua.execute("""
        local env = setmetatable({}, {__index = _G})
        local digs, at = {}, nil
        env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        local function trap(kind, items) return {trap_type = kind, contained_items = items, getType = function() return 9 end,
            getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end} end
        local function cage(u) return {item = {unit = u, getType = function() return 5 end}} end
        env.df = {building_type = {[9] = 'Trap', [2] = 'Table'}, trap_type = {CageTrap = 4, Lever = 0}, item_type = {CAGE = 5},
                  general_ref_type = {CONTAINS_UNIT = 3}}
        env.dfhack = {buildings = {findAtTile = function() return at end},
            items = {getGeneralRef = function(it) return it.unit and {unit_id = it.unit} or nil end},
            maps = {getWalkableGroup = function(p) return p.x end}}
        local mods = {['ai-builder'] = {qf_try = function(mode, cells, z, x, y, dry, need) table.insert(digs, {z, #cells, need, cells[1].text, dry}) return true end},
            ['ai-gates'] = {GATES = {scanned = true, entrances = {{kind = 'cavern', x = 1, y = 1, z = 1}, {kind = 'surface', x = 5, y = 6, z = 7}}}},
            ['ai-util'] = {citizens = function() return {{pos = {x = 0}}, {pos = {x = 0}}, {pos = {x = 0}}, {pos = {x = 4}}, {pos = {x = 4}}, {pos = {x = 8}}} end}}
        env.reqscript = function(n) return mods[n] or error(n) end
        assert(load(..., 'ai-bait', 't', env))()
        local G = env.GAME
        G.dig({{x = 1, y = 1, z = 9, key = 'j'}, {x = 1, y = 1, z = 8, key = 'u'}, {x = 2, y = 1, z = 8, key = 'd'}}, false)
        local p = {x = 1, y = 1, z = 8}
        at = trap(4, {cage(77)}) local full = G.look('trap', p)
        at = trap(4, {cage()}) local empty = G.look('trap', p)
        at = trap(0, {}) local lever = G.look('trap', p)
        local a = G.anchors()
        return {digs = digs, full = full, empty = empty, lever = lever or 'none', bait = G.look('bait', p) or 'none', a = a, home = G.home()}
        """, (ROOT / "lua/ai-bait.lua").read_text(encoding="utf-8"))
    r = back(r)
    assert sorted(d[:4] for d in r["digs"]) == [[8, 2, 2, "u"], [9, 1, 1, "j"]], r["digs"]
    assert r["full"] == {"built": True, "caught": 77} and r["empty"] == {"built": True, "loaded": True}
    assert r["lever"] == "none" and r["bait"] == "none" and r["a"] == [{"x": 5, "y": 6, "z": 7}] and r["home"] == 4


@test("lua: a half-dug room whose marks are taken off every time is given up, not ordered for ever; a date gone back: tried again")
def _():
    lua, W = world()
    act(lua, W)
    top = back(W.env.parts(W.store.site))["top"]
    W.set(top["x"], top["y"], top["z"], "STAIR_DOWN")
    asked = 0
    for _ in range(20):
        for t in W.tiles.values():
            t.designated = None
        r = act(lua, W)
        asked += r["ok"] is True
        if r.get("rejected"):
            break
    assert asked == 5 and r["rejected"] and sec(W)["state"] == "refused", (asked, r)
    W.tick = 5
    assert sec(W)["retry_ticks"] == 0


@test("lua: the bench's catch is written down the tick the beast is caged, before a hauler takes the cage")
def _():
    lua, W = built()
    lua.execute("""local W = ...
        W.timers = {}
        W.u = {flags1 = {caged = false}}
        W.env.df = {unit = {find = function() return W.u end}}
        W.env.dfhack = {units = {isDead = function() return false end}, timeout = function(n, _, f) table.insert(W.timers, f) end}
        W.beat = function() local l = W.timers W.timers = {} for _, f in ipairs(l) do f() end return #W.timers end""", W)
    W.env.follow_catch(7)
    assert W.beat() == 1 and "caught" not in {k for k, v in sec(W).items() if v}
    k = back(W.env.parts(W.store.site))["traps"][0]
    W.u.flags1.caged = True
    W.bld[f"{k['x']},{k['y']},{k['z']}"]["trap"] = lua.table_from({"built": True, "caught": 7})
    assert W.beat() == 0
    W.bld[f"{k['x']},{k['y']},{k['z']}"]["trap"] = lua.table_from({"built": True, "loaded": True})
    assert [c["id"] for c in back(W.env.bench(lua.table_from([7])))["caught"]] == [7]


@test("lua: a cage pocket on record does not open for a beast that breaks its inner door")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    got = lua.execute("""
        local env = setmetatable({}, {__index = _G})
        local rec, level = {x = 1, y = 1, z = 1, beast = 7, immune = false, tiles = {}, traps = {}}, 2
        env.reqscript = function(n) if n == 'ai-util' then return {site_get = function() return {lures = {['1,1,1'] = rec}} end,
            now_tick = function() return 1 end, citizens = function() return {} end} end error(n) end
        env.dfhack = {units = {getCitizens = function() return {} end}, buildings = {findAtTile = function() end}}
        env.xyz2pos = function() return {} end
        env.df = {unit = {find = function() return {race = 1, caste = 0} end}, creature_raw = {find = function()
            return {caste = {[0] = {misc = {buildingdestroyer = level}}}} end}}
        assert(load(..., 'ai-lure', 't', env))()
        env.lure_row = function() return {phase = 'ready', built = true, inner = {shut = true}} end
        local a = env.lure_open('1,1,1', true).error
        level = 0
        return {a, env.lure_open('1,1,1', true).error}""", (ROOT / "lua/ai-lure.lua").read_text(encoding="utf-8"))
    assert "breaks doors" in got[1] and "breaks doors" not in got[2], (got[1], got[2])


# --- the brain --------------------------------------------------------------------------------

def st(bait, **kw):
    s = {"date": {"year": 255, "tick": 50_000, "season": "spring"}, "dwarves": {"total": 90, "adults": 80}, "settings": {},
         "civ_alert": False, "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0},
         "stocks": {"food": 900, "drink": 900}, "orders": [], "bait": bait, "buildings": {},
         "entrances": {"entrances": [{"id": 1, "kind": "surface", "sealed": True}]}}
    s.update(kw)
    return s


def run(s, citizens=90, memory=None, **cfg):
    m = memory or Memory()
    m.ext = getattr(m, "ext", None) or {}
    props, notes = [], []
    young, short = PB.young_fort, PB._links_short
    PB.young_fort, PB._links_short = lambda *_a: False, lambda s: s.get("short", 0)
    try:
        PB.build(s, features.context(s, m, dict(PLANNER_CONFIG, bait_on=True, **cfg), {}, citizens, {}), props, notes)
    finally:
        PB.young_fort, PB._links_short = young, short
    return props, notes


@test("brain: taken whole, off by default; the bridge's list has it too")
def _():
    assert "bait" in features.FEATURES, features.ERRORS.get("bait")
    assert PLANNER_CONFIG["bait_on"] is False and "bait" not in features.active(dict(PLANNER_CONFIG))
    assert "'bait'" in (ROOT / "lua/ai-bridge-features.lua").read_text(encoding="utf-8")


@test("brain: a step in quiet times only: not with an alarm, a threat, no gate that shuts, few dwarves, no section")
def _():
    none = {"state": "none"}
    p, _n = run(st(none))
    assert [(x.rule, x.action) for x in p] == [("bait_room", {"type": "bait_room"})]
    assert not run(st(none, civ_alert=True))[0] and not run(st(none, civ_alert=None))[0]
    assert not run(st(none, others_on_map={"threats": [{"id": 1}], "threats_that_can_reach_dwarves": 1}))[0]
    assert not run(st(none, others_on_map={}))[0]
    assert not run(st(none, entrances={"entrances": [{"id": 1, "kind": "surface", "sealed": False}]}))[0]
    assert not run(st(none, entrances={"entrances": [{"id": 1, "kind": "surface", "sealed": True},
                                                      {"id": 2, "kind": "surface", "sealed": False}]}))[0]
    assert not run(st(none), citizens=11)[0] and run(st(none), citizens=11, bait_min_citizens=7)[0]
    for d in ({}, None, {"error": "x"}, {"state": "ready"}):
        assert run(st(d)) == ([], []), d
    p, n = run(st({"state": "refused", "why": "an aquifer", "retry_ticks": 9}))
    assert not p and "an aquifer" in n[0]


@test("brain: what it lacks is ordered once; the gates' levers have the mechanisms first; a step under way is asked for once a day")
def _():
    p, _n = run(st({"state": "building", "stage": "bait", "bait": False, "tables": 0}))
    assert [x.action.get("recipe") for x in p] == ["stone_table"]
    traps = {"state": "building", "stage": "traps", "missing": 4, "mechanisms": 1}
    p, _n = run(st(traps))
    assert [x.rule for x in p] == ["bait_parts", "bait_room"] and p[0].action["amount"] == 3
    assert [x.rule for x in run(st(traps, short=2))[0]] == ["bait_parts"]
    assert [x.rule for x in run(st(dict(traps, mechanisms=0)))[0]] == ["bait_parts"]
    cages = {"state": "building", "stage": "cages", "cages": 1, "traps": {"built": 4, "loaded": 0, "full": 1}}
    p, _n = run(st(cages))
    assert [x.action for x in p] == [{"type": "work_order", "recipe": "wooden_cage", "amount": 2}]
    m, s = Memory(), st({"state": "building", "stage": "dig", "wait": "being dug"})
    assert run(s, memory=m)[0] and not run(s, memory=m)[0]


@test("brain: one that avoids traps is told of; the journal has a line when it changes")
def _():
    kz = {"threats": [{"id": 5, "name": "Gopet", "great": True, "trapavoid": True}]}
    _p, n = run(st({"state": "ready"}, killzones=kz))
    assert "Gopet avoids traps" in n[0]
    m = Memory()
    m.ext = {}
    assert not PB.journal(st({"state": "none"}), m)
    assert PB.journal(st({"state": "building", "stage": "dig"}), m) and not PB.journal(st({"state": "building", "stage": "dig"}), m)
    assert PB.journal(st({"state": "ready", "caught": [{"id": 7}]}), m)[0]["caught"] == [{"id": 7}]


# --- the bench ---------------------------------------------------------------------------------

def quiet(*_a):
    pass


@test("bench: both can pass, fail and be void; the bait room is waited for, and one never ready is void with why")
def _():
    for name in ("beast_gate", "beast_bait"):
        for how in ("pass", "fail", "void"):
            r = SF.play(name, how, log=quiet)
            assert r["outcome"] == how, (name, how, r["reasons"])
    r = SF.play("beast_bait", "void", log=quiet)
    assert "not ready in 60 days (building, traps)" in r["reasons"][0] and r.get("staged") is None, r["reasons"]
    r = SF.play("beast_bait", "pass", log=quiet)
    assert "caught in the bait room" in [e["what"] for e in r["timeline"]]
    assert ST.estimate("beast_bait", SD.SCENARIOS["beast_bait"], None, [])[0] > 5      # (0.117: hurried on; 14 and more until then)


def judged(rows, days=10):
    """rows(day) -> (the staged unit's row, the room's facts)"""
    b = {"year": 251, "tick": 3000, "citizens": [1, 2, 3], "soldiers": [], "outside": [], "entrances": [], "staged": []}
    tr = SD.Track(SD.SCENARIOS["beast_bait"], {"units": [900]}, b)
    for i in range(1, days * 10 + 1):
        u, room = rows(i / 10)
        tr.update({**b, "tick": 3000 + i * 120, "staged": [{"id": 900, "found": True, "dead": False, "active": True, "reach": False, **u}],
                   **({"bait": room} if room else {})})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == days * 10)
        if got:
            return got
    return None


@test("the judge: only a catch in the room passes; caged elsewhere, killed, walked off or unread is void; ignored fails")
def _():
    room = {"state": "ready", "bait": True, "inside": [], "caught": []}
    assert judged(lambda d: ({"held": d > 2}, dict(room, caught=[{"id": 900}] if 2 < d < 2.4 else [])))[0] == "pass"
    for u, word in (({"held": True}, "caged, but not"), ({"dead": True}, "killed"), ({"active": False}, "walked off")):
        got = judged(lambda d, u=u: (u if d > 2 else {}, room))
        assert got[0] == "void" and word in got[1][0], got
    assert judged(lambda d: ({}, None))[0] == "void"
    got = judged(lambda d: ({}, room))
    assert got[0] == "fail" and "never went into" in got[1][0], got
    for u in ({"dead": True}, {"held": True}):              # it stood at the table: every trap was crossed
        got = judged(lambda d, u=u: (u if d > 4 else {}, dict(room, bait=d < 3)))
        assert got[0] == "fail" and "broke the table" in got[1][0], got
    got = judged(lambda d: ({}, dict(room, inside=[900], bait=d < 3)))
    assert got[0] == "fail" and "no trap held it" in got[1][0], got


def gate_run(reach, alarm_at=100, placed=0, name="beast_gate"):
    """14 days beside the gate; reach(day); the alarm and the placing so many ticks after the base facts."""
    b = {"year": 251, "tick": 3000, "citizens": [1, 2, 3], "soldiers": [], "outside": [], "entrances": [{"id": 1, "shut": False}],
         "staged": []}
    tr = SD.Track(SD.SCENARIOS[name], {"units": [900], "year": 251, "tick": 3000 + placed}, b)
    for i in range(1, 141):
        d = i / 10
        tr.update({**b, "tick": 3000 + placed + i * 120, "alarm": placed + i * 120 >= alarm_at,
                   **({"alarm_at": {"year": 251, "tick": 3000 + alarm_at}} if placed + i * 120 >= alarm_at else {}),
                   "staged": [{"id": 900, "found": True, "dead": False, "active": True, "reach": reach(d)}]})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == 140)
        if got:
            return got
    return None


@test("the judge: a gate shut only for the last look is no pass, by either beast; shut out three days is")
def _():
    for name in ("beast_gate", "beast_surface"):
        got = gate_run(lambda d: d < 13.95, name=name)
        assert got[0] == "fail" and "shut out for only" in got[1][0], (name, got)
        assert gate_run(lambda d: d < 10.5, name=name)[0] == "pass", name
        got = gate_run(lambda d: round(d * 10) % 2 == 0 and d < 14 or d < 1, name=name)
        assert got[0] == "fail", (name, got)               # (open at every other look)


@test("the judge: the alarm's 300 ticks run from the placing, not from the look before it")
def _():
    assert gate_run(lambda d: d < 1, alarm_at=350, placed=250)[0] == "pass"
    assert gate_run(lambda d: d < 1, alarm_at=600, placed=250)[0] == "fail"


@test("bench: a scenario's own settings reach that run's planner only; an unknown one is an error; no file changes nothing")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        cfg = dict(PLANNER_CONFIG)
        assert SB.run_config(tmp, cfg) == {} and SB.run_config(None, cfg) == {} and cfg == PLANNER_CONFIG
        (Path(tmp) / SB.RUN_CONFIG).write_text(json.dumps(SD.SCENARIOS["beast_bait"]["config"]))
        import digest
        real = digest._normalize
        try:
            SB.run_config(tmp, cfg)
        finally:
            digest._normalize = real
        assert cfg["bait_on"] is True and PLANNER_CONFIG["bait_on"] is False
        (Path(tmp) / SB.RUN_CONFIG).write_text('{"bait_onn": true}')
        try:
            SB.run_config(tmp, cfg)
            raise AssertionError("taken")
        except KeyError:
            pass
    import planner  # noqa: F401  (0.111: with the features' settings, as the game's planner has them)
    for sc in SD.SCENARIOS.values():
        assert not {k for k in sc.get("config", {}) if not k.startswith("rules.")} - set(PLANNER_CONFIG)      # (0.117: the Rules tab's)


# the bench's Lua over the first set's fake game (read, not imported: importing runs its tests)
_WORLD = next(n.value.value for n in ast.parse((ROOT / "tests/test_106_scenario.py").read_text(encoding="utf-8")).body
              if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LUA_WORLD")


def bench_world(bait=None, avoid=False):
    need_lua()
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    lua = LuaRuntime(unpack_returned_tuples=True)
    H = lua.table()
    install(lua, H)
    env, w = lua.execute(_WORLD, __import__("lua_modules_util").hub_src("ai-feat-scenario.lua"), H)
    w.decode = lambda t: lua.table_from(json.loads(t))
    tmp = tempfile.mkdtemp(prefix="dfai-bait-")
    w.save_path = tmp
    w.site["ai-overseer/run"] = lua.table_from({"id": "any"})
    (Path(tmp) / "ai-scenario.json").write_text(json.dumps({"copy": "AI Run X", "run_id": "r1"}))
    lua.execute("""local env, w, avoid = ...
        local old = env.reqscript
        env.reqscript = function(n) if n ~= 'ai-bait' then return old(n) end
            if not w.bait then error('none') end
            return {bench = function() return w.bait end} end
        for _, c in ipairs(env.df.global.world.raws.creatures.all) do
            c.caste = {{flags = {TRAPAVOID = avoid}, misc = {buildingdestroyer = 2}}}
        end
        local G = w.G.GATES.entrances[1]
        G.x, G.y, G.z = 49, 100, 5
        w.more_gates = function()
            local find = env.df.building.find
            env.df.building.find = function(id) if id == 51 then return {gate_flags = {raised = false}} end return find(id) end
            table.insert(w.G.GATES.entrances, {id = 3, kind = 'surface', x = 150, y = 100, z = 5, equipment = {{id = 51, kind = 'bridge'}}})
        end
        env.dfhack.maps.getWalkableGroup = function(p) return p.x >= 50 and (w.gates_shut and 2 or 1) or 1 end""", env, w, avoid)
    if bait:
        w.bait = lua.table_from({"state": bait, "stage": "traps", "stair": lua.table_from({"x": 90, "y": 100, "z": 5})})

    def ask(**args):
        return back(env.handle(lua.table_from({"op": "beast_surface", "run": "r1", "args": lua.table_from(args)})))
    return ask, w


@test("lua: near=gate: 15-25 tiles from the open way in, on its walk area; every gate shut: refused, nothing set down")
def _():
    ask, w = bench_world()
    r = ask(near="gate")
    assert r["ok"] and r["units"] and r["near"] == "gate", r
    assert 15 <= max(abs(r["spot"]["x"] - 49), abs(r["spot"]["y"] - 100)) <= 25 and r["spot"]["x"] >= 50, r["spot"]
    ask, w = bench_world()
    w.gates_shut = True
    r = ask(near="gate")
    assert r["rejected"] and "gate shut" in r["error"] and len(w.calls) == 0, r
    assert ask(near="moon")["rejected"]
    # the near gate shut, another open 100 tiles off: by the open one
    ask, w = bench_world()
    w.bld.gate_flags.raised = True
    w.more_gates()
    r = ask(near="gate")
    assert r["ok"] and 15 <= max(abs(r["spot"]["x"] - 150), abs(r["spot"]["y"] - 100)) <= 25, r
    assert isinstance(r["year"], int) and isinstance(r["tick"], int), r


@test("lua: near=bait: by the ready room's stair, a kind that breaks furniture and springs traps; else refused")
def _():
    ask, w = bench_world("ready")
    r = ask(near="bait")
    assert r["ok"] and r["avoids_traps"] is False and r["breaks"] == 2, r
    assert 15 <= max(abs(r["spot"]["x"] - 90), abs(r["spot"]["y"] - 100)) <= 25
    for bait, avoid, word in (("building", False, "not ready (traps)"), (None, False, "not ready"), ("ready", True, "no test")):
        ask, w = bench_world(bait, avoid)
        r = ask(near="bait")
        assert r["rejected"] and word in r["error"] and len(w.calls) == 0, (bait, avoid, r)


@test("lua: ai-lure reads the building breakers from the caste's misc, where DF has them (it was nil for every beast)")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    got = lua.execute("""
        local env = setmetatable({}, {__index = _G})
        env.reqscript = function() return {} end
        local level = 2
        env.df = {creature_raw = {find = function() return {caste = {[0] = {misc = {buildingdestroyer = level},
            flags = setmetatable({}, {__index = function(_, k) error('no caste flag ' .. k) end})}}} end}}
        assert(load(..., 'ai-lure', 't', env))()
        local a = env.destroyer({race = 1, caste = 0})
        level = 0
        return {a, env.destroyer({race = 1, caste = 0})}""", (ROOT / "lua/ai-lure.lua").read_text(encoding="utf-8"))
    assert (got[1], got[2]) == (True, False)


if __name__ == "__main__":
    finish()

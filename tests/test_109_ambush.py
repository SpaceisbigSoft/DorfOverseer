"""(0.109) The ambush: a baited pit outside the gates with a slab of rock over it.

  * lua/ai-ambush.lua with the real ai-drop.lua and ai-bait.lua, on drawn ground: where it fits and where
    not (a cavern, water, an opening near), the whole build a step at a time with the map changed as the
    dwarves would, a small copy of the cave-in rules that says what holds the slab, the arming, a beast
    walking in, the fall, the second slab, who is never harmed;
  * brain/planner_ambush.py: off by default, built in peace only, kept armed with a beast about;
  * the bench: near = 'ambush', the scenario beast_ambush.

What only a game can say: whether the beast comes for the table, and what a fall does. Both are faked.

    python tests/test_109_ambush.py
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
import planner_ambush as PA  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

features.load()
DAY = 1200

SIM = r"""
local amb, drop, bait, feat = ...
local W = {tiles = {}, bld = {}, units = {}, orders = {}, tick = 1000000, store = {}, mech = 9, dangers = {}, group = 1,
           timers = {}, pulls = 0, take_pull = 1, targets = {}, said = {}, nb = 100, halted = false}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
W.k = k
-- open ground at z 100, soil under it, the fort's way in at 100, 100
function W.get(x, y, z)
    if W.unread and W.unread[k(x, y, z)] then return nil end
    local t = W.tiles[k(x, y, z)]
    if t then return t end
    if z == 100 then return {shape = 'FLOOR', material = 'GRASS_DARK', outside = true} end
    if z < 100 then return {shape = 'WALL', material = z > 97 and 'SOIL' or 'STONE', hidden = true} end
    return {shape = 'EMPTY', material = 'AIR', outside = true}
end
function W.set(x, y, z, shape, material, more)
    local t = {shape = shape, material = material or 'STONE'}
    for a, b in pairs(more or {}) do t[a] = b end
    W.tiles[k(x, y, z)] = t
end
local env, mods = {}, {}
local dfh = {timeout = function(n, u, f) table.insert(W.timers, {at = W.tick + n, f = f}); return #W.timers end,
             timeout_active = function(i, v) local t = W.timers[i]; if v == nil and t and t.f then return 1 end end}
local function req(n) return mods[n] or error('no ' .. n) end
for n, src in pairs({['ai-drop'] = drop, ['ai-bait'] = bait, ['ai-ambush'] = amb}) do
    local e = setmetatable({dfhack = dfh, reqscript = req}, {__index = _G})
    assert(load(src, n, 't', e))()
    mods[n] = e
end
local G, B, A = mods['ai-drop'].GAME, mods['ai-bait'].GAME, mods['ai-ambush'].GAME
local function copy(v) if type(v) ~= 'table' then return v end local o = {} for a, b in pairs(v) do o[a] = copy(b) end return o end
G.tick = function() return W.tick end
G.halted = function() return W.halted end
G.read = function(x, y, z)
    local t = copy(W.get(x, y, z))
    if t then t.building = W.bld[k(x, y, z)] ~= nil or t.building end
    return t
end
G.forbid = function(x, y, z) return W.forbid and W.forbid(x, y, z) end
G.building = function(p, kind)
    local b = W.bld[k(p.x, p.y, p.z)]
    if b and b.kind == kind then return {id = b.id, built = b.built} end
end
G.planned = function(p) return G.building(p, 'Construction') ~= nil end
G.dig = function(cells, text)
    for _, c in ipairs(cells) do
        assert(c.z == cells[1].z, 'two levels in one dig')
        local t = copy(W.get(c.x, c.y, c.z)); t.designated = true; W.tiles[k(c.x, c.y, c.z)] = t
        table.insert(W.orders, {text = text, x = c.x, y = c.y, z = c.z})
    end
    return true
end
G.build = function(text, p)
    local kinds = {Cf = 'Construction', Cw = 'Construction', S = 'Support', Tl = 'Trap', t = 'Table'}
    if W.bld[k(p.x, p.y, p.z)] then return false end
    W.nb = W.nb + 1
    W.bld[k(p.x, p.y, p.z)] = {kind = kinds[text], id = W.nb, built = false}
    table.insert(W.orders, {text = text, x = p.x, y = p.y, z = p.z})
    return true
end
G.unbuild = function(p)
    local t = W.get(p.x, p.y, p.z)
    if t.material ~= 'CONSTRUCTION' then return false end
    t.designated = true
    table.insert(W.orders, {text = 'x', x = p.x, y = p.y, z = p.z})
    return true
end
G.mechanisms = function() return W.mech end
G.lever_spot = function() return {x = 10, y = 10, z = 90} end
G.lever_targets = function() return copy(W.targets) end
G.linking = function() return W.link ~= nil end
G.link = function(l, s) W.link = s; W.mech = W.mech - 2; return {ok = true} end
G.say = function(t) table.insert(W.said, t) end
G.units = function() if W.no_units then error('unread') end return W.units end
G.pos = function(u) return u.x, u.y, u.z end
G.dead = function(u) return u.dead == true end
G.folk = function(u) return u.kind == 'dwarf' end
G.beast_dead = function(id) for _, u in ipairs(W.units) do if u.id == id then return u.dead == true end end error('gone') end
A.great = function(u) return u.kind == 'beast' end
A.load = function() return copy(W.store) end
A.save = function(d) W.store = copy(d) end
A.name_lever = function() end
A.hidden = function(u) return u.hidden == true end
A.keep_off = function(tiles) W.kept = tiles end
A.death_cause = function(id) return W.cause ~= 'unread' and W.cause or nil end
W.cause = 'CAVEIN'
B.anchors = function() if W.unmapped then return nil end return {{x = 100, y = 100, z = 99}} end
B.home = function() return 1 end
B.group = function() return W.group end
B.free_ground = function() return true end
B.dangers = function() if W.dangers == 'unread' then error('x') end return W.dangers end
B.tables = function() return 1 end
B.unit = function(id) return {name = 'Titan ' .. id} end
-- the dwarves do what was ordered
function W.work()
    local dug = {d = 'FLOOR', j = 'STAIR_DOWN', i = 'STAIR_UPDOWN', u = 'STAIR_UP'}
    for _, o in ipairs(W.orders) do
        local key = k(o.x, o.y, o.z)
        if dug[o.text] then W.set(o.x, o.y, o.z, dug[o.text], nil, {outside = o.text == 'j'})
        elseif o.text == 'h' then
            assert(W.get(o.x, o.y, o.z - 1).shape ~= 'WALL', 'a channel over rock leaves a ramp at ' .. key)
            W.set(o.x, o.y, o.z, 'EMPTY')
        elseif o.text == 'x' then W.set(o.x, o.y, o.z, W.under[key])
        elseif o.text == 'Cw' or o.text == 'Cf' then
            W.under = W.under or {}
            W.under[key] = W.get(o.x, o.y, o.z).shape
            W.set(o.x, o.y, o.z, o.text == 'Cw' and 'WALL' or 'FLOOR', 'CONSTRUCTION')
            W.bld[key] = nil
        else W.bld[key].built = true end
    end
    W.orders = {}
    if W.link then W.targets = {W.link}; W.link = nil end
end
local function fall()
    local p = mods['ai-drop'].parts(W.store.site)
    W.bld[k(p.support.x, p.support.y, p.support.z)], W.targets = nil, {}
    for _, c in ipairs(p.slab) do
        W.set(c.x, c.y, c.z, 'EMPTY')
        W.set(c.x, c.y, c.z - 1, 'EMPTY')
        W.bld[k(c.x, c.y, c.z - 2)] = nil
        for _, u in ipairs(W.units) do if u.x == c.x and u.y == c.y and u.z < c.z and u.z >= c.z - 2 then u.dead = not W.tough end end
    end
end
G.pull = function(id) W.pulls = W.pulls + 1; if W.pulls >= W.take_pull then fall() end return true end
G.trigger = function() W.triggered = true; fall() return true end
function W.pass(n, each)
    local stop = W.tick + n
    while W.tick < stop do
        W.tick = W.tick + 1
        if each then each(W) end
        for i = 1, #W.timers do
            local t = W.timers[i]
            if t.f and t.at <= W.tick then local f = t.f; t.f = nil; f() end
        end
    end
end
W.env, W.drop = mods['ai-ambush'], mods['ai-drop']
local fenv = setmetatable({reqscript = req}, {__index = _G})
assert(load(feat, 'ai-feat-ambush', 't', fenv))()
W.F = fenv.FEATURE
return W
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / n).read_text(encoding="utf-8") for n in ("ai-ambush.lua", "ai-drop.lua", "ai-bait.lua", "ai-feat-ambush.lua")]
    W = lua.execute(SIM, *src)
    unit(W, lua, "dwarf", (1, 1, 90), 1)
    return lua, W


def back(v):
    if type(v).__name__ != "_LuaTable":
        return v
    keys = list(v.keys())
    return [back(v[k]) for k in sorted(keys)] if keys and all(isinstance(k, int) for k in keys) else {k: back(v[k]) for k in keys}


def act(lua, W, step="build", **kw):
    return back(W.F.actions.beast_ambush(lua.table_from(dict(kw, step=step))))


def sec(W):
    return back(W.F.sections.ambush())


def unit(W, lua, kind, at, uid):
    u = lua.table_from({"id": uid, "kind": kind, "x": at[0], "y": at[1], "z": at[2]})
    W.units[len(W.units) + 1] = u
    return u


def cell(W, i, side=0, dz=0):
    return xyz(W.drop.cell(W.store.site, i, side, dz))


def xyz(c):
    return tuple(c[k] for k in "xyz")


def put(u, at):
    u["x"], u["y"], u["z"] = at


def build_all(lua, W, until=None):
    stages = []
    for _ in range(60):
        r = act(lua, W)
        assert r["ok"], (r, stages)
        if r["stage"] in ("ready", until):
            return stages
        stages.append(r["stage"])
        W.work()
        W.tick += 100
    raise AssertionError(stages)


def armed():
    lua, W = world()
    build_all(lua, W)
    assert act(lua, W, "arm")["ok"] and sec(W)["state"] == "armed", sec(W)
    return lua, W


def holds(W, start, support):
    """The cave-in rule, small (as test_106_drop's): what the tile hangs on, as far as rock nine tiles off."""
    p = W.drop.parts(W.store.site)
    sup = xyz(p.support)
    top = (sup[0], sup[1], sup[2] + 1)

    def kind(c):
        shape = W.get(*c)["shape"]
        return None if shape in ("EMPTY", "RAMP_TOP") else "wall" if shape == "WALL" else "floor"
    seen, todo_ = {start}, [start]
    while todo_:
        c = todo_.pop()
        if max(abs(a - b) for a, b in zip(c, start)) > 9:
            return True
        near = [(c[0] + dx, c[1] + dy, c[2]) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        if kind(c) == "wall":
            near += [(c[0], c[1], c[2] - 1), (c[0], c[1], c[2] + 1)]
        elif kind((c[0], c[1], c[2] - 1)) == "wall":
            near.append((c[0], c[1], c[2] - 1))
        if support and c in (sup, top):
            near.append(top if c == sup else sup)
        for n in near:
            if n not in seen and kind(n):
                seen.add(n)
                todo_.append(n)
    return False


# --- the place --------------------------------------------------------------------------------

@test("lua: the dry run names the stair, the kill tiles, the table and what it needs, and changes nothing")
def _():
    lua, W = world()
    r = act(lua, W, dry_run=True)
    assert r["ok"] and r["dry_run"] and len(r["kill"]) == 3 and r["needs"]["mechanisms"] == 3, r
    st = r["stair"]
    assert st["z"] == 100 and max(abs(st["x"] - 100), abs(st["y"] - 100)) == 12 and r["bait"]["z"] == 96
    last = r["kill"][-1]
    assert abs(last["x"] - r["bait"]["x"]) + abs(last["y"] - r["bait"]["y"]) == 1, "whoever breaks the table stands on a kill tile"
    assert not back(W.store) and len(W.orders) == 0 and sec(W)["state"] == "none"


@test("lua: refused: a cavern, an open space, water or an aquifer in, beside, over or up to two levels under it, the dig "
      "guard; a tile that can't be read")
def _():
    lua, W = world()
    act(lua, W)
    s, why = W.store.site, lambda: W.env.site_fault(W.drop.GAME.read, W.drop.GAME.forbid, W.store.site)
    assert why() is None
    for (i, side, dz), shape, more, word in (
            ((4, 0, -2), "FLOOR", {"feature": True}, "cavern"), ((4, 1, -1), "EMPTY", {}, "open space"), ((7, 0, 0), "WALL", {"feature": True}, "cavern"),
            ((8, 0, 1), "FLOOR", {}, "open space"), ((4, 2, 2), "WALL", {"liquid": True}, "water"), ((4, 0, 3), "RAMP", {}, "open space"),
            ((5, 0, 2), "WALL", {"aquifer": True}, "aquifer"), ((-1, 1, 1), "FLOOR", {}, "open space"), ((0, 0, -1), "EMPTY", {}, "open space"),
            ((3, 0, 0), "WALL", {"warm": True}, "warm")):
        at = xyz(W.drop.cell(s, i, side, dz))
        W.set(*at, shape, None, lua.table_from(more))
        assert word in str(why()), ((i, side, dz), why())
        W.tiles[W.k(*at)] = None
    W.unread = lua.table_from({W.k(*cell(W, 4, 0, -2)): True})
    assert "can't be read" in why()
    W.unread = None
    W.forbid = lambda x, y, z: "adamantine"
    assert "adamantine" in why()
    # a cavern under all of it: no place at all, and nothing dug
    lua, W = world()
    W.get = None
    lua.execute("""local W = ...
        W.get = function(x, y, z)
            if z == 100 then return {shape = 'FLOOR', material = 'GRASS_DARK', outside = true} end
            if z == 94 then return {shape = 'FLOOR', material = 'STONE', feature = true, hidden = true} end
            return {shape = z < 100 and 'WALL' or 'EMPTY', material = 'STONE'}
        end""", W)
    r = act(lua, W)
    assert r["refused"] and "cavern" in r["error"] and len(W.orders) == 0 and sec(W)["retry_ticks"] > 0, r


# --- the build --------------------------------------------------------------------------------

STAGES = ["site", "pit", "dig", "support", "lever", "link", "bait", "shaft", "ring", "cut", "lid"]


@test("lua: the whole build: the table before the slab hangs; then the support alone holds it, nothing leads out but the stair")
def _():
    lua, W = world()
    assert act(lua, W, "arm")["rejected"]
    stages = build_all(lua, W)
    assert stages == STAGES, stages
    p = W.drop.parts(W.store.site)
    for c in p.slab.values():
        assert holds(W, xyz(c), True) and not holds(W, xyz(c), False)
    for i in (3, 4, 5):
        assert [W.get(*cell(W, i, 0, dz))["shape"] for dz in (0, 1, 2)] == ["FLOOR", "EMPTY", "FLOOR"]
    # every tile open below the ground is reached by the pit's own stair or walled off from it: no way on
    opened = [tuple(map(int, k.split(","))) for k, t in W.tiles.items() if t["shape"] not in ("WALL",)]
    mine = {xyz(c) for l in (p.tunnel, p.deck, p.upper) for c in l.values()} | {cell(W, 0, 0, dz) for dz in range(5)}
    assert set(opened) <= mine and W.env.spoilt(W.drop.GAME.read, W.store.site) is None
    s = sec(W)
    assert s["state"] == "ready" and "arm_why" not in s and act(lua, W, "arm", dry_run=True)["ok"] and not W.store.armed


@test("lua: nothing is dug or built with a danger within reach, or dangers unread, or the units unread")
def _():
    for stop in STAGES[1:]:
        lua, W = world()
        while act(lua, W, dry_run=True)["stage"] != stop:
            act(lua, W)
            W.work()
        for d in (lua.table_from([lua.table_from({"name": "Titan", "d": 30})]), "unread"):
            W.dangers = d
            r = act(lua, W)
            assert r["waiting"] and len(W.orders) == 0 and not W.link, (stop, r)
        W.dangers = lua.table()
        W.no_units = True
        assert act(lua, W)["waiting"] and len(W.orders) == 0
        W.no_units = None
        assert act(lua, W)["ok"], stop


@test("lua: the ground round it opened later, by a cavern or a dig: no step more, not armed, and said; its place taken "
      "before the first dig: another is looked for")
def _():
    for stop in ("dig", "cut", None):
        lua, W = world()
        build_all(lua, W, stop)
        if stop:
            W.orders = lua.table()
            for t in W.tiles.values():
                t["designated"] = None
        W.set(*cell(W, 5, 1, -1), "FLOOR", None, lua.table_from({"feature": True}))
        r = act(lua, W)
        assert r.get("spoilt") and "cavern" in r["error"] and len(W.orders) == 0, r
        assert sec(W)["state"] == "spoilt" and act(lua, W, "arm")["rejected"] and not W.store.armed
    lua, W = world()
    act(lua, W)
    W.set(*cell(W, 5), "WALL", None, lua.table_from({"aquifer": True}))
    r = act(lua, W)
    assert r["rejected"] and "place is taken" in r["error"] and act(lua, W)["stage"] == "site"


@test("lua: one behind the walls is let out first; one under the slab stops the cut; one in the rooms stops the walls")
def _():
    lua, W = world()
    build_all(lua, W)
    u = unit(W, lua, "dwarf", cell(W, 2, 0, 1), 2)
    assert sec(W)["trapped"] and act(lua, W, "arm")["rejected"]
    assert act(lua, W)["stage"] == "open_lids"
    put(u, (1, 1, 90))
    for stop, at in (("cut", (4, 0, 0)), ("lid", (3, 1, 2))):
        lua, W = world()
        while act(lua, W, dry_run=True)["stage"] != stop:
            act(lua, W)
            W.work()
        u = unit(W, lua, "dwarf", cell(W, *at), 2)
        r = act(lua, W)
        assert r["waiting"] and "someone" in r["error"] and len(W.orders) == 0, r
        put(u, (1, 1, 90))
        assert act(lua, W)["ok"]


# --- the fight -------------------------------------------------------------------------------

def walk(lua, W, uid=50):
    """A beast that comes down the stair to the table's side and stays there."""
    way = [cell(W, 0, 0, dz) for dz in (4, 3, 2, 1, 0)] + [cell(W, i) for i in range(1, 6)]
    b = unit(W, lua, "beast", (way[0][0] + 20, way[0][1], 100), uid)
    st = {"n": 0}

    def each(_w):
        st["n"] += 1
        if not b["dead"] and st["n"] % 9 == 0 and st["n"] // 9 <= len(way):
            put(b, way[st["n"] // 9 - 1])
    return b, each


@test("lua: the beast under the slab: sprung by itself, dead, the ground still whole; three days nobody goes in; the "
      "second slab of built floors, held by the new support alone, and armed again")
def _():
    lua, W = armed()
    b, each = walk(lua, W)
    W.dangers = lua.table_from([lua.table_from({"name": "Titan", "d": 5})])      # (no builder could come)
    W.pass_ = W["pass"]
    W.pass_(300, each)
    s = sec(W)
    assert b["dead"] and W.pulls == 1 and s["fired"]["result"] == "killed" and [k["id"] for k in s["killed"]] == [50], s
    assert s["state"] == "resting" and W.env.spoilt(W.drop.GAME.read, W.store.site) is None
    W.dangers = lua.table()
    assert "nobody goes in" in act(lua, W)["error"]
    W.tick += 3 * DAY
    stages = build_all(lua, W)
    assert stages == ["open_lids"] + ["deck"] + ["gap_floor"] + ["slab"] * 4 + ["support", "link", "bait", "cut", "lid"], stages
    for c in W.drop.parts(W.store.site).slab.values():
        assert holds(W, xyz(c), True) and not holds(W, xyz(c), False)
    assert act(lua, W, "arm")["ok"]


@test("lua: a pull that does not take is made good while the beast stands there; one that lives is a miss, three misses the end")
def _():
    lua, W = armed()
    W.take_pull = 9
    _b, each = walk(lua, W)
    W["pass"](400, each)
    assert W.pulls == 2 and W.triggered and sec(W)["fired"]["result"] == "killed"
    lua, W = armed()
    W.tough = True
    _b, each = walk(lua, W)
    W["pass"](900, each)
    assert sec(W)["fired"]["result"] == "missed" and W.store.misses == 1
    W.store.misses = 3
    W.tick += 4 * DAY
    assert act(lua, W)["given_up"] and sec(W)["given_up"] and act(lua, W, "arm")["rejected"]


@test("lua: never on the fort's own, never halted, never by a lever that works something else; not renewed for three days: "
      "stood down; the watcher goes on after a load")
def _():
    def under(change):
        lua, W = armed()
        put(unit(W, lua, "beast", (300, 300, 100), 50), cell(W, 4))
        change(lua, W)
        W["pass"](300)
        return lua, W
    lua, W = under(lambda lua, W: unit(W, lua, "dwarf", cell(W, 1), 2))
    assert W.pulls == 0 and "of the fort's" in sec(W)["watch"]["held"]
    W.units[len(W.units)]["dead"] = True
    W["pass"](20)
    assert W.pulls == 1
    lua, W = under(lambda lua, W: setattr(W, "halted", True))
    assert W.pulls == 0 and W.store.armed
    lua, W = under(lambda lua, W: setattr(W, "no_units", True))
    assert W.pulls == 0 and W.store.armed
    lua, W = under(lambda lua, W: setattr(W, "targets", lua.table_from([*W.targets.values(), 5])))
    assert W.pulls == 0 and not W.store.armed
    lua, W = armed()
    W["pass"](3 * DAY + 100)
    assert not W.store.armed
    put(unit(W, lua, "beast", (300, 300, 100), 50), cell(W, 4))
    W["pass"](300)
    assert W.pulls == 0
    lua, W = armed()
    W.F.on_unload()
    W.F.on_load()
    _b, each = walk(lua, W)
    W["pass"](300, each)
    assert W.pulls == 1


@test("lua: a beast deep in a cavern is not near (one look in a hundred ticks); the table broken: a step again, disarmed for it")
def _():
    lua, W = armed()
    unit(W, lua, "beast", (*cell(W, 4)[:2], 60), 50)
    W["pass"](1000)
    assert sec(W)["watch"].get("near") is None and sec(W)["watch"]["beats"] <= 12
    W.bld[W.k(*cell(W, 6))] = None
    s = sec(W)
    assert s["state"] == "building" and s["stage"] == "bait" and W.store.armed
    assert act(lua, W)["stage"] == "bait" and not W.store.armed


@test("(review) the rock round the pit is kept from the AI's digs from the first step on; a dig ordered in it stops the work and "
      "the arming until it is gone; a room of the fort's behind that rock holds nothing up")
def _():
    lua, W = world()
    act(lua, W)
    kept = back(W.kept)
    walls = [cell(W, 3, 1), cell(W, 3, 2, 1), cell(W, -1), cell(W, 7), cell(W, 4, 0, -2), cell(W, 4, 1, 3)]
    assert all(W.k(*c) in kept for c in walls) and not any(W.k(*cell(W, i)) in kept for i in range(7))
    # the review's case: one dig of the pit called off, a tunnel ordered up to its wall
    act(lua, W)
    W.tiles[W.k(*cell(W, 3))] = None
    W.orders = lua.table_from([o for o in W.orders.values() if xyz(o) != cell(W, 3)])
    W.work()
    W.set(*cell(W, 3, 1), "WALL", None, lua.table_from({"designated": True}))
    r = act(lua, W)
    assert r["waiting"] and "a dig ordered" in r["error"] and len(W.orders) == 0, r
    W.tiles[W.k(*cell(W, 3, 1))] = None
    build_all(lua, W)
    W.set(*cell(W, 3, 1), "WALL", None, lua.table_from({"designated": True}))
    assert "a dig ordered" in act(lua, W, "arm")["error"]
    W.tiles[W.k(*cell(W, 3, 1))] = None
    u = unit(W, lua, "dwarf", cell(W, 4, 3), 2)
    W.set(*cell(W, 4, 3), "FLOOR")
    assert act(lua, W, "arm")["ok"]
    put(unit(W, lua, "beast", (300, 300, 100), 50), cell(W, 4))
    W["pass"](10)
    assert W.pulls == 1 and u["dead"] is None
    W.F.on_unload()
    assert W.kept is None


@test("(review) the guard every dig of the AI's asks refuses the kept rock, and lets it go again")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    U = lua.execute("local e = setmetatable({PARTS = {}}, {__index = _G}); assert(load(..., 'ai-util-dig', 't', e))(); return e",
                    (ROOT / "lua/ai-util-dig.lua").read_text(encoding="utf-8"))
    U.dig_keep_off("ambush", lua.table_from({"5,6,150": True}), "the rock round the ambush's pit")
    assert "ambush" in U.dig_forbidden(5, 6, 150) and U.dig_forbidden(5, 7, 150) is None
    U.dig_keep_off("ambush", None)
    assert U.dig_forbidden(5, 6, 150) is None


@test("(review) the ground opened after the arming: not pulled, stood down; opened between two pulls: no second; unread: held")
def _():
    def breach(W, lua):
        W.set(*cell(W, 5, 1, -1), "FLOOR", None, lua.table_from({"feature": True}))
    lua, W = armed()
    put(unit(W, lua, "beast", (300, 300, 100), 50), cell(W, 4))
    breach(W, lua)
    W["pass"](300)
    assert W.pulls == 0 and not W.store.armed and "not whole" in back(W.store.log)[-1]["text"]
    lua, W = armed()
    W.take_pull = 9
    put(unit(W, lua, "beast", (300, 300, 100), 50), cell(W, 4))
    W["pass"](7)
    breach(W, lua)
    W["pass"](300)
    assert W.pulls == 1 and not W.triggered
    lua, W = armed()
    put(unit(W, lua, "beast", (300, 300, 100), 50), cell(W, 4))
    W.unread = lua.table_from({W.k(*cell(W, 4, 0, -2)): True})
    W["pass"](300)
    assert W.pulls == 0 and W.store.armed
    W.unread = None
    W["pass"](10)
    assert W.pulls == 1


@test("(review) one shut in by the walls is let out by the watcher, no brain asking; not while halted or a danger is near; "
      "the rest after a fall does not keep him in")
def _():
    lua, W = world()
    while act(lua, W, dry_run=True)["stage"] != "lid":
        act(lua, W)
        W.work()
    act(lua, W)
    W.work()
    u = unit(W, lua, "dwarf", cell(W, 2, 0, 1), 2)
    W.halted = True
    W["pass"](300)
    assert len(W.orders) == 0
    W.halted = False
    W.dangers = lua.table_from([lua.table_from({"name": "Titan", "d": 5})])
    W["pass"](300)
    assert len(W.orders) == 0
    W.dangers = lua.table()
    W["pass"](300)
    assert [o["text"] for o in W.orders.values()] == ["x", "x"]
    W.work()
    put(u, (1, 1, 90))
    W["pass"](300)
    assert not W.store.lidded
    lua, W = armed()
    unit(W, lua, "dwarf", cell(W, 2, 0, 1), 2)
    W.store.armed = None
    W.store.fired = lua.table_from({"tick": W.tick, "done": W.tick, "result": "missed"})
    assert act(lua, W)["stage"] == "open_lids"


@test("(review) the kill is the fall's only: dead before it fell, or by another cause: 'died otherwise', no kill and no miss; "
      "another beast under the slab gets no second pull; a pull that drops nothing counts to the three")
def _():
    lua, W = armed()
    W.take_pull = 9
    b = unit(W, lua, "beast", cell(W, 4), 50)
    W["pass"](7)
    b["dead"] = True
    W["pass"](700)
    f = sec(W)["fired"]
    assert f["result"] == "died otherwise" and "killed" not in sec(W) and not W.store.misses and W.pulls == 1, f
    for cause, want in (("STRUCK_DOWN", "died otherwise"), ("CAVE_IN", "killed"), ("unread", "killed")):
        lua, W = armed()
        W.cause = cause
        unit(W, lua, "beast", cell(W, 4), 50)
        W["pass"](700)
        assert sec(W)["fired"]["result"] == want, cause
    lua, W = armed()
    W.take_pull = 9
    b = unit(W, lua, "beast", cell(W, 4), 50)
    W["pass"](7)
    put(b, (300, 300, 100))
    unit(W, lua, "beast", cell(W, 4), 51)
    W["pass"](700)
    assert W.pulls == 1 and sec(W)["fired"]["result"] == "no fall" and W.store.misses == 1


@test("(review) on the stair's top is not in the pit; a hidden beast in a cavern close under does not hurry the watcher")
def _():
    lua, W = armed()
    b = unit(W, lua, "beast", cell(W, 0, 0, 4), 50)
    inside = lambda: back(W.env.bench(lua.table_from([50])))["inside"]      # noqa: E731
    assert not inside()
    put(b, cell(W, 0))
    assert inside() == [50]
    lua, W = armed()
    unit(W, lua, "beast", (*cell(W, 4)[:2], 88), 50)["hidden"] = True
    W["pass"](1000)
    assert sec(W)["watch"]["beats"] <= 12 and sec(W)["watch"].get("near") is None


@test("no site: the report counts no items (it walks them each report, switched off too)")
def _():
    need_lua()
    lua, W = world()
    lua.execute("local W = ...; W.counted = 0", W)
    W.site = None
    s = sec(W)
    assert s["state"] == "none" and "mechanisms" not in s and "tables" not in s, s


# --- the brain --------------------------------------------------------------------------------

def st(d, **kw):
    s = {"date": {"year": 255, "tick": 50_000, "season": "spring"}, "dwarves": {"total": 90, "adults": 80}, "settings": {},
         "civ_alert": False, "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0},
         "stocks": {"food": 900, "drink": 900}, "orders": [], "ambush": d, "buildings": {},
         "entrances": {"entrances": [{"id": 1, "kind": "surface", "sealed": True}]}}
    s.update(kw)
    return s


def run(s, citizens=90, memory=None, **cfg):
    m = memory or Memory()
    m.ext = getattr(m, "ext", None) or {}
    props, notes = [], []
    young, short = PA.young_fort, PA._links_short
    PA.young_fort, PA._links_short = lambda *_a: False, lambda s: s.get("short", 0)
    try:
        ctx = features.context(s, m, dict(PLANNER_CONFIG, ambush_on=True, **cfg), {}, citizens, {})
        PA.arm(s, ctx, props, notes)
        PA.build(s, ctx, props, notes)
    finally:
        PA.young_fort, PA._links_short = young, short
    return props, notes


@test("brain: taken whole, off by default; built in quiet times only")
def _():
    assert "ambush" in features.FEATURES, features.ERRORS.get("ambush")
    assert PLANNER_CONFIG["ambush_on"] is False and "ambush" not in features.active(dict(PLANNER_CONFIG))
    none = {"state": "none"}
    assert [(x.rule, x.action) for x in run(st(none))[0]] == [("ambush_build", {"type": "beast_ambush", "step": "build"})]
    loud = {"others_on_map": {"threats": [{"id": 1}], "threats_that_can_reach_dwarves": 1}}
    for d in (none, {"state": "building", "stage": "dig"}):
        assert run(st(d))[0]
        for kw in ({"civ_alert": True}, {"civ_alert": None}, loud, {"others_on_map": {}}, {"entrances": {}}):
            assert not run(st(d, **kw))[0], (d, kw)
        assert not run(st(d), citizens=11)[0]
    for d in ({}, None, {"error": "x"}, {"state": "resting"}, {"state": "fired"}):
        assert run(st(d)) == ([], []), d
    for d, word in (({"state": "spoilt", "why": "a cavern"}, "a cavern"), ({"state": "building", "given_up": True, "misses": 3}, "3 falls"),
                    ({"state": "refused", "why": "an aquifer", "retry_ticks": 9}, "aquifer")):
        p, n = run(st(d))
        assert not p and word in n[0]


@test("brain: armed and renewed in peace and with the beast at the gates; one shut in is let out first")
def _():
    loud = {"civ_alert": True, "others_on_map": {"threats": [{"id": 1}], "threats_that_can_reach_dwarves": 1}}
    for kw in ({}, loud):
        for d in ({"state": "ready"}, {"state": "armed", "renewed_ticks": 700}, {"state": "armed"}):
            assert [x.action["step"] for x in run(st(d, **kw))[0]] == ["arm"], (d, kw)
        assert not run(st({"state": "armed", "renewed_ticks": 10}, **kw))[0]
    p, n = run(st({"state": "ready", "arm_why": "its lever works something else too"}))
    assert not p and "something else" in n[0]
    assert [x.priority for x in run(st({"state": "building", "stage": "open_lids", "trapped": True}, **loud))[0]] == [0]


@test("brain: switched off while armed: disarmed at once; whoever is shut in is still let out; nothing else asked, no memory")
def _():
    def off(d, **kw):
        s, m = st(d, **kw), Memory()
        props, notes = [], []
        features.run("safety", s, features.context(s, m, dict(PLANNER_CONFIG), {}, 90, {}), props, notes, lambda f, *a: f(*a))
        assert "ambush" not in m.ext
        return [x.action for x in props if x.rule.startswith("ambush")]
    gone = {"type": "ambush_disarm", "why": "switched off"}
    assert off({"state": "armed", "armed": True}) == [gone]
    assert off({"state": "building", "armed": True, "stage": "lid"}) == [gone]
    assert off({"state": "building", "stage": "open_lids", "trapped": True}) == [{"type": "beast_ambush", "step": "build"}]
    for d in ({"state": "none"}, {"state": "ready"}, {"state": "building", "stage": "dig"}, {"error": "x"}, None):
        assert not off(d), d


@test("brain: what it lacks is ordered; the gates' levers have the mechanisms first; asked once a day while under way; the journal")
def _():
    p, _n = run(st({"state": "building", "stage": "support", "mechanisms": 1}))
    assert [(x.rule, x.action.get("amount")) for x in p] == [("ambush_parts", 2), ("ambush_build", None)]
    assert [x.rule for x in run(st({"state": "building", "stage": "link", "mechanisms": 1}))[0]] == ["ambush_parts"]
    assert not run(st({"state": "building", "stage": "lever", "mechanisms": 3}, short=2))[0]
    assert [x.action.get("recipe") for x in run(st({"state": "building", "stage": "bait", "tables": 0}))[0]] == ["stone_table"]
    m, s = Memory(), st({"state": "building", "stage": "dig", "wait": True})
    assert run(s, memory=m)[0] and not run(s, memory=m)[0]
    m = Memory()
    m.ext = {}
    assert not PA.journal(st({"state": "none"}), m) and PA.journal(st({"state": "armed"}), m) and not PA.journal(st({"state": "armed"}), m)
    assert PA.journal(st({"state": "resting", "fired": {"result": "killed"}}), m)[0]["fired"]["result"] == "killed"


# --- the bench --------------------------------------------------------------------------------

@test("bench: beast_ambush can pass, fail and be void; its switch is on for its own copy only")
def _():
    for how in ("pass", "fail", "void"):
        r = SF.play("beast_ambush", how, log=lambda *_a: None)
        assert r["outcome"] == how, (how, r["reasons"])
    assert "ambush was not ready in 60 days" in r["reasons"][0]
    assert SD.SCENARIOS["beast_ambush"]["config"]["ambush_on"] is True and PLANNER_CONFIG["ambush_on"] is False


def judged(rows, days=10):
    b = {"year": 251, "tick": 3000, "citizens": [1, 2, 3], "soldiers": [], "outside": [], "entrances": [], "staged": []}
    tr = SD.Track(SD.SCENARIOS["beast_ambush"], {"units": [900], "avoids_traps": True}, b)
    for i in range(1, days * 10 + 1):
        u, room = rows(i / 10)
        tr.update({**b, "tick": 3000 + i * 120, "staged": [{"id": 900, "found": True, "dead": False, "active": True, "reach": False, **u}],
                   **({"ambush": room} if room else {})})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == days * 10)
        if got:
            return got
    return None


@test("the judge: only the fall's kill passes, told late or not; killed otherwise, caged, gone or unread is void; ignored or "
      "alive after the fall fails")
def _():
    room = {"state": "ready", "inside": []}
    done = dict(room, killed=[{"id": 900, "cause": "CAVEIN"}], fired={"beast": 900, "result": "killed"})
    assert judged(lambda d: ({"dead": d > 2}, done if d > 2.5 else room))[0] == "pass"
    got = judged(lambda d: ({"dead": d > 2}, dict(done, killed=[{"id": 900}]) if d > 2 else room))
    assert got[0] == "void" and "cause of death" in got[1][0], got
    for u, word in (({"held": True}, "caged"), ({"dead": True}, "not by the fall"), ({"active": False}, "walked off")):
        got = judged(lambda d, u=u: (u if d > 2 else {}, room))
        assert got[0] == "void" and word in got[1][0], got
    assert judged(lambda d: ({}, None))[0] == "void"
    for facts, word in ((room, "never went into"), (dict(room, inside=[900]), "never sprung"),
                        (dict(room, fired={"beast": 900, "result": "missed"}), "did not kill it")):
        got = judged(lambda d, f=facts: ({}, f))
        assert got[0] == "fail" and word in got[1][0], got


_WORLD = next(n.value.value for n in ast.parse((ROOT / "tests/test_106_scenario.py").read_text(encoding="utf-8")).body
              if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LUA_WORLD")


@test("lua: near=ambush: by the armed ambush's stair, a titan or forgotten beast that walks and breaks buildings before a "
      "cyclops; not armed: refused")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install

    def ask(state, titan):
        lua = LuaRuntime(unpack_returned_tuples=True)
        H = lua.table()
        install(lua, H)
        env, w = lua.execute(_WORLD, __import__("lua_modules_util").hub_src("ai-feat-scenario.lua"), H)
        w.decode = lambda t: lua.table_from(json.loads(t))
        tmp = tempfile.mkdtemp(prefix="dfai-ambush-")
        w.save_path = tmp
        w.site["ai-overseer/run"] = lua.table_from({"id": "any"})
        (Path(tmp) / "ai-scenario.json").write_text(json.dumps({"copy": "AI Run X", "run_id": "r1"}))
        lua.execute("""local env, w, state, titan = ...
            local old = env.reqscript
            env.reqscript = function(n) if n ~= 'ai-ambush' then return old(n) end
                return {bench = function() return {state = state, stage = 'cut', stair = {x = 90, y = 100, z = 5}} end} end
            local all = env.df.global.world.raws.creatures.all
            for _, c in ipairs(all) do c.caste = {{flags = {TRAPAVOID = false, FLIER = false}, misc = {buildingdestroyer = 2}}} end
            if titan then
                for i, flies in ipairs({true, false}) do
                    table.insert(all, {creature_id = 'TITAN_' .. i, caste = {{flags = {TRAPAVOID = true, FLIER = flies}, misc = {buildingdestroyer = 2}}}})
                end
            end
            env.dfhack.maps.getWalkableGroup = function(p) return 1 end""", env, w, state, titan)
        return back(env.handle(lua.table_from({"op": "beast_surface", "run": "r1", "args": lua.table_from({"near": "ambush"})}))), w
    r, _w = ask("ready", True)
    assert r["ok"] and r["race"] == "TITAN_2" and r["avoids_traps"] is True and r["near"] == "ambush", r
    assert 15 <= max(abs(r["spot"]["x"] - 90), abs(r["spot"]["y"] - 100)) <= 25
    r, _w = ask("ready", False)
    assert r["ok"] and r["avoids_traps"] is False, r
    r, w = ask("not armed", True)
    assert r["rejected"] and "ambush is not ready" in r["error"] and len(w.calls) == 0, r


if __name__ == "__main__":
    finish()

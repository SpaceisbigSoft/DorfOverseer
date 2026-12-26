"""(0.106 drop) A slab of rock dropped on a great beast lured into the cavern way.

lua/ai-drop.lua is run in Lua 5.3 on drawn maps (the five cavern ways of the 5 Dec
run, tests/fixtures/f106/drop_ways.json, set in solid rock): where it fits, the whole
build a step at a time with the map changed as the dwarves would, a small copy of the
cave-in rules that says what holds the slab, the arming's facts, a beast walking in,
the fall, the clean-up and the second slab. The game itself is faked (GAME): what a
fall does in 53.17, and whether a bait draws, only a live check can say.
Then brain/planner_drop.py and its feature file.

    python tests/test_106_drop.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

WAYS = json.loads((ROOT / "tests" / "fixtures" / "f106" / "drop_ways.json").read_text(encoding="utf-8"))
DAY = 1200

SIM = r"""
local src, feat = ...
local W = {tiles = {}, bld = {}, units = {}, tick = 1000000, store = {}, log = {}, doors = {}, mech = 5, animals = true,
           sealed = false, dangers = {}, reached = false, said = {}, pulls = 0, falls = true, timers = {}, wayrec = nil,
           forbid = nil, unread = {}, halted = false, up = true, hatch_closed = true, nb = 100, take_pull = 1, targets = nil}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
W.k = k
function W.get(x, y, z)
    if W.unread[k(x, y, z)] then return nil end
    return W.tiles[k(x, y, z)] or {shape = 'WALL', material = 'STONE'}
end
function W.set(x, y, z, shape, material, extra)
    local t = {shape = shape, material = material or 'STONE'}
    for a, b in pairs(extra or {}) do t[a] = b end
    W.tiles[k(x, y, z)] = t
end
local env = setmetatable({}, {__index = _G})
env.dfhack = {timeout = function(n, u, f) table.insert(W.timers, {at = W.tick + n, f = f}); return #W.timers end,
              timeout_active = function(i, v) local t = W.timers[i]; if v == nil and t and t.f then return 1 end end}
env.reqscript = function(n) error('no ' .. n) end
assert(load(src, 'ai-drop', 't', env))()
local G = env.GAME
local function copy(v) if type(v) ~= 'table' then return v end local o = {} for a, b in pairs(v) do o[a] = copy(b) end return o end
G.tick = function() return W.tick end
G.halted = function() return W.halted end
G.read = function(x, y, z)
    local t = W.get(x, y, z)
    if not t then return nil end
    t = copy(t); t.building = (W.bld[k(x, y, z)] ~= nil) or t.building; return t
end
G.forbid = function(x, y, z) return W.forbid and W.forbid(x, y, z) end
G.load = function() return copy(W.store) end
G.save = function(d) W.store = copy(d) end
G.way = function() return copy(W.wayrec) end
G.way_status = function()
    return {state = 'ready', bridge = {built = true}, bridge_linked = true, hatch_closed = W.hatch_closed,
            closed = W.hatch_closed and W.up, door = W.no_door ~= true and {id = 9, built = true} or nil, gate = 'closed'}
end
G.say = function(t) table.insert(W.said, t) end
G.building = function(p, kind)
    local b = W.bld[k(p.x, p.y, p.z)]
    if b and b.kind == kind then return {id = b.id, built = b.built} end
end
local function order(o) table.insert(W.log, o); return true end
W.orders = {}
G.dig = function(cells, text)
    for _, c in ipairs(cells) do
        local t = W.tiles[k(c.x, c.y, c.z)] or {shape = 'WALL', material = 'STONE'}
        t.designated = true; W.tiles[k(c.x, c.y, c.z)] = t
        table.insert(W.orders, {text = text, x = c.x, y = c.y, z = c.z})
    end
    return order({what = 'dig ' .. text, n = #cells})
end
G.build = function(text, p, mode)
    local kinds = {Cf = 'Construction', Cw = 'Construction', S = 'Support', Tl = 'Trap', t = 'Table'}
    if W.bld[k(p.x, p.y, p.z)] then return false end
    W.nb = W.nb + 1
    W.bld[k(p.x, p.y, p.z)] = {kind = kinds[text], id = W.nb, built = false}
    table.insert(W.orders, {text = text, x = p.x, y = p.y, z = p.z})
    return order({what = 'build ' .. text, n = 1})
end
G.unbuild = function(p)
    local t = W.get(p.x, p.y, p.z)
    if t.material ~= 'CONSTRUCTION' then return false end
    t.designated = true
    table.insert(W.orders, {text = 'x', x = p.x, y = p.y, z = p.z})
    return order({what = 'unbuild', n = 1})
end
-- the dwarves do what was ordered
function W.work()
    for _, o in ipairs(W.orders) do
        local key = k(o.x, o.y, o.z)
        local b = W.bld[key]
        if o.text == 'd' then W.set(o.x, o.y, o.z, 'FLOOR')
        elseif o.text == 'h' then
            local below = W.get(o.x, o.y, o.z - 1)
            assert(below.shape ~= 'WALL', 'a channel over rock leaves a ramp at ' .. key)
            W.set(o.x, o.y, o.z, 'EMPTY')
        elseif o.text == 'x' then
            local under = W.get(o.x, o.y, o.z - 1)
            local was = W.under and W.under[key]
            W.set(o.x, o.y, o.z, was or (under.shape == 'WALL' and 'FLOOR' or 'EMPTY'))
        elseif o.text == 'Cw' or o.text == 'Cf' then
            W.under = W.under or {}
            W.under[key] = W.get(o.x, o.y, o.z).shape
            W.set(o.x, o.y, o.z, o.text == 'Cw' and 'WALL' or 'FLOOR', 'CONSTRUCTION')
            W.bld[key] = nil
        elseif b then b.built = true end
    end
    W.orders = {}
    if W.link then W.targets = {W.link}; W.link = nil end
end
G.mechanisms = function() return W.mech end
G.lever_spot = function() return {x = 10, y = 10, z = 160} end
G.lever_targets = function() return W.targets or {} end
G.linking = function() return W.link ~= nil end
G.link = function(l, s) W.link = s; W.mech = W.mech - 2; order({what = 'link', n = 1}); return {ok = true} end
G.name_lever = function() end
G.planned = function(p) return G.building(p, 'Construction') ~= nil end
function W.fall()
    local s = W.store.site
    local p = env.parts(s)
    W.bld[k(p.support.x, p.support.y, p.support.z)] = nil
    W.targets = {}
    for _, c in ipairs(p.slab) do
        W.set(c.x, c.y, c.z, 'EMPTY')
        W.set(c.x, c.y, c.z - 1, 'EMPTY')
        for _, u in ipairs(W.units) do if u.x == c.x and u.y == c.y and u.z < c.z and u.z >= c.z - 2 then u.dead = true end end
    end
end
G.pull = function(id) W.pulls = W.pulls + 1; W.pulled_at = W.tick; if W.pulls >= W.take_pull then W.fall() end return true end
G.trigger = function() W.triggered = true; if W.take_pull < 99 then W.fall() end return true end
G.barrier = function() return W.up end
G.units = function() if W.no_units then error('unread') end return W.units end
G.pos = function(u) return u.x, u.y, u.z end
G.dead = function(u) return u.dead == true end
G.great = function(u) return u.kind == 'beast' end
G.folk = function(u) if u.kind == 'blur' then error('unread') end return u.kind == 'dwarf' end
G.beasts = function()
    local o = {}
    for _, u in ipairs(W.units) do
        if u.kind == 'beast' and not u.dead then table.insert(o, {id = u.id, name = u.name, kind = 'forgotten beast', cavern = true, x = u.x, y = u.y, z = u.z}) end
    end
    return o
end
W.below = 0
G.below = function() if W.below == 'unread' then return nil end return W.below end
G.dangers = function() return W.dangers end
G.sealed = function() return W.sealed end
G.reached = function() return W.reached or not W.hatch_closed end
G.pull_hatch = function() W.hatch_closed = not W.hatch_closed; order({what = 'hatch ' .. (W.hatch_closed and 'shut' or 'open'), n = 1}); return true end
G.lock_door = function(id, l) W.doors[id] = l end
G.door_locked = function(id) return W.doors[id] == true end
G.set_gate = function(open) W.hatch_closed = not open; W.up = not open; order({what = 'gate ' .. (open and 'open' or 'shut'), n = 1}); return {ok = true} end
G.find_animal = function() return W.animals and 70 or nil end
G.set_animal = function(id, p) table.insert(W.units, {id = id, kind = 'dwarf', x = p.x, y = p.y, z = p.z, bait = true}); return {id = id, from = {x = 1, y = 1, z = 160}} end
G.return_animal = function(b) for i, u in ipairs(W.units) do if u.id == b.id and not u.dead then table.remove(W.units, i); W.returned = b.id; return true end end return false end
G.animal_pos = function(id) for _, u in ipairs(W.units) do if u.id == id and not u.dead then return {x = u.x, y = u.y, z = u.z} end end end
G.beast_dead = function(id) if W.blind_dead then error('unread') end for _, u in ipairs(W.units) do if u.id == id then return u.dead == true end end error('gone') end
G.post = function(top) return {x = top.x + 1, y = top.y, z = top.z} end
W.env = env
-- n ticks pass, the watcher's timers run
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
if feat then
    local fenv = setmetatable({reqscript = function(n) assert(n == 'ai-drop'); return env end}, {__index = _G})
    assert(load(feat, 'ai-feat-drop', 't', fenv))()
    W.FEATURE, W.PART_VERSION = fenv.FEATURE, fenv.PART_VERSION
end
return W
"""


def world(way: dict | None = None, high: int = 0):
    """A world of solid rock with a cavern way as the fort's report has it; the cavern
    beyond its door `high` levels tall over the tunnel's level."""
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-drop.lua").read_text(encoding="utf-8")
    feat = (ROOT / "lua" / "ai-feat-drop.lua").read_text(encoding="utf-8")
    W = lua.execute(SIM, src, feat)
    way = way or WAYS["C"]["cavern_way"]
    top, b1, door, out = way["top"], way["bridge"], way["door"], way["out"]
    z, n = door["z"], way["length"]
    d = (out["x"] - door["x"], out["y"] - door["y"])
    assert (top["x"] + d[0] * n, top["y"] + d[1] * n) == (door["x"], door["y"]), way
    assert (b1["x"], b1["y"]) == (top["x"] + d[0], top["y"] + d[1])
    for zz in range(z, top["z"] + 1):
        W["set"](top["x"], top["y"], zz, "STAIR_UPDOWN")
    tunnel = []
    for i in range(1, n + 1):
        p = {"x": top["x"] + d[0] * i, "y": top["y"] + d[1] * i, "z": z}
        W["set"](p["x"], p["y"], z, "FLOOR")
        tunnel.append(p)
    for i in range(n + 1, n + 8):
        for side in range(-4, 5):
            for dz in range(0, high + 1):
                W["set"](top["x"] + d[0] * i - d[1] * side, top["y"] + d[1] * i + d[0] * side, z + dz,
                         "FLOOR" if dz == 0 else "EMPTY", "STONE", lua.table_from({"feature": True}))
    W["wayrec"] = lua.table_from({"plan": {"top": top, "bottom_z": z, "tunnel": tunnel, "door": door, "dir": list(d),
                                          "out": out}, "started": 77, "bridge_id": 5, "lever_id": 6, "z_bottom": z - 14,
                                  "z_top": z + 9}, recursive=True)
    W.lua = lua
    return W, lua


def place(W, lua, kind, i, side=0, dz=0, uid=1, name="Urist"):
    c = W["env"]["cell"](W["store"]["site"], i, side, dz)
    u = lua.table_from({"id": uid, "kind": kind, "x": c["x"], "y": c["y"], "z": c["z"], "name": name})
    n = len(W["units"])
    W["units"][n + 1] = u
    return u


def far_dwarf(W, lua):
    W["units"][len(W["units"]) + 1] = lua.table_from({"id": 1, "kind": "dwarf", "x": 1, "y": 1, "z": 160})


def do(W, lua, step="build", **kw):
    return W["FEATURE"]["actions"]["drop"](lua.table_from(dict(kw, step=step)))


def built(way=None, high=0, stop=None, shaft=False):
    """The whole build, the dwarves doing each step before the next; the stages in order."""
    W, lua = world(way, high)
    far_dwarf(W, lua)
    W["doors"][9] = True
    stages = []
    for _ in range(60):
        r = do(W, lua, shaft=shaft)
        if r["ok"]:
            stages.append(r["stage"])
            if stop and r["stage"] == stop:
                return W, lua, stages
        elif r["error"] == "it is built":
            return W, lua, stages
        else:
            raise AssertionError((r["error"], stages))
        W["work"]()
        W["tick"] += 100
    raise AssertionError(stages)


def holds(W, start, support=True):
    """The cave-in rule, copied small: tiles held through their four neighbours, the walls over and
    under, and a support (its tile and the one over it), as far as untouched rock three tiles off."""
    p = W["env"]["parts"](W["store"]["site"])
    sup = tuple(p["support"][c] for c in "xyz")
    top = (sup[0], sup[1], sup[2] + 1)

    def kind(c):
        t = W["get"](*c)
        if t["shape"] in ("EMPTY", "RAMP_TOP"):
            return None
        return "wall" if t["shape"] == "WALL" else "floor"
    seen, todo_ = {start}, [start]
    while todo_:
        c = todo_.pop()
        if max(abs(a - b) for a, b in zip(c, start)) > 9:
            return True
        near = [(c[0] + dx, c[1] + dy, c[2]) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        if kind(c) == "wall":
            near += [(c[0], c[1], c[2] - 1), (c[0], c[1], c[2] + 1)]
        else:
            near += [(c[0], c[1], c[2] - 1)] if kind((c[0], c[1], c[2] - 1)) == "wall" else []
        if support and c == sup:
            near.append(top)
        if support and c == top:
            near.append(sup)
        for n in near:
            if n not in seen and kind(n):
                seen.add(n)
                todo_.append(n)
    return False


def xyz(c):
    return tuple(c[k] for k in "xyz")


# --- the site -----------------------------------------------------------------------------

@test("the old code has no such trap; the ways of B, C, D, E and F as the forts dug them (8 to 18 tiles) all take one")
def _():
    for f, r in WAYS.items():
        W, _lua = world(r["cavern_way"])
        s = W["env"]["plan_site"](W["env"]["GAME"]["read"], None, W["wayrec"]["plan"])
        s = s[0] if isinstance(s, tuple) else s
        assert s and s["k"] == 3, (f, s)
        p = W["env"]["parts"](s)
        # the bait right behind the kill tiles, B1 before it; the slab over the kill tiles and one more
        assert xyz(p["bait"]) == xyz(W["env"]["cell"](s, 2, 0, 0))
        assert [xyz(c)[:2] for c in p["kill"].values()] == [xyz(c)[:2] for c in p["slab"].values()][:3]
        assert max(c["i"] for c in p["upper"].values()) < r["cavern_way"]["length"], f


@test("no site: a cavern as tall as the room at the way's end, water, a hall beside, a level over it, an open "
      "level under the tunnel, a trap on its tiles, the dig guard, an unread tile, a short tunnel")
def _():
    def why(change=None, way=None, high=0, forbid=None):
        W, lua = world(way, high)
        sites = {"x": 104 - 1, "y": 160, "z": 137, "dx": 1, "dy": 0, "k": 3, "length": 8}
        c = lambda i, side, dz: xyz(W["env"]["cell"](lua.table_from(sites), i, side, dz))     # noqa: E731
        if change:
            change(W, lua, c)
        r = W["env"]["plan_site"](W["env"]["GAME"]["read"], forbid, W["wayrec"]["plan"])
        assert isinstance(r, tuple) and r[0] is None, r
        return r[1]

    t = lambda **kw: (lambda W, lua, c, at: W["set"](*c(*at), kw.get("shape", "WALL"), kw.get("mat", "STONE"),  # noqa: E731
                                                     lua.table_from(kw.get("extra", {}))))
    assert "water" in why(lambda W, lua, c: t(extra={"liquid": True})(W, lua, c, (4, 1, 1)))
    assert "aquifer" in why(lambda W, lua, c: t(extra={"aquifer": True})(W, lua, c, (4, 0, 3)))
    assert "beside the room" in why(lambda W, lua, c: t(shape="FLOOR")(W, lua, c, (5, 2, 2)))
    assert "over the room" in why(lambda W, lua, c: t(shape="FLOOR")(W, lua, c, (5, 0, 3)))
    assert "under the tunnel" in why(lambda W, lua, c: t(shape="FLOOR")(W, lua, c, (4, 0, -1)))
    assert "under the tunnel" in why(lambda W, lua, c: t(extra={"feature": True})(W, lua, c, (4, 1, -2)))
    assert "building" in why(lambda W, lua, c: t(shape="FLOOR", extra={"building": True})(W, lua, c, (4, 0, 0)))
    assert "read" in why(lambda W, lua, c: W["unread"].__setitem__(",".join(map(str, c(4, 0, 2))), True))
    assert "dig guard" in why(forbid=lambda x, y, z: "a spire" if z == 139 else None)
    # the cavern reaching over the door's tile at the room's height: the margin is not rock
    assert why(lambda W, lua, c: t(shape="EMPTY", extra={"feature": True})(W, lua, c, (8, 0, 2)))
    short = copy.deepcopy(WAYS["C"]["cavern_way"])
    short.update(length=7, door=dict(short["door"], x=110), out=dict(short["out"], x=111))
    assert "7 tiles long" in why(way=short)


@test("a longer tunnel with bad rock at its start takes the slab farther along")
def _():
    W, lua = world(WAYS["D"]["cavern_way"])
    s0 = W["env"]["plan_site"](W["env"]["GAME"]["read"], None, W["wayrec"]["plan"])
    c = W["env"]["cell"](s0, 5, 0, -1)
    W["set"](c["x"], c["y"], c["z"], "FLOOR")
    s = W["env"]["plan_site"](W["env"]["GAME"]["read"], None, W["wayrec"]["plan"])
    assert s["k"] == 7, s["k"]           # tile 6 is the first whose bait has rock under it


# --- the build ----------------------------------------------------------------------------

@test("built a step at a time, in this order; B1 never lowered; the hatch opened for the builders and shut after")
def _():
    W, lua, stages = built()
    assert stages == ["site", "dig", "dig", "support", "lever", "link", "ring", "cut", "lid"], stages
    what = [x["what"] for x in W["log"].values()]
    assert not any(w.startswith("gate") for w in what) and W["up"] is True
    assert what[0] == "hatch open" and W["hatch_closed"] is True and not W["store"]["hatch"], what
    r = W["FEATURE"]["sections"]["drop"]()
    assert r["state"] == "ready" and r["arm_why"] == "no great beast in its cavern", r["arm_why"]


@test("the slab is held at every step, by the support alone at the end, and by nothing without it; the rest stays")
def _():
    for shaft in (False, True):
        for stop in ("support", "link", "ring", "cut", "lid"):
            W, _lua, _st = built(stop=stop, shaft=shaft)
            W["work"]()
            p = W["env"]["parts"](W["store"]["site"])
            for c in p["slab"].values():
                assert holds(W, xyz(c)), (stop, xyz(c))
                assert holds(W, xyz(c), support=False) == (stop in ("support", "link", "ring")), (stop, xyz(c))
            for c in list(p["deck"].values()) + list(p["tunnel"].values()):
                if W["get"](*xyz(c))["shape"] != "EMPTY":
                    assert holds(W, xyz(c), support=False), (stop, xyz(c))


@test("each step is judged by the map: marked but not dug waits; a support not finished waits; a planned wall is "
      "not ordered twice; no mechanisms, no link")
def _():
    W, lua, _s = built(stop="dig")
    r = do(W, lua)
    assert r["ok"] and r["stage"] == "dig"            # the other level
    r = do(W, lua)
    assert not r["ok"] and r["waiting"] and "dig is under way" in r["error"], r["error"]
    W, lua, _s = built(stop="support")
    assert "support is under way" in do(W, lua)["error"]
    W, lua, _s = built(stop="lid")
    n = len(W["log"])
    assert "lid is under way" in do(W, lua)["error"] and len(W["log"]) == n
    W, lua, _s = built(stop="lever")
    W["work"]()
    W["mech"] = 1
    assert "2 free mechanisms" in do(W, lua)["error"]


@test("the last cut and the walls wait for whoever is on, under or beside the slab; one left on it gets a floor back, "
      "one walled in gets out at once (a danger near or not)")
def _():
    W, lua, _s = built(stop="ring")
    W["work"]()
    for at in ((4, 0, 0), (4, 0, 2), (5, 0, 1), (8, 0, 0)):
        u = place(W, lua, "dwarf", *at, uid=2)
        assert "the last cut waits" in do(W, lua)["error"], at
        u["dead"] = True
    W["up"] = False
    assert "drawbridge is down" in do(W, lua)["error"]
    W, lua, _s = built(stop="cut")
    W["work"]()
    u = place(W, lua, "dwarf", 4, 0, 2, uid=2)
    r = do(W, lua)
    assert r["ok"] and r["stage"] == "gap_floor"
    u["dead"] = True
    W, lua, _s = built()
    place(W, lua, "dwarf", 5, 1, 1, uid=2)
    W["dangers"] = lua.table_from([lua.table_from({"name": "a troll", "d": 3})])
    r = do(W, lua)
    assert r["ok"] and r["stage"] == "open_lids", r["error"]


@test("the builders' hatch: not with a danger near, a seal, the drawbridge down or the dangers unread; a danger "
      "that comes shuts it, but not on a dwarf in the room; at most three days")
def _():
    W, lua = world()
    far_dwarf(W, lua)
    do(W, lua)
    for k, v, words in (("dangers", lua.table_from([lua.table_from({"name": "a troll"})]), "a troll is near"),
                        ("dangers", None, "could not be read"), ("sealed", True, "the seal holds"), ("up", False, "is down")):
        old = W[k]
        W[k] = v
        r = do(W, lua)
        assert r["waiting"] and words in r["error"] and W["hatch_closed"], (k, r["error"])
        W[k] = old
    assert do(W, lua)["ok"] and not W["hatch_closed"]
    u = place(W, lua, "dwarf", 0, 0, 1, uid=2)
    W["dangers"] = lua.table_from([lua.table_from({"name": "a troll", "d": 9})])
    W["pass"](200)
    assert not W["hatch_closed"]
    u["dead"] = True
    W["pass"](200)
    assert W["hatch_closed"]
    W["dangers"] = lua.table()
    assert do(W, lua)["ok"] or not W["hatch_closed"]
    W["pass"](3 * DAY + 200)
    assert W["hatch_closed"]


# --- armed --------------------------------------------------------------------------------

def ready(**kw):
    W, lua, _s = built(**kw)
    W["doors"][9] = True
    return W, lua, place(W, lua, "beast", 14, uid=50, name="Shoreperplex")


@test("armed only with every fact read and good; the bait set and the way's door opened; else why not")
def _():
    W, lua, beast = ready()
    def refused(words):
        r = do(W, lua, "arm")
        assert not r["ok"] and words in r["error"], (words, r["error"])
        assert not W["store"]["armed"] and W["doors"][9] is True and len(W["units"]) <= 3
    for k, v, words in (("up", False, "not proven shut"), ("up", None, "not proven shut"), ("below", 2, "in the caverns"),
                        ("below", "unread", "can't be counted"), ("no_units", True, "not built (unread)"),
                        ("targets", lua.table_from([101, 5]), "support alone"), ("animals", False, "no bait")):
        old = W[k]
        W[k] = v
        refused(words)
        W[k] = old
    u = place(W, lua, "dwarf", 6, uid=2)
    refused("in the tunnel or the rooms")
    u["dead"] = True
    r = do(W, lua, "arm")
    assert r["ok"] and r["bait"] == "animal" and W["doors"][9] is False
    assert list(W["env"]["held_open"]()) == [9]
    bait = [u for u in W["units"].values() if u["bait"]][0]
    assert xyz(bait) == xyz(W["env"]["parts"](W["store"]["site"])["bait"])
    assert W["FEATURE"]["sections"]["drop"]()["state"] == "armed"


def walk(W, beast, from_i, ticks_a_tile=10):
    """The beast one tile nearer each ticks_a_tile, as far as the tile before the bait."""
    n = {"t": 0, "i": from_i}

    def each(_w):
        n["t"] += 1
        if beast["dead"] or n["t"] % ticks_a_tile or n["i"] <= 3:
            return
        n["i"] -= 1
        c = W["env"]["cell"](W["store"]["site"], n["i"], 0, 0)
        beast["x"], beast["y"], beast["z"] = xyz(c)
    return each


@test("the beast walks in: nothing before it is under the slab, then pulled within a look, killed, bait kept, door locked")
def _():
    for shaft in (False, True):
        W, lua, beast = ready(shaft=shaft)
        assert do(W, lua, "arm")["ok"]
        site = W["store"]["site"]
        seen = []
        step = walk(W, beast, 14)

        def each(w):
            step(w)
            if not W["pulls"]:
                seen.append((xyz(beast), W["tick"]))
        W["pass"](100 + 14 * 10, each)
        kill = [xyz(c) for c in W["env"]["parts"](site)["kill"].values()]
        assert W["pulls"] == 1 and beast["dead"], (W["pulls"], xyz(beast))
        first = min(t for p, t in seen if p in kill)
        assert W["pulled_at"] - first <= 5, (W["pulled_at"], first)
        f = W["store"]["fired"]
        assert f["result"] == "killed" and W["store"]["kills"] == 1 and f["fell"] <= 5
        assert W["doors"][9] is True and W["returned"] == 70 and W["up"] is True
        assert W["FEATURE"]["sections"]["drop"]()["state"] == "resting"


@test("a citizen on, under or beside the slab, a unit that can't be read, or a halted AI: not pulled; the first two "
      "gone, it is")
def _():
    for kind, at in (("dwarf", (3, 0, 0)), ("dwarf", (5, 0, 2)), ("dwarf", (6, 1, 1)), ("dwarf", (7, 0, 0)), ("blur", (4, 0, 1))):
        W, lua, beast = ready()
        do(W, lua, "arm")
        c = W["env"]["cell"](W["store"]["site"], 4, 0, 0)
        beast["x"], beast["y"], beast["z"] = xyz(c)
        u = place(W, lua, kind, *at, uid=2)
        W["pass"](60)
        assert W["pulls"] == 0 and W["store"]["armed"], (kind, at)
        assert any("held" in e["text"] for e in W["store"]["log"].values())
        u["dead"] = True
        if kind == "blur":
            u["kind"] = "dwarf"
        W["pass"](20)
        assert W["pulls"] == 1, (kind, at)
    W, lua, beast = ready()
    do(W, lua, "arm")
    W["halted"] = True
    c = W["env"]["cell"](W["store"]["site"], 4, 0, 0)
    beast["x"], beast["y"], beast["z"] = xyz(c)
    W["pass"](200)
    assert W["pulls"] == 0


@test("it stands down by itself: the drawbridge down, a citizen below, no beast left, not renewed for three days, "
      "nothing came in 28 days (then it rests); the door locked, the bait home")
def _():
    def run(change, ticks=300, renew=False):
        W, lua, beast = ready()
        W["pass"](1)
        beast["x"] += 60                               # far off
        assert do(W, lua, "arm")["ok"]
        change(W, beast)
        for _ in range(max(1, ticks // DAY)):
            if renew:
                do(W, lua, "keep")
            W["pass"](min(ticks, DAY))
        assert not W["store"]["armed"] and W["doors"][9] is True and W["returned"] == 70 and W["pulls"] == 0
        return W, lua, [e["text"] for e in W["store"]["log"].values()][-1]
    assert "barrier" in run(lambda W, b: W.__setitem__("up", False))[2]
    assert "citizens in the caverns" in run(lambda W, b: W.__setitem__("below", 1))[2]
    assert "no beast" in run(lambda W, b: b.__setitem__("dead", True))[2]
    assert "no longer asks" in run(lambda W, b: None, 4 * DAY)[2]
    W, lua, text = run(lambda W, b: None, 29 * DAY, renew=True)
    assert "nothing came" in text and "rests" in do(W, lua, "arm")["error"]


@test("the bait gone is replaced while nothing is near; an arming with no animal left stands down")
def _():
    W, lua, beast = ready()
    beast["x"] += 60
    do(W, lua, "arm")
    bait = [u for u in W["units"].values() if u["bait"]][0]
    bait["dead"], bait["id"] = True, 71
    W["pass"](200)
    assert W["store"]["armed"] and any(e["text"] == "bait replaced" for e in W["store"]["log"].values())
    for u in W["units"].values():
        if u["bait"]:
            u["dead"] = True
    W["animals"] = False
    W["pass"](200)
    assert not W["store"]["armed"]


@test("no spare animal: a table is set by dwarves through the way's own gate, its door locked, no beast about; "
      "then the gate is shut and the trap arms on it")
def _():
    W, lua, _s = built()
    W["animals"] = False
    assert do(W, lua)["stage"] == "bait" and W["up"] is False and W["doors"][9] is True
    W["work"]()
    for at in ((2, 0, 0), (1, 0, 0), (0, 0, 5)):          # in the tunnel, on B1, on the stair: never shut on him
        u = place(W, lua, "dwarf", *at, uid=2)
        W["pass"](120)
        assert W["up"] is False and W["store"]["table_open"], at
        u["dead"] = True
    W["pass"](120)
    assert W["up"] is True and W["hatch_closed"] is True and not W["store"]["table_open"]
    do(W, lua)
    assert W["doors"][9] is False                 # the way's door given back
    place(W, lua, "beast", 14, uid=50)
    assert do(W, lua, "arm")["bait"] == "table"


@test("the bait animal in the game: a spare male of the commonest kind, never a pet, a grazer, a war beast or a "
      "caged one; moved into a pen of its own, and back into its old one")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    out = lua.execute(r"""
local src = ...
local zones, units = {}, {}
local function vec(t)
    return setmetatable(t, {__index = {erase = function(s, i) table.remove(s, i + 1) end,
                                       insert = function(s, _, v) table.insert(s, v) end}})
end
-- DF's vectors count from 0
local function vec0(list)
    local d = list
    return setmetatable({}, {__len = function() return #d end, __index = function(_, i)
        if type(i) == 'number' then return d[i + 1] end
        if i == 'erase' then return function(_, n) table.remove(d, n + 1) end end
        if i == 'insert' then return function(_, _, v) table.insert(d, v) end end
        if i == 'list' then return d end
    end})
end
local function unit(id, race, x)
    local u = {id = id, race = race, pos = {x = 1, y = id, z = 160}, flags1 = {}, general_refs = vec0({}), x = x or {}}
    units[#units + 1] = u
    return u
end
local env = setmetatable({}, {__index = _G})
local function is(k, no) return function(u) return (u.x[k] or false) ~= (no or false) end end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.require = function() return {insert_sorted = function(v, id) v:insert('#', id) end} end
local REF = 7
env.df = {general_ref_type = {BUILDING_CIVZONE_ASSIGNED = REF}, global = {world = {units = {active = units}}},
    unit = {find = function(id) for _, u in ipairs(units) do if u.id == id then return u end end end},
    building = {find = function(id) return zones[id] end},
    general_ref_building_civzone_assignedst = {new = function() return {getType = function() return REF end, delete = function() end} end}}
env.dfhack = {units = {isAlive = is('dead', true), isTame = is('wild', true), isOwnCiv = is('foreign', true), isAnimal = is('person', true),
    isAdult = is('young', true), isPet = is('pet'), isGrazer = is('grazer'), isWar = is('war'), isHunter = is('hunter'),
    isMarkedForSlaughter = is('knife'), isMale = is('male'), isDead = is('dead'),
    getGeneralRef = function(u, ty) for _, r in ipairs(u.general_refs.list) do if r:getType() == ty then return r end end end,
    teleport = function(u, p) u.pos = p return true end},
    buildings = {findCivzonesAt = function(p) for _, z in pairs(zones) do if z.x == p.x then return {z} end end end}}
env.reqscript = function() error('not here') end
assert(load(src, 'f', 't', env))()
for i = 1, 5 do unit(i, 1, {grazer = true}) end
unit(10, 2, {pet = true}); unit(11, 2, {war = true}); unit(12, 2); unit(13, 2); unit(14, 2, {male = true})
unit(15, 2, {male = true}).flags1.caged = true
unit(20, 3); unit(21, 3)
local id = env.find_animal()
zones[1] = {id = 1, x = 500, name = 'the pasture', assigned_units = vec0({14})}
local u = env.df.unit.find(14)
local r = env.df.general_ref_building_civzone_assignedst.new(); r.building_id = 1; u.general_refs:insert('#', r)
local b = env.set_animal(id, {x = 40, y = 2, z = 9}, 'AI drop bait', function(text, p, mode)
    zones[2] = {id = 2, x = p.x, name = text:match('name="([^"]+)"'), assigned_units = vec0({})} assert(mode == 'zone') return true end)
local mid = {u.pos.x, #zones[1].assigned_units, #zones[2].assigned_units, #u.general_refs, u.general_refs[0].building_id}
env.return_animal(b)
return {id = id, mid = mid, last = {u.pos.y, #zones[1].assigned_units, #zones[2].assigned_units, #u.general_refs, u.general_refs[0].building_id}}
""", (ROOT / "lua" / "ai-feat-drop.lua").read_text(encoding="utf-8"))
    assert out["id"] == 14
    assert list(out["mid"].values()) == [40, 0, 1, 1, 2], list(out["mid"].values())
    assert list(out["last"].values()) == [14, 1, 0, 1, 1], list(out["last"].values())


# --- the fall, and after -------------------------------------------------------------------

@test("a pull that does not take is made again, then the support's own bit; if the beast has gone meanwhile it is not")
def _():
    for take, stay in ((2, True), (50, True), (99, False)):
        W, lua, beast = ready()
        W["take_pull"] = take
        do(W, lua, "arm")
        c = W["env"]["cell"](W["store"]["site"], 4, 0, 0)
        beast["x"], beast["y"], beast["z"] = xyz(c)
        W["pass"](6)
        assert W["pulls"] == 1
        if not stay:
            beast["x"] += 30
        W["pass"](700)
        f = W["store"]["fired"]
        if stay:
            assert f["result"] == "killed" and W["pulls"] == 2 and bool(W["triggered"]) == (take == 50)
        else:
            assert f["result"] == "no fall" and W["pulls"] == 1 and not W["triggered"] and not W["store"]["misses"]


@test("a miss is a miss: counted, nothing opened; whether the beast is dead unread is not a kill; three misses, no more")
def _():
    W, lua, beast = ready()
    do(W, lua, "arm")
    c = W["env"]["cell"](W["store"]["site"], 4, 0, 0)
    beast["x"], beast["y"], beast["z"] = xyz(c)
    W["blind_dead"] = True
    W["pass"](700)
    assert W["store"]["fired"]["result"] == "missed" and W["store"]["misses"] == 1 and W["up"] is True
    assert "nobody goes in" in do(W, lua)["error"]
    W["store"]["misses"] = 3
    W["tick"] += 5 * DAY
    assert do(W, lua)["given_up"]
    assert W["FEATURE"]["sections"]["drop"]()["given_up"]


@test("after a fall: the rooms stay walled while the way's door is not shut, then the deck and a slab of built floors, "
      "held by the new support alone, and it arms again")
def _():
    W, lua, beast = ready()
    do(W, lua, "arm")
    W["pass"](300, walk(W, beast, 14))
    assert beast["dead"]
    W["tick"] += 4 * DAY
    W["no_door"] = True
    r = do(W, lua)
    assert r["waiting"] and "stays walled" in r["error"], r["error"]
    W["no_door"] = None
    assert W["store"]["door_held"] and W["doors"][9] is True      # (as the fall left it, never touched below)
    W["mech"] = 5
    stages = []
    for _ in range(60):
        r = do(W, lua)
        if not r["ok"]:
            assert r["error"] == "it is built", (r["error"], stages)
            break
        stages.append(r["stage"])
        W["work"]()
        W["tick"] += 100
    assert W["doors"][9] is False                 # built again: the way's door given back
    assert stages == ["open_lids"] + ["deck"] * 4 + ["gap_floor"] + ["slab"] * 4 + ["support", "link", "cut", "lid"], stages
    p = W["env"]["parts"](W["store"]["site"])
    for c in p["slab"].values():
        assert holds(W, xyz(c)) and not holds(W, xyz(c), support=False)
    place(W, lua, "beast", 14, uid=51, name="Crawledace")
    assert do(W, lua, "arm")["ok"]


@test("(review) the bait's table: not with the way open already, nor when its door does not lock; a table never "
      "built does not keep the gate open, a load in between or not")
def _():
    W, lua, _s = built()
    W["animals"] = False
    W["up"] = False
    assert "way is open" in do(W, lua)["error"] and not W["store"]["table_open"]
    W["up"] = True
    lock = W["env"]["GAME"]["lock_door"]
    W["env"]["GAME"]["lock_door"] = lambda i, on: None
    W["doors"][9] = False
    assert "did not lock" in do(W, lua)["error"] and W["up"] is True and W["hatch_closed"] is True
    W["env"]["GAME"]["lock_door"] = lock
    assert do(W, lua)["stage"] == "bait" and W["up"] is False
    W["FEATURE"]["on_unload"]()
    W["FEATURE"]["on_load"]()
    W["pass"](3 * DAY + 200)
    assert W["up"] is True and not W["store"]["table_open"] and W["store"]["bait_rest"] > W["tick"]


@test("(review) the lever linked to something more, or another support in its place: not pulled, stood down; nor a "
      "second pull then, nor while halted; the barrier down with the beast under the slab, it is pulled")
def _():
    def under(change, take=1, late=None):
        W, lua, beast = ready()
        W["take_pull"] = take
        assert do(W, lua, "arm")["ok"]
        beast["x"], beast["y"], beast["z"] = xyz(W["env"]["cell"](W["store"]["site"], 4, 0, 0))
        change(W, lua)
        W["pass"](7)
        if late:
            late(W, lua)
        W["pass"](100)
        return W
    more = lambda W, lua: W.__setitem__("targets", lua.table_from([*W["targets"].values(), 5]))     # noqa: E731

    def other(W, lua):
        p = W["env"]["parts"](W["store"]["site"])["support"]
        W["bld"][",".join(map(str, xyz(p)))]["id"] = 999
    for change in (more, other):
        W = under(change)
        assert W["pulls"] == 0 and not W["store"]["armed"] and W["doors"][9] is True
    none = lambda W, lua: None     # noqa: E731
    halt = lambda W, lua: W.__setitem__("halted", True)     # noqa: E731
    for late in (more, other, halt):
        W = under(none, 50, late)
        assert W["pulls"] == 1 and not W["triggered"]
    assert under(lambda W, lua: W.__setitem__("up", False))["pulls"] == 1


@test("(review) a lapsed arming never fires, even as the last thing that held it goes; a dry arm renews nothing")
def _():
    W, lua, beast = ready()
    do(W, lua, "arm")
    beast["x"], beast["y"], beast["z"] = xyz(W["env"]["cell"](W["store"]["site"], 4, 0, 0))
    u = place(W, lua, "dwarf", 6, uid=2)
    then = W["store"]["armed"]["renewed"]
    W["pass"](DAY)
    assert W["store"]["armed"] and do(W, lua, "arm", dry_run=True)["ok"] and W["store"]["armed"]["renewed"] == then
    W["pass"](2 * DAY + 60)
    assert not W["store"]["armed"]
    u["dead"] = True
    W["pass"](200)
    assert W["pulls"] == 0


@test("(review) one behind the walls is let out: by the watcher after the walls are ordered, by the step with a danger "
      "near, after a fall or with the drawbridge broken; the hatch opened for him while B1 is up")
def _():
    W, lua, _s = built(stop="lid")
    W["work"]()
    W["reached"], W["hatch_closed"] = False, True
    place(W, lua, "dwarf", 2, 0, 1, uid=2)
    assert W["FEATURE"]["sections"]["drop"]()["trapped"]
    W["pass"](120)
    assert [x["what"] for x in W["log"].values()][-3:] == ["unbuild", "unbuild", "hatch open"]
    for kind in ("fall", "bridge"):
        W, lua, _s = built()
        W["pass"](200)
        place(W, lua, "dwarf", 2, 0, 1, uid=2)
        if kind == "fall":
            W["store"]["fired"] = lua.table_from({"tick": W["tick"], "done": W["tick"]})
        else:
            W["env"]["GAME"]["way_status"] = lambda *_a: lua.table_from({"state": "bridge"})
        assert W["FEATURE"]["sections"]["drop"]()["trapped"]
        assert do(W, lua)["stage"] == "open_lids", kind


@test("(review) the way's door is given back when the brain is gone, and when it is given up; a new way starts anew")
def _():
    for how in ("gone", "given up"):
        W, lua, beast = ready()
        do(W, lua, "arm")
        W["FEATURE"]["actions"]["drop_disarm"](lua.table())
        assert W["doors"][9] is True
        if how == "gone":
            W["pass"](2 * DAY)
            beast["dead"] = True
            W["pass"](4 * DAY)
        else:
            beast["dead"] = True
            W["store"]["misses"] = 3
            assert do(W, lua, dry_run=True)["given_up"] and W["doors"][9] is True
            do(W, lua)
        assert W["doors"][9] is False, how
    W["wayrec"]["started"] = 78
    W["store"]["misses"] = 0
    assert W["FEATURE"]["sections"]["drop"]()["state"] == "none"


@test("after a load the watcher takes up an armed trap again, once; an unload stops it; a disarm works while halted")
def _():
    W, lua, beast = ready()
    do(W, lua, "arm")
    F = W["FEATURE"]
    F["on_unload"]()
    c = W["env"]["cell"](W["store"]["site"], 4, 0, 0)
    old = xyz(beast)
    beast["x"], beast["y"], beast["z"] = xyz(c)
    W["pass"](50)
    assert W["pulls"] == 0
    beast["x"], beast["y"], beast["z"] = old
    F["on_load"]()
    F["on_load"]()
    assert sum(1 for t in W["timers"].values() if t["f"]) <= 2
    beast["x"], beast["y"], beast["z"] = xyz(c)
    W["pass"](50)
    assert W["pulls"] == 1
    assert list(F["halted_ok"].values()) == ["drop_disarm"]
    W, lua, beast = ready()
    do(W, lua, "arm")
    assert F["actions"] and W["FEATURE"]["actions"]["drop_disarm"](lua.table())["ok"] and not W["store"]["armed"]


@test("dry runs change nothing; every read of the game's names is one this DF has")
def _():
    W, lua = world()
    far_dwarf(W, lua)
    assert do(W, lua, dry_run=True)["dry_run"] and not W["store"]["site"]
    do(W, lua)
    assert do(W, lua, dry_run=True)["dry_run"] and not len(W["log"])
    import strict_fakes
    assert strict_fakes.known("building_supportst", "support_flags")
    assert "triggered" in strict_fakes.data()["types"]["building_support_flag"]["f"]
    for t, f in (("building_bridgest", "gate_flags"), ("building_civzonest", "assigned_units"), ("unit_flags1", "rider"),
                 ("unit_flags1", "ridden"), ("unit_flags1", "caged"), ("unit_flags1", "chained")):
        assert strict_fakes.known(t, f), (t, f)
    assert (ROOT / "lua" / "ai-drop.lua").stat().st_size < 60_000      # (0.117: the limit of every Lua file, as test_106_artifacts has it)


# --- the brain -----------------------------------------------------------------------------

import planner_drop as PD  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402
import features  # noqa: E402

features.load()
WAY_OK = {"state": "ready", "guard": "bridge", "bridge_linked": True, "bridge_up": True, "dangers": [], "gate": "closed",
          "door": {"x": 111, "y": 160, "z": 137}}


def st(drop, way=None, **kw):
    s = {"date": {"year": 255, "tick": 50_000, "season": "spring"}, "dwarves": {"total": 90, "adults": 80},
         "settings": {}, "others_on_map": {}, "stocks": {"food": 900, "drink": 900}, "drop": drop,
         "cavern_way": dict(WAY_OK, **(way or {})), "military": {"squads": []}, "orders": []}
    s.update(kw)
    return s


def ctx(memory=None, s=None, **cfg):
    m = memory or Memory()
    m.ext = getattr(m, "ext", None) or {}
    return features.context(s or st({}), m, dict(PLANNER_CONFIG, drop_on=True, **cfg), {}, 90, {})


def run(fn, s, props=None, c=None):
    props, notes = list(props or []), []
    fn(s, c or ctx(s=s), props, notes)
    return props, notes


@test("the feature is taken whole, and is off by default: nothing of it is asked")
def _():
    assert "drop" in features.FEATURES, features.ERRORS.get("drop")
    assert PLANNER_CONFIG["drop_on"] is False
    assert "drop" not in features.active(dict(PLANNER_CONFIG))
    assert "drop" in features.active(dict(PLANNER_CONFIG, drop_on=True))


@test("build: only on a finished way with its drawbridge; a refusal and a wait are said; a step under way is asked "
      "again once a day; mechanisms ordered before the lever")
def _():
    young = PD.young_fort
    PD.young_fort = lambda s, cfg: False
    try:
        p, _n = run(PD.build, st({"state": "none"}))
        assert [x.action for x in p] == [{"type": "drop", "step": "build"}]
        assert not run(PD.build, st({"state": "none"}, {"guard": "door only"}))[0]
        assert not run(PD.build, st({"state": "none"}, dwarves={"total": 90}, others_on_map={
            "threats_that_can_reach_dwarves": [{"id": 1}]}))[0]
        p, n = run(PD.build, st({"state": "refused", "why": "an aquifer", "retry_ticks": 9}))
        assert not p and "an aquifer" in n[0]
        s = st({"state": "building", "stage": "dig", "wait": True})
        c = ctx(s=s)
        assert run(PD.build, s, c=c)[0] and not run(PD.build, s, c=c)[0]
        s = st({"state": "building", "stage": "link", "mechanisms": 1})
        p, _n = run(PD.build, s)
        assert [x.rule for x in p] == ["drop_parts"] and p[0].action["amount"] == 1
        assert not run(PD.build, st({"state": "armed"}))[0]
        # (review) one shut in: asked first of all, in a small fort with an enemy about too
        for state in ("building", "resting", "waiting"):
            p, _n = run(PD.build, st({"state": state, "trapped": True}, dwarves={"total": 9}, others_on_map={
                "threats_that_can_reach_dwarves": [{"id": 1}]}))
            assert [x.priority for x in p] == [0], state
    finally:
        PD.young_fort = young


@test("arm: a beast and every fact good; else said why; armed, it is renewed; no section or an error: nothing")
def _():
    b = {"id": 5, "name": "Gopet"}
    p, _n = run(PD.arm, st({"state": "ready", "beast": b}))
    assert p[0].rule == "drop_arm" and p[0].action == {"type": "drop", "step": "arm"}
    p, n = run(PD.arm, st({"state": "ready", "beast": b, "arm_why": "2 citizen(s) are in the caverns"}))
    assert not p and "2 citizen(s)" in n[0]
    assert not run(PD.arm, st({"state": "ready"}))[0]
    assert run(PD.arm, st({"state": "armed", "beast": b, "renewed_ticks": 900}))[0][0].rule == "drop_keep"
    assert not run(PD.arm, st({"state": "armed", "beast": b, "renewed_ticks": 10}))[0]
    for d in ({}, {"error": "x"}, None):
        assert run(PD.arm, st(d)) == ([], [])


@test("ambush: two free armed squads to the stair's top while a beast is near, never into the tunnel; off it after")
def _():
    q = lambda i, **kw: dict({"id": i, "members": 10, "power": {"armed": 8, "power": i}, "orders": 0, "ai_orders": 0}, **kw)  # noqa: E731
    post = {"x": 9, "y": 9, "z": 166}
    mil = {"squads": [q(1), q(2), q(3), q(4, orders=1), q(5, power={"armed": 1})]}
    p, _n = run(PD.ambush, st({"state": "armed", "post": post, "watch": {"near": 30}}, military=mil))
    assert [x.action["squad_id"] for x in p] == [3, 2] and all({k: x.action[k] for k in "xyz"} == post for x in p)
    assert not run(PD.ambush, st({"state": "armed", "post": post, "watch": {}}, military=mil))[0]
    mil = {"squads": [q(1, stationed=post, orders=1, ai_orders=1)]}
    p, _n = run(PD.ambush, st({"state": "resting", "post": post}, military=mil))
    assert p[0].action == {"type": "squad_orders", "squad_id": 1, "clear": True}


@test("the filter: the builders' hatch is not shut as 'job done' (a danger still shuts it); no lure or kill zone in the "
      "tunnel; armed, nothing opens the way or the seal but for a citizen left outside")
def _():
    P = lambda r, a, pr=2: Proposal(r, a, "x", pr)     # noqa: E731
    shut, now = P("cavern_way_shut", {"type": "cavern_way", "step": "shut"}), P("cavern_way_shut", {"type": "cavern_way"}, 0)
    s = st({"state": "building", "hatch_open": True})
    assert run(PD.make_way, s, [shut, now])[0] == [now]
    near = st({"state": "building", "hatch_open": True}, {"dangers": [{"id": 1, "d": 9}]})
    assert run(PD.make_way, near, [shut])[0] == [shut]
    assert run(PD.make_way, st({"state": "building", "hatch_open": True}, {"bridge_up": False}), [shut])[0] == [shut]
    lure = P("lure_build", {"type": "build_lure", "opening": "111,160,137"})
    other = P("lure_build", {"type": "build_lure", "opening": "1,2,3"})
    zone = P("killzone", {"type": "build_killzone", "entrance_id": 2})
    s = st({"state": "ready"}, killzones={"entrances": [{"id": 2, "x": 111, "y": 160, "z": 137}]})
    assert run(PD.make_way, s, [lure, other, zone])[0] == [other]
    silk = P("cavern_way_open", {"type": "cavern_way", "step": "open", "why": "silk"})
    back = P("cavern_way_open", {"type": "cavern_way", "step": "open", "why": "stranded"})
    unseal = P("beast_hunt", {"type": "seal_cavern", "open": True})
    seal = P("seal_cavern", {"type": "seal_cavern", "openings": True})
    assert run(PD.make_way, st({"state": "armed"}), [silk, back, unseal, seal])[0] == [back, seal]
    assert run(PD.make_way, st({"state": "none"}), [silk, lure])[0] == [silk, lure]


@test("journal: a line when its state, stage or a fall's result changes, not each cycle")
def _():
    m = Memory()
    m.ext = {}
    s = st({"state": "armed"})
    assert len(PD.journal(s, m)) == 1 and not PD.journal(s, m)
    s = st({"state": "resting", "fired": {"result": "killed", "fell_ticks": 5}, "kills": 1})
    assert PD.journal(s, m)[0]["fired"]["fell_ticks"] == 5
    assert not PD.journal(st({}), m)


if __name__ == "__main__":
    finish()

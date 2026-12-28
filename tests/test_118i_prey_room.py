"""(0.118 prey) The baits that no beast went for, made of a living animal in plain sight and in reach.

  * the bait room: whoever comes to the chained animal, from any side, stands on a cage trap first; a look goes to it from all sides;
  * the bench sets the beast down where it sees the animal, for the Drop too, and reads at each look whether it still does;
  * the Drop's door stays open while it is armed, and is shut again behind it;
  * the judge: never in sight is void, seen and not come for a fail; beast_prey: does it come at all.

What only a game can say: whether DF's beasts see what this reading of the map calls in sight, and whether they come.

    python tests/test_118i_prey_room.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import scenario_beast as SBE  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402


def load(path):
    """Another test file's rig, its tests not run."""
    import harness
    g = {"__file__": str(ROOT / "tests" / path), "__name__": "rig"}
    real, harness.test = harness.test, lambda name, *_a, **_k: lambda fn: fn
    try:
        exec(compile((ROOT / "tests" / path).read_text(encoding="utf-8"), path, "exec"), g)
    finally:
        harness.test = real
    return g


def src(name):
    return (ROOT / "lua" / f"{name}.lua").read_text(encoding="utf-8")


BA, DR = load("test_109_beast_bait.py"), load("test_106_drop.py")

# a drawn map for the look: W.t["x,y,z"] = a tile's shape (else FLOOR), W.door = the tile of a door
MAP = r"""
local srcs = ...
local W = {t = {}, doors = {}, bld = {}, units = {}}
local env = setmetatable({}, {__index = _G})
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
W.k = k
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {tiletype_shape = setmetatable({}, {__index = function(_, i) return i end}),
          tiletype = {attrs = setmetatable({}, {__index = function(_, i) return {shape = i} end})}, building_type = {Door = 8},
          unit = {find = function(id) return W.units[id] end}}
env.dfhack = {maps = {getTileType = function(x, y, z) if W.t[k(x, y, z)] == 'unread' then return nil end return W.t[k(x, y, z)] or 'FLOOR' end,
                      getWalkableGroup = function(p) return (W.group or {})[k(p.x, p.y, p.z)] or 1 end},
              units = {isDead = function() return false end},
              buildings = {findAtTile = function(p) return W.doors[k(p.x, p.y, p.z)] end}}
W.mods = {['ai-util'] = {}, ['ai-last-seen'] = {edge_distance = function() return 60 end},
          ['ai-spawn'] = {standable = function(x, y, z) local s = W.t[k(x, y, z)]; return s == nil or s == 'FLOOR' end}}
env.reqscript = function(n) return W.mods[n] or error('no ' .. n) end
for _, n in ipairs({'ai-beast-stay', 'ai-scenario-prey'}) do
    local e = setmetatable({}, {__index = env})
    assert(load(srcs[n], n, 't', e))()
    W.mods[n] = e
end
W.env = env
return W
"""


def drawn():
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute(MAP, lua.table_from({n: src(n) for n in ("ai-beast-stay", "ai-scenario-prey")}))


def pos(lua, x, y, z=100):
    return lua.table_from({"x": x, "y": y, "z": z})


@test("the room: from no side, slantwise either, can one stand beside the animal but over a cage trap; a look goes to it from every side")
def _():
    blua, B = BA["built"]()
    p = BA["back"](B.env.parts(B.store.site))
    at = lambda c: (c["x"], c["y"])                         # noqa: E731
    walls, traps, prey = {at(c) for c in p["walls"]}, {at(c) for c in p["traps"]}, at(p["bait"])
    near = lambda c: [(c[0] + i, c[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j]       # noqa: E731
    # walk the open ground without a step on a trap
    start = (prey[0] + 9, prey[1] + 9)
    seen, todo = {start}, [start]
    while todo:
        for n in near(todo.pop()):
            if n not in seen and n not in walls | traps and max(abs(n[0] - prey[0]), abs(n[1] - prey[1])) < 12:
                seen.add(n)
                todo.append(n)
    # the animal's chain lets it a tile off: there and at its post nobody free of a trap is beside it but behind the walls
    assert prey not in seen and at(p["top"]) in seen
    assert set(near(prey)) <= walls | traps, "a gap beside the animal"
    first = min(traps, key=lambda c: max(abs(c[0] - p["top"]["x"]), abs(c[1] - p["top"]["y"])))
    assert not {c for c in traps - {first} for n in near(c) if n in seen and n == at(p["top"])}, "the mouth reaches past the first trap"
    lua, W = drawn()
    for c in walls:
        W.t[W.k(c[0], c[1], 100)] = "FORTIFICATION"
    for dx, dy in ((12, 0), (-12, 0), (0, 12), (0, -12), (9, 7), (-5, 11), (10, -10)):
        assert W.mods["ai-beast-stay"].sees(pos(lua, prey[0] + dx, prey[1] + dy), pos(lua, *prey)) is True, (dx, dy)


@test("the look: a wall or a shut door ends it, an open one not; another level or a tile not read: not known; it stands in the beast's row")
def _():
    lua, W = drawn()
    BS = W.mods["ai-beast-stay"]
    a, b = pos(lua, 10, 10), pos(lua, 20, 10)
    assert BS.sees(a, b) is True and BS.sees(a, pos(lua, 20, 10, 99)) is None
    W.t["15,10,100"] = "WALL"
    assert BS.sees(a, b) is False
    W.t["15,10,100"] = "unread"
    assert BS.sees(a, b) is None
    W.t["15,10,100"] = None
    lua.execute("local W, shut = ...; W.d = {getType = function() return 8 end, door_flags = {closed = true}}; W.doors['15,10,100'] = W.d", W)
    assert BS.sees(a, b) is False and BS.sees(a, b, True) is True
    lua.execute("local W = ...; W.units[7] = {pos = {x = 10, y = 10, z = 100}}", W)
    row = lambda: dict(BS.approach(lua.table_from([7]), pos(lua, 18, 10), b)[1])       # noqa: E731
    assert (row()["sees"], row()["p"], row()["d"]) == (False, 10, 8), row()
    W.d.door_flags.closed = False
    assert row()["sees"] is True
    assert "p" not in dict(BS.approach(lua.table_from([7]), b)[1])


@test("the beast is set down 9-14 tiles from the animal, in its sight and off the gates; none such: the old ring is taken")
def _():
    lua, W = drawn()
    lua.execute("local W = ...; W.mods['ai-bait'] = {GAME = {anchors = function() return {{x = 86, y = 100, z = 100}} end}}", W)
    for y in range(80, 121):                                # a cliff to the east of the animal
        W.t[f"103,{y},100"] = "WALL"
    b = lua.table_from({"prey_at": pos(lua, 100, 100)})
    p = W.mods["ai-scenario-prey"].spot(b, 1)
    assert 9 <= max(abs(p.x - 100), abs(p.y - 100)) <= 14 and p.x < 103 and max(abs(p.x - 86), abs(p.y - 100)) >= 15, dict(p)
    for i in range(99, 102):
        for j in range(99, 102):
            if (i, j) != (100, 100):
                W.t[f"{i},{j},100"] = "WALL"
    assert W.mods["ai-scenario-prey"].spot(b, 1) is None
    assert W.mods["ai-scenario-prey"].in_sight("gate") is None


@test("the Drop's beast: set down in the line of the tunnel, where the animal can be seen, before any nearer tile; none: the nearest")
def _():
    lua, W = drawn()
    # stair at 50, tunnel 51..60 with its door at 60, the cavern from 61 on
    for x in range(40, 61):
        for y in range(70, 131):
            if y != 100 or x < 50:
                W.t[f"{x},{y},100"] = "WALL"
    lua.execute(r"""local W, src = ...
        W.mods['ai-drop'] = {GAME = {load = function() return {site = {x = 50, y = 100, z = 100, dx = 1, dy = 0, length = 10}} end}, parts = function() return {bait = {x = 52, y = 100, z = 100}} end}
        W.doors['60,100,100'] = {getType = function() return 8 end, door_flags = {closed = true}}
        W.mods['ai-util'].site_get = function() return {plan = {out = {x = 61, y = 100, z = 100}}} end
        local e = setmetatable({}, {__index = W.env})
        assert(load(src, 'ai-beast-invite', 't', e))()
        W.BI = e""", W, src("ai-beast-invite"))
    stand = W.mods["ai-spawn"].standable
    plain, aimed = W.BI.spot(stand)[0], W.BI.spot(stand, None, None, "drop")[0]
    see = W.mods["ai-scenario-prey"].in_sight("drop")
    assert aimed.x > 60 and see(aimed) is True and see(plain) is False, (dict(plain), dict(aimed))
    W.t["55,100,100"] = "WALL"
    again = W.BI.spot(stand, None, None, "drop")[0]
    assert (again.x, again.y) == (plain.x, plain.y), (dict(again), dict(plain), dict(aimed), see(again))


@test("the Drop armed: its door is kept open at every look, so the animal is in sight; stood down, halted or fallen: let go and locked")
def _():
    def armed():
        W, lua, beast = DR["ready"]()
        lua.execute("local W = ...; W.held = {}; W.env.GAME.hold_door = function(id, open) table.insert(W.held, {id = id, open = open, locked = W.doors[id]}) return true end", W)
        assert DR["do"](W, lua, "arm")["ok"]
        return W, lua, beast, lambda: [(h["id"], h["open"], h["locked"]) for h in W["held"].values()]
    W, lua, beast, held = armed()
    assert held() == [(9, True, False)]
    beast["x"] += 60
    W["pass"](300)
    n = len(held())
    assert n >= 4 and set(held()) == {(9, True, False)}, held()
    W["halted"] = True
    W["pass"](300)
    assert len(held()) == n, "held open while halted"
    W["halted"] = False
    W["up"] = False
    W["pass"](60)
    assert held()[-1] == (9, False, False) and W["doors"][9] is True and not W["store"]["armed"]
    n = len(held())
    W["pass"](300)
    assert len(held()) == n
    W, lua, beast, held = armed()                           # the fall
    W["pass"](100 + 14 * 10, DR["walk"](W, beast, 14))
    assert beast["dead"] and held()[-1] == (9, False, False) and W["doors"][9] is True


@test("the door in DF's own fields: open with its timer up; a locked one is not opened; let go it is shut, but not on somebody in it")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    e = lua.execute(r"""local src = ...
        local e = setmetatable({}, {__index = _G})
        e.b = {x1 = 1, y1 = 2, z = 3, close_timer = 0, door_flags = {closed = true, forbidden = false}}
        e.df = {building = {find = function() return e.b end}}
        e.dfhack = {units = {getUnitsInBox = function() return e.there or {} end}}
        e.reqscript = function(n) if n == 'ai-util' then return {shut_door = function(b, c) b.door_flags.closed = c end} end error(n) end
        assert(load(src, 'ai-feat-drop', 't', e))()
        return e""", src("ai-feat-drop"))
    assert e.hold_door(9, True) is True and e.b.door_flags.closed is False and e.b.close_timer == e.DOOR_TICKS > 50
    e.there = lua.table_from([1])
    assert e.hold_door(9, False) is False and e.b.door_flags.closed is False and e.b.close_timer == 0
    e.there = None
    assert e.hold_door(9, False) is True and e.b.door_flags.closed is True
    e.b.door_flags.forbidden = True
    assert e.hold_door(9, True) is False and e.b.door_flags.closed is True


@test("the animal is given to the chain as DFHack's zone screen does it: out of its pens, then the chain's own; a dead one is no prey")
def _():
    lua = LuaRuntime(unpack_returned_tuples=True)
    W = lua.execute(r"""local bait, drop = ...
        local W = {u = {id = 70, general_refs = {}}, zone = {id = 3}}
        local function vec(d) return setmetatable({}, {__len = function() return #d end, __index = function(_, i)
            if type(i) == 'number' then return d[i + 1] end
            if i == 'erase' then return function(_, n) table.remove(d, n + 1) end end end}) end
        local ref = {building_id = 3, getType = function() return 11 end, delete = function() end}
        W.u.general_refs, W.zone.assigned_units = vec({ref}), vec({70})
        W.chain = {getType = function() return 5 end, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
        local e = setmetatable({}, {__index = _G})
        e.xyz2pos = function() return {} end
        e.df = {building_type = {[5] = 'Chain'}, general_ref_type = {BUILDING_CIVZONE_ASSIGNED = 11},
                unit = {find = function(id) return id == 70 and W.u or nil end}, building = {find = function() return W.zone end},
                building_chainst = {is_instance = function(_, b) return b == W.chain end}}
        e.dfhack = {buildings = {findAtTile = function() return W.at end}, units = {isDead = function(u) return u.dead == true end,
            getGeneralRef = function(u) return u.general_refs[0] end}}
        local F = setmetatable({}, {__index = e})
        e.reqscript = function(n) assert(n == 'ai-feat-drop', n) return F end
        assert(load(drop, 'ai-feat-drop', 't', F))()
        assert(load(bait, 'ai-bait', 't', e))()
        W.e = e
        W.refs = function() return #W.u.general_refs end
        W.penned = function() return #W.zone.assigned_units end
        return W""", src("ai-bait"), src("ai-feat-drop"))
    G, p = W.e.GAME, pos(lua, 1, 1)
    assert G.tether(70, p) is False and W.refs() == 1        # no chain there
    W.at = W.chain
    assert G.tether(70, p) is True and W.chain.assigned.id == 70
    assert W.refs() == 0 and W.penned() == 0
    assert dict(G.look("chain", p)) == {"built": True, "assigned": 70}
    W.chain.chained = W.u
    assert G.look("chain", p).chained == 70
    W.u.dead = True
    assert G.look("chain", p).chained is None


@test("the staging: `avoids` asks for a beast no trap takes, and none in the raws is a refusal")
def _():
    ask, w = BA["bench_world"]("ready", True)
    r = ask(near="bait", avoids=True)
    assert r["ok"] and r["avoids_traps"] is True and r["near"] == "bait", r
    ask, w = BA["bench_world"]("ready", False)
    r = ask(near="bait", avoids=True)
    assert r["rejected"] and "no test" in r["error"] and len(w.calls) == 0, r


# --- the judge ---------------------------------------------------------------------------------

def judged(name, look, end=None):
    """look(day) -> (the room's or the Drop's facts, the beast's row in `near`, its unit row)"""
    b = {"year": 251, "tick": 3000, "citizens": [1, 2, 3], "soldiers": [], "outside": [], "entrances": [], "staged": []}
    sc = SD.SCENARIOS[name]
    key = "drop" if name == "beast_drop" else "bait"
    tr = SD.Track(sc, {"units": [900]}, b)
    for i in range(1, sc["days"] * 10 + 1):
        f, near, u = look(i / 10)
        tr.update({**b, "tick": 3000 + i * 120, key: {"state": "armed" if key == "drop" else "ready", "bait": True, "inside": [], "caught": [], **f,
                                                      "near": [{"id": 900, "dz": 0, "way": True, **near}]},
                   "staged": [{"id": 900, "found": True, "dead": False, "active": True, "reach": False, **u}]})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == sc["days"] * 10)
        if got:
            return (*got, tr)
    return None


@test("the judge: the animal never in the beast's sight is void; seen and not come for is a fail, with how often it was seen")
def _():
    for name in ("beast_drop", "beast_bait", "beast_prey"):
        got = judged(name, lambda d: ({}, {"d": 9, "p": 12, "sees": False}, {}))
        assert got[0] == "void" and "never had the prey in its sight" in got[1][0], (name, got)
        got = judged(name, lambda d: ({}, {"d": 9, "p": 12, "sees": d < 1}, {}))
        assert got[0] == "fail" and "the prey in its sight at 9 of" in got[1][0], (name, got)
        assert any(e["what"] == "the beast has the prey in its sight" for e in got[2].timeline)


@test("beast_prey: in the passage, or the animal gone with the beast by it: drawn; gone with nobody near, or the beast dead first: void")
def _():
    say = lambda **f: (lambda d: ({k: v for k, v in f.items() if d > 2}, {"d": 5, "p": 6, "sees": True}, {}))        # noqa: E731
    assert judged("beast_prey", say(inside=[900]))[0] == "pass"
    got = judged("beast_prey", say(bait=False))
    assert got[0] == "pass" and "living prey draws it" in got[1][0]
    got = judged("beast_prey", lambda d: ({"bait": d < 2}, {"d": 40, "p": 41, "sees": d < 1}, {}))
    assert got[0] == "void" and "nowhere near" in got[1][0], got
    got = judged("beast_prey", lambda d: ({}, {"d": 5, "p": 6, "sees": True}, {"dead": d > 2}))
    assert got[0] == "void" and "before it came" in got[1][0], got


@test("the scenes: beast_prey can pass, fail and be void; each says within 15 days of the staging; the Drop's and the ambush's switches stay off as shipped")
def _():
    for how in ("pass", "fail", "void"):
        r = SF.play("beast_prey", how, log=lambda *_a: None)
        assert r["outcome"] == how, (how, r["reasons"])
    for name in ("beast_bait", "beast_prey", "beast_drop"):
        assert SD.SCENARIOS[name]["days"] < 15
    assert SD.SCENARIOS["beast_drop"]["stage"][1] == {"near": "drop"} and SBE.SCENARIOS["beast_prey"]["stage"][1]["avoids"] is True
    from planner_core import PLANNER_CONFIG
    import planner  # noqa: F401
    assert not any(PLANNER_CONFIG[k] for k in ("ambush_on", "drop_on")) and PLANNER_CONFIG["bait_on"] is True      # (on since 28 Dec: beast_bait passed)
    assert "'ai-scenario-prey'" in src("ai-bridge")
    json.dumps(SD.SCENARIOS["beast_prey"])


if __name__ == "__main__":
    finish()

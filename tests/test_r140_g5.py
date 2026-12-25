"""(0.105.140 G5) The cavern junctions' gates, from the 29 Nov live audit.

1. A, C, E, F: the fort's hall lies right under Cavern1's floor; its way in
   is a two-step stair (z136 a fort STAIR_UP, z137 the cavern's STAIR_DOWN).
   The side was decided from the citizens' median z (167: "fort above"), so
   no hatch spot was found. Now a cavern stair straight over the junction
   takes the hatch itself.
2. A through stair (on past the cavern to fort levels) got no gate and was
   off the openings record: now its CAVERN side is gated (a wall on each
   cavern floor tile beside the stair, a door where a wall stands beside
   that tile), the doors on the openings record; nothing on the stair.
3. Wet tiles ("build_unsuitable ... liquid" in C, D, F) are passed over and
   a refusal is booked; the scan box trims stray citizens (D's fishers).

    python tests/test_r140_g5.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, skip  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

LUA_DIR = ROOT / "lua"

WORLD = r"""
local src = ...
local W = {tiles = {}, builds = {}, placed = {}, reads = 0, spot = {}}
local env = setmetatable({}, {__index = _G})
env.df = {tiletype = {attrs = setmetatable({}, {__index = function(_, k) return {shape = k} end})},
          tiletype_shape = setmetatable({}, {__index = function(_, k) return k end}),
          global = {cur_year = 100, cur_year_tick = 0}}
env.dfhack = {maps = {}}
assert(load(src, 'ai-cavern-junctions', 't', env))()
function W.k(x, y, z) return x .. ',' .. y .. ',' .. z end
function W.set(x, y, z, shape, cave, g, flow) W.tiles[W.k(x, y, z)] = {tt = shape, cave = cave or false, g = g or 0, flow = flow} end
function W.read(x, y, z)
    W.reads = W.reads + 1
    return W.tiles[W.k(x, y, z)] or {tt = 'WALL', cave = false, g = 0}
end
function W.bldg(x, y, z)
    local b = W.builds[W.k(x, y, z)]
    if b then return {type = b, built = true} end
end
env.building_at = function(x, y, z) return W.bldg(x, y, z) end
env.spot_state = function(x, y, z) return W.spot[W.k(x, y, z)] or {} end
function W.place(k, pos) W.placed[#W.placed + 1] = {k = k, x = pos.x, y = pos.y, z = pos.z}; return true end
function W.cavern(x1, x2, y1, y2, z, ztop)
    for x = x1, x2 do for y = y1, y2 do
        W.set(x, y, z, 'FLOOR', true, 1)
        for zz = z + 1, ztop do W.set(x, y, zz, 'EMPTY', true, 0) end
    end end
end
function W.floor(x1, x2, y1, y2, z)
    for x = x1, x2 do for y = y1, y2 do W.set(x, y, z, 'FLOOR', false, 1) end end
end
W.env = env
return W
"""


def world():
    if LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")
    lua = LuaRuntime(unpack_returned_tuples=True)
    w = lua.execute(WORLD, whole_src("ai-cavern-junctions.lua"))
    return lua, w


def py(v):
    if v is None or isinstance(v, (int, float, str, bool)):
        return v
    try:
        keys = list(v.keys())
    except AttributeError:
        return v
    if not keys:
        return []
    if all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
        return [py(v[k]) for k in sorted(keys)]
    return {k: py(v[k]) for k in keys}


def T(lua, d):
    if isinstance(d, dict):
        return lua.table_from({k: T(lua, v) for k, v in d.items()})
    if isinstance(d, list):
        return lua.table_from([T(lua, v) for v in d])
    return d


def find(lua, w, row, cits, now=1000):
    opts = {"read": w.read, "bldg": w.bldg, "budget": T(lua, {"reads": 10 ** 7, "ms": 10 ** 6})}
    js, ops = w.env.find(T(lua, row), T(lua, {1: True}), T(lua, cits), "map1", now, lua.table_from(opts))
    return py(js), py(ops)


CITS_HIGH = [{"x": 118 + i % 5, "y": 124 + i // 5, "z": 167} for i in range(12)]


def fort_a_hall(w, wet=False):
    """A: the fort's hall at z136 right under Cavern1's floor (z137); the fort's up stair at x118 y126 z136
    under the cavern's down stair at z137; z135 rock. The citizens' median z is 167."""
    w.floor(110, 126, 120, 132, 136)
    w.set(118, 126, 136, "STAIR_UP", False, 1)
    w.cavern(110, 126, 120, 132, 137, 145)
    w.set(118, 126, 137, "STAIR_DOWN", True, 1, 3 if wet else None)
    # (r140 verifier) the hall's own way up to the fort past the cavern (as in A, C, E, F): a hall
    # reached only through the cavern takes no hatch (tests/test_r140_verifier.py)
    for x in range(106, 110):
        w.set(x, 120, 136, "FLOOR", False, 1)
    for z in range(136, 151):
        w.set(106, 120, z, "STAIR_UP" if z == 136 else "STAIR_DOWN" if z == 150 else "STAIR_UPDOWN", False, 1)
    return {"name": "Cavern1", "z_top": 145, "z_bottom": 132, "open_at": {"x": 118, "y": 126, "z": 137}}


@test("A's two-step stair (fort STAIR_UP z136 under the cavern's STAIR_DOWN z137, citizens at z167): the "
      "hatch on the cavern's stair, on the openings record; build_gate takes a spot on a cave tile")
def _():
    lua, w = world()
    row = fort_a_hall(w)
    js, ops = find(lua, w, row, CITS_HIGH)
    st = [j for j in js if j["kind"] == "stair"]
    assert st and (st[0]["x"], st[0]["y"], st[0]["z"]) == (118, 126, 136), js
    assert st[0]["gate"] == {"x": 118, "y": 126, "z": 137, "build": "hatch"}, st[0]
    assert "no stair step" not in str(st[0].get("why")), st[0]
    rec = py(w.env.openings())
    assert {"x": 118, "y": 126, "z": 137, "kind": "stair", "closed": False, "layer": "Cavern1"} in rec, rec
    r = w.env.build_gate(T(lua, {"x": 118, "y": 126, "z": 137, "build": "hatch"}), w.place, 1000)
    assert r.ok is True and py(w.placed) == [{"k": "H", "x": 118, "y": 126, "z": 137}], py(r)
    # a hatch standing there: closed on record
    w.builds[w.k(118, 126, 137)] = "Hatch"
    js, _ = find(lua, w, row, CITS_HIGH, now=1100)
    assert [j for j in js if j["kind"] == "stair"][0]["closed"] is True


@test("the cavern's stair wet: no hatch on it (said why), no spot asked for")
def _():
    lua, w = world()
    row = fort_a_hall(w, wet=True)
    js, _ = find(lua, w, row, CITS_HIGH)
    j = [j for j in js if j["kind"] == "stair"][0]
    assert j.get("gate") is None and "liquid" in j["why"], j


def through(w):
    """A stair at x50 y50 from a fort floor at z100 up to one at z130, through Cavern2 (z110-120); the
    cavern's floor at z115 on the 3x3 round the stair only (rock beyond)."""
    for z in range(100, 131):
        w.set(50, 50, z, "STAIR_UPDOWN", False, 1)
    w.set(50, 50, 100, "STAIR_UP", False, 1)
    w.set(50, 50, 130, "STAIR_DOWN", False, 1)
    w.floor(45, 49, 45, 55, 100)
    w.floor(51, 55, 45, 55, 130)
    for x in (49, 50, 51):
        for y in (49, 50, 51):
            if (x, y) != (50, 50):
                w.set(x, y, 115, "FLOOR", True, 1)
    return {"name": "Cavern2", "z_top": 120, "z_bottom": 110, "open_at": {"x": 49, "y": 50, "z": 115}}


CITS_T = [{"x": 53, "y": 50, "z": 130}, {"x": 54, "y": 51, "z": 130}, {"x": 46, "y": 50, "z": 100}]


@test("a through stair: its cavern side gated (a wall on each cavern floor tile beside it, one door a level "
      "where a rock wall stands beside the tile), none on the stair column, no fort level shut in; the doors "
      "on the openings record, the stair not (SIDE_DOOR on: 0.105.140's door a level; off since the "
      "forgotten-beast round: tests/test_fb_stair.py)")
def _():
    lua, w = world()
    w.env.SIDE_DOOR = True
    row = through(w)
    js, _ = find(lua, w, row, CITS_T)
    j = [j for j in js if j["kind"] == "stair"][0]
    assert j.get("gate") is None and j["through"] is True and "cavern side gated" in j["why"], j
    spots = {(g["x"], g["y"], g["z"]): g["build"] for g in j["gates"]}
    assert set(spots) == {(x, y, 115) for x in (49, 50, 51) for y in (49, 50, 51)} - {(50, 50, 115)}, spots
    assert list(spots.values()).count("door") == 1 and spots[(50, 49, 115)] == "door", spots
    assert all(not (x == 50 and y == 50) for x, y, _ in spots), spots     # nothing on the stair
    assert j["uncovered"] == 0 and j["closed"] is False, j
    rec = py(w.env.openings())
    assert [(o["x"], o["y"], o["z"], o["kind"]) for o in rec] == [(50, 49, 115, "stair_side")], rec
    # the brain: one spot a cycle; no blocks or stone: blocks ordered from the mason
    import planner_cavern_junctions as PCJ
    s = {"deep": {"caverns": [{"name": "Cavern2", "open": True, "junctions": js}]},
         "entrances": {"parts": {"doors": 2}}, "stocks": {"blocks": 0, "boulders": 0}, "orders": []}
    props, notes = [], []
    assert PCJ.junction_gates(s, props, notes) and len(props) == 1, props
    assert props[0].action == {"type": "work_order", "recipe": "stone_blocks", "amount": 1}, props[0].action
    s["stocks"] = {"blocks": 0, "boulders": 30}
    props = []
    PCJ.junction_gates(s, props, notes)
    a = props[0].action
    assert a["type"] == "build_gate_doors" and a["build"] == "wall" and (a["x"], a["y"], a["z"]) == (49, 49, 115), a
    # the bridge places the wall (Cw); planned, the next cycle takes the next spot (the door)
    r = w.env.build_gate(T(lua, a), w.place, 1000)
    assert r.ok is True and py(w.placed)[-1] == {"k": "Cw", "x": 49, "y": 49, "z": 115}, py(r)
    w.builds[w.k(49, 49, 115)] = "Construction"
    js, _ = find(lua, w, row, CITS_T, now=1010)
    s["deep"]["caverns"][0]["junctions"] = js
    props = []
    PCJ.junction_gates(s, props, notes)
    a = props[0].action
    assert (a["x"], a["y"], a["z"], a["build"]) == (50, 49, 115, "door"), a
    # every spot built: the junction reads closed, nothing asked
    for (x, y, z), b in spots.items():
        if b == "wall":
            w.set(x, y, z, "WALL", True, 0)
            w.builds[w.k(x, y, z)] = None
        else:
            w.builds[w.k(x, y, z)] = "Door"
    js, _ = find(lua, w, row, CITS_T, now=1020)
    j = [j for j in js if j["kind"] == "stair"][0]
    assert j["closed"] is True, j
    s["deep"]["caverns"][0]["junctions"] = js
    props = []
    assert PCJ.junction_gates(s, props, notes) is False and not props
    assert py(w.env.openings())[0]["closed"] is True


@test("liquid: a wet cavern tile beside a through stair takes no wall (left open, said why); a wet spot "
      "at build time is refused and booked, the brain moves on to the next spot")
def _():
    lua, w = world()
    row = through(w)
    w.set(51, 51, 115, "FLOOR", True, 1, 4)
    js, _ = find(lua, w, row, CITS_T)
    j = [j for j in js if j["kind"] == "stair"][0]
    assert (51, 51, 115) not in {(g["x"], g["y"], g["z"]) for g in j["gates"]}, j
    assert j["uncovered"] == 1 and "liquid" in j["why"], j
    w.spot[w.k(49, 49, 115)] = lua.table_from({"liquid": 2})
    r = w.env.build_gate(T(lua, {"x": 49, "y": 49, "z": 115, "build": "wall"}), w.place, 1000)
    assert r.ok is False and "liquid" in r.error and not py(w.placed), py(r)
    js, _ = find(lua, w, row, CITS_T, now=1010)
    j = [j for j in js if j["kind"] == "stair"][0]
    g = [g for g in j["gates"] if (g["x"], g["y"]) == (49, 49)][0]
    assert g["refused"] is True, g
    import planner_cavern_junctions as PCJ
    s = {"deep": {"caverns": [{"name": "Cavern2", "open": True, "junctions": js}]},
         "entrances": {"parts": {"doors": 2}}, "stocks": {"blocks": 9}, "orders": []}
    props = []
    PCJ.junction_gates(s, props, [])
    assert (props[0].action["x"], props[0].action["y"]) != (49, 49), props[0].action


@test("liquid: a dug tunnel's wet floor by the cavern: the door on the next dry narrow tile along it")
def _():
    lua, w = world()
    w.cavern(10, 20, 10, 20, 50, 55)
    for x in range(21, 30):
        w.set(x, 15, 50, "FLOOR", False, 1)
    w.set(21, 15, 50, "FLOOR", False, 1, 2)          # wet by the cavern
    w.floor(30, 40, 10, 20, 50)
    row = {"name": "Cavern2", "z_top": 55, "z_bottom": 48, "open_at": {"x": 20, "y": 15, "z": 50}}
    js, _ = find(lua, w, row, [{"x": 35, "y": 15, "z": 50}])
    assert js[0]["kind"] == "floor" and js[0]["gate"] == {"x": 22, "y": 15, "z": 50, "build": "door"}, js


@test("the scan box: a stray citizen far out (a fisher) is trimmed off; the box keeps open_at and the fort")
def _():
    lua, w = world()
    row = fort_a_hall(w)
    cits = [{"x": 115 + i % 6, "y": 122 + i // 6, "z": 167} for i in range(24)] + [{"x": 20, "y": 230, "z": 140}]
    js, _ = find(lua, w, row, cits)
    box = py(w.env.JSTATE["Cavern1"].box)
    assert box["x1"] >= 100 and box["y2"] <= 140, box
    assert box["x1"] <= 118 <= box["x2"] and box["y1"] <= 126 <= box["y2"], box
    assert w.env.JSTATE["Cavern1"].cut is None and any(j["kind"] == "stair" for j in js)


@test("the bridge routes build_gate_doors x, y, z with build wall; an unknown build refused; files compile, "
      "under 60 KB")
def _():
    src = (LUA_DIR / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    assert "wall = true" in src and "ai-cavern-junctions').build_gate(a)" in src
    if LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")
    L = LuaRuntime()
    chk = L.eval('function(s) local f, e = load(s, "b", "t", {}) return e end')
    for f in ("ai-cavern-junctions.lua", "ai-threats-survey.lua", "ai-bridge-actions-fort.lua"):
        s = (LUA_DIR / f).read_text(encoding="utf-8")
        assert chk(s) is None, f
        assert len(s.encode("utf-8")) < 60 * 1024, (f, len(s))


if __name__ == "__main__":
    finish()

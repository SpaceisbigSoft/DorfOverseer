"""(0.105.138 G3) The ways into the caverns are all found, stairs included.

Fort A (28-29 Nov): the main stair at x124 y152 ran from Cavern1's floor
up to z164 with no door or hatch; the deep report's junction search looked
only at z_top-1..z_top+3, so Cavern1 read `junctions: []` and the seal had
nothing on the stair to lock. lua/ai-cavern-junctions.lua searches the
cavern's whole height (cached per cavern, a pass a game day, in slices),
each junction with its fort-side end (a hatch on the first stair step clear
of the cavern, a door on a narrow tunnel); brain/planner_cavern_junctions.py
asks for the hatch or door; ai-threats puts every junction on its openings
record (the seal locks them).

    python tests/test_r138_g3.py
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

# A fake map: tiles set by the test, everything else rock (no walk group).
# A tile's tt is its shape's name (the fake tiletype tables answer it back).
WORLD = r"""
local src = ...
local W = {tiles = {}, builds = {}, placed = {}, reads = 0}
local env = setmetatable({}, {__index = _G})
env.df = {tiletype = {attrs = setmetatable({}, {__index = function(_, k) return {shape = k} end})},
          tiletype_shape = setmetatable({}, {__index = function(_, k) return k end}),
          global = {cur_year = 100, cur_year_tick = 0}}
env.dfhack = {maps = {}}
assert(load(src, 'ai-cavern-junctions', 't', env))()
function W.k(x, y, z) return x .. ',' .. y .. ',' .. z end
function W.set(x, y, z, shape, cave, g) W.tiles[W.k(x, y, z)] = {tt = shape, cave = cave or false, g = g or 0} end
function W.read(x, y, z)
    W.reads = W.reads + 1
    return W.tiles[W.k(x, y, z)] or {tt = 'WALL', cave = false, g = 0}
end
function W.bldg(x, y, z)
    local b = W.builds[W.k(x, y, z)]
    if b then return {type = b, built = true} end
end
env.building_at = function(x, y, z) return W.bldg(x, y, z) end
function W.place(k, pos) W.placed[#W.placed + 1] = {k = k, x = pos.x, y = pos.y, z = pos.z}; return W.ok_place ~= false, 'blocked' end
-- a cavern floor (walk group 1) over x1..x2, y1..y2 at z, open air (no walk) above it up to ztop
function W.cavern(x1, x2, y1, y2, z, ztop)
    for x = x1, x2 do for y = y1, y2 do
        W.set(x, y, z, 'FLOOR', true, 1)
        for zz = z + 1, ztop do W.set(x, y, zz, 'EMPTY', true, 0) end
    end end
end
-- a fort level's floor (walk group 1)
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


def find(lua, w, row, cits, now=1000, key="map1", budget=None):
    opts = {"read": w.read, "bldg": w.bldg}
    if budget:
        opts["budget"] = T(lua, budget)
    js, ops = w.env.find(T(lua, row), T(lua, {1: True}), T(lua, cits), key, now, lua.table_from(opts))
    return py(js), py(ops)


def fort_a(lua, w):
    """Fort A: Cavern1 z_bottom 132, z_top 145, its floor at z135 (10 levels under z_top); the main stair at
    x124 y152 from the cavern's floor (an up stair, z135) up through the rock to the fort's floor at z164."""
    w.cavern(110, 123, 140, 160, 135, 145)
    w.cavern(125, 135, 140, 160, 135, 145)
    w.set(124, 152, 135, "STAIR_UP", False, 1)
    for z in range(136, 164):
        w.set(124, 152, z, "STAIR_UPDOWN", False, 1)
    w.floor(118, 130, 148, 156, 164)
    w.set(124, 152, 164, "STAIR_DOWN", False, 1)
    row = {"name": "Cavern1", "z_top": 145, "z_bottom": 132, "open_at": {"x": 123, "y": 152, "z": 135}}
    cits = [{"x": 120, "y": 150, "z": 164}, {"x": 128, "y": 154, "z": 164}, {"x": 125, "y": 152, "z": 164}]
    return row, cits


@test("A's main stair: a stair column meeting the cavern 10 levels under z_top is found (the old band "
      "z_top-1..z_top+3 never saw it), a stair, its hatch on the first step clear of the cavern")
def _():
    lua, w = world()
    row, cits = fort_a(lua, w)
    js, ops = find(lua, w, row, cits)
    assert js, js
    stairs = [j for j in js if j["kind"] == "stair"]
    assert stairs and (stairs[0]["x"], stairs[0]["y"], stairs[0]["z"]) == (124, 152, 135), js
    assert js[0]["kind"] == "stair", js                       # stairs first
    j = stairs[0]
    assert j["gate"] == {"x": 124, "y": 152, "z": 136, "build": "hatch"}, j
    assert j["closed"] is False, j
    op = [o for o in ops if o["kind"] == "stair"][0]
    assert (op["x"], op["y"], op["z"], op["closed"], op["build"]) == (124, 152, 136, False, "hatch"), op
    # on the openings record (ai-threats' gather_openings reads this)
    rec = py(w.env.openings())
    assert {"x": 124, "y": 152, "z": 136, "kind": "stair", "closed": False, "layer": "Cavern1"} in rec, rec
    # the old band would not have found it: nothing walkable of the fort meets the cavern on z144..148
    assert all(not (row["z_top"] - 1 <= x["z"] <= row["z_top"] + 3) for x in js), js


@test("the old case still found: a stair dug down onto the cavern's ceiling level (a down stair over the "
      "cavern's up stair): the hatch on the junction's own step")
def _():
    lua, w = world()
    w.cavern(10, 30, 10, 30, 40, 40)
    w.set(20, 20, 40, "STAIR_UP", True, 1)           # the cavern's tile under the stair
    w.set(20, 20, 41, "STAIR_UPDOWN", False, 1)
    w.set(20, 20, 42, "STAIR_UPDOWN", False, 1)
    w.set(20, 20, 43, "STAIR_DOWN", False, 1)
    w.floor(15, 25, 15, 25, 43)
    w.set(20, 20, 43, "STAIR_DOWN", False, 1)
    row = {"name": "Cavern1", "z_top": 40, "z_bottom": 30, "open_at": {"x": 20, "y": 20, "z": 40}}
    js, ops = find(lua, w, row, [{"x": 18, "y": 18, "z": 43}, {"x": 22, "y": 22, "z": 43}])
    assert js and js[0]["kind"] == "stair" and (js[0]["x"], js[0]["y"], js[0]["z"]) == (20, 20, 41), js
    assert js[0]["cave"]["z"] == 40, js
    assert js[0]["gate"] == {"x": 20, "y": 20, "z": 41, "build": "hatch"}, js


@test("a junction with a hatch on it already: recorded closed, nothing to build (the brain asks for nothing)")
def _():
    lua, w = world()
    row, cits = fort_a(lua, w)
    w.builds[w.k(124, 152, 136)] = "Hatch"
    js, ops = find(lua, w, row, cits)
    j = [x for x in js if x["kind"] == "stair"][0]
    assert j["closed"] is True and j["building"] == "Hatch", j
    op = [o for o in ops if o["kind"] == "stair"][0]
    assert op["closed"] is True and op.get("build") is None, op
    import planner_cavern_junctions as PCJ
    s = {"deep": {"caverns": [{"name": "Cavern1", "open": True, "junctions": [j]}]}}
    props, notes = [], []
    assert PCJ.junction_gates(s, props, notes) is False and not props, props
    rec = py(w.env.openings())
    assert any(o["z"] == 136 and o["closed"] is True for o in rec), rec


@test("a door on the junction's own tile already: that door is the opening on record, closed")
def _():
    lua, w = world()
    row, cits = fort_a(lua, w)
    w.builds[w.k(124, 152, 135)] = "Door"
    js, ops = find(lua, w, row, cits)
    op = [o for o in ops if o["kind"] == "stair"][0]
    assert (op["z"], op["closed"], op["building"]) == (135, True, "Door"), op


@test("brain: an open junction with a gate spot gets build_gate_doors x, y, z, build (through "
      "planner_threats._cavern_doors); no hatch cover free: one ordered from the mason")
def _():
    lua, w = world()
    row, cits = fort_a(lua, w)
    js, _ = find(lua, w, row, cits)
    import planner_threats as PT
    from planner import Memory
    s = {"deep": {"caverns": [{"name": "Cavern1", "open": True, "junctions": js}]}, "settings": {},
         "entrances": {"entrances": [], "parts": {"hatch_covers": 2}}, "orders": []}
    props, notes = [], []
    PT._cavern_doors(s, Memory(), props, notes)
    assert len(props) == 1, props
    a = props[0].action
    assert a == {"type": "build_gate_doors", "x": 124, "y": 152, "z": 136, "build": "hatch", "layer": "Cavern1"}, a
    assert props[0].rule == "cavern_openings"
    s["entrances"]["parts"]["hatch_covers"] = 0
    props = []
    PT._cavern_doors(s, Memory(), props, notes)
    assert len(props) == 1 and props[0].action["type"] == "work_order", props
    assert props[0].action["recipe"] == "stone_hatch_cover"
    # the rules say no doors: nothing
    s["settings"] = {"build_gate_doors": False}
    props = []
    PT._cavern_doors(s, Memory(), props, notes)
    assert not props, props


@test("bridge: build_gate places the hatch on the gate spot only (via ai-gates' place); a refusal is "
      "said in the report for a day; a spot not on record is refused")
def _():
    lua, w = world()
    row, cits = fort_a(lua, w)
    find(lua, w, row, cits)
    r = w.env.build_gate(T(lua, {"x": 1, "y": 2, "z": 3}), w.place, 1000)
    assert r.ok is False and r.rejected, py(r)
    r = w.env.build_gate(T(lua, {"x": 124, "y": 152, "z": 136, "build": "hatch"}), w.place, 1000)
    assert r.ok is True and r.built == "hatch", py(r)
    assert py(w.placed) == [{"k": "H", "x": 124, "y": 152, "z": 136}], py(w.placed)
    w.ok_place = False
    r = w.env.build_gate(T(lua, {"x": 124, "y": 152, "z": 136}), w.place, 1100)
    assert r.ok is False, py(r)
    js, _ = find(lua, w, row, cits, now=1200)
    j = [x for x in js if x["kind"] == "stair"][0]
    assert j["refused"] is True, j
    js, _ = find(lua, w, row, cits, now=1100 + 1200)
    j = [x for x in js if x["kind"] == "stair"][0]
    assert j.get("refused") is None, j


@test("a stair that goes on past the cavern to fort levels on the far side: no hatch (it would shut them in "
      "with the cavern), said why; still on record")
def _():
    lua, w = world()
    row, cits = fort_a(lua, w)
    w.set(124, 152, 135, "STAIR_UPDOWN", False, 1)
    for z in range(120, 135):
        w.set(124, 152, z, "STAIR_UPDOWN", False, 1)
    w.floor(120, 128, 148, 156, 120)
    js, ops = find(lua, w, row, cits)
    j = [x for x in js if x["kind"] == "stair"][0]
    assert j.get("gate") is None and "past the cavern" in j["why"], j
    # (0.105.139, the verifier) not on the openings record either: the seal would lock the fort's own stair
    assert not any(o["kind"] == "stair" for o in py(w.env.openings()))
    # (0.105.140 G5) its cavern side gated instead: a wall on each cavern floor tile beside the stair
    spots = {(g["x"], g["y"], g["z"], g["build"]) for g in j["gates"]}
    # (r140 verifier) one of them a door (every level keeps an orthogonal door); (29 Nov, the forgotten-beast
    # round) walls only since: a forgotten beast breaks doors (SIDE_DOOR, tests/test_fb_stair.py)
    assert spots == {(x, y, 135, "wall") for x in (123, 125) for y in (151, 152, 153)}, spots
    assert j["through"] is True and j["uncovered"] == 0, j


@test("a dug tunnel's narrow floor meeting the cavern: a floor junction, a door on it")
def _():
    lua, w = world()
    w.cavern(10, 20, 10, 20, 50, 55)
    for x in range(21, 30):
        w.set(x, 15, 50, "FLOOR", False, 1)          # the tunnel, rock both sides
    w.floor(30, 40, 10, 20, 50)
    row = {"name": "Cavern2", "z_top": 55, "z_bottom": 48, "open_at": {"x": 20, "y": 15, "z": 50}}
    js, ops = find(lua, w, row, [{"x": 35, "y": 15, "z": 50}])
    assert js and js[0]["kind"] == "floor" and (js[0]["x"], js[0]["y"], js[0]["z"]) == (21, 15, 50), js
    assert js[0]["gate"] == {"x": 21, "y": 15, "z": 50, "build": "door"}, js


@test("size and time guard: a pass is read in slices (a report's reads capped), the found kept and given "
      "back with no reads till a game day passes, then looked at again; no pass bigger than PASS_MAX")
def _():
    lua, w = world()
    row, cits = fort_a(lua, w)
    cits = cits + [{"x": 20, "y": 20, "z": 164}, {"x": 220, "y": 230, "z": 164}]   # a wide span
    budget = {"reads": 4000, "ms": 60000}
    st = None
    reports, js = 0, None
    while js is None:
        js, _ = find(lua, w, row, cits, now=1000 + reports, budget=budget)
        st = w.env.JSTATE["Cavern1"]
        # a report's reads: the budget, plus one row of the span at most (each tile and its neighbours once)
        assert st.last_reads <= 4000 + 230 * 27, st.last_reads
        reports += 1
        assert reports < 400
    assert reports > 3, reports
    assert any(j["kind"] == "stair" and j["z"] == 135 for j in js), js
    w.reads = 0
    js2, _ = find(lua, w, row, cits, now=1000 + reports + 100, budget=budget)
    assert st.last_reads == 0 and js2 == js, st.last_reads
    assert w.reads < 50, w.reads                 # what stands on the junctions only
    find(lua, w, row, cits, now=1000 + reports + 1300, budget=budget)
    assert st.last_reads > 0                     # a day on: a new pass under way, the old junctions kept meanwhile
    js3, _ = find(lua, w, row, cits, now=1000 + reports + 1301, budget=budget)
    assert js3 is not None
    # the pass cap
    lua2, w2 = world()
    row2, cits2 = fort_a(lua2, w2)
    w2.env.PASS_MAX = 5000
    js4, _ = find(lua2, w2, row2, cits2 + [{"x": 400, "y": 400, "z": 164}], budget={"reads": 10 ** 7, "ms": 60000})
    assert js4 is not None and w2.env.JSTATE["Cavern1"].cut is True
    assert w2.reads < 5000 + 500 * 27, w2.reads


@test("the report and the gathering code: the deep part asks ai-cavern-junctions over the cavern's whole "
      "height (no z_top-1..z_top+3 band left); ai-threats' openings record takes the junctions; the module is "
      "listed in BRIDGE_MODULES; the files under 60 KB and compile")
def _():
    world_src = (LUA_DIR / "ai-bridge-report-world.lua").read_text(encoding="utf-8")
    assert "reqscript('ai-cavern-junctions').find(" in world_src
    assert "row.z_top - 1, row.z_top + 3" not in world_src
    assert "reqscript('ai-cavern-junctions').openings()" in (LUA_DIR / "ai-threats-survey.lua").read_text(encoding="utf-8")
    assert "'ai-cavern-junctions'" in (LUA_DIR / "ai-bridge.lua").read_text(encoding="utf-8")
    assert "ai-cavern-junctions').build_gate(a)" in (LUA_DIR / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    if LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")
    L = LuaRuntime()
    chk = L.eval('function(s) local f, e = load(s, "b", "t", {}) return e end')
    for f in ("ai-cavern-junctions.lua", "ai-bridge-report-world.lua", "ai-threats-survey.lua", "ai-bridge.lua",
              "ai-bridge-actions-fort.lua"):
        src = (LUA_DIR / f).read_text(encoding="utf-8")
        assert chk(src) is None, f
        assert len(src.encode("utf-8")) < 60 * 1024, (f, len(src))


if __name__ == "__main__":
    finish()

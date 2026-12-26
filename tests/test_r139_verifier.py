"""(0.105.139) The 0.105.138 verifier's findings, each a test.

1. A stale seal plan never seals against a danger that isn't its beast (in
   tests/test_r138_g2.py: "a stale plan never seals ...").
2. A great danger on the surface (a titan) doesn't keep the caverns locked:
   citizens shut out below are let back.
3. A cavern beast listed as an interrupter is not "inside": its no-melee cut
   stays, and the drink-and-food rule sends no melee squad at it.
4. A cavern junction on a stair that goes on to fort levels (past the cavern,
   or off it inside the cavern's height) gets no hatch and is never on the
   openings record the seal locks.

    python tests/test_r139_verifier.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402

import planner_threats as PT  # noqa: E402
from planner_core import Memory  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402


@test("a titan on the surface, the forgotten beast dead: the ways into the caverns open again")
def _():
    s = {"date": {"tick": 50000, "year": 3}, "map": {"elevation_offset": 0},
         "deep": {"caverns": [{"name": "Cavern1", "z_top": 120, "z_bottom": 110, "open": True}],
                  "dangers": [{"id": 77, "name": "Titan", "kind": "titan", "layer": "upper_levels",
                               "can_reach_dwarves": False}]},
         "others_on_map": {"threats": []}}
    props, notes = [], []
    PT._seal_reopen(s, dict(PLANNER_CONFIG), Memory(), props, notes)
    assert [p.action for p in props] == [{"type": "seal_cavern", "layer": "all caverns", "open": True}], notes
    # a forgotten beast up top still keeps them locked (it comes from below)
    s["deep"]["dangers"][0].update(kind="forgotten beast", name="Ozkak")
    props, notes = [], []
    PT._seal_reopen(s, dict(PLANNER_CONFIG), Memory(), props, notes)
    assert not props and any("still on the map" in n for n in notes), notes


@test("a cavern dust beast that is an interrupter: not inside, the cut stays, no melee squad from the "
      "drink-and-food rule")
def _():
    import planner_inside_beast as PIB
    t = {"id": 900, "name": "Baitinsects", "great_danger": True, "breath": ["dust"], "layer": "Cavern2",
         "can_reach_dwarves": True}
    s = {"threats": {"interrupters": {"list": [{"id": 900, "name": "Baitinsects", "inside": True}]}},
         "others_on_map": {"threats": [t]}}
    assert PIB.beast_inside(s, t) is False
    assert 900 not in PIB.strict_inside_ids(dict(s, threats={"interrupters": {"list": [{"id": 900}]}}))
    # the row's own inside (the fort, not a cavern) still counts
    assert PIB.beast_inside(s, dict(t, layer="upper_levels", inside=True)) is True
    # the gate scan's intruders inside count; a cavern hunt target doesn't
    assert PIB.beast_inside({"entrances": {"intruders_inside": [900]}}, dict(t, layer="between_layers"))
    assert not PIB.beast_inside({"hunt": {"targets": [{"id": 900, "region": "inside", "layer": "Cavern2"}]}}, t)


def lua_env():
    try:
        from lupa.lua53 import LuaRuntime
    except ImportError:
        return None, None
    L = LuaRuntime(unpack_returned_tuples=True)
    src = whole_src("ai-cavern-junctions.lua")
    E = L.execute(r"""
local src = ...
local e = setmetatable({}, {__index = _G})
e.df = {tiletype = {attrs = setmetatable({}, {__index = function(_, k) return {shape = k} end})},
        tiletype_shape = setmetatable({}, {__index = function(_, k) return k end})}
e.dfhack = {maps = {}, buildings = {findAtTile = function() return nil end}}
assert(load(src, 'jx', 't', e))()
return e
""", src)
    return L, E


def run(L, E, tiles, cits, bldg=None):
    def read(x, y, z):
        t = tiles.get((x, y, z))
        return L.table_from({"cave": t[1], "g": t[2], "tt": t[0]}) if t else None
    row = L.table_from({"name": "Cavern1", "z_top": 20, "z_bottom": 10})
    cits = L.table_from([L.table_from({"x": x, "y": y, "z": z}) for x, y, z in cits])
    js, _ = E.find(row, L.table_from({1: True}), cits, "k", 1000,
                   L.table_from({"read": read, "bldg": bldg or (lambda x, y, z: None),
                                 "budget": L.table_from({"reads": 10 ** 7, "ms": 10 ** 6})}))
    op = E.openings()
    return [js[i] for i in range(1, len(js) + 1)], [op[i] for i in range(1, len(op) + 1)]


@test("lua: a stair on through the cavern with a hatch at the junction: no gate, NOT on the openings record")
def _():
    L, E = lua_env()
    if L is None:
        return
    tiles = {}
    for z in range(3, 31):
        tiles[(5, 5, z)] = ("STAIR_UPDOWN", False, 1)
    tiles[(5, 5, 2)] = ("STAIR_UP", False, 1)
    tiles[(6, 5, 2)] = ("FLOOR", False, 1)
    tiles[(6, 5, 18)] = ("FLOOR", True, 1)
    for p in ((6, 4, 18), (6, 6, 18), (7, 5, 18)):      # (r140 verifier) rock round it: the door stands by it
        tiles[p] = ("WALL", False, 0)
    hatch = lambda x, y, z: L.table_from({"type": "Hatch", "id": 7}) if (x, y, z) == (5, 5, 18) else None
    js, op = run(L, E, tiles, [(5, 5, 30), (5, 5, 29), (6, 5, 2)], hatch)
    assert js and js[0].gate is None and "goes on past" in str(js[0].why)
    assert not any(o.kind == "stair" for o in op), [(o.x, o.y, o.z, o.kind) for o in op]
    # (0.105.140 G5) the cavern side gated instead: a wall on the cavern floor beside the stair (no lock needed)
    g = js[0].gates
    # (r140 verifier) one orthogonal door a level at least; (29 Nov, the forgotten-beast round) walls only
    # since: a forgotten beast breaks doors, the caverns are reached by the guarded cavern way (SIDE_DOOR)
    assert [(g[i].x, g[i].y, g[i].z, g[i].build) for i in range(1, len(g) + 1)] == [(6, 5, 18, "wall")]


@test("lua: a fort workshop level off the stair inside the cavern's height: no hatch (it would shut it in)")
def _():
    L, E = lua_env()
    if L is None:
        return
    tiles = {}
    for z in range(13, 31):
        tiles[(5, 5, z)] = ("STAIR_UPDOWN", False, 1)
    tiles[(5, 5, 12)] = ("STAIR_UP", False, 1)
    for x in range(6, 10):
        tiles[(x, 5, 12)] = ("FLOOR", False, 1)
    tiles[(6, 5, 18)] = ("FLOOR", True, 1)
    for p in ((6, 4, 18), (6, 6, 18), (7, 5, 18)):      # (r140 verifier) rock round it: the door stands by it
        tiles[p] = ("WALL", False, 0)
    js, op = run(L, E, tiles, [(5, 5, 30), (5, 5, 29), (8, 5, 12)])
    assert js and js[0].gate is None, (js[0].gate and dict(js[0].gate))
    assert not any(o.kind == "stair" for o in op)
    g = js[0].gates      # (0.105.140 G5) the cavern side gated; the workshop level keeps its stair
    # (r140 verifier) one orthogonal door a level at least; (29 Nov, the forgotten-beast round) walls only
    # since: a forgotten beast breaks doors, the caverns are reached by the guarded cavern way (SIDE_DOOR)
    assert [(g[i].x, g[i].y, g[i].z, g[i].build) for i in range(1, len(g) + 1)] == [(6, 5, 18, "wall")]



@test("(0.105.140) seal_tiles never lists a through stair's own tiles, only its cavern-side doors and hatches")
def _():
    c = {"open_at": {"x": 1, "y": 1, "z": 9},
         "junctions": [{"x": 5, "y": 5, "z": 18, "through": True, "cave": {"x": 6, "y": 5, "z": 18},
                        "gates": [{"x": 6, "y": 5, "z": 18, "build": "door"}, {"x": 4, "y": 5, "z": 18, "build": "wall"}]},
                       {"x": 7, "y": 7, "z": 18, "cave": {"x": 7, "y": 7, "z": 19}}]}
    tiles = [(t["x"], t["y"], t["z"]) for t in PT.seal_tiles(c)]
    assert (5, 5, 18) not in tiles and (6, 5, 18) in tiles and (4, 5, 18) not in tiles, tiles
    assert (7, 7, 18) in tiles and (7, 7, 19) in tiles, tiles


finish()

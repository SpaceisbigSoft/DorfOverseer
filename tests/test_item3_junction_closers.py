"""(item3, C 30 Nov) Every way down gets a closer, or the seal says why not.

Fort C's seal said every cycle "STILL OPEN: 2 way(s) down with nothing on
them to lock (x119 y123 elevation 7, x118 y134 elevation ...)": two fort
halls under Cavern1 (a fort STAIR_UP at z136 under the cavern's STAIR_DOWN at
z137, the 0.105.140 G5 two-step stair). The hatch on the cavern's stair is
given only where the hall reaches the rest of the fort without the cavern
(`reaches_fort`); that walk went breadth-first over the hall's own wide level
and spent its 3000 tiles before it climbed the fort's stair ("could not be
followed"), so no hatch, no walls, and the junction's own tile went on the
openings record with nothing on it.

1. reaches_fort walks best-first, the highest level first (WALK_MAX 8000):
   a wide hall's stair is climbed and the hatch is given.
2. Where the cavern's stair takes no hatch (liquid on it, it goes on up, or
   the hall can't be followed) the next-best closer: walls on the cavern
   floor round that stair (`column_walls`, the junction `through` with
   `closer` 'cavern_column'), only where nobody is shut in.
3. The junction rows the search no longer lists leave the openings record
   (`prune_junction_rows`), unless a door or hatch stands there.
4. The seal line names why each bare way has no closer; the brain notes a
   junction with nothing to shut it, and asks the column's walls.

    python tests/test_item3_junction_closers.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import test, finish  # noqa: E402

import planner  # noqa: E402,F401
import planner_cavern_junctions as PCJ  # noqa: E402
from planner_threats import seal_open_words, bare_reasons  # noqa: E402

LUA_DIR = ROOT / "lua"


def _quiet(name):
    spec = importlib.util.spec_from_file_location(f"_{name}", ROOT / "tests" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    real = harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


g5 = _quiet("test_r140_g5")
T, py = g5.T, g5.py


def c_hall(w, wide=True, wet=False, goes_up=False, way_up=True):
    """C: a fort hall at z136 under Cavern1 (z137-145), the fort's STAIR_UP x118 y126 z136 under the cavern's
    stair at z137; wide: the hall is 121 x 61 tiles and its own stair up past the cavern is at its far corner."""
    if wide:
        w.floor(40, 160, 100, 160, 136)
    else:
        w.floor(110, 126, 120, 132, 136)
    w.set(118, 126, 136, "STAIR_UP", False, 1)
    w.cavern(110, 126, 120, 132, 137, 145)
    w.set(118, 126, 137, "STAIR_UPDOWN" if goes_up else "STAIR_DOWN", True, 1, 3 if wet else None)
    if goes_up:
        w.set(118, 126, 138, "STAIR_DOWN", True, 1)
    if way_up:
        sx, sy = (41, 101) if wide else (106, 120)
        if not wide:
            for x in range(106, 110):
                w.set(x, 120, 136, "FLOOR", False, 1)
        for z in range(136, 151):
            w.set(sx, sy, z, "STAIR_UP" if z == 136 else "STAIR_DOWN" if z == 150 else "STAIR_UPDOWN", False, 1)
    return {"name": "Cavern1", "z_top": 145, "z_bottom": 132, "open_at": {"x": 118, "y": 126, "z": 137}}


def stair(js):
    st = [j for j in js if j["kind"] == "stair"]
    assert st, js
    return st[0]


# --- 1. the walk ------------------------------------------------------------------------------------

@test("C: a wide hall (121 x 61) under the cavern's stair, its way up at the far corner: the walk climbs it "
      "(best-first) and the hatch goes on the cavern's stair; the opening on record is the hatch's tile")
def _():
    lua, w = g5.world()
    row = c_hall(w)
    js, _ = g5.find(lua, w, row, g5.CITS_HIGH)
    j = stair(js)
    assert j["gate"] == {"x": 118, "y": 126, "z": 137, "build": "hatch"}, j
    rec = py(w.env.openings())
    assert [(o["x"], o["y"], o["z"]) for o in rec] == [(118, 126, 137)], rec
    assert w.env.WALK_MAX >= 8000


@test("reaches_fort: the highest level first (a stair up taken before the rest of a wide level); a level with "
      "no way up: false; the walk cut: nil")
def _():
    lua, w = g5.world()
    w.floor(40, 160, 100, 160, 136)
    for z in range(136, 151):
        w.set(41, 101, z, "STAIR_UP" if z == 136 else "STAIR_UPDOWN", False, 1)
    assert w.env.reaches_fort(w.read, T(lua, [[118, 126, 136]]), T(lua, [132, 145])) is True
    lua, w = g5.world()
    w.floor(110, 126, 120, 132, 136)
    assert w.env.reaches_fort(w.read, T(lua, [[118, 126, 136]]), T(lua, [132, 145])) is False
    lua, w = g5.world()
    w.floor(20, 180, 20, 180, 136)
    assert w.env.reaches_fort(w.read, T(lua, [[118, 126, 136]]), T(lua, [132, 145])) is None


# --- 2. the next-best closer ------------------------------------------------------------------------

@test("liquid on the cavern's stair: no hatch; walls on the cavern floor round it instead (8), a 'through' "
      "junction with closer cavern_column, said why; the brain asks for a wall there")
def _():
    lua, w = g5.world()
    row = c_hall(w, wide=False, wet=True)
    js, _ = g5.find(lua, w, row, g5.CITS_HIGH)
    j = stair(js)
    assert j.get("gate") is None and j["through"] is True and j["closer"] == "cavern_column", j
    assert len(j["gates"]) == 8 and all(g["build"] == "wall" and g["z"] == 137 for g in j["gates"]), j["gates"]
    assert "liquid" in j["why"] and "walled instead" in j["why"], j["why"]
    assert py(w.env.openings()) == [], "walls need no locking: nothing bare on record"
    s = {"deep": {"caverns": [{"name": "Cavern1", "open": True, "junctions": js}]},
         "entrances": {"parts": {}}, "stocks": {"blocks": 30}, "orders": []}
    props = []
    assert PCJ.junction_gates(s, props, [])
    a = props[0].action
    assert a["type"] == "build_gate_doors" and a["build"] == "wall" and a["z"] == 137, a
    assert "the cavern's own stair" in props[0].reason, props[0].reason
    r = w.env.build_gate(T(lua, {"x": a["x"], "y": a["y"], "z": a["z"], "build": "wall"}), w.place, 1000)
    assert r.ok is True, py(r)


@test("the cavern's stair goes on up: walls round it at each cavern level it has floor beside; nothing on the "
      "fort's own stair")
def _():
    lua, w = g5.world()
    row = c_hall(w, wide=False, goes_up=True)
    js, _ = g5.find(lua, w, row, g5.CITS_HIGH)
    j = stair(js)
    assert j["closer"] == "cavern_column" and "goes on up" in j["why"], j
    assert all((g["x"], g["y"]) != (118, 126) for g in j["gates"]), j["gates"]


@test("a hall reached ONLY through the cavern: no hatch and no walls (they would shut it in), said why")
def _():
    lua, w = g5.world()
    row = c_hall(w, wide=False, way_up=False)
    js, _ = g5.find(lua, w, row, g5.CITS_HIGH)
    j = stair(js)
    assert j.get("gate") is None and not j.get("gates") and not j.get("through"), j
    assert "only through the cavern" in j["why"] and "shut that level in" in j["why"], j["why"]


@test("column_walls: a hall reached only through the cavern's stair, that stair going on up to a fort stair that "
      "reaches the fort: safe (the fort's way kept), 8 walls; without that fort stair: not safe")
def _():
    lua, w = g5.world()
    c_hall(w, wide=False, goes_up=True, way_up=False)
    for z in range(138, 146):
        w.set(118, 126, z, "STAIR_UPDOWN", True, 1)
    for z in range(146, 151):
        w.set(118, 126, z, "STAIR_DOWN" if z == 150 else "STAIR_UPDOWN", False, 1)
    gl, n_open, why, safe = w.env.column_walls(w.read, w.bldg, 118, 126, 137, T(lua, [132, 145]), False)
    assert safe is True and len(py(gl)) == 8 and n_open == 0, (py(gl), n_open, why)
    lua, w = g5.world()
    c_hall(w, wide=False, goes_up=True, way_up=False)
    gl, n_open, why, safe = w.env.column_walls(w.read, w.bldg, 118, 126, 137, T(lua, [132, 145]), False)
    assert not safe and py(gl) == [] and "shut that level in" in why, (py(gl), why)


# --- 3. stale rows ----------------------------------------------------------------------------------

@test("prune_junction_rows: a junction row its search no longer lists leaves the record (not with a door or "
      "hatch on it, not another cavern's, not a cavern entrance's)")
def _():
    if g5.LuaRuntime is None:
        g5.skip("needs the lupa package (pip install lupa)")
    src = (LUA_DIR / "ai-threats-survey.lua").read_text(encoding="utf-8")
    a = src.index("function prune_junction_rows")
    b = src.index("\nend\n", a) + 5
    lua = g5.LuaRuntime(unpack_returned_tuples=True)
    env = lua.eval("function(src) local e = setmetatable({}, {__index = _G}); assert(load(src, 'p', 't', e))(); "
                   "return e end")(src[a:b])
    d = T(lua, {"openings": {
        "118,134,136": {"x": 118, "y": 134, "z": 136, "kind": "open", "source": "cavern junction Cavern1 (stair)"},
        "118,134,137": {"x": 118, "y": 134, "z": 137, "kind": "open", "source": "cavern junction Cavern1 (stair)"},
        "119,123,136": {"x": 119, "y": 123, "z": 136, "kind": "open", "source": "cavern junction Cavern1 (stair)"},
        "10,10,50": {"x": 10, "y": 10, "z": 50, "kind": "open", "source": "cavern junction Cavern2 (stair)"},
        "5,5,5": {"x": 5, "y": 5, "z": 5, "kind": "open", "source": "cavern entrance 3"}}})
    gate = lua.eval("function(x, y, z) return x == 119 end")
    n = env.prune_junction_rows(d, T(lua, {"Cavern1": True}), T(lua, {"118,134,137": True}), gate)
    assert n == 1, n
    assert sorted(py(d.openings).keys()) == ["10,10,50", "118,134,137", "119,123,136", "5,5,5"]


# --- 4. the words -----------------------------------------------------------------------------------

CAV = [{"name": "Cavern1", "open": True, "junctions": [
    {"x": 119, "y": 123, "z": 136, "kind": "stair", "closed": False,
     "why": "the fort level under the cavern's stair could not be followed to the rest of the fort (8000 tiles "
            "walked): no hatch; nobody can tell whether walls round the cavern's stair would shut that level in: "
            "left an open way"},
    {"x": 118, "y": 134, "z": 136, "kind": "stair", "closed": False, "refused": True,
     "gate": {"x": 118, "y": 134, "z": 137, "build": "hatch"}}]}]


@test("the seal line: each bare way down says why it has no closer (the junction's reason, its gate not built "
      "yet, a cavern entrance's), not a bare 'nothing to lock'")
def _():
    ops = [{"x": 119, "y": 123, "z": 136, "kind": "open", "source": "cavern junction Cavern1 (stair)"},
           {"x": 118, "y": 134, "z": 137, "kind": "open", "source": "cavern junction Cavern1 (stair)"},
           {"x": 5, "y": 6, "z": 7, "kind": "open", "source": "cavern entrance 4"},
           {"x": 1, "y": 2, "z": 3, "kind": "open", "source": "cavern junction Cavern1 (stair)"}]
    w = seal_open_words({}, ops[:3], CAV, -129)
    assert "x119 y123 elevation 7: the fort level under the cavern's stair could not be followed" in w, w
    assert "x118 y134 elevation 8: its hatch is not built yet (refused lately" in w, w
    assert "x5 y6 elevation -122: a cavern entrance with no door" in w, w
    assert bare_reasons(ops[3:], CAV) == ["its junction is no longer found there (walled, or moved)"]
    assert bare_reasons([{"x": 9, "y": 9, "z": 9}], []) == [""]


@test("the brain notes a junction with nothing to shut it, with the search's reason; the seal line counts a "
      "column's walls as walls round the cavern's stair")
def _():
    notes = []
    PCJ.junction_gates({"deep": {"caverns": CAV}, "map": {"elevation_offset": -129}}, [], notes)
    hit = [n for n in notes if "nothing to shut them" in n]
    assert hit and "x119 y123 elevation 7: the fort level under the cavern's stair could not be followed" in hit[0], \
        notes
    cav = [{"name": "Cavern1", "junctions": [{"x": 118, "y": 134, "z": 136, "through": True, "closer": "cavern_column",
                                              "closed": False, "gates": [{"build": "wall", "done": True},
                                                                         {"build": "wall", "done": False}]}]}]
    w = seal_open_words({}, [], cav, 0)
    assert "x118 y134 (1 of 2 walls round the cavern's stair over it)" in w, w


@test("files compile and stay under 60 KB (texluac where there is one)")
def _():
    import shutil
    import subprocess
    for f in ("ai-cavern-junctions.lua", "ai-threats-survey.lua"):
        p = LUA_DIR / f
        assert p.stat().st_size < 60 * 1024, (f, p.stat().st_size)
        luac = shutil.which("texluac") or shutil.which("luac5.3") or shutil.which("luac")
        if luac:
            r = subprocess.run([luac, "-p", str(p)], capture_output=True, text=True)
            assert r.returncode == 0, r.stderr


if __name__ == "__main__":
    finish()

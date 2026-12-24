"""(24 Dec) A second way in that no gate closed. C (x126 y128) and E (x121 y128), 5 Dec: a
stair two levels deep in a hillside and one tunnel tile, both level with open ground beside
them. fortify refused it ("a stair up, which walls and doors can't stand on") to the run's
end. Now: dug only where one hatch closes it, the gate planned before the first tile is
marked; an old one gets a door on its tunnel, or after 28 days is shut for good.

    python tests/test_secondway_gated.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import make_test, finish  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

import test_r32_wayin as R32  # noqa: E402
import planner  # noqa: E402,F401
from features import f_gates as F  # noqa: E402

LUA, B, W, G = R32.boot()
lt = LUA.table_from


def reset():
    W.reset()
    G.GATES = lt({"scanned": False})
    W.sw = True


LUA.execute("""local W, G = ...
W.sw = true
local old = reqscript
_G.reqscript = function(n)
  if n == 'ai-feat-gates' then return {SWITCH = {second_way = W.sw}} end
  if n == 'ai-builder' then return {load_projects = function() return W.persist['ai-overseer/projects'] or {list = {}} end} end
  return old(n)
end
G.reqscript = _G.reqscript""", W, G)
test = make_test(before=reset)


def hillside():
    """A second fort level (z 28, x 44-58, y 20-30) just under the ground, joined to the
    fort; the ground falls to z 28 at y <= 18: the shortest way up is at the slope's edge."""
    W.box(41, 25, 42, 25, 24, lt({"shape": "FLOOR"}))
    for z in range(24, 29):
        W.set(43, 25, z, lt({"shape": "STAIR_UP" if z == 24 else "STAIR_DOWN" if z == 28 else "STAIR_UPDOWN"}))
    W.box(44, 20, 58, 30, 28, lt({"shape": "FLOOR"}))
    for z in (29, 30):
        W.box(0, 0, 63, 18, z, lt({"shape": "EMPTY", "outside": True, "material": "AIR"}))
    W.box(0, 0, 63, 18, 28, lt({"shape": "FLOOR", "outside": True, "material": "SOIL"}))
    W.scan_inside()


def dig():
    return B.dig_way_in(lt({"second": True}), lt({"year": 253, "tick": 100}), False)


def scan():
    starts = lt({1: lt({"x": 25, "y": 25, "z": 24})})
    es, inside = G.find_entrances(starts, LUA.table())[0:2]
    G.GATES = lt({"scanned": True, "entrances": es, "inside": inside})
    G.mark_second_ways(es)
    return [es[i] for i in range(1, len(es) + 1) if es[i].kind == "surface"], starts


def fortify(e, style, starts):
    placed = []
    G.place_hook = lambda k, p: (placed.append((k, p.x, p.y, p.z)) or True)
    try:
        return G.fortify(e.id, style, starts), placed
    finally:
        G.place_hook = None


def old_way(boxes=None, open_at=((49, 18),)):
    """C's case as dug: stair top (50, 18, 30), stair up (50, 18, 29), tunnel (50, 19, 29), the
    fort's hall from y 20 on that level; open ground at open_at, z 29, beside stair and tunnel."""
    W.box(41, 25, 42, 25, 24, lt({"shape": "FLOOR"}))
    for z in range(24, 30):
        W.set(43, 25, z, lt({"shape": "STAIR_UP" if z == 24 else "STAIR_DOWN" if z == 29 else "STAIR_UPDOWN"}))
    W.box(43, 20, 58, 24, 29, lt({"shape": "FLOOR"}))
    W.box(44, 25, 58, 30, 29, lt({"shape": "FLOOR"}))
    W.set(50, 18, 30, lt({"shape": "STAIR_DOWN"}))
    W.set(50, 18, 29, lt({"shape": "STAIR_UP"}))
    W.set(50, 19, 29, lt({"shape": "FLOOR"}))
    for x, y in open_at:
        W.set(x, y, 29, lt({"shape": "FLOOR", "outside": True}))
        W.set(x, y, 30, lt({"shape": "EMPTY", "outside": True}))
    # (the open ground runs on to the map's edge under the slope)
    for y in range(0, 18):
        W.set(open_at[0][0], y, 29, lt({"shape": "FLOOR", "outside": True}))
        W.set(open_at[0][0], y, 30, lt({"shape": "EMPTY", "outside": True}))
    W.persist["ai-overseer/projects"] = lt({"next_id": 44, "list": lt({1: lt({
        "id": 43, "kind": "way_in", "second": True, "phase": "done", "z": 29,
        "area": lt({"x1": 50, "y1": 18, "x2": 50, "y2": 19, "z": 29}),
        "shaft_stairs": lt({1: lt({"x": 50, "y": 18, "z": 30}), 2: lt({"x": 50, "y": 18, "z": 29})}),
        "gallery": lt({1: lt({"x": 50, "y": 19})})})})})
    W.scan_inside()


@test("dug on a hillside: one hatch closes what is dug (the old plan took no gate)")
def _():
    hillside()
    r = dig()
    assert r.ok and r.second and r.gate, dict(r)
    W.dig_all()
    es, starts = scan()
    new = [e for e in es if e.second_way == r.project_id]
    assert len(new) == 1 and len(es) == 2, [(e.x, e.y, e.z, e.width, e.second_way) for e in es]
    f, placed = fortify(new[0], "plain", starts)
    assert f.ok and placed == [("H", r.gate.x, r.gate.y, r.gate.z)], (dict(f), placed)


@test("switch off (0.108.1's plan): the same hillside gets a way beside open ground that no hatch closes")
def _():
    hillside()
    W.sw = False
    r = dig()
    assert r.ok and not r.gate, dict(r)
    W.dig_all()
    es, starts = scan()
    f, placed = fortify(next(e for e in es if e.second_way == r.project_id), "plain", starts)
    assert not [p for p in placed if p[0] == "H"], (dict(r), dict(f), placed)


@test("no hatch would close it: nothing is marked")
def _():
    G2 = G.gate_dry_run
    try:
        G.gate_dry_run = lambda dug: (None, "no")
        r = dig()
    finally:
        G.gate_dry_run = G2
    assert not r.ok and r.rejected and "no gate would close" in r.error, dict(r)
    assert not [t for t in W.idx.values() if t.designated] and not W.persist["ai-overseer/projects"]


@test("C's way as dug (2 wide, a stair and its tunnel): a door on the tunnel tile closes it")
def _():
    old_way()
    es, starts = scan()
    e = next(e for e in es if e.second_way == 43)
    assert e.width == 2, e.width
    f, placed = fortify(e, "plain", starts)
    assert f.ok and [p for p in placed if p[0] == "d"] == [("d", 50, 19, 29)], (dict(f), placed)
    W.sw = False                       # the switch off: as before
    f, placed = fortify(e, "plain", starts)
    W.sw = True
    assert not placed or ("d", 50, 19, 29) not in placed, placed


@test("shut for good: the tunnel walled; refused when it is the only way out")
def _():
    old_way()
    es, starts = scan()
    e = next(e for e in es if e.second_way == 43)
    f, placed = fortify(e, "sealed", starts)
    assert f.ok and placed == [("Cw", 50, 19, 29)], (dict(f), placed)
    G.GATES.closed = lt({next(x.id for x in es if not x.second_way): True})
    f, placed = fortify(e, "sealed", starts)
    assert not f.ok and "no other way" in f.error and not placed, dict(f)


@test("cut: a dwarf on the way's own stair doesn't refuse the hatch (D, 5 Dec)")
def _():
    # a stair straight up out of the fort, open ground level with its middle tile
    for z, s in ((24, "STAIR_UP"), (25, "STAIR_UPDOWN"), (26, "STAIR_UPDOWN"), (27, "STAIR_UPDOWN"),
                 (28, "STAIR_UPDOWN"), (29, "STAIR_UPDOWN"), (30, "STAIR_DOWN")):
        W.set(41, 25, z, lt({"shape": s}))
    for x in range(42, 64):
        W.set(x, 25, 29, lt({"shape": "FLOOR", "outside": True}))
    W.scan_inside()
    es, _s = scan()
    e = next(e for e in es if e.x == 41)
    starts = lt({1: lt({"x": 25, "y": 25, "z": 24}), 2: lt({"x": 41, "y": 25, "z": 29})})
    got = G.plan_cut(e, starts, True)
    plan = got[0] if isinstance(got, tuple) else got
    assert plan and len(plan.hatches) == 1, got
    W.sw = False
    got = G.plan_cut(e, starts, True)
    W.sw = True
    assert "dwarves live" in str(got[1]), got


# --- the brain ---------------------------------------------------------------------------

def state(**e):
    way = dict({"id": 2, "kind": "surface", "x": 126, "y": 128, "z": 165, "width": 2, "sealed": False,
                "closing": False, "second_way": 43}, **e)
    return {"entrances": {"scanned": True, "gates_watch": {"on": True, "second_way_on": True}, "entrances": [
        {"id": 1, "kind": "surface", "x": 108, "y": 149, "z": 170, "sealed": True, "closed": False}, way]}}


def run(s, mem, day, props=None, cfg=None):
    props, notes = props if props is not None else [], []
    F.second_way_rule(s, SimpleNamespace(memory=mem, cfg=cfg or {}, now=1000 + day * 1200), props, notes)
    return [p for p in props if p.rule.startswith("second_way")], notes


def answer(mem, p, day, ok):
    F.record(p.action, {"ok": ok, "error": None if ok else "nothing fits"}, mem, 1000 + day * 1200)


@test("brain: open and no gate: asked every 3 days, shut for good from day 28, told when that is refused")
def _():
    mem, asked = SimpleNamespace(ext={}), []
    for day in range(0, 40):
        ps, notes = run(state(), mem, day)
        for p in ps:
            asked.append((day, p.action["style"]))
            answer(mem, p, day, False)
    assert asked[0] == (0, "plain") and all(b[0] - a[0] >= 3 for a, b in zip(asked, asked[1:])), asked
    walls = [d for d, st in asked if st == "sealed"]
    assert walls and 28 <= walls[0] <= 30, asked
    assert any("neither a gate nor a wall" in str(n) for n in run(state(), mem, 40)[1])


@test("brain: gated or being gated: nothing, counted afresh; the last way out never walled; switch off")
def _():
    mem = SimpleNamespace(ext={})
    run(state(), mem, 0)
    ps, notes = run(state(closing=True), mem, 30)               # planned, never built: its days go on, said
    assert not ps and any("not built yet" in str(n) for n in notes), notes
    assert not run(state(sealed=True), mem, 31)[0] and not mem.ext["gates"]["second_way"]
    s = state()
    run(s, mem, 28)
    s["entrances"]["entrances"][0]["closed"] = True
    ps, _n = run(s, mem, 60)
    assert ps and ps[0].action.get("style") == "plain", ps
    assert not run(state(), SimpleNamespace(ext={}), 0, cfg={"gates_second_way_on": False})[0]
    s = state()
    del s["entrances"]["gates_watch"]["second_way_on"]          # an older bridge
    assert not run(s, SimpleNamespace(ext={}), 0)[0]


if __name__ == "__main__":
    finish()

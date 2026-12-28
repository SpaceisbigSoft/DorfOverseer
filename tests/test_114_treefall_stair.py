"""(0.114 treefall) A stair built up to a dwarf stuck in a tree (lua/ai-tree-stair.lua, features/f_gates.py
stair_turn; on trial). The walk map is the rig's: whether DF joins a down stair to a branch is for the game.

    python tests/test_114_treefall_stair.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

_ns: dict = {"__file__": str(ROOT / "tests" / "test_114_treefall_pickers.py"), "__name__": "rig114"}
_src = (ROOT / "tests" / "test_114_treefall_pickers.py").read_text(encoding="utf-8")
exec(compile(_src[:_src.index("def move(")], "rig114", "exec"), _ns)
LUA, t, up, DAY = _ns["LUA"], _ns["t"], _ns["up"], _ns["DAY"]
SRC = (ROOT / "lua" / "ai-tree-stair.lua").read_text(encoding="utf-8")


def rig():
    """He holds on at 60,60,172, ground at z170; beside him, x61: open air down to a floor of the fort's walk group."""
    E, G, F, u = up(0)
    G.units[1] = None
    u.flags1 = t({"inactive": False})
    E.dfhack.units.isDead = lambda _u: False
    home = E.fort_interior().group
    for z, shape in ((172, "EMPTY"), (171, "EMPTY"), (170, "FLOOR")):
        G.shapes[f"61,60,{z}"] = shape
    G.groups["61,60,170"], G.groups["61,60,171"], G.groups["61,60,172"] = home, 0, 0
    E.df.building_type.Construction = "Construction"
    laid: list = []
    here: dict = {}

    def apply(mode, cells, z, x, y, *a):
        laid.append((cells[1].text, x, y, z))
        here[(x, y, z)] = t({"id": len(laid), "getType": lambda _b: "Construction"})
        return t({"build_designated": t({"value": 1})})
    E._B = t({"quickfort_apply": apply, "stat": lambda st, n: st[n].value if st[n] else 0})
    E._halt = t({"is_halted": lambda: False})
    E.dfhack.buildings = E.dfhack.buildings or t({})
    old = E.dfhack.buildings.findAtTile
    E.dfhack.buildings.findAtTile = lambda p: here.get((p.x, p.y, p.z)) or (old(p) if old else None)
    E.dfhack.buildings.deconstruct = lambda b: [here.pop(k) for k in [k for k in here if here[k].id == b.id]] and True
    S = LUA.execute("""local E, src = ...
    local old = E.reqscript
    local env = setmetatable({}, {__index = E})
    env.TIMER = nil
    E.reqscript = function(n)
        if n == 'ai-tree-stair' then return env elseif n == 'ai-builder' then return E._B elseif n == 'ai-status' then return E._halt end
        return old(n)
    end
    env.reqscript = function(n) if n == 'ai-gates' then return E end return E.reqscript(n) end
    assert(load(src, 'ai-tree-stair', 't', env))()
    return env""", E, SRC)
    G.advance(2 * DAY)
    E.stranded_citizens()
    return E, G, F, S, u, laid, here, home


def stands(G, here, spot, shape):
    G.shapes[f"{spot[0]},{spot[1]},{spot[2]}"] = shape
    here.pop(spot)


@test("lua: step by step from the ground, the next only when the one below stands; down again: over, the stair stays")
def _():
    E, G, F, S, u, laid, here, home = rig()
    assert S.build(t({"unit_id": 1, "dry_run": True})).up == 2 and not laid
    r = S.build(t({"unit_id": 1}))
    assert r.ok and laid == [("Cu", 61, 60, 170)], (dict(r), laid)
    G.advance(500)
    assert len(laid) == 1 and S.report().n == 1
    stands(G, here, (61, 60, 170), "STAIR_UP")
    G.advance(200)
    assert laid[1:] == [("Cx", 61, 60, 171)], laid
    stands(G, here, (61, 60, 171), "STAIR_UPDOWN")
    G.advance(200)
    assert laid[2:] == [("Cd", 61, 60, 172)], laid
    stands(G, here, (61, 60, 172), "STAIR_DOWN")
    G.advance(200)
    assert S.report().n == 1 and len(laid) == 3
    G.groups["60,60,172"] = home
    G.advance(200)
    assert S.report().n == 1 and S.report().done == 0             # (0.118: a way down is not down yet)
    u.pos.z, u.pos.x = 170, 63
    G.shapes["63,60,170"], G.groups["63,60,170"] = "FLOOR", home
    G.advance(200)
    assert S.report().n == 0 and S.report().done == 1 and len(laid) == 3
    assert "tree_stair_over" in [x.kind for x in F.section().log.values()] and F.section().tree_stair.done == 1


@test("lua: an enemy near: the unbuilt step is taken back, laid again once it is gone; halted: nothing is laid")
def _():
    E, G, F, S, u, laid, here, home = rig()
    assert S.build(t({"unit_id": 1})).ok
    _ns["_ns"]["beast"](G, 80, y=60, z=171, great=False)
    G.advance(200)
    assert not here and S.report().list[1].held and len(laid) == 1
    G.units[1] = None
    G.advance(200)
    assert len(laid) == 2 and here and not S.report().list[1].held
    stands(G, here, (61, 60, 170), "STAIR_UP")
    E._halt.is_halted = lambda: True
    G.advance(500)
    assert len(laid) == 2


@test("lua: dead: the unbuilt step goes; two weeks: given up; no open column, or ground nobody can walk to: refused")
def _():
    for how in ("dead", "late"):
        E, G, F, S, u, laid, here, home = rig()
        assert S.build(t({"unit_id": 1})).ok
        if how == "dead":
            E.dfhack.units.isDead = lambda _u: True
        G.advance(200 if how == "dead" else 14 * DAY + 200)
        assert S.report().n == 0 and S.report().given_up == 1 and not here, how
    for change in (("shapes", "61,60,171", "BRANCH"), ("groups", "61,60,170", 9999)):
        E, G, F, S, u, laid, here, home = rig()
        G[change[0]][change[1]] = change[2]
        r = S.build(t({"unit_id": 1}))
        assert not r.ok and r.no_site and not laid, change


@test("brain: off: the axe as ever; on: the stair for a fall of three levels or a tree nobody cut; refused or late: the axe")
def _():
    from features import f_gates
    from planner import Memory
    from switches_off import TRIAL
    assert f_gates.CONFIG["gates_tree_stair_on"] is False and "gates_tree_stair_on" in TRIAL

    def asked(m, now=100000, levels=1, on=True):
        r = {"id": 1, "name": "n", "cause": "no_path", "out_ticks": 5000, "out_days": 4, "x": 1, "y": 1, "z": 170,
             "perch": {"kind": "tree", "up": levels}}
        s = {"others_on_map": {"threats_that_can_reach_dwarves": 0}, "entrances": {"stranded": [r]}}
        props: list = []
        f_gates.tree_rule(s, SimpleNamespace(memory=m, cfg=dict(f_gates.CONFIG, gates_tree_stair_on=on), now=now), props, [])
        return [p.action["type"] for p in props]
    stair, fell = ["gates_tree_stair"], ["gates_fell_tree"]
    assert asked(Memory(), levels=5, on=False) == fell and asked(Memory()) == fell and asked(Memory(), levels=3) == stair
    m = Memory()
    f_gates.record({"type": "gates_fell_tree", "unit_id": 1}, {"ok": True}, m, 100000)
    assert asked(m, 101000) == [] and asked(m, 100000 + 3 * DAY) == stair and asked(m, 100000 + 3 * DAY, on=False) == fell
    f_gates.record({"type": "gates_tree_stair", "unit_id": 1}, {"ok": True}, m, 104000)
    assert asked(m, 105000) == [] and asked(m, 104000 + 10 * DAY) == fell
    m = Memory()
    f_gates.record({"type": "gates_tree_stair", "unit_id": 1}, {"ok": False, "waiting": True}, m, 100000)
    assert asked(m, levels=3) == stair
    f_gates.record({"type": "gates_tree_stair", "unit_id": 1}, {"ok": False, "no_site": True}, m, 100000)
    assert asked(m, levels=3) == fell


@test("brain: the effect is read from the later report")
def _():
    from effects import treefall_stair as e
    a = {"type": "gates_tree_stair", "unit_id": 5}
    check = e.EFFECTS[0]["check"]
    assert check({}, {}, a, {}) is None
    assert check({}, {"entrances": {"stranded": [{"id": 5}]}}, a, {}) is False
    # (0.114 round 2) off the list is down or dead: the stair's own watch says which
    now = lambda **t: {"entrances": {"stranded": [], "gates_watch": {"on": True, **({"tree_stair": t} if t else {})}}}      # noqa: E731
    assert check(now(), now(n=0, done=1, given_up=0), a, {}) is True
    assert check(now(), now(n=0, done=0, given_up=1), a, {}) is False
    assert check(now(done=2, given_up=0), now(n=1, done=2, given_up=0), a, {}) is None
    assert check(now(), {"entrances": {"stranded": []}}, a, {}) is None


if __name__ == "__main__":
    finish()
